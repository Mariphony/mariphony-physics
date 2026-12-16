r"""Analytical acoustic modes and frequency screening for rectangular tanks.

Separation of variables in the lossless Helmholtz equation,
``nabla² p + k² p = 0``, gives the rigid-wall modes

.. math::

   f_{mnq}=\frac{c}{2}
   \sqrt{(m/L)^2+(n/W)^2+(q/H)^2}.

Here ``m,n,q`` are non-negative integers, excluding the all-zero mode. For
rigid side walls and bottom but a pressure-release free surface at ``z=H``,
``dp/dz=0`` at the bottom and ``p=0`` at the surface, so the vertical term is
``((q+1/2)/H)^2`` instead. These are acoustic cavity modes; gravity-driven
sloshing, compliant tank walls, absorptive linings, and fluid-structure
coupling are not included.

The modal-overlap (Schroeder) estimate uses the diffuse-field approximation
``f_s = sqrt(3 c³ T60 / (8.8 pi V))``. It corresponds to the common room-acoustic
rule ``f_s ~= 2000 sqrt(T60/V)`` when ``c`` is the speed of sound in air. For a
water tank this is an extrapolated modal-density heuristic; measured decay
time and mode overlap should be used for final calibration.

Standing-wave risk is screened by a configurable fractional band around the
nearest analytical mode. That band is a flagging heuristic, not a measured
resonator linewidth: damping, tank construction, transducer position, and
absorptive treatments determine actual distortion.

References
----------
Kinsler, Frey, Coppens, and Sanders (2000), *Fundamentals of Acoustics*,
4th ed., Wiley: Helmholtz equation and rectangular-cavity modes.
Schroeder, M. R. (1996), *The "Schroeder frequency" revisited*, J. Acoust.
Soc. Am. 99, 3240-3241.
"""

from dataclasses import dataclass
from enum import StrEnum
from math import pi, sqrt

import numpy as np
from pydantic import BaseModel, ConfigDict, Field


class TankBoundaryCondition(StrEnum):
    """Idealized acoustic boundary condition at the tank surface."""

    RIGID_ALL_WALLS = "rigid_all_walls"
    PRESSURE_RELEASE_SURFACE = "pressure_release_surface"


class RectangularTank(BaseModel):
    """Internal water-filled tank dimensions."""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

    length_m: float = Field(gt=0.0)
    width_m: float = Field(gt=0.0)
    water_depth_m: float = Field(gt=0.0)

    @property
    def volume_m3(self) -> float:
        """Return water volume in cubic metres."""
        return self.length_m * self.width_m * self.water_depth_m


@dataclass(frozen=True, slots=True)
class TankMode:
    """One analytical acoustic eigenmode."""

    mode_indices: tuple[int, int, int]
    frequency_hz: float
    boundary_condition: TankBoundaryCondition


@dataclass(frozen=True, slots=True)
class TankFrequencyAssessment:
    """Standing-wave and pressure-to-velocity screening result."""

    proposed_frequency_hz: float
    nearest_mode: TankMode
    relative_detuning: float
    inside_standing_wave_zone: bool
    below_schroeder_cutoff: bool | None
    normalized_impedance_ratio: float | None
    anomalous_pressure_velocity_ratio: bool


def rectangular_tank_modes(
    tank: RectangularTank,
    sound_speed_m_s: float,
    boundary_condition: TankBoundaryCondition = TankBoundaryCondition.RIGID_ALL_WALLS,
    max_mode_indices: tuple[int, int, int] = (3, 3, 3),
) -> tuple[TankMode, ...]:
    """Enumerate rectangular-tank acoustic eigenfrequencies.

    Parameters
    ----------
    tank
        Internal water dimensions in metres.
    sound_speed_m_s
        Water sound speed in m/s.
    boundary_condition
        All-rigid cavity, or rigid walls/bottom with a pressure-release top.
    max_mode_indices
        Inclusive maximum ``(m,n,q)`` index for each dimension.

    Returns
    -------
    tuple of TankMode
        Modes sorted by increasing eigenfrequency.

    Raises
    ------
    ValueError
        If sound speed or mode limits are invalid.
    """
    if sound_speed_m_s <= 0.0 or not np.isfinite(sound_speed_m_s):
        raise ValueError("sound_speed_m_s must be finite and greater than zero")
    if len(max_mode_indices) != 3 or any(
        not isinstance(index, int) or isinstance(index, bool) or index < 0
        for index in max_mode_indices
    ):
        raise ValueError("max_mode_indices must contain three non-negative integers")
    if not isinstance(boundary_condition, TankBoundaryCondition):
        raise ValueError("boundary_condition must be a TankBoundaryCondition")

    modes: list[TankMode] = []
    length, width, depth = tank.length_m, tank.width_m, tank.water_depth_m
    for mode_x in range(max_mode_indices[0] + 1):
        for mode_y in range(max_mode_indices[1] + 1):
            for mode_z in range(max_mode_indices[2] + 1):
                if (
                    boundary_condition is TankBoundaryCondition.RIGID_ALL_WALLS
                    and mode_x == mode_y == mode_z == 0
                ):
                    continue
                vertical_index = (
                    mode_z + 0.5
                    if boundary_condition is TankBoundaryCondition.PRESSURE_RELEASE_SURFACE
                    else float(mode_z)
                )
                frequency_hz = (sound_speed_m_s / 2.0) * sqrt(
                    (mode_x / length) ** 2 + (mode_y / width) ** 2 + (vertical_index / depth) ** 2
                )
                modes.append(
                    TankMode(
                        mode_indices=(mode_x, mode_y, mode_z),
                        frequency_hz=frequency_hz,
                        boundary_condition=boundary_condition,
                    )
                )
    return tuple(sorted(modes, key=lambda mode: (mode.frequency_hz, mode.mode_indices)))


def schroeder_frequency_hz(
    volume_m3: float,
    reverberation_time_s: float,
    sound_speed_m_s: float,
) -> float:
    """Estimate the modal-overlap (Schroeder) cutoff for a water volume.

    Uses Weyl's 3-D modal density ``n(f)=4*pi*V*f²/c³`` and a modal bandwidth
    of approximately ``2.2/T60``. Setting the overlap ``n(f)*2.2/T60`` to
    three gives ``f_s = sqrt(3 c³ T60 / (8.8 pi V))``. Unlike blindly applying
    the usual air-room coefficient of 2000, this expression scales with the
    provided medium's sound speed.

    Parameters
    ----------
    volume_m3
        Water volume in cubic metres.
    reverberation_time_s
        Measured or estimated T60 in seconds.
    sound_speed_m_s
        Sound speed in the water in m/s.

    Returns
    -------
    float
        Approximate Schroeder cutoff in Hz.
    """
    if volume_m3 <= 0.0 or not np.isfinite(volume_m3):
        raise ValueError("volume_m3 must be finite and greater than zero")
    if reverberation_time_s <= 0.0 or not np.isfinite(reverberation_time_s):
        raise ValueError("reverberation_time_s must be finite and greater than zero")
    if sound_speed_m_s <= 0.0 or not np.isfinite(sound_speed_m_s):
        raise ValueError("sound_speed_m_s must be finite and greater than zero")
    return sqrt((3.0 * sound_speed_m_s**3 * reverberation_time_s) / (8.8 * pi * volume_m3))


def assess_experiment_frequency(
    frequency_hz: float,
    modes: tuple[TankMode, ...],
    density_kg_m3: float,
    sound_speed_m_s: float,
    resonance_tolerance_fraction: float = 0.02,
    pressure_amplitude_pa: float | None = None,
    particle_velocity_m_s: float | None = None,
    anomalous_impedance_ratio: float = 2.0,
    schroeder_cutoff_hz: float | None = None,
) -> TankFrequencyAssessment:
    """Flag frequencies near tank modes or with anomalous measured ``p/u``.

    The resonance flag uses ``abs(f-f_mode)/f_mode <= tolerance``. When both
    pressure and particle-velocity amplitudes are supplied, the normalized
    impedance ratio is ``(|p|/|u|)/(rho*c)``; values above the configurable
    threshold or below its reciprocal are flagged as anomalous. This test is
    meaningful only when both amplitudes describe the same location and
    frequency.

    Parameters
    ----------
    frequency_hz
        Proposed experiment or analysis frequency in Hz.
    modes
        Modes returned by :func:`rectangular_tank_modes`.
    density_kg_m3
        Water density in kg/m³.
    sound_speed_m_s
        Water sound speed in m/s.
    resonance_tolerance_fraction
        Relative half-width of the severe standing-wave screening zone.
    pressure_amplitude_pa, particle_velocity_m_s
        Optional colocated amplitudes in Pa and m/s. Supply both or neither.
    anomalous_impedance_ratio
        Symmetric normalized-impedance threshold, greater than one.
    schroeder_cutoff_hz
        Optional previously calculated modal-overlap cutoff in Hz. When
        supplied, the result records whether the proposed frequency is below it.

    Returns
    -------
    TankFrequencyAssessment
        Nearest-mode detuning and standing-wave/impedance flags.

    Raises
    ------
    ValueError
        If inputs are invalid, no modes are supplied, or only one amplitude is
        provided.
    """
    if frequency_hz <= 0.0 or not np.isfinite(frequency_hz):
        raise ValueError("frequency_hz must be finite and greater than zero")
    if not modes:
        raise ValueError("at least one analytical tank mode is required")
    if not 0.0 <= resonance_tolerance_fraction < 1.0:
        raise ValueError("resonance_tolerance_fraction must be in [0, 1)")
    if anomalous_impedance_ratio <= 1.0 or not np.isfinite(anomalous_impedance_ratio):
        raise ValueError("anomalous_impedance_ratio must be finite and greater than one")
    if schroeder_cutoff_hz is not None and (
        schroeder_cutoff_hz <= 0.0 or not np.isfinite(schroeder_cutoff_hz)
    ):
        raise ValueError("schroeder_cutoff_hz must be finite and greater than zero")
    if (pressure_amplitude_pa is None) != (particle_velocity_m_s is None):
        raise ValueError("pressure and particle-velocity amplitudes must be supplied together")
    if pressure_amplitude_pa is not None and (
        not np.isfinite(pressure_amplitude_pa) or pressure_amplitude_pa < 0.0
    ):
        raise ValueError("pressure_amplitude_pa must be finite and non-negative")
    if particle_velocity_m_s is not None and (
        not np.isfinite(particle_velocity_m_s) or particle_velocity_m_s < 0.0
    ):
        raise ValueError("particle_velocity_m_s must be finite and non-negative")
    if pressure_amplitude_pa == 0.0 and particle_velocity_m_s == 0.0:
        raise ValueError("pressure and particle-velocity amplitudes must not both be zero")
    if density_kg_m3 <= 0.0 or not np.isfinite(density_kg_m3):
        raise ValueError("density_kg_m3 must be finite and greater than zero")
    if sound_speed_m_s <= 0.0 or not np.isfinite(sound_speed_m_s):
        raise ValueError("sound_speed_m_s must be finite and greater than zero")

    nearest_mode = min(modes, key=lambda mode: abs(frequency_hz - mode.frequency_hz))
    relative_detuning = abs(frequency_hz - nearest_mode.frequency_hz) / nearest_mode.frequency_hz
    impedance_ratio: float | None = None
    anomalous_ratio = False
    if pressure_amplitude_pa is not None and particle_velocity_m_s is not None:
        if particle_velocity_m_s == 0.0:
            impedance_ratio = float("inf") if pressure_amplitude_pa > 0.0 else 0.0
        else:
            impedance_ratio = (pressure_amplitude_pa / particle_velocity_m_s) / (
                density_kg_m3 * sound_speed_m_s
            )
        anomalous_ratio = (
            impedance_ratio > anomalous_impedance_ratio
            or impedance_ratio < 1.0 / anomalous_impedance_ratio
        )
    return TankFrequencyAssessment(
        proposed_frequency_hz=frequency_hz,
        nearest_mode=nearest_mode,
        relative_detuning=relative_detuning,
        inside_standing_wave_zone=relative_detuning <= resonance_tolerance_fraction,
        below_schroeder_cutoff=(
            frequency_hz < schroeder_cutoff_hz if schroeder_cutoff_hz is not None else None
        ),
        normalized_impedance_ratio=impedance_ratio,
        anomalous_pressure_velocity_ratio=anomalous_ratio,
    )
