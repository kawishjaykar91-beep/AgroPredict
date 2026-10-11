import pytest
from datetime import datetime, UTC, timedelta

def test_forecast_horizon_hours(operator_client, monkeypatch):
    """Test that risk forecast maps weather properly and calculates horizon_hours."""
    now = datetime.now(UTC)
    
    # Mock weather.get_forecast to return a dummy forecast skipping to +24h and +48h
    # to prove horizon_h is based on time, not index
    mock_forecast = [
        {
            "time": (now + timedelta(hours=24)).isoformat(),
            "temperature_2m": 35.0, # High temp
            "relative_humidity_2m": 95.0, # High humidity
            "precipitation": 0.0,
            "wind_speed_10m": 5.0,
            "cloud_cover": 20.0,
            "weather_code": 0,
            "provider": "open-meteo",
            "kind": "forecast"
        },
        {
            "time": (now + timedelta(hours=48)).isoformat(),
            "temperature_2m": 25.0,
            "relative_humidity_2m": 50.0,
            "precipitation": 0.0,
            "wind_speed_10m": 5.0,
            "cloud_cover": 20.0,
            "weather_code": 0,
            "provider": "open-meteo",
            "kind": "forecast"
        }
    ]

    import greenhouse.weather as weather
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days: mock_forecast)

    resp = operator_client.get("/api/risk/rice/forecast?hours=72")
    assert resp.status_code == 200
    data = resp.json()
    
    assert len(data) == 2
    
    # Check horizon hours (should be ~24 and ~48, not 0 and 1)
    assert 23 <= data[0]["horizon_hours"] <= 24
    assert 47 <= data[1]["horizon_hours"] <= 48
    
    # Check kind
    assert data[0]["kind"] == "forecast"
    assert data[1]["kind"] == "forecast"
    
def test_forecast_missing_variables(operator_client, monkeypatch):
    """Test that missing forecast variables (e.g. humidity) gracefully degrade."""
    now = datetime.now(UTC)
    mock_forecast = [
        {
            "time": (now + timedelta(hours=1)).isoformat(),
            "temperature_2m": 25.0,
            "relative_humidity_2m": None, # Missing!
            "precipitation": 0.0,
            "wind_speed_10m": 5.0,
            "cloud_cover": 20.0,
            "weather_code": 0,
            "provider": "open-meteo",
            "kind": "forecast"
        }
    ]

    import greenhouse.weather as weather
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days: mock_forecast)

    resp = operator_client.get("/api/risk/rice/forecast?hours=24")
    assert resp.status_code == 200
    data = resp.json()
    
    assert len(data) == 1
    # Missing humidity means we cannot assess rice blast properly
    assert any("relative humidity" in x for x in data[0]["missing_inputs"])

def test_forecast_timezone_robustness(operator_client, monkeypatch):
    """Test that equivalent timestamps with different offsets produce the same horizon."""
    now = datetime.now(UTC)
    
    # +24h from now, in UTC (naive string, matching existing contract)
    naive_utc_str = (now + timedelta(hours=24)).replace(tzinfo=None).isoformat()
    
    # +48h from now, but represented with a +05:30 offset
    from datetime import timezone
    tz_530 = timezone(timedelta(hours=5, minutes=30))
    aware_530_str = (now + timedelta(hours=48)).astimezone(tz_530).isoformat()
    
    mock_forecast = [
        {
            "time": naive_utc_str,
            "temperature_2m": 25.0,
            "relative_humidity_2m": 50.0,
            "precipitation": 0.0,
            "wind_speed_10m": 5.0,
            "cloud_cover": 20.0,
            "weather_code": 0,
            "provider": "open-meteo",
            "kind": "forecast"
        },
        {
            "time": aware_530_str,
            "temperature_2m": 25.0,
            "relative_humidity_2m": 50.0,
            "precipitation": 0.0,
            "wind_speed_10m": 5.0,
            "cloud_cover": 20.0,
            "weather_code": 0,
            "provider": "open-meteo",
            "kind": "forecast"
        }
    ]

    import greenhouse.weather as weather
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days: mock_forecast)

    resp = operator_client.get("/api/risk/rice/forecast?hours=72")
    assert resp.status_code == 200
    data = resp.json()
    
    assert len(data) == 2
    
    # First should be ~24h
    assert 23 <= data[0]["horizon_hours"] <= 24
    
    # Second should be ~48h despite the +05:30 offset in the string
    assert 47 <= data[1]["horizon_hours"] <= 48
    
    # Both should be normalized to UTC in forecast_time
    assert data[0]["forecast_time"].endswith("+00:00") or data[0]["forecast_time"].endswith("Z") or "+00:00" in data[0]["forecast_time"]
    assert data[1]["forecast_time"].endswith("+00:00") or data[1]["forecast_time"].endswith("Z") or "+00:00" in data[1]["forecast_time"]
