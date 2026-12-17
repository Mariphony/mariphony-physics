"""Vector-sensor 3D Direction-of-Arrival (DOA) and 3D TDOA acoustic localization.

Implements:
- Nehorai & Paldi (1994) collocated 4-channel (P, Vx, Vy, Vz) cross-spectral
  active/reactive acoustic intensity DOA estimation.
- Least-squares 2D multi-sensor bearing triangulation with position covariance.
- Knapp & Carter (1976) Generalized Cross-Correlation with Phase Transform
  (GCC-PHAT) and parabolic sub-sample delay interpolation.
- Spiesberger & Fristrup (1990) 3D hyperbolic TDOA nonlinear least-squares
  localization with analytical Jacobian GDOP and 3D position standard errors.
"""

from __future__ import annotations

import math
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from pydantic import BaseModel, ConfigDict, Field
from scipy.optimize import least_squares

FloatArray = NDArray[np.float64]


class VectorDoaResult(BaseModel):
    """3D direction-of-arrival estimate from a collocated vector sensor."""

    model_config = ConfigDict(extra="forbid")

    unit_vector_enu: tuple[float, float, float]
    azimuth_deg: float = Field(ge=0.0, lt=360.0)
    elevation_deg: float = Field(ge=-90.0, le=90.0)
    active_intensity_w_m2: tuple[float, float, float]
    reactive_intensity_w_m2: tuple[float, float, float]
    active_to_reactive_ratio: float = Field(ge=0.0)
    angular_uncertainty_deg: float = Field(ge=0.0)
    field_regime: Literal["far_field", "mixed", "near_field_or_standing"]


class Triangulation2DResult(BaseModel):
    """2D least-squares bearing intersection and 1-sigma error ellipse."""

    model_config = ConfigDict(extra="forbid")

    position_xy_m: tuple[float, float]
    covariance_xy_m2: tuple[tuple[float, float], tuple[float, float]]
    sigma_major_m: float = Field(ge=0.0)
    sigma_minor_m: float = Field(ge=0.0)
    ellipse_angle_deg: float
    residual_rms_m: float = Field(ge=0.0)


class GccPhatResult(BaseModel):
    """GCC-PHAT time-delay estimate between two acoustic channels."""

    model_config = ConfigDict(extra="forbid")

    delay_s: float
    peak_confidence: float = Field(ge=0.0, le=1.0)
    sample_delay: float


class Tdoa3DResult(BaseModel):
    """3D hyperbolic TDOA source position, GDOP, and standard errors."""

    model_config = ConfigDict(extra="forbid")

    position_xyz_m: tuple[float, float, float]
    gdop: float = Field(ge=0.0)
    sigma_xyz_m: tuple[float, float, float]
    sigma_xy_m: float = Field(ge=0.0)
    residual_rms_m: float = Field(ge=0.0)
    converged: bool


def estimate_vector_doa(
    pressure: ArrayLike,
    velocity_xyz: ArrayLike,
    sample_rate_hz: float,
    freq_band_hz: tuple[float, float] | None = None,
    *,
    pointing_to_source: bool = True,
) -> VectorDoaResult:
    """Estimate 3D Direction-of-Arrival from collocated (P, Vx, Vy, Vz) signals.

    Uses the Nehorai & Paldi (1994) cross-spectral active acoustic intensity
    estimator: ``I = 0.5 * Re(P * conj(V))`` and reactive intensity
    ``Q = 0.5 * Im(P * conj(V))``.

    Parameters
    ----------
    pressure : ArrayLike
        1D pressure time series ``p(t)`` of length ``N`` in Pascals.
    velocity_xyz : ArrayLike
        2D particle velocity array of shape ``(3, N)`` or ``(N, 3)`` in m/s
        aligned with ENU axes ``(East +x, North +y, Up +z)``.
    sample_rate_hz : float
        Sampling rate in Hz (strictly positive).
    freq_band_hz : tuple[float, float] | None, optional
        Optional ``(f_low_hz, f_high_hz)`` passband for cross-spectral integration.
    pointing_to_source : bool, default True
        If ``True``, returns unit vector pointing *toward* the acoustic source
        (``-I / ||I||`` for standard outgoing-wave velocity sign). If ``False``,
        returns the energy propagation direction ``+I / ||I||``.

    Returns
    -------
    VectorDoaResult
        Estimated ENU unit vector, azimuth ``[0, 360)`` deg clockwise from North,
        elevation ``[-90, 90]`` deg, intensity vectors, active-to-reactive ratio,
        and angular uncertainty in degrees.
    """
    if sample_rate_hz <= 0.0:
        raise ValueError("sample_rate_hz must be strictly positive")

    p = np.asarray(pressure, dtype=np.float64).reshape(-1)
    v_raw = np.asarray(velocity_xyz, dtype=np.float64)
    if v_raw.ndim != 2:
        raise ValueError("velocity_xyz must be a 2D array of shape (3, N) or (N, 3)")
    if v_raw.shape[0] == 3 and v_raw.shape[1] == p.size:
        v = v_raw
    elif v_raw.shape[1] == 3 and v_raw.shape[0] == p.size:
        v = v_raw.T
    else:
        raise ValueError("velocity_xyz shape must match pressure length along axis 0 or 1")

    n = p.size
    if n < 8:
        raise ValueError("At least 8 samples are required for spectral DOA estimation")

    win = np.hanning(n)
    p_fft = np.fft.rfft(p * win)
    v_fft = np.fft.rfft(v * win[None, :], axis=1)
    freqs = np.fft.rfftfreq(n, d=1.0 / sample_rate_hz)

    if freq_band_hz is not None:
        f_lo, f_hi = freq_band_hz
        if f_lo < 0.0 or f_hi <= f_lo:
            raise ValueError("freq_band_hz must satisfy 0 <= f_low < f_high")
        mask = (freqs >= f_lo) & (freqs <= f_hi)
    else:
        mask = freqs > 0.0

    if not np.any(mask):
        raise ValueError("No FFT bins fall inside the requested freq_band_hz")

    # Cross-spectral intensity normalized by window energy
    norm = float(np.sum(win**2)) * sample_rate_hz
    cross = p_fft[None, mask] * np.conj(v_fft[:, mask]) / max(norm, 1e-30)
    active_bins = 0.5 * np.real(cross)
    reactive_bins = 0.5 * np.imag(cross)

    i_vec = np.sum(active_bins, axis=1)
    q_vec = np.sum(reactive_bins, axis=1)

    i_norm = float(np.linalg.norm(i_vec))
    q_norm = float(np.linalg.norm(q_vec))
    if i_norm <= 1e-30:
        raise ValueError("Zero active acoustic intensity; cannot determine DOA")

    sign = -1.0 if pointing_to_source else 1.0
    u = sign * (i_vec / i_norm)
    ux, uy, uz = float(u[0]), float(u[1]), float(np.clip(u[2], -1.0, 1.0))

    az_deg = float(math.degrees(math.atan2(ux, uy)) % 360.0)
    el_deg = float(math.degrees(math.asin(uz)))

    ratio = i_norm / max(q_norm, 1e-18)
    if ratio >= 3.0:
        regime: Literal["far_field", "mixed", "near_field_or_standing"] = "far_field"
    elif ratio >= 1.0:
        regime = "mixed"
    else:
        regime = "near_field_or_standing"

    # Angular uncertainty from spectral coherence between pressure and projected velocity
    p_pow = float(np.sum(np.abs(p_fft[mask]) ** 2))
    v_proj = np.sum(v_fft[:, mask] * u[:, None], axis=0)
    v_pow = float(np.sum(np.abs(v_proj) ** 2))
    cross_mag = float(np.abs(np.sum(p_fft[mask] * np.conj(v_proj))))
    coh_sq = float(np.clip((cross_mag**2) / max(p_pow * v_pow, 1e-30), 0.0, 0.999999))
    snr_eff = coh_sq / max(1.0 - coh_sq, 1e-6)
    n_eff = max(1.0, float(np.sum(mask)))
    sigma_rad = 1.0 / math.sqrt(max(1e-6, 2.0 * n_eff * snr_eff))
    ang_unc_deg = float(np.clip(math.degrees(sigma_rad), 0.01, 90.0))

    return VectorDoaResult(
        unit_vector_enu=(ux, uy, uz),
        azimuth_deg=az_deg,
        elevation_deg=el_deg,
        active_intensity_w_m2=(float(i_vec[0]), float(i_vec[1]), float(i_vec[2])),
        reactive_intensity_w_m2=(float(q_vec[0]), float(q_vec[1]), float(q_vec[2])),
        active_to_reactive_ratio=float(min(ratio, 1e6)),
        angular_uncertainty_deg=ang_unc_deg,
        field_regime=regime,
    )


def triangulate_bearings_2d(
    sensor_positions_xy: ArrayLike,
    azimuths_deg: ArrayLike,
    bearing_sigma_deg: float = 2.0,
) -> Triangulation2DResult:
    """Triangulate a 2D source position from two or more vector-sensor bearings.

    Azimuths follow navigation/ENU convention: ``0 deg = North (+y)``,
    ``90 deg = East (+x)``.

    Parameters
    ----------
    sensor_positions_xy : ArrayLike
        Sensor coordinates of shape ``(M, 2)`` in meters ``(x_east, y_north)``.
    azimuths_deg : ArrayLike
        Measured source azimuths of length ``M`` in degrees clockwise from North.
    bearing_sigma_deg : float, default 2.0
        1-sigma bearing measurement standard deviation in degrees.

    Returns
    -------
    Triangulation2DResult
        Least-squares position ``(x, y)`` in meters and 1-sigma covariance ellipse.
    """
    sensors = np.asarray(sensor_positions_xy, dtype=np.float64)
    az = np.asarray(azimuths_deg, dtype=np.float64).reshape(-1)
    if sensors.ndim != 2 or sensors.shape[1] != 2 or sensors.shape[0] < 2:
        raise ValueError("sensor_positions_xy must have shape (M, 2) with M >= 2")
    if az.size != sensors.shape[0]:
        raise ValueError("azimuths_deg length must match number of sensors")
    if bearing_sigma_deg <= 0.0:
        raise ValueError("bearing_sigma_deg must be strictly positive")

    rad = np.deg2rad(az)
    # Normal to bearing unit vector (sin(az), cos(az)) is (cos(az), -sin(az))
    normals = np.column_stack([np.cos(rad), -np.sin(rad)])
    rhs = np.sum(normals * sensors, axis=1)

    ata = normals.T @ normals
    det = float(np.linalg.det(ata))
    if abs(det) < 1e-10:
        raise ValueError("Bearings are parallel or degenerate; cannot triangulate")

    pos = np.linalg.solve(ata, normals.T @ rhs)
    residuals = normals @ pos - rhs
    residual_rms = float(np.sqrt(np.mean(residuals**2)))

    # Distance-weighted covariance propagation from angular standard error
    dists = np.maximum(np.linalg.norm(pos[None, :] - sensors, axis=1), 1.0)
    sigma_rad = math.radians(bearing_sigma_deg)
    weights = 1.0 / np.maximum((dists * sigma_rad) ** 2, 1e-12)
    info = normals.T @ (weights[:, None] * normals)
    cov = np.linalg.inv(info)

    eigvals, eigvecs = np.linalg.eigh(cov)
    order = np.argsort(eigvals)[::-1]
    eigvals = np.maximum(eigvals[order], 0.0)
    eigvecs = eigvecs[:, order]
    sigma_major = float(math.sqrt(eigvals[0]))
    sigma_minor = float(math.sqrt(eigvals[1]))
    ellipse_angle = float(math.degrees(math.atan2(eigvecs[1, 0], eigvecs[0, 0])))

    return Triangulation2DResult(
        position_xy_m=(float(pos[0]), float(pos[1])),
        covariance_xy_m2=(
            (float(cov[0, 0]), float(cov[0, 1])),
            (float(cov[1, 0]), float(cov[1, 1])),
        ),
        sigma_major_m=sigma_major,
        sigma_minor_m=sigma_minor,
        ellipse_angle_deg=ellipse_angle,
        residual_rms_m=residual_rms,
    )


def gcc_phat_delay(
    sig_a: ArrayLike,
    sig_b: ArrayLike,
    sample_rate_hz: float,
    max_tau_s: float | None = None,
) -> GccPhatResult:
    """Estimate inter-sensor time delay via GCC-PHAT (Knapp & Carter, 1976).

    Computes ``delay_s = t_a - t_b`` (positive when ``sig_a`` arrives later than
    ``sig_b``, i.e. ``sig_a(t) ≈ sig_b(t - delay_s)``) with parabolic sub-sample
    peak interpolation.

    Parameters
    ----------
    sig_a : ArrayLike
        First channel waveform (e.g. sensor ``i``).
    sig_b : ArrayLike
        Reference channel waveform (e.g. sensor ``0``).
    sample_rate_hz : float
        Sampling rate in Hz.
    max_tau_s : float | None, optional
        Optional symmetric maximum lag bound ``[-max_tau_s, +max_tau_s]`` in seconds.

    Returns
    -------
    GccPhatResult
        Sub-sample time delay in seconds, sample offset, and normalized peak confidence.
    """
    if sample_rate_hz <= 0.0:
        raise ValueError("sample_rate_hz must be strictly positive")

    a = np.asarray(sig_a, dtype=np.float64).reshape(-1)
    b = np.asarray(sig_b, dtype=np.float64).reshape(-1)
    if a.size < 4 or b.size < 4:
        raise ValueError("Signals must contain at least 4 samples")

    n_lin = a.size + b.size - 1
    n_fft = 1 << (n_lin - 1).bit_length()

    fa = np.fft.rfft(a - np.mean(a), n=n_fft)
    fb = np.fft.rfft(b - np.mean(b), n=n_fft)
    cross = fa * np.conj(fb)
    mag = np.abs(cross)
    reg = max(1e-15, 1e-6 * float(np.max(mag)))
    cc = np.fft.irfft(cross / (mag + reg), n=n_fft)

    max_shift = n_fft // 2
    if max_tau_s is not None:
        if max_tau_s <= 0.0:
            raise ValueError("max_tau_s must be strictly positive")
        max_shift = min(max_shift, math.ceil(max_tau_s * sample_rate_hz))

    cc_ordered = np.concatenate((cc[-max_shift:], cc[: max_shift + 1]))
    peak_idx = int(np.argmax(cc_ordered))
    peak_val = float(cc_ordered[peak_idx])

    # Parabolic sub-sample interpolation around peak
    delta = 0.0
    if 0 < peak_idx < cc_ordered.size - 1:
        y_m = float(cc_ordered[peak_idx - 1])
        y_0 = peak_val
        y_p = float(cc_ordered[peak_idx + 1])
        denom_p = y_m - 2.0 * y_0 + y_p
        if abs(denom_p) > 1e-15:
            delta = float(np.clip(0.5 * (y_m - y_p) / denom_p, -0.5, 0.5))

    sample_delay = float(peak_idx - max_shift) + delta
    delay_s = sample_delay / sample_rate_hz

    rms_cc = float(np.sqrt(np.mean(cc_ordered**2)))
    snr_ratio = max(0.0, peak_val / max(rms_cc, 1e-12))
    confidence = float(np.clip(snr_ratio / (snr_ratio + 4.0), 0.0, 1.0))

    return GccPhatResult(
        delay_s=delay_s,
        peak_confidence=confidence,
        sample_delay=sample_delay,
    )


def localize_tdoa_3d(
    sensor_positions_xyz_m: ArrayLike,
    delays_s: ArrayLike,
    sound_speed_m_s: float = 1500.0,
    timing_sigma_s: float = 1e-4,
    initial_guess_xyz_m: tuple[float, float, float] | None = None,
) -> Tdoa3DResult:
    """Solve 3D hyperbolic TDOA localization (Spiesberger & Fristrup, 1990).

    Solves ``||x - s_i|| - ||x - s_0|| = c * tau_i0`` for ``i = 1..M-1`` using
    nonlinear least squares and computes the analytical Jacobian GDOP and 3D
    position standard errors ``(sigma_x, sigma_y, sigma_z)``.

    Parameters
    ----------
    sensor_positions_xyz_m : ArrayLike
        Sensor coordinates of shape ``(M, 3)`` in meters with ``M >= 4``.
    delays_s : ArrayLike
        Observed time-difference-of-arrival vector ``tau_i0 = t_i - t_0`` of
        length ``M - 1`` (or length ``M`` with ``delays_s[0] == 0``) in seconds.
    sound_speed_m_s : float, default 1500.0
        Effective acoustic propagation speed in m/s.
    timing_sigma_s : float, default 1e-4
        1-sigma TDOA timing standard error in seconds for uncertainty scaling.
    initial_guess_xyz_m : tuple[float, float, float] | None, optional
        Optional initial 3D guess in meters.

    Returns
    -------
    Tdoa3DResult
        Estimated 3D position, GDOP, 3D standard errors, and residual RMS.
    """
    sensors = np.asarray(sensor_positions_xyz_m, dtype=np.float64)
    if sensors.ndim != 2 or sensors.shape[1] != 3 or sensors.shape[0] < 4:
        raise ValueError("sensor_positions_xyz_m must have shape (M, 3) with M >= 4")
    if sound_speed_m_s <= 0.0:
        raise ValueError("sound_speed_m_s must be strictly positive")
    if timing_sigma_s <= 0.0:
        raise ValueError("timing_sigma_s must be strictly positive")

    tau = np.asarray(delays_s, dtype=np.float64).reshape(-1)
    if tau.size == sensors.shape[0]:
        tau = tau[1:] - tau[0]
    elif tau.size != sensors.shape[0] - 1:
        raise ValueError("delays_s must have length M - 1 (or M relative to sensor 0)")

    dr_obs = sound_speed_m_s * tau
    s0 = sensors[0]
    si = sensors[1:]

    def residuals(x: FloatArray) -> FloatArray:
        d0 = float(np.linalg.norm(x - s0))
        di = np.linalg.norm(x[None, :] - si, axis=1)
        return np.asarray((di - d0) - dr_obs, dtype=np.float64)

    def jacobian(x: FloatArray) -> FloatArray:
        d0_vec = x - s0
        d0 = max(float(np.linalg.norm(d0_vec)), 1e-9)
        di_vec = x[None, :] - si
        di = np.maximum(np.linalg.norm(di_vec, axis=1, keepdims=True), 1e-9)
        return np.asarray((di_vec / di) - (d0_vec[None, :] / d0), dtype=np.float64)

    centroid = np.mean(sensors, axis=0)
    span = float(np.max(np.linalg.norm(sensors - centroid[None, :], axis=1)))
    scale = max(span, 50.0)

    starts: list[FloatArray] = []
    if initial_guess_xyz_m is not None:
        starts.append(np.asarray(initial_guess_xyz_m, dtype=np.float64))
    starts.extend(
        [
            centroid + np.array([0.2 * scale, 0.2 * scale, -0.2 * scale]),
            centroid + np.array([-0.5 * scale, 0.5 * scale, -0.5 * scale]),
            centroid + np.array([scale, -0.5 * scale, 0.3 * scale]),
        ]
    )

    best_sol = None
    best_cost = float("inf")
    for x0 in starts:
        sol = least_squares(residuals, x0, jac=jacobian, method="lm", ftol=1e-12, xtol=1e-12)
        if sol.cost < best_cost:
            best_cost = float(sol.cost)
            best_sol = sol

    assert best_sol is not None
    x_hat = best_sol.x
    res_m = residuals(x_hat)
    rms_m = float(np.sqrt(np.mean(res_m**2)))

    jac = jacobian(x_hat)
    jtj = jac.T @ jac
    cond = float(np.linalg.cond(jtj))
    if not np.isfinite(cond) or cond > 1e12:
        gdop = 1e6
        sigma_r = sound_speed_m_s * timing_sigma_s
        sigma_xyz = (sigma_r * 1e5, sigma_r * 1e5, sigma_r * 1e5)
        sigma_xy = math.hypot(sigma_xyz[0], sigma_xyz[1])
    else:
        inv_jtj = np.linalg.inv(jtj)
        diag = np.maximum(np.diag(inv_jtj), 0.0)
        gdop = float(math.sqrt(float(np.sum(diag))))
        sigma_r = sound_speed_m_s * timing_sigma_s
        sigma_xyz = (
            float(sigma_r * math.sqrt(float(diag[0]))),
            float(sigma_r * math.sqrt(float(diag[1]))),
            float(sigma_r * math.sqrt(float(diag[2]))),
        )
        sigma_xy = float(math.hypot(sigma_xyz[0], sigma_xyz[1]))

    return Tdoa3DResult(
        position_xyz_m=(float(x_hat[0]), float(x_hat[1]), float(x_hat[2])),
        gdop=gdop,
        sigma_xyz_m=sigma_xyz,
        sigma_xy_m=sigma_xy,
        residual_rms_m=rms_m,
        converged=bool(best_sol.success),
    )
