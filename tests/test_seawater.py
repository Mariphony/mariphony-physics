"""Numerical tests for seawater sound-speed and absorption equations."""

import pytest
from pydantic import ValidationError

from mariphony_physics.seawater import (
    FrancoisGarrisonConditions,
    francois_garrison_components,
    sound_absorption_db_per_km,
    sound_speed_m_s,
)


def test_mackenzie_sound_speed_published_reference_value() -> None:
    assert sound_speed_m_s(temperature_c=15.0, salinity_psu=35.0, depth_m=0.0) == pytest.approx(
        1506.69, abs=0.01
    )


def test_mackenzie_sound_speed_increases_with_depth() -> None:
    surface_speed = sound_speed_m_s(temperature_c=10.0, salinity_psu=35.0, depth_m=0.0)
    deep_speed = sound_speed_m_s(temperature_c=10.0, salinity_psu=35.0, depth_m=1000.0)

    assert deep_speed > surface_speed
    assert deep_speed - surface_speed == pytest.approx(16.4675, abs=0.01)


@pytest.mark.parametrize(
    ("temperature", "salinity", "depth"),
    [(31.0, 35.0, 0.0), (10.0, 24.9, 0.0), (10.0, 35.0, 8001.0)],
)
def test_mackenzie_rejects_out_of_domain_conditions(
    temperature: float, salinity: float, depth: float
) -> None:
    with pytest.raises(ValidationError):
        sound_speed_m_s(temperature, salinity, depth)


def test_francois_garrison_terms_match_reference_case() -> None:
    terms = francois_garrison_components(
        temperature_c=4.0,
        salinity_psu=35.0,
        depth_m=1000.0,
        frequency_hz=200_000.0,
        ph=8.0,
    )

    assert terms.boric_acid_db_per_km == pytest.approx(0.09307, abs=0.00001)
    assert terms.magnesium_sulfate_db_per_km == pytest.approx(24.1398, abs=0.001)
    assert terms.pure_water_db_per_km == pytest.approx(15.5381, abs=0.001)
    assert terms.total_db_per_km == pytest.approx(
        terms.boric_acid_db_per_km + terms.magnesium_sulfate_db_per_km + terms.pure_water_db_per_km
    )


def test_total_absorption_is_sum_of_francois_garrison_components() -> None:
    args = {
        "temperature_c": 10.0,
        "salinity_psu": 35.0,
        "depth_m": 100.0,
        "frequency_hz": 10_000.0,
        "ph": 8.1,
    }

    expected = francois_garrison_components(**args).total_db_per_km

    assert sound_absorption_db_per_km(**args) == pytest.approx(expected)


def test_lower_ph_reduces_low_frequency_absorption() -> None:
    common_conditions = {
        "temperature_c": 10.0,
        "salinity_psu": 35.0,
        "depth_m": 100.0,
        "frequency_hz": 1000.0,
    }
    present_ocean = sound_absorption_db_per_km(**common_conditions, ph=8.1)
    acidified_scenario = sound_absorption_db_per_km(**common_conditions, ph=7.7)
    present_boric_term = francois_garrison_components(**common_conditions, ph=8.1)
    acidified_boric_term = francois_garrison_components(**common_conditions, ph=7.7)

    assert acidified_scenario < present_ocean
    assert acidified_boric_term.boric_acid_db_per_km < present_boric_term.boric_acid_db_per_km
    assert acidified_boric_term.magnesium_sulfate_db_per_km == pytest.approx(
        present_boric_term.magnesium_sulfate_db_per_km
    )


@pytest.mark.parametrize(
    ("frequency", "temperature", "salinity", "depth"),
    [
        (199.0, 10.0, 35.0, 0.0),
        (1000.0, 23.0, 35.0, 0.0),
        (600_000.0, -0.1, 35.0, 0.0),
        (600_000.0, 10.0, 41.0, 0.0),
        (600_000.0, 10.0, 35.0, 10_001.0),
    ],
)
def test_francois_garrison_rejects_out_of_range_parameters(
    frequency: float, temperature: float, salinity: float, depth: float
) -> None:
    with pytest.raises(ValidationError):
        FrancoisGarrisonConditions(
            temperature_c=temperature,
            salinity_psu=salinity,
            depth_m=depth,
            frequency_hz=frequency,
            ph=8.0,
        )


def test_francois_garrison_supports_high_frequency_domain() -> None:
    absorption = sound_absorption_db_per_km(
        temperature_c=25.0,
        salinity_psu=37.0,
        depth_m=5000.0,
        frequency_hz=800_000.0,
        ph=8.0,
    )

    assert absorption > 0.0
