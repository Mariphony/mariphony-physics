r"""Seawater sound speed and frequency-dependent absorption.

The sound-speed implementation is Mackenzie's nine-term fit (1981):

.. math::

   c = 1448.96 + 4.591T - 5.304\,10^{-2}T^2 + 2.374\,10^{-4}T^3
       + 1.340(S-35) + 1.630\,10^{-2}D + 1.675\,10^{-7}D^2
       - 1.025\,10^{-2}T(S-35) - 7.139\,10^{-13}TD^3.

Here ``T`` is °C, ``S`` is practical salinity (approximately PSU), ``D`` is
depth in m, and ``c`` is m/s. The documented fit range is approximately
``-2 <= T <= 30``, ``25 <= S <= 40``, ``0 <= D <= 8000``.

Absorption follows Francois and Garrison (1982), the sum of boric-acid,
magnesium-sulfate, and pure-water contributions:

.. math::

   \alpha = \frac{A_1P_1f_1f^2}{f_1^2+f^2}
           + \frac{A_2P_2f_2f^2}{f_2^2+f^2} + A_3P_3f^2.

``f`` and relaxation frequencies are in kHz; ``alpha`` is dB/km. The
implemented coefficients are

.. math::

   A_1=(8.86/C)10^{0.78pH-5},\quad
   f_1=2.8\sqrt{S/35}\,10^{4-1245/T_K},\quad P_1=1,

   A_2=21.44(S/C)(1+0.025T),\quad
   f_2=\frac{8.17\,10^{8-1990/T_K}}{1+0.0018(S-35)},\quad
   P_2=1-1.37\,10^{-4}D+6.2\,10^{-9}D^2,

   A_3=\begin{cases}
   4.937\,10^{-4}-2.590\,10^{-5}T+9.11\,10^{-7}T^2-1.5\,10^{-8}T^3,
      & T\leq20,\\
   3.964\,10^{-4}-1.146\,10^{-5}T+1.45\,10^{-7}T^2-6.5\,10^{-10}T^3,
      & T>20,
   \end{cases}

   P_3=1-3.83\,10^{-5}D+4.9\,10^{-10}D^2,\quad
   T_K=T+273,\quad C=1412+3.21T+1.19S+0.0167D.

The combined fit is used here over 200 Hz-1 MHz. Its pH sensitivity enters
through boric-acid relaxation, supporting low-frequency acidification
scenarios; it does not model carbonate chemistry or site-specific ocean state.

The boric-acid dependence makes the low-frequency contribution pH-sensitive;
this is an empirical forecasting parameterization, not a complete carbonate
chemistry or site-specific ocean-acidification model.

References
----------
Mackenzie, K. V. (1981), “Nine-term equation for sound speed in the oceans,”
J. Acoust. Soc. Am. 70, 807-812.
Francois, R. E. and G. R. Garrison (1982), “Sound absorption based on ocean
measurements,” J. Acoust. Soc. Am. 72, Parts I and II.
Ainslie, M. A. and J. G. McColm (1998), “A simplified formula for viscous and
chemical absorption in sea water,” J. Acoust. Soc. Am. 103, 1671-1672.
"""

from dataclasses import dataclass
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MackenzieConditions(BaseModel):
    """Validated input range for Mackenzie's seawater sound-speed fit."""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

    temperature_c: float = Field(ge=-2.0, le=30.0)
    salinity_psu: float = Field(ge=25.0, le=40.0)
    depth_m: float = Field(ge=0.0, le=8000.0)


class FrancoisGarrisonConditions(BaseModel):
    """Validated input range for the Francois-Garrison absorption fit."""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

    temperature_c: float = Field(ge=-2.0, le=30.0)
    salinity_psu: float = Field(ge=0.0, le=40.0)
    depth_m: float = Field(ge=0.0, le=10_000.0)
    frequency_hz: float = Field(ge=200.0, le=1_000_000.0)
    ph: float = Field(ge=0.0, le=14.0)

    @model_validator(mode="after")
    def _check_frequency_dependent_range(self) -> Self:
        """Apply the published temperature, salinity, and depth ranges."""
        if self.frequency_hz <= 500_000.0:
            valid = (
                -2.0 <= self.temperature_c <= 22.0
                and 30.0 <= self.salinity_psu <= 35.0
                and self.depth_m <= 3500.0
            )
        else:
            valid = (
                0.0 <= self.temperature_c <= 30.0
                and 0.0 <= self.salinity_psu <= 40.0
                and self.depth_m <= 10_000.0
            )
        if not valid:
            msg = (
                "temperature_c, salinity_psu, or depth_m is outside the "
                "Francois-Garrison range for this frequency"
            )
            raise ValueError(msg)
        return self


@dataclass(frozen=True, slots=True)
class AbsorptionComponents:
    """Francois-Garrison absorption contributions in dB/km."""

    boric_acid_db_per_km: float
    magnesium_sulfate_db_per_km: float
    pure_water_db_per_km: float

    @property
    def total_db_per_km(self) -> float:
        """Return the sum of the three absorption contributions."""
        return (
            self.boric_acid_db_per_km + self.magnesium_sulfate_db_per_km + self.pure_water_db_per_km
        )


def sound_speed_m_s(temperature_c: float, salinity_psu: float, depth_m: float) -> float:
    """Compute Mackenzie's (1981) nine-term seawater sound speed in m/s.

    Parameters
    ----------
    temperature_c
        In-situ temperature in degrees Celsius, from -2 to 30 °C.
    salinity_psu
        Practical salinity (approximately parts per thousand), 25 to 40.
    depth_m
        Depth below the sea surface in metres, 0 to 8000 m.

    Returns
    -------
    float
        Sound speed in metres per second.

    Raises
    ------
    pydantic.ValidationError
        If an input is outside the published fit domain.
    """
    conditions = MackenzieConditions(
        temperature_c=temperature_c,
        salinity_psu=salinity_psu,
        depth_m=depth_m,
    )
    temperature = conditions.temperature_c
    salinity_anomaly = conditions.salinity_psu - 35.0
    depth = conditions.depth_m
    return (
        1448.96
        + 4.591 * temperature
        - 5.304e-2 * temperature**2
        + 2.374e-4 * temperature**3
        + 1.340 * salinity_anomaly
        + 1.630e-2 * depth
        + 1.675e-7 * depth**2
        - 1.025e-2 * temperature * salinity_anomaly
        - 7.139e-13 * temperature * depth**3
    )


def francois_garrison_components(
    temperature_c: float,
    salinity_psu: float,
    depth_m: float,
    frequency_hz: float,
    ph: float,
) -> AbsorptionComponents:
    """Compute the three Francois-Garrison (1982) absorption terms.

    Parameters
    ----------
    temperature_c
        In-situ temperature in degrees Celsius.
    salinity_psu
        Practical salinity (approximately parts per thousand).
    depth_m
        Depth below the sea surface in metres.
    frequency_hz
        Acoustic frequency in hertz. The combined fit spans 200 Hz to 1 MHz.
    ph
        Seawater pH, dimensionless. This explicit input controls the boric-acid
        relaxation term and enables low-frequency ocean-acidification scenarios.

    Returns
    -------
    AbsorptionComponents
        Boric-acid, magnesium-sulfate, and pure-water contributions in dB/km.

    Raises
    ------
    pydantic.ValidationError
        If a parameter is outside the equation's published or physical range.

    Notes
    -----
    The relaxation frequencies use kHz. ``frequency_hz`` is divided by 1000
    internally. This is the Francois-Garrison empirical model, not an
    extrapolation below 200 Hz or above 1 MHz.
    """
    conditions = FrancoisGarrisonConditions(
        temperature_c=temperature_c,
        salinity_psu=salinity_psu,
        depth_m=depth_m,
        frequency_hz=frequency_hz,
        ph=ph,
    )
    temperature = conditions.temperature_c
    salinity = conditions.salinity_psu
    depth = conditions.depth_m
    frequency_khz = conditions.frequency_hz / 1000.0
    temperature_kelvin = temperature + 273.0
    fg_sound_speed = 1412.0 + 3.21 * temperature + 1.19 * salinity + 0.0167 * depth

    boric_amplitude = (8.86 / fg_sound_speed) * 10.0 ** (0.78 * conditions.ph - 5.0)
    boric_relaxation_khz = (
        2.8 * (salinity / 35.0) ** 0.5 * 10.0 ** (4.0 - 1245.0 / temperature_kelvin)
    )
    boric = (
        boric_amplitude
        * boric_relaxation_khz
        * frequency_khz**2
        / (boric_relaxation_khz**2 + frequency_khz**2)
    )

    magnesium_amplitude = 21.44 * (salinity / fg_sound_speed) * (1.0 + 0.025 * temperature)
    magnesium_pressure = 1.0 - 1.37e-4 * depth + 6.2e-9 * depth**2
    magnesium_relaxation_khz = (
        8.17 * 10.0 ** (8.0 - 1990.0 / temperature_kelvin) / (1.0 + 0.0018 * (salinity - 35.0))
    )
    magnesium = (
        magnesium_amplitude
        * magnesium_pressure
        * magnesium_relaxation_khz
        * frequency_khz**2
        / (magnesium_relaxation_khz**2 + frequency_khz**2)
    )

    if temperature <= 20.0:
        pure_water_amplitude = (
            4.937e-4 - 2.590e-5 * temperature + 9.11e-7 * temperature**2 - 1.5e-8 * temperature**3
        )
    else:
        pure_water_amplitude = (
            3.964e-4 - 1.146e-5 * temperature + 1.45e-7 * temperature**2 - 6.5e-10 * temperature**3
        )
    pure_water_pressure = 1.0 - 3.83e-5 * depth + 4.9e-10 * depth**2
    pure_water = pure_water_amplitude * pure_water_pressure * frequency_khz**2
    return AbsorptionComponents(
        boric_acid_db_per_km=boric,
        magnesium_sulfate_db_per_km=magnesium,
        pure_water_db_per_km=pure_water,
    )


def sound_absorption_db_per_km(
    temperature_c: float,
    salinity_psu: float,
    depth_m: float,
    frequency_hz: float,
    ph: float,
) -> float:
    """Return total Francois-Garrison seawater absorption in dB/km.

    The pH dependence is strongest at low frequencies through boric-acid
    relaxation. Compare scenarios by passing their respective pH values,
    for example 8.1 and 7.7, while holding the other conditions fixed.

    Parameters
    ----------
    temperature_c, salinity_psu, depth_m, frequency_hz, ph
        Same SI-unit inputs and validity ranges as
        :func:`francois_garrison_components`.

    Returns
    -------
    float
        Total sound absorption coefficient in decibels per kilometre.
    """
    return francois_garrison_components(
        temperature_c=temperature_c,
        salinity_psu=salinity_psu,
        depth_m=depth_m,
        frequency_hz=frequency_hz,
        ph=ph,
    ).total_db_per_km
