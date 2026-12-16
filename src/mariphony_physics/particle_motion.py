r"""Pressure, particle motion, and impedance in ideal acoustic wave fields.

The linear momentum equation (Euler equation) used here is
``rho * du/dt = -grad(p)``. For a progressive plane wave in a lossless fluid,
the specific acoustic impedance is ``Z = p/u = rho*c`` and the velocity is
parallel to propagation. For an outgoing spherical wave with the ``exp(i wt)``
phasor convention,

.. math::

   u_r = \frac{p}{\rho c}\left(1-\frac{i}{kr}\right),\qquad
   Z_r = \frac{p}{u_r}
       = \frac{\rho c}{1-i/(kr)},\qquad k=\frac{2\pi f}{c}.

Thus ``|u_r|/(|p|/(rho*c)) = sqrt(1+(kr)^(-2))``: the reactive near-field
velocity is approximately ``1/(kr)`` times the plane-wave value when ``kr<<1``.
The frequency-domain acceleration phasor is ``a=i*2*pi*f*u``.

For hydrophone arrays the estimator applies the linearized Euler relation
``a = -grad(p)/rho`` and fits a local 3-D pressure gradient by least squares.
It assumes a locally linear field over the array aperture. Large phase spread
or sensor spacing at/above half a wavelength is flagged because spatial
aliasing and model error invalidate that local-gradient approximation.

References
----------
Urick, R. J. (1983), *Principles of Underwater Sound*, 3rd ed., McGraw-Hill:
plane and spherical waves, intensity, and specific acoustic impedance.
Kinsler, Frey, Coppens, and Sanders (2000), *Fundamentals of Acoustics*,
4th ed., Wiley: linearized Euler equation and harmonic particle motion.
"""

import warnings
from math import pi
from typing import Literal, TypeAlias

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field
from scipy.linalg import lstsq
from scipy.spatial.distance import pdist, squareform

FloatArray: TypeAlias = NDArray[np.float64]
ComplexArray: TypeAlias = NDArray[np.complex128]
PressureArray: TypeAlias = FloatArray | ComplexArray


class AcousticMedium(BaseModel):
    """Positive density and sound speed for a homogeneous fluid."""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

    density_kg_m3: float = Field(gt=0.0)
    sound_speed_m_s: float = Field(gt=0.0)


def plane_wave_particle_velocity(
    pressure_pa: float | complex | FloatArray | ComplexArray,
    density_kg_m3: float,
    sound_speed_m_s: float,
    direction: tuple[float, float, float] | FloatArray = (1.0, 0.0, 0.0),
) -> PressureArray:
    """Convert plane-wave pressure to a 3-D particle-velocity vector.

    For a single progressive wave ``u = p/(rho*c) * n``. Real inputs represent
    instantaneous time-domain pressure samples; complex inputs represent
    pressure phasors. This relation does not apply to a standing-wave pressure
    field by simple pointwise division.

    Parameters
    ----------
    pressure_pa
        Instantaneous pressure in Pa or complex harmonic pressure phasor in Pa.
    density_kg_m3
        Fluid density in kg/m³.
    sound_speed_m_s
        Sound speed in m/s.
    direction
        Unit propagation direction in Cartesian coordinates.

    Returns
    -------
    PressureArray
        Velocity vector in m/s, shape ``(3,)`` for scalar pressure or
        ``(3, ...)`` for array-valued pressure.
    """
    medium = AcousticMedium(
        density_kg_m3=density_kg_m3,
        sound_speed_m_s=sound_speed_m_s,
    )
    unit_direction = _unit_direction(direction)
    pressure = np.asarray(pressure_pa)
    if not np.issubdtype(pressure.dtype, np.number) or not np.all(np.isfinite(pressure)):
        raise ValueError("pressure_pa must contain finite numeric values")
    shaped_direction = unit_direction.reshape((3,) + (1,) * pressure.ndim)
    velocity = shaped_direction * pressure / (medium.density_kg_m3 * medium.sound_speed_m_s)
    if np.iscomplexobj(velocity):
        return np.asarray(velocity, dtype=np.complex128)
    return np.asarray(velocity, dtype=np.float64)


def plane_wave_particle_acceleration(
    velocity_phasor_m_s: complex | ComplexArray,
    frequency_hz: float,
) -> ComplexArray:
    """Convert a harmonic particle-velocity phasor to acceleration.

    Uses the ``exp(i*2*pi*f*t)`` convention, so ``a = i*2*pi*f*u``.

    Parameters
    ----------
    velocity_phasor_m_s
        Complex velocity phasor in m/s.
    frequency_hz
        Positive frequency in Hz.

    Returns
    -------
    ComplexArray
        Complex acceleration phasor in m/s².
    """
    if frequency_hz <= 0.0 or not np.isfinite(frequency_hz):
        raise ValueError("frequency_hz must be finite and greater than zero")
    velocity = np.asarray(velocity_phasor_m_s, dtype=np.complex128)
    if not np.all(np.isfinite(velocity)):
        raise ValueError("velocity_phasor_m_s must contain finite values")
    return 1j * (2.0 * pi * frequency_hz) * velocity


def spherical_wave_particle_velocity(
    pressure_phasor_pa: complex | ComplexArray,
    frequency_hz: float,
    radius_m: float,
    density_kg_m3: float,
    sound_speed_m_s: float,
    radial_direction: tuple[float, float, float] | FloatArray = (1.0, 0.0, 0.0),
) -> ComplexArray:
    """Convert outgoing spherical-wave pressure phasor to 3-D velocity.

    With ``exp(i*wt - i*k*r)``, the monopole's radial velocity is
    ``u_r = p/(rho*c) * (1 - i/(k*r))``. Its magnitude exceeds the plane-wave
    value near the source because the reactive term scales as ``1/(k*r)``.

    Parameters
    ----------
    pressure_phasor_pa
        Complex acoustic pressure phasor at radius ``radius_m`` in Pa.
    frequency_hz
        Positive frequency in Hz.
    radius_m
        Distance from the spherical source centre, greater than zero.
    density_kg_m3
        Fluid density in kg/m³.
    sound_speed_m_s
        Sound speed in m/s.
    radial_direction
        Unit vector pointing radially away from the source.

    Returns
    -------
    ComplexArray
        Complex 3-D particle velocity phasor in m/s.
    """
    medium = AcousticMedium(
        density_kg_m3=density_kg_m3,
        sound_speed_m_s=sound_speed_m_s,
    )
    if frequency_hz <= 0.0 or not np.isfinite(frequency_hz):
        raise ValueError("frequency_hz must be finite and greater than zero")
    if radius_m <= 0.0 or not np.isfinite(radius_m):
        raise ValueError("radius_m must be finite and greater than zero")
    pressure = np.asarray(pressure_phasor_pa, dtype=np.complex128)
    if not np.all(np.isfinite(pressure)):
        raise ValueError("pressure_phasor_pa must contain finite values")
    direction = _unit_direction(radial_direction)
    wave_number_per_m = 2.0 * pi * frequency_hz / medium.sound_speed_m_s
    kr = wave_number_per_m * radius_m
    radial_velocity = pressure / (medium.density_kg_m3 * medium.sound_speed_m_s)
    radial_velocity = radial_velocity * (1.0 - 1j / kr)
    shaped_direction = direction.reshape((3,) + (1,) * pressure.ndim)
    return np.asarray(shaped_direction * radial_velocity, dtype=np.complex128)


def spherical_wave_particle_acceleration(
    pressure_phasor_pa: complex | ComplexArray,
    frequency_hz: float,
    radius_m: float,
    density_kg_m3: float,
    sound_speed_m_s: float,
    radial_direction: tuple[float, float, float] | FloatArray = (1.0, 0.0, 0.0),
) -> ComplexArray:
    """Return outgoing spherical-wave particle acceleration phasor in m/s²."""
    velocity = spherical_wave_particle_velocity(
        pressure_phasor_pa=pressure_phasor_pa,
        frequency_hz=frequency_hz,
        radius_m=radius_m,
        density_kg_m3=density_kg_m3,
        sound_speed_m_s=sound_speed_m_s,
        radial_direction=radial_direction,
    )
    return plane_wave_particle_acceleration(velocity, frequency_hz)


def plane_wave_specific_impedance(density_kg_m3: float, sound_speed_m_s: float) -> float:
    """Return plane progressive-wave specific impedance ``rho*c`` in Pa·s/m."""
    medium = AcousticMedium(
        density_kg_m3=density_kg_m3,
        sound_speed_m_s=sound_speed_m_s,
    )
    return medium.density_kg_m3 * medium.sound_speed_m_s


def spherical_wave_specific_impedance(
    frequency_hz: float,
    radius_m: float,
    density_kg_m3: float,
    sound_speed_m_s: float,
) -> complex:
    """Return complex radial impedance of an outgoing spherical wave.

    ``Z_r = rho*c / (1 - i/(k*r))`` under the module's harmonic convention.
    """
    medium = AcousticMedium(
        density_kg_m3=density_kg_m3,
        sound_speed_m_s=sound_speed_m_s,
    )
    if frequency_hz <= 0.0 or not np.isfinite(frequency_hz):
        raise ValueError("frequency_hz must be finite and greater than zero")
    if radius_m <= 0.0 or not np.isfinite(radius_m):
        raise ValueError("radius_m must be finite and greater than zero")
    kr = 2.0 * pi * frequency_hz * radius_m / medium.sound_speed_m_s
    return complex(medium.density_kg_m3 * medium.sound_speed_m_s / (1.0 - 1j / kr))


def differentiate_particle_velocity(
    velocity_m_s: FloatArray,
    sample_rate_hz: float,
    axis: int = -1,
) -> FloatArray:
    """Differentiate sampled velocity to obtain acceleration in m/s².

    Uses second-order central differences for interior samples and the matching
    second-order one-sided formula at boundaries when at least three samples
    are available.
    """
    if sample_rate_hz <= 0.0 or not np.isfinite(sample_rate_hz):
        raise ValueError("sample_rate_hz must be finite and greater than zero")
    velocity = np.asarray(velocity_m_s, dtype=np.float64)
    if not np.all(np.isfinite(velocity)):
        raise ValueError("velocity_m_s must contain finite values")
    if velocity.ndim == 0 or axis < -velocity.ndim or axis >= velocity.ndim:
        raise ValueError(f"axis must be in the range [-{velocity.ndim}, {velocity.ndim - 1}]")
    normalized_axis = axis if axis >= 0 else axis + velocity.ndim
    sample_count = velocity.shape[normalized_axis]
    if sample_count < 2:
        raise ValueError("velocity_m_s needs at least two samples along axis")
    edge_order: Literal[1, 2] = 2 if sample_count >= 3 else 1
    acceleration = np.gradient(
        velocity,
        1.0 / sample_rate_hz,
        axis=normalized_axis,
        edge_order=edge_order,
    )
    return np.asarray(acceleration, dtype=np.float64)


def pressure_gradient_acceleration(
    pressures_pa: FloatArray,
    sensor_positions_m: FloatArray,
    density_kg_m3: float,
    sound_speed_m_s: float,
    frequency_hz: float,
    max_phase_difference_rad: float = pi / 4.0,
) -> FloatArray:
    """Estimate 3-D particle acceleration from a 3-D hydrophone array.

    The centered least-squares fit is ``p_i = p_0 + grad(p)·(r_i-r_0)``;
    linearized Euler momentum gives ``a = -grad(p)/rho``. Provide real
    instantaneous samples, with shape ``(n_sensors,)`` or
    ``(n_sensors, n_samples)``. At least four non-coplanar hydrophones are
    required for a full-rank 3-D estimate.

    Spatial-sampling diagnostics are emitted as ``RuntimeWarning`` when the
    worst nearest-neighbour spacing is at least half a wavelength or the
    phase spread across the full aperture exceeds ``max_phase_difference_rad``.
    These warnings indicate the assumptions may be unreliable; they do not
    alter or silently band-limit the estimate.

    Parameters
    ----------
    pressures_pa
        Simultaneous pressure samples in Pa, one leading row per sensor.
    sensor_positions_m
        Sensor Cartesian coordinates in metres, shape ``(n_sensors, 3)``.
    density_kg_m3
        Fluid density in kg/m³.
    sound_speed_m_s
        Sound speed in m/s.
    frequency_hz
        Highest frequency represented by the pressure data, in Hz.
    max_phase_difference_rad
        Maximum acceptable end-to-end aperture phase spread in radians.

    Returns
    -------
    FloatArray
        Estimated acceleration in m/s², shape ``(3,)`` or ``(3, n_samples)``.
    """
    medium = AcousticMedium(
        density_kg_m3=density_kg_m3,
        sound_speed_m_s=sound_speed_m_s,
    )
    positions = np.asarray(sensor_positions_m, dtype=np.float64)
    pressures = np.asarray(pressures_pa, dtype=np.float64)
    if positions.ndim != 2 or positions.shape[1] != 3 or positions.shape[0] < 4:
        raise ValueError("sensor_positions_m must have shape (n_sensors, 3), n_sensors >= 4")
    if np.unique(positions, axis=0).shape[0] != positions.shape[0]:
        raise ValueError("sensor_positions_m must not contain duplicate sensor positions")
    if pressures.ndim not in {1, 2} or pressures.shape[0] != positions.shape[0]:
        raise ValueError("pressures_pa must have one row per sensor and one or two dimensions")
    if not np.all(np.isfinite(positions)) or not np.all(np.isfinite(pressures)):
        raise ValueError("sensor positions and pressures must contain finite values")
    if frequency_hz <= 0.0 or not np.isfinite(frequency_hz):
        raise ValueError("frequency_hz must be finite and greater than zero")
    if max_phase_difference_rad <= 0.0 or not np.isfinite(max_phase_difference_rad):
        raise ValueError("max_phase_difference_rad must be finite and greater than zero")

    centered_positions = positions - np.mean(positions, axis=0)
    if np.linalg.matrix_rank(centered_positions) < 3:
        raise ValueError("sensor_positions_m must span three dimensions")
    pairwise_distances = squareform(pdist(positions))
    nearest_neighbour_spacing = np.min(
        np.where(pairwise_distances > 0.0, pairwise_distances, np.inf),
        axis=1,
    )
    wavelength_m = medium.sound_speed_m_s / frequency_hz
    if float(np.max(nearest_neighbour_spacing)) >= wavelength_m / 2.0:
        warnings.warn(
            "hydrophone spacing reaches half a wavelength; pressure-gradient estimate "
            "may be spatially aliased",
            RuntimeWarning,
            stacklevel=2,
        )
    aperture_m = float(np.max(pairwise_distances))
    phase_spread_rad = 2.0 * pi * frequency_hz * aperture_m / medium.sound_speed_m_s
    if phase_spread_rad > max_phase_difference_rad:
        warnings.warn(
            "phase spread (phase mismatch) across the hydrophone aperture exceeds the "
            "local-gradient tolerance; estimate may be biased",
            RuntimeWarning,
            stacklevel=2,
        )

    centered_pressure = pressures - np.mean(pressures, axis=0)
    pressure_gradient, _, rank, _ = lstsq(centered_positions, centered_pressure)
    if rank < 3:
        raise ValueError("sensor_positions_m do not support a full-rank pressure gradient")
    return np.asarray(-pressure_gradient / medium.density_kg_m3, dtype=np.float64)


def _unit_direction(
    direction: tuple[float, float, float] | FloatArray,
) -> FloatArray:
    """Validate and normalize a 3-D direction vector."""
    vector = np.asarray(direction, dtype=np.float64)
    if vector.shape != (3,) or not np.all(np.isfinite(vector)):
        raise ValueError("direction must be a finite three-element vector")
    magnitude = float(np.linalg.norm(vector))
    if magnitude == 0.0:
        raise ValueError("direction must not be the zero vector")
    return np.asarray(vector / magnitude, dtype=np.float64)
