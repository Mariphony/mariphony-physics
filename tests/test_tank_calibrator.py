"""Numerical tests for rectangular tank modes and distortion screening."""

import pytest

from mariphony_physics.tank_calibrator import (
    RectangularTank,
    TankBoundaryCondition,
    assess_experiment_frequency,
    rectangular_tank_modes,
    schroeder_frequency_hz,
)


@pytest.fixture
def tank() -> RectangularTank:
    """Return a rectangular tank with distinct dimensions."""
    return RectangularTank(length_m=4.0, width_m=2.0, water_depth_m=1.0)


def test_rigid_tank_modes_exclude_zero_mode_and_have_expected_axial_frequencies(
    tank: RectangularTank,
) -> None:
    modes = rectangular_tank_modes(
        tank,
        sound_speed_m_s=1500.0,
        max_mode_indices=(1, 1, 1),
    )
    mode_frequencies = {mode.mode_indices: mode.frequency_hz for mode in modes}

    assert (0, 0, 0) not in mode_frequencies
    assert mode_frequencies[(1, 0, 0)] == pytest.approx(187.5)
    assert mode_frequencies[(0, 1, 0)] == pytest.approx(375.0)
    assert mode_frequencies[(0, 0, 1)] == pytest.approx(750.0)
    assert tuple(mode.frequency_hz for mode in modes) == tuple(
        sorted(mode.frequency_hz for mode in modes)
    )


def test_pressure_release_surface_has_quarter_wave_vertical_fundamental(
    tank: RectangularTank,
) -> None:
    modes = rectangular_tank_modes(
        tank,
        sound_speed_m_s=1500.0,
        boundary_condition=TankBoundaryCondition.PRESSURE_RELEASE_SURFACE,
        max_mode_indices=(0, 0, 0),
    )

    assert len(modes) == 1
    assert modes[0].mode_indices == (0, 0, 0)
    assert modes[0].frequency_hz == pytest.approx(375.0)


def test_tank_mode_frequencies_scale_inversely_with_dimensions(
    tank: RectangularTank,
) -> None:
    original = rectangular_tank_modes(tank, 1500.0, max_mode_indices=(2, 1, 1))
    doubled_tank = RectangularTank(
        length_m=8.0,
        width_m=4.0,
        water_depth_m=2.0,
    )
    doubled = rectangular_tank_modes(doubled_tank, 1500.0, max_mode_indices=(2, 1, 1))

    assert [mode.frequency_hz / 2.0 for mode in original] == pytest.approx(
        [mode.frequency_hz for mode in doubled]
    )


def test_schroeder_cutoff_has_expected_volume_scaling(tank: RectangularTank) -> None:
    cutoff = schroeder_frequency_hz(
        volume_m3=tank.volume_m3,
        reverberation_time_s=0.5,
        sound_speed_m_s=1500.0,
    )
    quadruple_volume_cutoff = schroeder_frequency_hz(
        volume_m3=4.0 * tank.volume_m3,
        reverberation_time_s=0.5,
        sound_speed_m_s=1500.0,
    )

    assert cutoff > 0.0
    assert cutoff == pytest.approx(4784.3314)
    assert quadruple_volume_cutoff == pytest.approx(cutoff / 2.0)


def test_frequency_screen_flags_resonant_distortion_zone(tank: RectangularTank) -> None:
    modes = rectangular_tank_modes(
        tank,
        sound_speed_m_s=1500.0,
        max_mode_indices=(2, 2, 2),
    )
    target_mode = next(mode for mode in modes if mode.mode_indices == (1, 0, 0))

    assessment = assess_experiment_frequency(
        frequency_hz=target_mode.frequency_hz * 1.01,
        modes=modes,
        density_kg_m3=1025.0,
        sound_speed_m_s=1500.0,
        schroeder_cutoff_hz=300.0,
    )

    assert assessment.nearest_mode == target_mode
    assert assessment.relative_detuning == pytest.approx(0.01)
    assert assessment.inside_standing_wave_zone is True
    assert assessment.below_schroeder_cutoff is True
    assert assessment.normalized_impedance_ratio is None


def test_frequency_screen_flags_anomalous_pressure_velocity_ratio(
    tank: RectangularTank,
) -> None:
    modes = rectangular_tank_modes(tank, 1500.0, max_mode_indices=(1, 1, 1))

    assessment = assess_experiment_frequency(
        frequency_hz=123.0,
        modes=modes,
        density_kg_m3=1025.0,
        sound_speed_m_s=1500.0,
        pressure_amplitude_pa=1.0,
        particle_velocity_m_s=1e-5,
    )

    assert assessment.normalized_impedance_ratio == pytest.approx((1.0 / 1e-5) / (1025.0 * 1500.0))
    assert assessment.anomalous_pressure_velocity_ratio is True


def test_frequency_screen_accepts_plane_wave_impedance_ratio(
    tank: RectangularTank,
) -> None:
    modes = rectangular_tank_modes(tank, 1500.0, max_mode_indices=(1, 1, 1))

    assessment = assess_experiment_frequency(
        frequency_hz=123.0,
        modes=modes,
        density_kg_m3=1025.0,
        sound_speed_m_s=1500.0,
        pressure_amplitude_pa=1.0,
        particle_velocity_m_s=1.0 / (1025.0 * 1500.0),
    )

    assert assessment.normalized_impedance_ratio == pytest.approx(1.0)
    assert assessment.anomalous_pressure_velocity_ratio is False


def test_frequency_screen_rejects_two_zero_amplitudes(tank: RectangularTank) -> None:
    modes = rectangular_tank_modes(tank, 1500.0, max_mode_indices=(1, 1, 1))

    with pytest.raises(ValueError, match="must not both be zero"):
        assess_experiment_frequency(
            frequency_hz=123.0,
            modes=modes,
            density_kg_m3=1025.0,
            sound_speed_m_s=1500.0,
            pressure_amplitude_pa=0.0,
            particle_velocity_m_s=0.0,
        )


@pytest.mark.parametrize(
    ("volume", "time", "speed"),
    [(0.0, 1.0, 1500.0), (1.0, 0.0, 1500.0), (1.0, 1.0, 0.0)],
)
def test_schroeder_cutoff_rejects_nonpositive_inputs(
    volume: float, time: float, speed: float
) -> None:
    with pytest.raises(ValueError):
        schroeder_frequency_hz(volume, time, speed)
