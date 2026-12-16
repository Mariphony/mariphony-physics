import asyncio

from api.main import app
from httpx import ASGITransport, AsyncClient, Response


def api_request(
    method: str,
    path: str,
    body: dict[str, float | int] | None = None,
) -> Response:
    async def send() -> Response:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            return await client.request(method, path, json=body)

    return asyncio.run(send())


def test_health_and_openapi_are_available() -> None:
    health = api_request("GET", "/health")
    schema = api_request("GET", "/openapi.json")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert schema.status_code == 200
    assert set(schema.json()["paths"]) >= {
        "/v1/seawater/absorption",
        "/v1/particle-motion/field",
        "/v1/tank/modes",
    }


def test_absorption_endpoint_compares_ocean_acidification_scenarios() -> None:
    response = api_request(
        "POST",
        "/v1/seawater/absorption",
        body={
            "temperature_c": 15,
            "salinity_psu": 35,
            "depth_m": 1000,
            "baseline_ph": 8.2,
            "target_ph": 7.7,
            "frequency_min_hz": 200,
            "frequency_max_hz": 20000,
            "point_count": 24,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert len(result["frequency_hz"]) == 24
    assert result["sound_speed_m_s"] > 1400
    assert result["target_absorption_db_per_km"][0] < result["baseline_absorption_db_per_km"][0]
    assert result["low_frequency_range_increase_percent"] > 0


def test_particle_field_exposes_near_and_far_field_quantities() -> None:
    response = api_request(
        "POST",
        "/v1/particle-motion/field",
        body={
            "frequency_hz": 1000,
            "range_min_m": 0.1,
            "range_max_m": 100,
            "point_count": 32,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert len(result["distance_m"]) == 32
    assert result["kr"][0] < 1 < result["kr"][-1]
    assert result["near_field_boost_ratio_approx"][0] > 1
    assert abs(result["velocity_boost_ratio"][-1] - 1.0) < 1e-3
    assert all(value > 0 for value in result["particle_acceleration_m_s2"])


def test_tank_modes_returns_resonances_risk_and_field_slice() -> None:
    response = api_request(
        "POST",
        "/v1/tank/modes",
        body={
            "length_m": 1.2,
            "width_m": 0.8,
            "height_m": 0.9,
            "water_depth_m": 0.72,
            "target_frequency_hz": 1200,
            "grid_resolution": 8,
            "max_mode_order": 2,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["risk_score"] in {"SAFE", "CAUTION", "SEVERE_ARTIFACT"}
    assert result["schroeder_cutoff_hz"] > 0
    assert result["modes"]
    assert result["nearest_mode"]["frequency_hz"] > 0
    pressure = result["standing_wave_slice"]["pressure_norm"]
    motion = result["standing_wave_slice"]["particle_motion_norm"]
    assert len(pressure) == len(motion) == 9
    assert all(len(row) == 9 for row in pressure)
    assert abs(max(max(abs(value) for value in row) for row in pressure) - 1.0) < 1e-10
    assert abs(max(max(row) for row in motion) - 1.0) < 1e-10


def test_api_rejects_invalid_tank_water_depth() -> None:
    response = api_request(
        "POST",
        "/v1/tank/modes",
        body={"height_m": 0.5, "water_depth_m": 0.7},
    )

    assert response.status_code == 422
