"""Typed FastAPI endpoints for the Mariphony scientific workbench."""

from __future__ import annotations

import os
from enum import StrEnum
from math import cos, pi, sin

import numpy as np
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator

from mariphony_physics.localization import (
    Tdoa3DResult,
    VectorDoaResult,
    estimate_vector_doa,
    localize_tdoa_3d,
)
from mariphony_physics.particle_motion import (
    plane_wave_particle_acceleration,
    plane_wave_particle_velocity,
    spherical_wave_particle_velocity,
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
    RayTraceResult,
    SeafloorProperties,
    trace_gaussian_beams,
)
from mariphony_physics.seawater import sound_absorption_db_per_km, sound_speed_m_s
from mariphony_physics.tank_calibrator import (
    RectangularTank,
    TankBoundaryCondition,
    TankMode,
    assess_experiment_frequency,
    rectangular_tank_modes,
    schroeder_frequency_hz,
)

FloatGrid = list[list[float]]


class APIModel(BaseModel):
    """Shared API-model configuration."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class AbsorptionRequest(APIModel):
    """Conditions and sweep bounds for an acidification scenario."""

    temperature_c: float = Field(default=15.0, ge=-2.0, le=22.0)
    salinity_psu: float = Field(default=35.0, ge=30.0, le=35.0)
    depth_m: float = Field(default=100.0, ge=0.0, le=3500.0)
    baseline_ph: float = Field(default=8.2, ge=0.0, le=14.0)
    target_ph: float = Field(default=7.7, ge=0.0, le=14.0)
    frequency_min_hz: float = Field(default=200.0, ge=200.0, le=500_000.0)
    frequency_max_hz: float = Field(default=20_000.0, ge=200.0, le=500_000.0)
    point_count: int = Field(default=64, ge=16, le=256)

    @model_validator(mode="after")
    def validate_frequency_range(self) -> AbsorptionRequest:
        """Require an ordered, non-degenerate frequency sweep."""
        if self.frequency_min_hz >= self.frequency_max_hz:
            raise ValueError("frequency_min_hz must be less than frequency_max_hz")
        return self


class AbsorptionResponse(APIModel):
    """Sound speed and pH-comparison absorption curves."""

    sound_speed_m_s: float
    frequency_hz: list[float]
    baseline_absorption_db_per_km: list[float]
    target_absorption_db_per_km: list[float]
    target_minus_baseline_db_per_km: list[float]
    low_frequency_range_increase_percent: float
    range_gain_reference_frequency_hz: float


class ParticleFieldRequest(APIModel):
    """Source and medium parameters for a spherical-wave range sweep."""

    frequency_hz: float = Field(default=1000.0, gt=0.0, le=100_000.0)
    source_pressure_pa_at_reference: float = Field(default=1.0, gt=0.0)
    reference_distance_m: float = Field(default=1.0, gt=0.0, le=100.0)
    range_min_m: float = Field(default=0.1, gt=0.0, le=1000.0)
    range_max_m: float = Field(default=100.0, gt=0.0, le=100_000.0)
    temperature_c: float = Field(default=15.0, ge=-2.0, le=30.0)
    salinity_psu: float = Field(default=35.0, ge=25.0, le=40.0)
    depth_m: float = Field(default=100.0, ge=0.0, le=8000.0)
    density_kg_m3: float = Field(default=1025.0, gt=0.0, le=2000.0)
    point_count: int = Field(default=96, ge=16, le=256)

    @model_validator(mode="after")
    def validate_range(self) -> ParticleFieldRequest:
        """Require a strictly increasing radial sweep."""
        if self.range_min_m >= self.range_max_m:
            raise ValueError("range_min_m must be less than range_max_m")
        return self


class ParticleFieldResponse(APIModel):
    """Radial pressure and particle-motion magnitudes."""

    sound_speed_m_s: float
    frequency_hz: float
    distance_m: list[float]
    kr: list[float]
    pressure_pa: list[float]
    particle_velocity_m_s: list[float]
    particle_acceleration_m_s2: list[float]
    near_field_boost_ratio_approx: list[float]
    velocity_boost_ratio: list[float]


class TankModesRequest(APIModel):
    """Rectangular tank dimensions and experiment screening parameters."""

    length_m: float = Field(default=1.2, gt=0.0, le=20.0)
    width_m: float = Field(default=0.8, gt=0.0, le=20.0)
    height_m: float = Field(default=0.8, gt=0.0, le=20.0)
    water_depth_m: float = Field(default=0.7, gt=0.0, le=20.0)
    boundary_condition: TankBoundaryCondition = TankBoundaryCondition.PRESSURE_RELEASE_SURFACE
    target_frequency_hz: float = Field(default=1200.0, gt=0.0, le=100_000.0)
    temperature_c: float = Field(default=18.0, ge=-2.0, le=30.0)
    salinity_psu: float = Field(default=35.0, ge=25.0, le=40.0)
    density_kg_m3: float = Field(default=1025.0, gt=0.0, le=2000.0)
    reverberation_time_s: float = Field(default=0.5, gt=0.0, le=120.0)
    max_mode_order: int = Field(default=4, ge=1, le=8)
    grid_resolution: int = Field(default=32, ge=8, le=64)

    @model_validator(mode="after")
    def water_must_fit_tank(self) -> TankModesRequest:
        """Ensure the modeled water column fits inside the tank."""
        if self.water_depth_m > self.height_m:
            raise ValueError("water_depth_m must not exceed height_m")
        return self


class TankModeResponse(APIModel):
    """One indexed tank resonance."""

    nx: int
    ny: int
    nz: int
    frequency_hz: float


class RiskScore(StrEnum):
    """Qualitative experimental-frequency screening levels."""

    SAFE = "SAFE"
    CAUTION = "CAUTION"
    SEVERE_ARTIFACT = "SEVERE_ARTIFACT"


class StandingWaveGrid(APIModel):
    """Normalized mid-depth pressure and harmonic particle-displacement (+∇p) slice."""

    x_m: list[float]
    y_m: list[float]
    z_m: float
    pressure_norm: FloatGrid
    particle_motion_norm: FloatGrid
    particle_motion_x_norm: FloatGrid
    particle_motion_y_norm: FloatGrid
    particle_motion_z_norm: FloatGrid


class TankModesResponse(APIModel):
    """Modal spectrum, experiment assessment, and visualization grid."""

    sound_speed_m_s: float
    boundary_condition: TankBoundaryCondition
    target_frequency_hz: float
    schroeder_cutoff_hz: float
    risk_score: RiskScore
    nearest_mode: TankModeResponse
    relative_detuning: float
    modes: list[TankModeResponse]
    standing_wave_slice: StandingWaveGrid


class HealthResponse(APIModel):
    """Basic service status."""

    status: str


app = FastAPI(
    title="Mariphony Physics API",
    description="Ocean acoustics calculations for the Mariphony scientific workbench.",
    version="0.1.0",
)

cors_origins = [
    origin.strip()
    for origin in os.environ.get(
        "MARIPHONY_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/health", response_model=HealthResponse, tags=["service"])
def health() -> HealthResponse:
    """Report that the API process is responsive."""
    return HealthResponse(status="ok")


@app.post(
    "/v1/seawater/absorption",
    response_model=AbsorptionResponse,
    tags=["seawater"],
)
def absorption_sweep(request: AbsorptionRequest) -> AbsorptionResponse:
    """Compare Francois-Garrison absorption across two pH conditions."""
    frequencies = np.geomspace(
        request.frequency_min_hz,
        request.frequency_max_hz,
        request.point_count,
    )
    baseline = [
        sound_absorption_db_per_km(
            request.temperature_c,
            request.salinity_psu,
            request.depth_m,
            float(frequency),
            request.baseline_ph,
        )
        for frequency in frequencies
    ]
    target = [
        sound_absorption_db_per_km(
            request.temperature_c,
            request.salinity_psu,
            request.depth_m,
            float(frequency),
            request.target_ph,
        )
        for frequency in frequencies
    ]
    reference_index = int(np.argmin(np.abs(frequencies - 1000.0)))
    range_gain_percent = (baseline[reference_index] / target[reference_index] - 1.0) * 100.0
    return AbsorptionResponse(
        sound_speed_m_s=sound_speed_m_s(
            request.temperature_c,
            request.salinity_psu,
            request.depth_m,
        ),
        frequency_hz=[float(value) for value in frequencies],
        baseline_absorption_db_per_km=baseline,
        target_absorption_db_per_km=target,
        target_minus_baseline_db_per_km=[
            future - present for present, future in zip(baseline, target, strict=True)
        ],
        low_frequency_range_increase_percent=range_gain_percent,
        range_gain_reference_frequency_hz=float(frequencies[reference_index]),
    )


@app.post(
    "/v1/particle-motion/field",
    response_model=ParticleFieldResponse,
    tags=["particle motion"],
)
def particle_motion_field(request: ParticleFieldRequest) -> ParticleFieldResponse:
    """Return spherical-wave pressure and particle-motion magnitude sweeps."""
    sound_speed = sound_speed_m_s(
        request.temperature_c,
        request.salinity_psu,
        request.depth_m,
    )
    distances = np.geomspace(request.range_min_m, request.range_max_m, request.point_count)
    wave_number = 2.0 * pi * request.frequency_hz / sound_speed
    pressures = request.source_pressure_pa_at_reference * request.reference_distance_m / distances
    pressure_velocity = plane_wave_particle_velocity(
        pressures,
        request.density_kg_m3,
        sound_speed,
    )
    plane_velocity_magnitudes = np.linalg.norm(pressure_velocity, axis=0)
    spherical_velocities = np.stack(
        [
            spherical_wave_particle_velocity(
                complex(float(pressure)),
                request.frequency_hz,
                float(distance),
                request.density_kg_m3,
                sound_speed,
            )
            for pressure, distance in zip(pressures, distances, strict=True)
        ],
        axis=1,
    )
    spherical_accelerations = plane_wave_particle_acceleration(
        spherical_velocities,
        request.frequency_hz,
    )
    velocity_magnitudes = np.linalg.norm(spherical_velocities, axis=0)
    acceleration_magnitudes = np.linalg.norm(spherical_accelerations, axis=0)
    kr_values = wave_number * distances
    boost_exact = velocity_magnitudes / plane_velocity_magnitudes
    return ParticleFieldResponse(
        sound_speed_m_s=sound_speed,
        frequency_hz=request.frequency_hz,
        distance_m=[float(value) for value in distances],
        kr=[float(value) for value in kr_values],
        pressure_pa=[float(value) for value in pressures],
        particle_velocity_m_s=[float(value) for value in velocity_magnitudes],
        particle_acceleration_m_s2=[float(value) for value in acceleration_magnitudes],
        near_field_boost_ratio_approx=[float(1.0 / value) for value in kr_values],
        velocity_boost_ratio=[float(value) for value in boost_exact],
    )


@app.post(
    "/v1/tank/modes",
    response_model=TankModesResponse,
    tags=["tank calibration"],
)
def tank_modes(request: TankModesRequest) -> TankModesResponse:
    """Solve tank modes and return a normalized mid-depth field slice."""
    tank = RectangularTank(
        length_m=request.length_m,
        width_m=request.width_m,
        water_depth_m=request.water_depth_m,
    )
    sound_speed = sound_speed_m_s(
        request.temperature_c,
        request.salinity_psu,
        request.water_depth_m,
    )
    modes = rectangular_tank_modes(
        tank,
        sound_speed,
        request.boundary_condition,
        (request.max_mode_order, request.max_mode_order, request.max_mode_order),
    )
    schroeder = schroeder_frequency_hz(
        tank.volume_m3,
        request.reverberation_time_s,
        sound_speed,
    )
    assessment = assess_experiment_frequency(
        request.target_frequency_hz,
        modes,
        request.density_kg_m3,
        sound_speed,
        schroeder_cutoff_hz=schroeder,
    )
    if assessment.inside_standing_wave_zone:
        risk = RiskScore.SEVERE_ARTIFACT
    elif assessment.below_schroeder_cutoff or assessment.relative_detuning <= 0.08:
        risk = RiskScore.CAUTION
    else:
        risk = RiskScore.SAFE

    nearest = assessment.nearest_mode
    mode_indices = nearest.mode_indices
    resolution = request.grid_resolution
    x_values = np.linspace(0.0, request.length_m, resolution + 1)
    y_values = np.linspace(0.0, request.width_m, resolution + 1)
    x_grid, y_grid = np.meshgrid(x_values, y_values)
    pressure, motion_x, motion_y, motion_z = _mode_slice(
        x_grid,
        y_grid,
        request.water_depth_m / 2.0,
        request.length_m,
        request.width_m,
        request.water_depth_m,
        mode_indices,
        request.boundary_condition,
    )
    pressure_scale = max(float(np.max(np.abs(pressure))), np.finfo(float).eps)
    motion_magnitude = np.sqrt(motion_x**2 + motion_y**2 + motion_z**2)
    motion_scale = max(float(np.max(motion_magnitude)), np.finfo(float).eps)
    pressure_normalized = pressure / pressure_scale
    motion_normalized = motion_magnitude / motion_scale
    grid = StandingWaveGrid(
        x_m=[float(value) for value in x_values],
        y_m=[float(value) for value in y_values],
        z_m=request.water_depth_m / 2.0,
        pressure_norm=_to_float_grid(pressure_normalized),
        particle_motion_norm=_to_float_grid(motion_normalized),
        particle_motion_x_norm=_to_float_grid(motion_x / motion_scale),
        particle_motion_y_norm=_to_float_grid(motion_y / motion_scale),
        particle_motion_z_norm=_to_float_grid(motion_z / motion_scale),
    )
    return TankModesResponse(
        sound_speed_m_s=sound_speed,
        boundary_condition=request.boundary_condition,
        target_frequency_hz=request.target_frequency_hz,
        schroeder_cutoff_hz=schroeder,
        risk_score=risk,
        nearest_mode=_mode_response(nearest),
        relative_detuning=assessment.relative_detuning,
        modes=[_mode_response(mode) for mode in modes],
        standing_wave_slice=grid,
    )


def _mode_slice(
    x: NDArray[np.float64],
    y: NDArray[np.float64],
    z: float,
    length: float,
    width: float,
    depth: float,
    indices: tuple[int, int, int],
    boundary: TankBoundaryCondition,
) -> tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
]:
    """Evaluate pressure mode and its spatial-gradient (+∇p, displacement-aligned) components."""
    nx, ny, nz = indices
    kx, ky = nx * pi / length, ny * pi / width
    vertical_index = nz + 0.5 if boundary is TankBoundaryCondition.PRESSURE_RELEASE_SURFACE else nz
    kz = vertical_index * pi / depth
    cx, cy, cz = np.cos(kx * x), np.cos(ky * y), cos(kz * z)
    pressure = cx * cy * cz
    motion_x = -kx * np.sin(kx * x) * cy * cz
    motion_y = -ky * cx * np.sin(ky * y) * cz
    motion_z = -kz * cx * cy * sin(kz * z)
    return pressure, motion_x, motion_y, motion_z


def _to_float_grid(values: NDArray[np.float64]) -> FloatGrid:
    """Convert a numeric matrix to JSON-safe Python float rows."""
    return [[float(value) for value in row] for row in values]


def _mode_response(mode: TankMode) -> TankModeResponse:
    """Map a physics-package mode to the stable API response shape."""
    indices = mode.mode_indices
    return TankModeResponse(
        nx=indices[0],
        ny=indices[1],
        nz=indices[2],
        frequency_hz=mode.frequency_hz,
    )


class PropagationProfileKind(StrEnum):
    """Selectable canonical sound-speed profiles for ray tracing."""

    MUNK = "munk"
    THERMOCLINE = "thermocline"
    ISOVELOCITY = "isovelocity"


class RayTraceRequest(APIModel):
    """Request payload for 2D Gaussian beam ray tracing and TL(r, z) grid."""

    profile: PropagationProfileKind = PropagationProfileKind.MUNK
    frequency_hz: float = Field(default=250.0, gt=0.0, le=500_000.0)
    source_depth_m: float = Field(default=1000.0, gt=0.0)
    max_range_m: float = Field(default=65_000.0, gt=0.0, le=200_000.0)
    water_depth_m: float = Field(default=5000.0, gt=5.0, le=11_000.0)
    n_rays: int = Field(default=41, ge=5, le=201)
    min_angle_deg: float = Field(default=-15.0, ge=-80.0, le=80.0)
    max_angle_deg: float = Field(default=15.0, ge=-80.0, le=80.0)
    range_grid_count: int = Field(default=80, ge=8, le=240)
    depth_grid_count: int = Field(default=40, ge=8, le=160)
    ph: float = Field(default=8.1, ge=6.0, le=9.0)
    ice_draft_m: float = Field(default=0.0, ge=0.0, le=30.0)
    ice_reflection_loss_db: float = Field(default=2.0, ge=0.0, le=40.0)
    bottom_sound_speed_m_s: float = Field(default=1650.0, gt=500.0, le=6000.0)
    bottom_density_kg_m3: float = Field(default=1800.0, gt=500.0, le=4000.0)
    bottom_attenuation_db_per_wavelength: float = Field(default=0.5, ge=0.0, le=10.0)


@app.post("/v1/propagation/ray-trace", response_model=RayTraceResult)
def propagation_ray_trace(request: RayTraceRequest) -> RayTraceResult:
    """Compute 2D Gaussian beam ray paths and Transmission Loss TL(r, z)."""
    ssp: SoundSpeedProfile
    if request.profile is PropagationProfileKind.MUNK:
        ssp = MunkProfile()
    elif request.profile is PropagationProfileKind.THERMOCLINE:
        ssp = ThermoclineProfile()
    else:
        ssp = IsovelocityProfile()

    bathy = BathymetryProfile(
        ranges_m=[0.0, request.max_range_m],
        depths_m=[request.water_depth_m, request.water_depth_m],
    )
    ice = SeaIceProfile(
        ranges_m=[0.0, request.max_range_m],
        ice_draft_m=[request.ice_draft_m, request.ice_draft_m],
        reflection_loss_db=request.ice_reflection_loss_db,
    )
    seafloor = SeafloorProperties(
        sound_speed_m_s=request.bottom_sound_speed_m_s,
        density_kg_m3=request.bottom_density_kg_m3,
        attenuation_db_per_wavelength=request.bottom_attenuation_db_per_wavelength,
    )
    step_m = max(10.0, request.max_range_m / 300.0)
    cfg = GaussianBeamConfig(
        frequency_hz=request.frequency_hz,
        source_depth_m=min(request.source_depth_m, request.water_depth_m - 1.0),
        max_range_m=request.max_range_m,
        n_rays=request.n_rays,
        min_angle_deg=request.min_angle_deg,
        max_angle_deg=request.max_angle_deg,
        step_m=step_m,
        range_grid_count=request.range_grid_count,
        depth_grid_count=request.depth_grid_count,
        ph=request.ph,
    )
    return trace_gaussian_beams(
        profile=ssp,
        bathymetry=bathy,
        config=cfg,
        seafloor=seafloor,
        sea_ice=ice,
    )


class VectorDoaRequest(APIModel):
    """Collocated 4-channel (P, Vx, Vy, Vz) waveforms for active-intensity DOA."""

    pressure: list[float] = Field(min_length=8)
    velocity_xyz: list[list[float]] = Field(min_length=3)
    sample_rate_hz: float = Field(gt=0.0, le=2_000_000.0)
    freq_band_hz: tuple[float, float] | None = None
    pointing_to_source: bool = True


class Tdoa3DRequest(APIModel):
    """3D hydrophone array geometry and observed TDOA delays."""

    sensor_positions_xyz_m: list[tuple[float, float, float]] = Field(min_length=4)
    delays_s: list[float] = Field(min_length=3)
    sound_speed_m_s: float = Field(default=1500.0, gt=500.0, le=3000.0)
    timing_sigma_s: float = Field(default=1e-4, gt=0.0, le=1.0)
    initial_guess_xyz_m: tuple[float, float, float] | None = None


@app.post("/v1/localization/vector-doa", response_model=VectorDoaResult)
def localization_vector_doa(request: VectorDoaRequest) -> VectorDoaResult:
    """Estimate 3D Direction-of-Arrival from a collocated vector sensor."""
    return estimate_vector_doa(
        pressure=request.pressure,
        velocity_xyz=request.velocity_xyz,
        sample_rate_hz=request.sample_rate_hz,
        freq_band_hz=request.freq_band_hz,
        pointing_to_source=request.pointing_to_source,
    )


@app.post("/v1/localization/tdoa-3d", response_model=Tdoa3DResult)
def localization_tdoa_3d(request: Tdoa3DRequest) -> Tdoa3DResult:
    """Solve 3D hyperbolic TDOA source position and GDOP."""
    return localize_tdoa_3d(
        sensor_positions_xyz_m=request.sensor_positions_xyz_m,
        delays_s=request.delays_s,
        sound_speed_m_s=request.sound_speed_m_s,
        timing_sigma_s=request.timing_sigma_s,
        initial_guess_xyz_m=request.initial_guess_xyz_m,
    )
