"""Database engine, session factory, and bootstrap helpers."""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

if TYPE_CHECKING:
    from greenhouse.config import Settings

log = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


# Default alert thresholds for the five actual sensor types.
# Values are reasonable lab/field defaults — operators should calibrate for
# their specific hardware and field conditions.
DEFAULT_THRESHOLDS: dict[str, tuple[float, float]] = {
    "air_temperature_c": (10.0, 40.0),     # BMP280 — warn outside 10–40 °C
    "pressure_hpa": (950.0, 1050.0),       # BMP280 — sea-level ± storm range
    "illuminance_lux": (100.0, 80000.0),   # BH1750 — low-light to direct sun
    "soil_moisture_pct": (25.0, 85.0),     # Capacitive — wilting to waterlogged
    "water_level_pct": (10.0, 90.0),       # Water-level — almost-empty to full
    # rain_detected is binary (0/1); threshold not useful here — handled by rule engine
}

DEFAULT_ACTUATORS: list[tuple[str, str]] = [
    ("fan", "Ventilation Fan"),
    ("pump", "Irrigation Pump"),
    ("light", "Grow Light"),
]


def normalize_database_url(database_url: str) -> str:
    """Normalize database connection URLs for SQLAlchemy 2.

    Replaces legacy or provider-specific 'postgres://' (Render, Supabase)
    with 'postgresql://'.
    """
    if database_url.startswith("postgres://"):
        return database_url.replace("postgres://", "postgresql://", 1)
    return database_url


def create_engine_for(database_url: str) -> Engine:
    """Create a SQLAlchemy engine appropriate for the given URL.

    For SQLite we relax the same-thread guard so FastAPI's thread-pool
    can use the session without complaint. Also normalizes postgres:// to postgresql://.
    """
    database_url = normalize_database_url(database_url)

    connect_args: dict[str, object] = {}
    engine_kwargs: dict[str, object] = {"future": True}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 30
        if database_url in ("sqlite:///:memory:", "sqlite://", "sqlite:///:memory:?cache=shared"):
            from sqlalchemy.pool import StaticPool
            engine_kwargs["poolclass"] = StaticPool
        else:
            from sqlalchemy.pool import NullPool
            engine_kwargs["poolclass"] = NullPool
    else:
        # Enable connection health checks for cloud PostgreSQL (e.g. Render / Supabase)
        engine_kwargs["pool_pre_ping"] = True
    return create_engine(database_url, connect_args=connect_args, **engine_kwargs)


def make_session_factory(engine: Engine) -> sessionmaker:
    """Build a session factory bound to the given engine."""
    return sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        future=True,
        expire_on_commit=False,
    )


def init_db(engine: Engine) -> None:
    """Create tables and seed defaults. Idempotent."""
    # Ensure SQLite parent directory exists when using a file-based URL.
    if engine.url.drivername.startswith("sqlite"):
        db_path = engine.url.database
        if db_path and db_path not in (":memory:", ""):
            parent = os.path.dirname(db_path)
            if parent:
                os.makedirs(parent, exist_ok=True)

    # Import models so they are registered on Base before create_all.
    from greenhouse import models  # noqa: F401

    Base.metadata.create_all(engine)

    # Ensure backward compatibility for columns if tables already exist across dialects
    try:
        from sqlalchemy import inspect
        inspector = inspect(engine)
        table_names = inspector.get_table_names()
        is_sqlite = engine.url.drivername.startswith("sqlite")
        dt_type = "DATETIME" if is_sqlite else "TIMESTAMP"

        with engine.connect() as conn:
            if "readings" in table_names:
                cols = {col["name"] for col in inspector.get_columns("readings")}
                if "retrieved_at" not in cols:
                    conn.exec_driver_sql(f"ALTER TABLE readings ADD COLUMN retrieved_at {dt_type}")
                if "owner_id" not in cols:
                    conn.exec_driver_sql("ALTER TABLE readings ADD COLUMN owner_id INTEGER")

                # Safe classification of legacy readings:
                # Do not automatically assign physical readings to user ID 1 unless verified
                # as the intended sole operator from the legacy single-tenant system.
                # If ownership cannot be established safely, readings remain unassigned (owner_id = NULL)
                # and are kept inaccessible to ordinary users by the query filters.
                user1_verified = False
                if "users" in table_names:
                    user_rows = conn.exec_driver_sql("SELECT id, username, role FROM users WHERE id = 1").mappings().all()
                    operator_count = conn.exec_driver_sql("SELECT COUNT(*) FROM users WHERE role IN ('operator', 'admin')").scalar()
                    if user_rows and operator_count == 1:
                        u1 = user_rows[0]
                        if u1.get("role") in ("operator", "admin"):
                            user1_verified = True

                if user1_verified:
                    if is_sqlite:
                        conn.exec_driver_sql("UPDATE readings SET owner_id = 1 WHERE owner_id IS NULL AND (is_simulated = 0 OR is_simulated IS FALSE)")
                    else:
                        conn.exec_driver_sql("UPDATE readings SET owner_id = 1 WHERE owner_id IS NULL AND is_simulated IS FALSE")
                else:
                    log.info("legacy physical readings kept unassigned; account ID 1 not verified as sole operator")
                conn.commit()

            if "alerts" in table_names:
                alert_cols = {col["name"] for col in inspector.get_columns("alerts")}
                if "owner_id" not in alert_cols:
                    conn.exec_driver_sql("ALTER TABLE alerts ADD COLUMN owner_id INTEGER")
                if "is_demo" not in alert_cols:
                    conn.exec_driver_sql("ALTER TABLE alerts ADD COLUMN is_demo BOOLEAN DEFAULT 0")
                conn.commit()

            if "users" in table_names:
                user_cols = {col["name"] for col in inspector.get_columns("users")}
                if "full_name" not in user_cols:
                    conn.exec_driver_sql("ALTER TABLE users ADD COLUMN full_name VARCHAR(128)")
                if "email" not in user_cols:
                    conn.exec_driver_sql("ALTER TABLE users ADD COLUMN email VARCHAR(128)")
                if "api_key" not in user_cols:
                    conn.exec_driver_sql("ALTER TABLE users ADD COLUMN api_key VARCHAR(64)")
                conn.commit()
    except Exception as exc:
        log.warning("migration check failed: %s", exc)

    _seed_defaults(engine)


def _seed_defaults(engine: Engine) -> None:
    """Insert default thresholds, actuators and crop config if absent."""
    from greenhouse.models import ActuatorState, CropConfig, Threshold

    factory = make_session_factory(engine)
    with factory() as session:
        for sensor_type, (mn, mx) in DEFAULT_THRESHOLDS.items():
            if not session.get(Threshold, sensor_type):
                session.add(Threshold(type=sensor_type, min_value=mn, max_value=mx))
        for actuator_id, name in DEFAULT_ACTUATORS:
            if not session.get(ActuatorState, actuator_id):
                session.add(ActuatorState(id=actuator_id, name=name, state="off"))
        # Seed default crop config (field_id = "default")
        if not session.query(CropConfig).filter_by(field_id="default").first():
            session.add(CropConfig(field_id="default"))
        session.commit()
    log.info("database initialized", extra={"ctx_url": str(engine.url)})


def seed_default_users(engine: Engine, settings: Settings) -> None:
    """Insert the demo operator and viewer accounts if they don't already exist.

    Idempotent, same as the threshold/actuator seeding above, so it's safe
    to call on every start.
    """
    from greenhouse import auth
    from greenhouse.models import User

    factory = make_session_factory(engine)
    with factory() as session:
        seeds = [
            (settings.seed_operator_username, settings.seed_operator_password, "operator", "op-device-key-default-32chars"),
            (settings.seed_viewer_username, settings.seed_viewer_password, "viewer", "vw-device-key-default-32chars"),
        ]
        for username, password, role, api_key in seeds:
            user = session.query(User).filter_by(username=username).first()
            if not user:
                session.add(
                    User(
                        username=username,
                        password_hash=auth.hash_password(password),
                        role=role,
                        api_key=api_key,
                    )
                )
            elif not user.api_key:
                user.api_key = api_key
        session.commit()
