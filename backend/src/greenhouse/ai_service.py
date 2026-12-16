"""AI Insights & Agricultural Chatbot orchestration service.

Combines controlled data retrieval (`ai_context.py`) with pluggable backend AI
providers (`ai_provider.py`) while strictly preserving existing deterministic
calculations (`risk_engine`, `irrigation`) and multi-tenant data isolation.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from greenhouse.ai_context import (
    build_chat_context_bundle,
    build_current_snapshot,
    compare_periods,
    query_historical_telemetry,
)
from greenhouse.ai_provider import (
    DEFAULT_GEMINI_MODEL,
    GEMINI_APPROVED_MODELS,
    GEMINI_MODEL_CATALOG,
    AiProviderUnavailableError,
    AiQuotaExceededError,
    generate_chat_completion,
    resolve_provider_status,
)
from greenhouse.config import Settings
from greenhouse.models import AiConversation, AiInsightRecord, AiMessage, AiUsageEvent, User, utc_now

log = logging.getLogger(__name__)

INSIGHTS_SYSTEM_PROMPT = """You are an Agronomic Telemetry & Crop Intelligence Analyst assisting operators of an Agricultural Intelligence Platform.

STRICT SCIENTIFIC & HONESTY RULES (NON-NEGOTIABLE):
1. Use ONLY the numeric measurements, timestamps, calculations, and metadata supplied in the JSON context. NEVER invent readings, weather values, or historical statistics.
2. Preserve exact source & provenance distinctions:
   - BMP280 measures air temperature and barometric pressure ONLY (it has NO humidity sensor).
   - Relative humidity and rainfall come from external Open-Meteo weather data.
   - Soil moisture is SIMULATED (labelled simulated) because the physical sensor is faulty/isolated.
   - HW-103 is a surface-wetness detector, NOT a validated leaf-wetness-duration instrument.
   - VPD is an ESTIMATE combining local temperature with external humidity.
   - Water level % is uncalibrated if flagged as uncalibrated.
3. Environmental disease suitability is NOT confirmed disease infection. Never diagnose a disease or recommend automatic pesticide spraying based solely on suitability scores.
4. Highlight any stale sensors, missing inputs, or forecast uncertainty (>48h indicative only).
5. Do NOT overwrite or recalculate ET0, ETc, or disease suitability scores; interpret the platform's computed values.

Respond strictly as a valid JSON object with these exact keys:
{
  "environmental_insight": "Concise paragraph interpreting current ESP32 readings, 24h/7d trends, and sensor freshness/staleness.",
  "crop_health_insight": "Concise paragraph interpreting crop heat stress, mixed-source VPD, and top disease suitability drivers (stating suitability != confirmed disease).",
  "forecast_insight": "Concise paragraph interpreting upcoming Open-Meteo forecast and +24h/+48h/+72h disease/heat risks.",
  "water_management_insight": "Concise paragraph interpreting ET0, Kc, ETc, effective rainfall, 3-day demand, and simulated soil-moisture caveats.",
  "key_takeaways": ["Short actionable monitoring bullet 1", "Short actionable bullet 2", "Short actionable bullet 3"]
}"""


CHAT_SYSTEM_PROMPT = """You are the Agricultural Intelligence Assistant for a Precision Greenhouse & Field Monitoring Platform.

STRICT GROUNDING & TRANSPARENCY RULES:
1. Answer using ONLY facts, dates, counts, aggregations, disease profiles, irrigation metrics, and alerts present in the supplied platform JSON context.
2. If data is missing, stale, or has count=0 for a requested period, explicitly state that no records exist for that period — NEVER fabricate or extrapolate missing history.
3. Always distinguish data types when citing values:
   - Measured ESP32 physical sensors (BMP280 temp/pressure, BH1750 light, HW-103 surface wetness, water level ADC)
   - Simulated soil moisture (explicitly note it is SIMULATED)
   - External weather / forecast (Open-Meteo)
   - Calculated / mixed-source estimates (VPD estimate, FAO-56 ET0/ETc, disease environmental suitability)
4. Environmental disease suitability is NOT confirmed disease diagnosis. When suitability is elevated, advise field scouting for characteristic symptoms before treatment.
5. Never invent pesticide brand names, chemical dosages, or mixing instructions; refer users to locally registered product labels and agricultural extension advisories.
6. Clearly cite the analyzed date/time window and sources at the end of your answer in concise bullet points.
Keep responses structured, practical, accurate, and easy to read for farmers and agronomic evaluators."""


def _build_deterministic_facts(
    snapshot: dict[str, Any],
    hist_7d: dict[str, Any],
    comparison_24h: dict[str, Any],
) -> list[str]:
    """Build factual bullet points strictly from verified platform calculations (no AI invention)."""
    facts: list[str] = []
    field = snapshot["field"]
    sensors = snapshot["sensors_latest"]
    health = snapshot["crop_health"]
    irrig = snapshot["irrigation"]

    facts.append(
        f"Active Crop Context: {field['crop_name']} ({field['crop_id']}) at '{field['growth_stage']}' growth stage ({field['location_name']})."
    )

    temp = sensors.get("air_temperature_c")
    if temp:
        stale_tag = " [STALE]" if temp["is_stale"] else " [LIVE]"
        facts.append(
            f"Air Temperature (ESP32 BMP280{stale_tag}): {temp['value']} {temp['unit']} (updated {temp['timestamp_utc']})."
        )
    else:
        facts.append("Air Temperature (ESP32 BMP280): unavailable.")

    sm = sensors.get("soil_moisture_pct")
    if sm:
        facts.append(
            f"Soil Moisture [SIMULATED]: {sm['value']}% ({irrig['moisture_status']}, target band {irrig['optimal_soil_moisture_min']:.0f}–{irrig['optimal_soil_moisture_max']:.0f}%)."
        )

    wx = snapshot["weather_current"]
    if wx.get("temperature_c") is not None or wx.get("relative_humidity_pct") is not None:
        facts.append(
            f"External Weather (Open-Meteo): {wx.get('temperature_c')} °C, RH {wx.get('relative_humidity_pct')}%, "
            f"precip {wx.get('precipitation_mm')} mm, wind {wx.get('wind_speed_kmh')} km/h."
        )

    facts.append(
        f"Crop Thermal & VPD Status: heat_stress={health['heat_stress']}, "
        f"VPD={health['vpd_kpa']} kPa ({health['vpd_status']}, mixed-source estimate: {health['vpd_source']})."
    )

    top_disease = max(
        health["diseases"],
        key=lambda d: d["suitability_score"] if d["suitability_score"] is not None else -1.0,
        default=None,
    )
    if top_disease:
        facts.append(
            f"Highest Environmental Disease Suitability (NOT diagnosis): {top_disease['disease']} at "
            f"{top_disease['suitability_score']}% ({top_disease['risk_level']})."
        )

    facts.append(
        f"FAO-56 Water Balance: ET0={irrig['et0_today_mm']} mm/d, Kc={irrig['kc']}, ETc={irrig['etc_today_mm']} mm/d, "
        f"3-day net demand={irrig['forecast_net_water_demand_3day_mm']} mm. Advisory: {irrig['advisory_message']}"
    )

    temp_hist = hist_7d.get("sensors", {}).get("air_temperature_c", {})
    if temp_hist.get("count", 0) > 0:
        facts.append(
            f"7-Day Temperature Archive ({temp_hist['count']} measured readings): min {temp_hist['min']} °C, "
            f"avg {temp_hist['avg']} °C, max {temp_hist['max']} °C."
        )

    comp_temp = comparison_24h.get("comparisons", {}).get("air_temperature_c", {})
    if "avg_delta" in comp_temp:
        facts.append(
            f"24h vs Prior 24h Air Temp Mean Delta: {comp_temp['avg_delta']:+.2f} °C."
        )

    return facts


def _parse_insights_json(raw_text: str) -> dict[str, Any]:
    """Parse structured JSON from LLM output safely, falling back gracefully if fenced/prose."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"(\{.*\})", cleaned, flags=re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(1)

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            takeaways = parsed.get("key_takeaways")
            if not isinstance(takeaways, list):
                takeaways = []
            return {
                "environmental_insight": str(parsed.get("environmental_insight") or "").strip(),
                "crop_health_insight": str(parsed.get("crop_health_insight") or "").strip(),
                "forecast_insight": str(parsed.get("forecast_insight") or "").strip(),
                "water_management_insight": str(parsed.get("water_management_insight") or "").strip(),
                "key_takeaways": [str(x) for x in takeaways if str(x).strip()],
            }
    except ValueError:
        pass

    # Graceful fallback if provider returned plain prose
    return {
        "environmental_insight": raw_text.strip(),
        "crop_health_insight": "",
        "forecast_insight": "",
        "water_management_insight": "",
        "key_takeaways": [],
    }


def _record_usage_event(
    db: Session,
    model: str,
    endpoint: str,
    status_val: str,
) -> None:
    """Record application-tracked request count for an AI model (distinct from official quotas)."""
    if not model:
        return
    try:
        db.add(AiUsageEvent(model=model, endpoint=endpoint, status=status_val))
        db.commit()
    except Exception as exc:
        log.warning("Failed to record AiUsageEvent: %s", exc)
        db.rollback()


def get_approved_models_usage(db: Session) -> list[dict[str, Any]]:
    """Return independent UTC-today application-tracked usage stats for both approved Gemini models."""
    today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    rows = (
        db.execute(
            select(AiUsageEvent)
            .where(AiUsageEvent.model.in_(GEMINI_APPROVED_MODELS))
            .where(AiUsageEvent.created_at >= today_start)
            .order_by(desc(AiUsageEvent.created_at))
        )
        .scalars()
        .all()
    )

    stats: dict[str, dict[str, Any]] = {
        mid: {"total": 0, "quota_errors": 0, "last_quota_at": None}
        for mid in GEMINI_APPROVED_MODELS
    }
    for row in rows:
        bucket = stats.get(row.model)
        if bucket is None:
            continue
        bucket["total"] += 1
        if row.status == "quota_exceeded":
            bucket["quota_errors"] += 1
            if bucket["last_quota_at"] is None:
                bucket["last_quota_at"] = row.created_at.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z")

    items: list[dict[str, Any]] = []
    for mid in GEMINI_APPROVED_MODELS:
        meta = GEMINI_MODEL_CATALOG[mid]
        st = stats[mid]
        items.append(
            {
                "id": meta["id"],
                "display_name": meta["display_name"],
                "badge": meta["badge"],
                "intended_for": meta["intended_for"],
                "usage_today": st["total"],
                "quota_errors_today": st["quota_errors"],
                "last_quota_error_at": st["last_quota_at"],
                "usage_note": (
                    "Application-tracked requests sent today (UTC). Official Google Gemini quota limits "
                    "are not reported by this API."
                ),
            }
        )
    return items


async def generate_agricultural_insights(
    db: Session,
    user: User,
    settings: Settings,
    *,
    crop_id: str | None = None,
    growth_stage: str | None = None,
    field_id: str = "default",
    focus: str = "all",
    model: str | None = None,
) -> dict[str, Any]:
    """Generate structured AI agricultural insights grounded in controlled farm data."""
    from datetime import timedelta

    now = datetime.now(UTC)
    snapshot = build_current_snapshot(
        db,
        user,
        settings,
        crop_id=crop_id,
        growth_stage=growth_stage,
        field_id=field_id,
    )
    hist_7d = query_historical_telemetry(
        db, user, settings, now - timedelta(days=7), now, sensor_types=["air_temperature_c", "pressure_hpa", "illuminance_lux", "soil_moisture_pct", "rainfall_mm"]
    )
    comp_24h = compare_periods(
        db,
        user,
        settings,
        current_start=now - timedelta(hours=24),
        current_end=now,
        previous_start=now - timedelta(hours=48),
        previous_end=now - timedelta(hours=24),
        label_current="last_24h",
        label_previous="prior_24h",
    )

    deterministic_facts = _build_deterministic_facts(snapshot, hist_7d, comp_24h)
    provider_status = resolve_provider_status(settings)
    selected_model = (
        (model or provider_status.model or DEFAULT_GEMINI_MODEL).strip()
        if provider_status.provider == "gemini"
        else (model or provider_status.model).strip()
    )
    missing_warnings = list(snapshot["crop_health"]["missing_inputs"])
    for sname, sdata in snapshot["sensors_latest"].items():
        if sdata.get("is_stale"):
            missing_warnings.append(f"{sname} reading is stale ({sdata['age_minutes']} min old)")

    provenance_notes = list(snapshot["scientific_disclosures"])
    eff_crop = snapshot["field"]["crop_id"]
    eff_stage = snapshot["field"]["growth_stage"]

    if not provider_status.available:
        result_payload = {
            "status": "unavailable",
            "ai_available": False,
            "provider": provider_status.provider,
            "model": selected_model,
            "error": provider_status.reason,
            "error_code": "provider_unavailable",
            "crop_id": eff_crop,
            "growth_stage": eff_stage,
            "focus": focus,
            "generated_at": now.isoformat().replace("+00:00", "Z"),
            "environmental_insight": None,
            "crop_health_insight": None,
            "forecast_insight": None,
            "water_management_insight": None,
            "key_takeaways": [],
            "deterministic_facts": deterministic_facts,
            "data_provenance_notes": provenance_notes,
            "missing_or_stale_warnings": missing_warnings,
        }
        _save_insight_record(db, user.id, field_id, eff_crop, eff_stage, focus, "unavailable", provider_status.provider, selected_model, result_payload)
        return result_payload

    context_payload = {
        "requested_focus": focus,
        "snapshot": snapshot,
        "historical_7d_summary": hist_7d,
        "comparison_24h_vs_prior_24h": comp_24h,
    }
    user_prompt = (
        f"Analyze the following sanitized Agricultural Intelligence Platform data for crop='{eff_crop}' "
        f"(stage='{eff_stage}'), requested focus='{focus}'.\n\n"
        f"PLATFORM_DATA_JSON:\n{json.dumps(context_payload, default=str, separators=(',', ':'))}"
    )

    try:
        completion = await generate_chat_completion(
            settings,
            [{"role": "user", "content": user_prompt}],
            system_prompt=INSIGHTS_SYSTEM_PROMPT,
            temperature=0.2,
            model_override=selected_model or None,
        )
        sections = _parse_insights_json(completion.text)
        _record_usage_event(db, completion.model, "insights", "success")
        result_payload = {
            "status": "generated",
            "ai_available": True,
            "provider": completion.provider,
            "model": completion.model,
            "error": None,
            "error_code": None,
            "crop_id": eff_crop,
            "growth_stage": eff_stage,
            "focus": focus,
            "generated_at": now.isoformat().replace("+00:00", "Z"),
            "environmental_insight": sections["environmental_insight"],
            "crop_health_insight": sections["crop_health_insight"],
            "forecast_insight": sections["forecast_insight"],
            "water_management_insight": sections["water_management_insight"],
            "key_takeaways": sections["key_takeaways"],
            "deterministic_facts": deterministic_facts,
            "data_provenance_notes": provenance_notes,
            "missing_or_stale_warnings": missing_warnings,
        }
        _save_insight_record(db, user.id, field_id, eff_crop, eff_stage, focus, "generated", completion.provider, completion.model, result_payload)
        return result_payload

    except AiQuotaExceededError as exc:
        _record_usage_event(db, selected_model, "insights", "quota_exceeded")
        result_payload = {
            "status": "unavailable",
            "ai_available": False,
            "provider": provider_status.provider,
            "model": selected_model,
            "error": str(exc),
            "error_code": "quota_exceeded",
            "crop_id": eff_crop,
            "growth_stage": eff_stage,
            "focus": focus,
            "generated_at": now.isoformat().replace("+00:00", "Z"),
            "environmental_insight": None,
            "crop_health_insight": None,
            "forecast_insight": None,
            "water_management_insight": None,
            "key_takeaways": [],
            "deterministic_facts": deterministic_facts,
            "data_provenance_notes": provenance_notes,
            "missing_or_stale_warnings": missing_warnings,
        }
        _save_insight_record(db, user.id, field_id, eff_crop, eff_stage, focus, "unavailable", provider_status.provider, selected_model, result_payload)
        return result_payload

    except AiProviderUnavailableError as exc:
        _record_usage_event(db, selected_model, "insights", "unavailable")
        result_payload = {
            "status": "unavailable",
            "ai_available": False,
            "provider": provider_status.provider,
            "model": selected_model,
            "error": str(exc),
            "error_code": "provider_unavailable",
            "crop_id": eff_crop,
            "growth_stage": eff_stage,
            "focus": focus,
            "generated_at": now.isoformat().replace("+00:00", "Z"),
            "environmental_insight": None,
            "crop_health_insight": None,
            "forecast_insight": None,
            "water_management_insight": None,
            "key_takeaways": [],
            "deterministic_facts": deterministic_facts,
            "data_provenance_notes": provenance_notes,
            "missing_or_stale_warnings": missing_warnings,
        }
        _save_insight_record(db, user.id, field_id, eff_crop, eff_stage, focus, "unavailable", provider_status.provider, selected_model, result_payload)
        return result_payload


def _save_insight_record(
    db: Session,
    owner_id: int,
    field_id: str,
    crop_id: str,
    growth_stage: str,
    focus: str,
    status_val: str,
    provider: str,
    model: str,
    payload: dict[str, Any],
) -> None:
    try:
        rec = AiInsightRecord(
            owner_id=owner_id,
            field_id=field_id,
            crop_id=crop_id,
            growth_stage=growth_stage,
            focus=focus,
            status=status_val,
            provider=provider,
            model=model,
            payload_json=json.dumps(payload, default=str),
        )
        db.add(rec)
        db.commit()
    except Exception as exc:
        log.warning("Failed to persist AiInsightRecord: %s", exc)
        db.rollback()


def _format_unavailable_chat_evidence(bundle: dict[str, Any], reason: str) -> str:
    """When AI provider is unavailable, return an honest error notice + retrieved database facts."""
    snap = bundle["snapshot"]
    field = snap["field"]
    win = bundle["analysis_window"]
    sensors = bundle["historical_telemetry"]["sensors"]
    irrig = snap["irrigation"]

    lines = [
        f"AI Assistant Unavailable: {reason}",
        "",
        "Retrieved Verified Platform Evidence (Non-AI Deterministic Summary):",
        f"- Active Crop & Stage: {field['crop_name']} ({field['growth_stage']})",
        f"- Analyzed Window: {win['label']} ({win['from_utc']} to {win['to_utc']})",
    ]
    temp_h = sensors.get("air_temperature_c", {})
    if temp_h.get("count", 0) > 0:
        lines.append(
            f"- Air Temperature (ESP32 measured, n={temp_h['count']}): avg {temp_h['avg']} °C, min {temp_h['min']} °C, max {temp_h['max']} °C"
        )
    sm_h = sensors.get("soil_moisture_pct", {})
    if sm_h.get("count", 0) > 0:
        lines.append(
            f"- Soil Moisture (SIMULATED, n={sm_h['count']}): avg {sm_h['avg']}%, latest {sm_h['last_value']}%"
        )
    lines.append(
        f"- Disease Risk Summary (Environmental Suitability, NOT diagnosis): overall={snap['crop_health']['overall_risk']}, heat_stress={snap['crop_health']['heat_stress']}"
    )
    lines.append(
        f"- Irrigation (FAO-56): ET0={irrig['et0_today_mm']} mm/d, Kc={irrig['kc']}, ETc={irrig['etc_today_mm']} mm/d, net demand={irrig['net_water_demand_today_mm']} mm"
    )
    return "\n".join(lines)


async def send_chat_message(
    db: Session,
    user: User,
    settings: Settings,
    conversation: AiConversation,
    *,
    question: str,
    model: str | None = None,
    crop_id: str | None = None,
    growth_stage: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> tuple[AiMessage, AiMessage, dict[str, Any]]:
    """Persist user question, pull controlled analytics, invoke selected model, persist assistant turn."""
    provider_status = resolve_provider_status(settings)
    selected_model = (
        (model or provider_status.model or DEFAULT_GEMINI_MODEL).strip()
        if provider_status.provider == "gemini"
        else (model or provider_status.model).strip()
    )
    selected_display_name = GEMINI_MODEL_CATALOG.get(selected_model, {}).get(
        "display_name", selected_model
    )

    # Update conversation crop context if supplied
    if crop_id:
        conversation.crop_id = crop_id
    if growth_stage:
        conversation.growth_stage = growth_stage
    if conversation.title == "New Agricultural Consultation":
        snippet = question.strip().replace("\n", " ")
        conversation.title = snippet[:64] + ("..." if len(snippet) > 64 else "")
    conversation.updated_at = utc_now()

    user_msg = AiMessage(
        conversation_id=conversation.id,
        role="user",
        content=question.strip(),
        metadata_json=json.dumps(
            {
                "requested_model": selected_model,
                "crop_id": conversation.crop_id,
                "growth_stage": conversation.growth_stage,
                "from_date": from_date.isoformat() if from_date else None,
                "to_date": to_date.isoformat() if to_date else None,
            }
        ),
    )
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    # Pull recent history BEFORE appending the new turn context (up to 6 prior messages across all models)
    prior_rows = (
        db.execute(
            select(AiMessage)
            .where(AiMessage.conversation_id == conversation.id)
            .where(AiMessage.id < user_msg.id)
            .order_by(desc(AiMessage.id))
            .limit(6)
        )
        .scalars()
        .all()
    )
    prior_rows = list(reversed(prior_rows))

    bundle = build_chat_context_bundle(
        db,
        user,
        settings,
        question=question,
        crop_id=conversation.crop_id,
        growth_stage=conversation.growth_stage,
        field_id=conversation.field_id,
        from_date=from_date,
        to_date=to_date,
    )

    transparency = dict(bundle["transparency"])

    llm_messages: list[dict[str, str]] = []
    for m in prior_rows:
        content = m.content
        if m.role == "assistant" and content.startswith("AI Assistant Unavailable:"):
            # Condense prior fallback evidence walls to the summary header line so context stays slim
            content = content.splitlines()[0][:240]
        llm_messages.append(
            {"role": m.role if m.role in ("user", "assistant") else "user", "content": content}
        )
    current_turn_prompt = (
        f"USER QUESTION: {question.strip()}\n\n"
        f"CONTROLLED_AGRICULTURAL_CONTEXT_JSON:\n{json.dumps(bundle, default=str, separators=(',', ':'))}"
    )
    llm_messages.append({"role": "user", "content": current_turn_prompt})

    if not provider_status.available:
        reply_text = _format_unavailable_chat_evidence(
            bundle, provider_status.reason or "AI service is unavailable."
        )
        meta = {
            **transparency,
            "ai_available": False,
            "ai_status": "unavailable",
            "provider": provider_status.provider,
            "model": selected_model,
            "model_display_name": selected_display_name,
            "error": provider_status.reason,
            "error_code": "provider_unavailable",
        }
    else:
        try:
            completion = await generate_chat_completion(
                settings,
                llm_messages,
                system_prompt=CHAT_SYSTEM_PROMPT,
                temperature=0.2,
                model_override=selected_model or None,
            )
            _record_usage_event(db, completion.model, "chat", "success")
            reply_text = completion.text
            used_display = GEMINI_MODEL_CATALOG.get(completion.model, {}).get(
                "display_name", completion.model
            )
            meta = {
                **transparency,
                "ai_available": True,
                "ai_status": "generated",
                "provider": completion.provider,
                "model": completion.model,
                "model_display_name": used_display,
                "error": None,
                "error_code": None,
            }
        except AiQuotaExceededError as exc:
            _record_usage_event(db, selected_model, "chat", "quota_exceeded")
            reply_text = _format_unavailable_chat_evidence(bundle, str(exc))
            meta = {
                **transparency,
                "ai_available": False,
                "ai_status": "quota_exceeded",
                "provider": provider_status.provider,
                "model": selected_model,
                "model_display_name": selected_display_name,
                "error": str(exc),
                "error_code": "quota_exceeded",
            }
        except AiProviderUnavailableError as exc:
            _record_usage_event(db, selected_model, "chat", "unavailable")
            reply_text = _format_unavailable_chat_evidence(bundle, str(exc))
            meta = {
                **transparency,
                "ai_available": False,
                "ai_status": "unavailable",
                "provider": provider_status.provider,
                "model": selected_model,
                "model_display_name": selected_display_name,
                "error": str(exc),
                "error_code": "provider_unavailable",
            }

    assistant_msg = AiMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=reply_text,
        metadata_json=json.dumps(meta, default=str),
    )
    conversation.updated_at = utc_now()
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return user_msg, assistant_msg, meta
