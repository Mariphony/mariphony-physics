"""Canonical ocean sound-speed, bathymetry, and sea-ice boundary profiles.

Provides analytically differentiable sound-speed profiles (Munk deep-water
channel, shallow thermocline, and isovelocity) together with piecewise-linear
bathymetry and sea-ice cover profiles for 2D range-dependent acoustic
propagation modeling (Jensen, Kuperman, Porter, & Schmidt, 2011).
"""

from __future__ import annotations

import math
from typing import Protocol

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator


class SoundSpeedProfile(Protocol):
    """Protocol for differentiable 1D depth-dependent sound-speed profiles."""

    def speed(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Return sound speed c(z) in m/s."""
        ...

    def dspeed_dz(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Return first vertical derivative dc/dz in s^-1."""
        ...

    def d2speed_dz2(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Return second vertical derivative d^2c/dz^2 in (m*s)^-1."""
        ...


class MunkProfile(BaseModel):
    r"""Canonical Munk deep-water sound-speed profile (Jensen et al., 2011).

    Defined by:

    .. math::
        \tilde{z} = \frac{2(z - z_1)}{B}, \qquad
        c(z) = c_0 \left[1 + \varepsilon \left(\tilde{z} - 1 + e^{-\tilde{z}}\right)\right]

    Attributes
    ----------
    c0_m_s : float
        Minimum sound speed at the channel axis (default 1500.0 m/s).
    axis_depth_m : float
        SOFAR sound-channel axis depth ``z_1`` in metres (default 1300.0 m).
    scale_depth_m : float
        Vertical scale depth ``B`` in metres (default 1300.0 m).
    epsilon : float
        Dimensionless perturbation coefficient (default 0.00737).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    c0_m_s: float = Field(default=1500.0, gt=0.0)
    axis_depth_m: float = Field(default=1300.0, gt=0.0)
    scale_depth_m: float = Field(default=1300.0, gt=0.0)
    epsilon: float = Field(default=0.00737, gt=0.0)

    def speed(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Evaluate Munk sound speed c(z) in m/s."""
        z = np.asarray(depth_m, dtype=np.float64)
        z_hat = 2.0 * (z - self.axis_depth_m) / self.scale_depth_m
        return np.asarray(
            self.c0_m_s * (1.0 + self.epsilon * (z_hat - 1.0 + np.exp(-z_hat))),
            dtype=np.float64,
        )

    def dspeed_dz(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Evaluate analytic vertical gradient dc/dz in s^-1."""
        z = np.asarray(depth_m, dtype=np.float64)
        z_hat = 2.0 * (z - self.axis_depth_m) / self.scale_depth_m
        factor = 2.0 * self.c0_m_s * self.epsilon / self.scale_depth_m
        return np.asarray(factor * (1.0 - np.exp(-z_hat)), dtype=np.float64)

    def d2speed_dz2(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Evaluate analytic second derivative d^2c/dz^2 in (m*s)^-1."""
        z = np.asarray(depth_m, dtype=np.float64)
        z_hat = 2.0 * (z - self.axis_depth_m) / self.scale_depth_m
        factor = 4.0 * self.c0_m_s * self.epsilon / (self.scale_depth_m**2)
        return np.asarray(factor * np.exp(-z_hat), dtype=np.float64)


class ThermoclineProfile(BaseModel):
    r"""Smooth shallow-water thermocline sound-speed profile.

    Models a warm upper mixed layer transitioning smoothly via a hyperbolic
    tangent into a cooler deep layer:

    .. math::
        c(z) = c_{\mathrm{mid}} - \frac{\Delta c}{2}
               \tanh\!\left(\frac{z - z_{\mathrm{th}}}{h_{\mathrm{th}}}\right)
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    surface_speed_m_s: float = Field(default=1525.0, gt=0.0)
    bottom_speed_m_s: float = Field(default=1485.0, gt=0.0)
    thermocline_depth_m: float = Field(default=35.0, gt=0.0)
    thermocline_thickness_m: float = Field(default=12.0, gt=0.0)

    def speed(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Evaluate thermocline sound speed c(z) in m/s."""
        z = np.asarray(depth_m, dtype=np.float64)
        c_mid = 0.5 * (self.surface_speed_m_s + self.bottom_speed_m_s)
        delta_c = self.surface_speed_m_s - self.bottom_speed_m_s
        u = (z - self.thermocline_depth_m) / self.thermocline_thickness_m
        return np.asarray(c_mid - 0.5 * delta_c * np.tanh(u), dtype=np.float64)

    def dspeed_dz(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Evaluate analytic vertical gradient dc/dz in s^-1."""
        z = np.asarray(depth_m, dtype=np.float64)
        delta_c = self.surface_speed_m_s - self.bottom_speed_m_s
        u = (z - self.thermocline_depth_m) / self.thermocline_thickness_m
        sech2 = 1.0 / (np.cosh(u) ** 2)
        return np.asarray(
            -0.5 * delta_c * sech2 / self.thermocline_thickness_m,
            dtype=np.float64,
        )

    def d2speed_dz2(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Evaluate analytic second derivative d^2c/dz^2 in (m*s)^-1."""
        z = np.asarray(depth_m, dtype=np.float64)
        delta_c = self.surface_speed_m_s - self.bottom_speed_m_s
        u = (z - self.thermocline_depth_m) / self.thermocline_thickness_m
        sech2 = 1.0 / (np.cosh(u) ** 2)
        return np.asarray(
            delta_c * sech2 * np.tanh(u) / (self.thermocline_thickness_m**2),
            dtype=np.float64,
        )


class IsovelocityProfile(BaseModel):
    """Constant sound-speed water column profile for analytical benchmarks."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    c0_m_s: float = Field(default=1500.0, gt=0.0)

    def speed(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Return constant sound speed c0 in m/s."""
        z = np.asarray(depth_m, dtype=np.float64)
        return np.full_like(z, self.c0_m_s, dtype=np.float64)

    def dspeed_dz(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Return zero vertical gradient."""
        z = np.asarray(depth_m, dtype=np.float64)
        return np.zeros_like(z, dtype=np.float64)

    def d2speed_dz2(self, depth_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Return zero second derivative."""
        z = np.asarray(depth_m, dtype=np.float64)
        return np.zeros_like(z, dtype=np.float64)


class BathymetryProfile(BaseModel):
    """Piecewise-linear range-dependent seafloor bathymetry H(r).

    Attributes
    ----------
    ranges_m : list[float]
        Strictly increasing range knots in metres (must start at >= 0).
    depths_m : list[float]
        Positive seafloor depths in metres at each range knot.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    ranges_m: list[float] = Field(min_length=1)
    depths_m: list[float] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_knots(self) -> BathymetryProfile:
        if len(self.ranges_m) != len(self.depths_m):
            raise ValueError("ranges_m and depths_m must have identical length")
        if any(not math.isfinite(r) or r < 0.0 for r in self.ranges_m):
            raise ValueError("ranges_m values must be finite and >= 0")
        if any(not math.isfinite(d) or d <= 0.0 for d in self.depths_m):
            raise ValueError("depths_m values must be finite and > 0")
        for i in range(1, len(self.ranges_m)):
            if self.ranges_m[i] <= self.ranges_m[i - 1]:
                raise ValueError("ranges_m must be strictly increasing")
        return self

    def depth_m(self, range_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Interpolate seafloor depth H(r) in metres with flat end extrapolation."""
        r = np.asarray(range_m, dtype=np.float64)
        return np.asarray(np.interp(r, self.ranges_m, self.depths_m), dtype=np.float64)

    def slope(self, range_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Return piecewise-constant seafloor slope dH/dr (dimensionless)."""
        r = np.asarray(range_m, dtype=np.float64)
        if len(self.ranges_m) == 1:
            return np.zeros_like(r, dtype=np.float64)
        knots_r = np.asarray(self.ranges_m, dtype=np.float64)
        knots_z = np.asarray(self.depths_m, dtype=np.float64)
        seg_slopes = np.diff(knots_z) / np.diff(knots_r)
        idx = np.searchsorted(knots_r, r, side="right") - 1
        out = np.zeros_like(r, dtype=np.float64)
        valid = (idx >= 0) & (idx < len(seg_slopes))
        out = np.where(valid, seg_slopes[np.clip(idx, 0, len(seg_slopes) - 1)], 0.0)
        return np.asarray(out, dtype=np.float64)


class SeaIceProfile(BaseModel):
    """Piecewise-linear sea-ice cover draft and reflection loss profile.

    Attributes
    ----------
    ranges_m : list[float]
        Strictly increasing range knots in metres.
    ice_draft_m : list[float]
        Submerged sea-ice draft z_ice(r) in metres (>= 0; 0 means open ocean).
    reflection_loss_db : float
        Additional acoustic reflection loss per sea-ice bounce in dB (>= 0).
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    ranges_m: list[float] = Field(default_factory=lambda: [0.0], min_length=1)
    ice_draft_m: list[float] = Field(default_factory=lambda: [0.0], min_length=1)
    reflection_loss_db: float = Field(default=0.0, ge=0.0)

    @model_validator(mode="after")
    def _validate_ice(self) -> SeaIceProfile:
        if len(self.ranges_m) != len(self.ice_draft_m):
            raise ValueError("ranges_m and ice_draft_m must have identical length")
        if any(not math.isfinite(d) or d < 0.0 for d in self.ice_draft_m):
            raise ValueError("ice_draft_m values must be finite and >= 0")
        for i in range(1, len(self.ranges_m)):
            if self.ranges_m[i] <= self.ranges_m[i - 1]:
                raise ValueError("ranges_m must be strictly increasing")
        return self

    def draft_m(self, range_m: float | NDArray[np.float64]) -> NDArray[np.float64]:
        """Interpolate submerged sea-ice draft z_ice(r) in metres."""
        r = np.asarray(range_m, dtype=np.float64)
        return np.asarray(np.interp(r, self.ranges_m, self.ice_draft_m), dtype=np.float64)

    def reflection_amplitude(self, range_m: float) -> complex:
        """Return complex surface reflection coefficient at ``range_m``."""
        draft = float(self.draft_m(range_m))
        if draft <= 0.0:
            return complex(-1.0, 0.0)
        atten = 10.0 ** (-self.reflection_loss_db / 20.0)
        return complex(-atten, 0.0)
