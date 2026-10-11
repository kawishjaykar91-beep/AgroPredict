import pytest
from datetime import datetime, UTC, timedelta

def test_risk_provenance_mixed(operator_client, monkeypatch):
    """Test mixed provenance (simulated local + external weather) and trends."""
    now = datetime.now(UTC)
    
    # Add multiple readings for a trend (3 readings, simulated)
    for i in range(3):
        ts = (now - timedelta(hours=i)).isoformat()
        operator_client.post("/api/readings", json={
            "sensor_id": "test", 
            "type": "soil_moisture_pct", 
            "value": 60.0 + i * 3.0, 
            "unit": "%",
            "timestamp": ts, 
            "source": "simulator", 
            "kind": "simulated",
            "quality": "good", 
            "is_simulated": True
        })
        
    # Add one LIVE reading for a different sensor to trigger mixed-source
    operator_client.post("/api/readings", json={
        "sensor_id": "esp32-real-01", 
        "type": "air_temperature_c", 
        "value": 24.5, 
        "unit": "C",
        "timestamp": now.isoformat(), 
        "source": "esp32", 
        "kind": "measured",
        "quality": "good", 
        "is_simulated": False
    })

    import greenhouse.weather as weather
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: {
        "temperature_2m": 25.0,
        "relative_humidity_2m": 85.0,
        "precipitation": 0.0,
        "wind_speed_10m": 5.0,
        "cloud_cover": 20.0,
        "weather_code": 0,
        "retrieved_at": now.isoformat().replace("+00:00", "Z")
    })

    # 1. Current risk endpoint
    resp = operator_client.get("/api/risk/rice")
    assert resp.status_code == 200
    data = resp.json()
    assert data["provenance_summary"] == "mixed-source (live and simulated)"
    
    # Check historical trends
    trends = {t["sensor_type"]: t for t in data["historical_trends"]}
    assert "soil_moisture_pct" in trends
    sm_trend = trends["soil_moisture_pct"]
    assert sm_trend["trend"] == "falling" # From 66 to 60 is -6, so falling
    
    # 2. Forecast endpoint
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days: [
        {
            "time": (now + timedelta(hours=i)).isoformat().replace("+00:00", ""),
            "temperature_2m": 25.0,
            "relative_humidity_2m": 85.0,
            "precipitation": 0.0,
            "wind_speed_10m": 5.0,
            "cloud_cover": 20.0,
            "weather_code": 0
        } for i in range(2)
    ])
    
    resp_forecast = operator_client.get("/api/risk/rice/forecast?hours=2")
    assert resp_forecast.status_code == 200
    fdata = resp_forecast.json()
    assert len(fdata) == 2
    assumptions = fdata[0]["scenario_assumptions"]
    assert any("held constant" in a for a in assumptions)
