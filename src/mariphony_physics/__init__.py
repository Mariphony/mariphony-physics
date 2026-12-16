"""SI-unit underwater acoustics tools for the Mariphony ecosystem."""

from mariphony_physics.particle_motion import (
    differentiate_particle_velocity,
    plane_wave_particle_acceleration,
    plane_wave_particle_velocity,
    plane_wave_specific_impedance,
    pressure_gradient_acceleration,
    spherical_wave_particle_acceleration,
    spherical_wave_particle_velocity,
    spherical_wave_specific_impedance,
)
from mariphony_physics.pekeris import (
    PekerisMode,
    PekerisWaveguide,
    evaluate_mode_shape,
    pekeris_cutoff_frequency_hz,
    pekeris_mode_count,
    pekeris_transmission_loss_db,
    solve_pekeris_modes,
)
from mariphony_physics.profiles import (
    BathymetryProfile,
    IsovelocityProfile,
    MunkProfile,
    SeaIceProfile,
    SoundSpeedProfile,
    ThermoclineProfile,
)
from mariphony_physics.ray_tracer import (
    GaussianBeamConfig,
    RayPath,
    RayTraceResult,
    SeafloorProperties,
    rayleigh_reflection_coeff,
    trace_gaussian_beams,
)
from mariphony_physics.seawater import (
    AbsorptionComponents,
    francois_garrison_components,
    sound_absorption_db_per_km,
    sound_speed_m_s,
)
from mariphony_physics.tank_calibrator import (
    RectangularTank,
    TankBoundaryCondition,
    assess_experiment_frequency,
    rectangular_tank_modes,
    schroeder_frequency_hz,
)

__all__ = [
    "AbsorptionComponents",
    "BathymetryProfile",
    "GaussianBeamConfig",
    "IsovelocityProfile",
    "MunkProfile",
    "PekerisMode",
    "PekerisWaveguide",
    "RayPath",
    "RayTraceResult",
    "RectangularTank",
    "SeaIceProfile",
    "SeafloorProperties",
    "SoundSpeedProfile",
    "TankBoundaryCondition",
    "ThermoclineProfile",
    "assess_experiment_frequency",
    "differentiate_particle_velocity",
    "evaluate_mode_shape",
    "francois_garrison_components",
    "pekeris_cutoff_frequency_hz",
    "pekeris_mode_count",
    "pekeris_transmission_loss_db",
    "plane_wave_particle_acceleration",
    "plane_wave_particle_velocity",
    "plane_wave_specific_impedance",
    "pressure_gradient_acceleration",
    "rayleigh_reflection_coeff",
    "rectangular_tank_modes",
    "schroeder_frequency_hz",
    "solve_pekeris_modes",
    "sound_absorption_db_per_km",
    "sound_speed_m_s",
    "spherical_wave_particle_acceleration",
    "spherical_wave_particle_velocity",
    "spherical_wave_specific_impedance",
    "trace_gaussian_beams",
]
