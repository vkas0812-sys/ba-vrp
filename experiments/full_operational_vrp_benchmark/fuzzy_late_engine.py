#!/usr/bin/env python3
"""Stage-1 Fuzzy-Neutrosophic -> End-to-End TFN Propagation -> Late-Defuzzification Engine.

Designed strictly for Pure Fixed-Station BA-VRP (`y_bar_w` exogenous, ZERO LRP):
  1. Multi-expert Single-Valued Neutrosophic Set (SVNS) assessments (T, I, F) in [0, 1]^3
  2. Disagreement-sensitive Max-Indeterminacy SVNS aggregation (Lean 4 Theorem 12)
  3. SVNS -> Triangular Fuzzy Number (TFN) mapping (L, M, R)
  4. NO early defuzzification during route risk calculation (default `late` mode):
       - Sign-locked residual contamination TFN: delta_tilde_w = (1 - eta_R, 1 - eta_M, 1 - eta_L)
       - Full TFN arithmetic propagation for decay, GIS high-density uplift,
         bounded algebraic-sum accumulation, farm exposure, wash attenuation, and depot return
       - Solution-level fuzzy bottleneck peak: Omega_tilde = (max r_L, max r_M, max r_R)
  5. Defuzzification ONLY at the final step (`defuzzify_tfn`):
       - Default: conservative right alpha-cut U_alpha(Omega_tilde) = Omega_R - alpha * (Omega_R - Omega_M)
       - Pluggable alternatives: 'gmir', 'centroid', 'three_cut' (Lean Theorem 19)
  6. Optional `build_early_crisp_risk_profile` for controlled Early-vs-Late ablation audits
     (matching Chapter 4 Lock #5 `Cach A` and Lean Theorems 9-11).
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any


EPS_NUM = 1e-12


def _clamp01(val: float) -> float:
    return max(0.0, min(1.0, float(val)))


def _clamp_nonneg(val: float) -> float:
    return 0.0 if val < 0.0 else float(val)


@dataclass(frozen=True)
class SVNS:
    """Single-Valued Neutrosophic Set triple (Truth, Indeterminacy, Falsity) in [0, 1]^3."""

    T: float
    I: float
    F: float

    def __post_init__(self) -> None:
        for name, val in (("T", self.T), ("I", self.I), ("F", self.F)):
            if not (0.0 - 1e-9 <= val <= 1.0 + 1e-9):
                raise ValueError(f"SVNS component {name}={val} must lie in [0.0, 1.0]")
        object.__setattr__(self, "T", _clamp01(self.T))
        object.__setattr__(self, "I", _clamp01(self.I))
        object.__setattr__(self, "F", _clamp01(self.F))

    def to_list(self) -> list[float]:
        return [round(self.T, 6), round(self.I, 6), round(self.F, 6)]


@dataclass(frozen=True)
class TFN:
    """Triangular Fuzzy Number (L, M, R) with 0 <= L <= M <= R (optionally unit-bounded in [0, 1])."""

    L: float
    M: float
    R: float
    unit_bounded: bool = True

    def __post_init__(self) -> None:
        l_val = float(self.L)
        m_val = float(self.M)
        r_val = float(self.R)
        if l_val < -1e-9:
            raise ValueError(f"TFN L={l_val} must be non-negative")
        if l_val > m_val + 1e-9 or m_val > r_val + 1e-9:
            raise ValueError(f"TFN ({l_val}, {m_val}, {r_val}) must satisfy L <= M <= R")
        if self.unit_bounded and r_val > 1.0 + 1e-9:
            raise ValueError(f"Unit-bounded TFN R={r_val} must be <= 1.0")

        l_val = _clamp_nonneg(l_val)
        m_val = max(l_val, _clamp_nonneg(m_val))
        r_val = max(m_val, _clamp_nonneg(r_val))
        if self.unit_bounded:
            l_val = min(1.0, l_val)
            m_val = max(l_val, min(1.0, m_val))
            r_val = max(m_val, min(1.0, r_val))

        object.__setattr__(self, "L", l_val)
        object.__setattr__(self, "M", m_val)
        object.__setattr__(self, "R", r_val)

    @classmethod
    def crisp(cls, val: float, unit_bounded: bool = True) -> "TFN":
        v = float(val)
        return cls(L=v, M=v, R=v, unit_bounded=unit_bounded)

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.L, self.M, self.R)

    def scale(self, factor: float) -> "TFN":
        k = float(factor)
        if k < 0.0:
            raise ValueError(f"Non-negative scale factor required, got {factor}")
        return TFN(L=k * self.L, M=k * self.M, R=k * self.R, unit_bounded=self.unit_bounded)

    def mul(self, other: "TFN", unit_bounded: bool | None = None) -> "TFN":
        ub = self.unit_bounded and other.unit_bounded if unit_bounded is None else unit_bounded
        return TFN(
            L=self.L * other.L,
            M=self.M * other.M,
            R=self.R * other.R,
            unit_bounded=ub,
        )

    def algebraic_sum(self, other: "TFN") -> "TFN":
        """Bounded probabilistic/algebraic sum a (+) b = a + b - a*b on unit [0, 1] TFNs.

        Because 1 - (1 - a)(1 - b) is non-decreasing in (a, b) on [0, 1]^2,
        L <= M <= R and closure in [0, 1] are strictly preserved.
        """
        if not (self.unit_bounded and other.unit_bounded):
            raise ValueError("algebraic_sum requires unit-bounded TFNs in [0, 1]")
        return TFN(
            L=_clamp01(self.L + other.L - self.L * other.L),
            M=_clamp01(self.M + other.M - self.M * other.M),
            R=_clamp01(self.R + other.R - self.R * other.R),
            unit_bounded=True,
        )

    def complement(self) -> "TFN":
        """Exact dual complement 1 - z = (1 - R, 1 - M, 1 - L) on unit [0, 1] TFN (Lean Theorem 9)."""
        if not self.unit_bounded:
            raise ValueError("complement requires a unit-bounded TFN in [0, 1]")
        return TFN(
            L=_clamp01(1.0 - self.R),
            M=_clamp01(1.0 - self.M),
            R=_clamp01(1.0 - self.L),
            unit_bounded=True,
        )

    def fuzzy_max(self, other: "TFN") -> "TFN":
        """Componentwise vertex-ordered fuzzy max preserving L <= M <= R."""
        return TFN(
            L=max(self.L, other.L),
            M=max(self.M, other.M),
            R=max(self.R, other.R),
            unit_bounded=self.unit_bounded and other.unit_bounded,
        )


def aggregate_svns(experts: list[SVNS]) -> SVNS:
    """Disagreement-sensitive Max-Indeterminacy SVNS aggregation (Lean 4 Theorem 12)."""
    if not experts:
        raise ValueError("aggregate_svns requires at least one expert SVNS triple")
    n = len(experts)
    t_agg = _clamp01(sum(e.T for e in experts) / n)
    f_agg = _clamp01(sum(e.F for e in experts) / n)
    conflict = max(abs(a.T - b.T) + abs(a.F - b.F) for a in experts for b in experts)
    i_agg = _clamp01(max(e.I for e in experts) + 0.5 * conflict)
    return SVNS(T=t_agg, I=i_agg, F=f_agg)


def svns_to_tfn(s: SVNS, spread_factor: float = 0.5) -> TFN:
    """Map an aggregated SVNS triple (T, I, F) into a Triangular Fuzzy Number (L, M, R)."""
    if not (0.0 <= spread_factor <= 1.0):
        raise ValueError(f"spread_factor={spread_factor} must lie in [0.0, 1.0]")
    m = _clamp01(0.5 * (s.T + (1.0 - s.F)))
    half_width = 0.5 * spread_factor * s.I
    return TFN(L=_clamp01(m - half_width), M=m, R=_clamp01(m + half_width), unit_bounded=True)


def upper_alpha_cut(tfn: TFN, alpha: float) -> float:
    """Conservative upper (right) alpha-cut U_alpha(z) = R - alpha * (R - M)."""
    if not (0.0 <= alpha <= 1.0):
        raise ValueError(f"alpha={alpha} must lie in [0.0, 1.0]")
    return float(tfn.R - alpha * (tfn.R - tfn.M))


def lower_alpha_cut(tfn: TFN, alpha: float) -> float:
    """Conservative lower (left) alpha-cut L_alpha(z) = L + alpha * (M - L)."""
    if not (0.0 <= alpha <= 1.0):
        raise ValueError(f"alpha={alpha} must lie in [0.0, 1.0]")
    return float(tfn.L + alpha * (tfn.M - tfn.L))


def defuzzify_tfn(
    tfn: TFN,
    method: str = "right_alpha_cut",
    alpha: float = 0.80,
    d_left: float = 0.0,
    d_right: float = 0.0,
) -> float:
    """Defuzzify a TFN (typically final solution Omega_tilde) at the last pipeline step."""
    if method == "right_alpha_cut":
        return upper_alpha_cut(tfn, alpha)
    if method == "gmir":
        return float((tfn.L + 4.0 * tfn.M + tfn.R) / 6.0)
    if method == "centroid":
        return float((tfn.L + tfn.M + tfn.R) / 3.0)
    if method == "three_cut":
        return float(max(tfn.L + float(d_left), tfn.M, tfn.R - float(d_right)))
    raise ValueError(f"Unknown defuzzification method {method!r}")


def _resolve_tfn(entry: dict[str, Any], spread_factor: float) -> tuple[TFN, SVNS | None]:
    if "experts_svns" in entry:
        experts = [SVNS(T=float(t), I=float(i), F=float(f)) for t, i, f in entry["experts_svns"]]
        agg = aggregate_svns(experts)
        return svns_to_tfn(agg, spread_factor=spread_factor), agg
    if "tfn" in entry:
        l_val, m_val, r_val = (float(x) for x in entry["tfn"])
        return TFN(L=l_val, M=m_val, R=r_val, unit_bounded=True), None
    raise ValueError(f"Fuzzy entry must contain 'experts_svns' or 'tfn': {entry}")


def _resolve_station_eta_tfn(entry: dict[str, Any], spread_factor: float) -> tuple[TFN, SVNS | None]:
    """Resolve station sanitation effectiveness eta_tilde so complement gives residual delta_tilde."""
    if "experts_svns" in entry or "tfn" in entry:
        return _resolve_tfn(entry, spread_factor)
    if "delta_tfn" in entry:
        d_l, d_m, d_r = (float(x) for x in entry["delta_tfn"])
        delta_t = TFN(L=d_l, M=d_m, R=d_r, unit_bounded=True)
        return delta_t.complement(), None
    raise ValueError(f"Station fuzzy entry must provide 'experts_svns', 'tfn', or 'delta_tfn': {entry}")


def build_fuzzy_risk_profile(
    fuzzy_spec: dict[str, Any],
    farm_risk_classes: dict[int | str, str],
    wash_stations: list[int],
) -> dict[str, Any]:
    """Build FULL TFN risk vectors WITHOUT premature defuzzification (Late-Defuzzification mode)."""
    spread_factor = float(fuzzy_spec.get("spread_factor", 0.50))

    sc_raw = fuzzy_spec.get("sc_tfn", fuzzy_spec.get("sc", 0.150))
    if isinstance(sc_raw, (list, tuple)):
        sc_tfn = TFN(L=float(sc_raw[0]), M=float(sc_raw[1]), R=float(sc_raw[2]), unit_bounded=True)
    elif isinstance(sc_raw, dict):
        sc_tfn, _ = _resolve_tfn(sc_raw, spread_factor)
    else:
        sc_tfn = TFN.crisp(float(sc_raw), unit_bounded=True)

    param_tfns: dict[str, dict[str, TFN]] = {"s": {}, "g": {}, "sus": {}}
    svns_audit: dict[str, dict[str, Any]] = {"s": {}, "g": {}, "sus": {}, "stations": {}}

    for pname in ("s", "g", "sus"):
        p_block = fuzzy_spec[pname]
        for rclass in ("high", "med", "low"):
            tfn, agg_svns = _resolve_tfn(p_block[rclass], spread_factor)
            param_tfns[pname][rclass] = tfn
            svns_audit[pname][rclass] = {
                "aggregated_svns": agg_svns.to_list() if agg_svns else None,
                "tfn": [round(x, 6) for x in tfn.as_tuple()],
            }

    farm_s_tfn: dict[int, TFN] = {}
    farm_g_tfn: dict[int, TFN] = {}
    farm_sus_tfn: dict[int, TFN] = {}
    for raw_fid, rclass in farm_risk_classes.items():
        fid = int(raw_fid)
        cls = str(rclass)
        if cls not in ("high", "med", "low"):
            raise ValueError(f"Unknown risk class {cls!r} for farm {fid}")
        farm_s_tfn[fid] = param_tfns["s"][cls]
        farm_g_tfn[fid] = param_tfns["g"][cls]
        farm_sus_tfn[fid] = param_tfns["sus"][cls]

    eta_block = fuzzy_spec.get("wash_eta", {})
    default_eta = eta_block.get("default")
    station_eta_tfn: dict[int, TFN] = {}
    station_delta_tfn: dict[int, TFN] = {}
    for w in wash_stations:
        entry = eta_block.get(str(w), default_eta)
        if entry is None:
            raise ValueError(f"Missing wash_eta entry for station {w} and no 'default' entry")
        eta_tfn, agg_svns = _resolve_station_eta_tfn(entry, spread_factor)
        delta_tfn = eta_tfn.complement()
        station_eta_tfn[w] = eta_tfn
        station_delta_tfn[w] = delta_tfn
        svns_audit["stations"][str(w)] = {
            "aggregated_svns": agg_svns.to_list() if agg_svns else None,
            "eta_tfn": [round(x, 6) for x in eta_tfn.as_tuple()],
            "delta_tfn": [round(x, 6) for x in delta_tfn.as_tuple()],
        }

    return {
        "spread_factor": spread_factor,
        "sc_tfn": sc_tfn,
        "S_tfn": farm_s_tfn,
        "g_tfn": farm_g_tfn,
        "Sus_tfn": farm_sus_tfn,
        "eta_tfn": station_eta_tfn,
        "delta_tfn": station_delta_tfn,
        "audit": svns_audit,
    }


def build_early_crisp_risk_profile(
    fuzzy_spec: dict[str, Any],
    farm_risk_classes: dict[int | str, str],
    wash_stations: list[int],
    alpha: float | None = None,
) -> dict[str, Any]:
    """Ablation-only Early-Defuzzification profile (Lock #5 `Cach A`, Lean Theorems 9-11)."""
    resolved_alpha = float(fuzzy_spec.get("alpha_default", 0.80)) if alpha is None else float(alpha)
    tfn_prof = build_fuzzy_risk_profile(fuzzy_spec, farm_risk_classes, wash_stations)
    sc = upper_alpha_cut(tfn_prof["sc_tfn"], resolved_alpha)
    s_vec: dict[int, float] = {}
    g_vec: dict[int, float] = {}
    sus_vec: dict[int, float] = {}
    gs_vec: dict[int, float] = {}
    for fid in tfn_prof["S_tfn"]:
        s_vec[fid] = upper_alpha_cut(tfn_prof["S_tfn"][fid], resolved_alpha)
        g_vec[fid] = upper_alpha_cut(tfn_prof["g_tfn"][fid], resolved_alpha)
        sus_vec[fid] = upper_alpha_cut(tfn_prof["Sus_tfn"][fid], resolved_alpha)
        gs_vec[fid] = g_vec[fid] * sus_vec[fid]

    dh_vec: dict[int, float] = {}
    for w in wash_stations:
        via_lower = 1.0 - lower_alpha_cut(tfn_prof["eta_tfn"][w], resolved_alpha)
        via_dual = upper_alpha_cut(tfn_prof["delta_tfn"][w], resolved_alpha)
        if abs(via_lower - via_dual) > 1e-12:
            raise AssertionError(f"Theorem 9 duality mismatch at station {w}: {via_lower} != {via_dual}")
        dh_vec[w] = via_dual

    return {
        "alpha": resolved_alpha,
        "sc": sc,
        "S": s_vec,
        "g": g_vec,
        "Sus": sus_vec,
        "GS": gs_vec,
        "dH": dh_vec,
    }


# ---------------------------------------------------------------------------
# End-to-End Fuzzy Contamination-Memory Propagation Primitives
# ---------------------------------------------------------------------------


def fuzzy_decay(rho: TFN, dist: float, lam: float) -> TFN:
    """Natural exponential pathogen decay rho * exp(-lambda * d) preserved in TFN form."""
    return rho.scale(math.exp(-float(lam) * float(dist)))


def fuzzy_gis_uplift(rho: TFN, g_from: TFN, coeff: float = 0.35) -> TFN:
    """GIS high-density zone shedding uplift: rho (+) min(1, coeff * g_from)."""
    k = float(coeff)
    uplift = TFN(
        L=_clamp01(k * g_from.L),
        M=_clamp01(k * g_from.M),
        R=_clamp01(k * g_from.R),
        unit_bounded=True,
    )
    return rho.algebraic_sum(uplift)


def fuzzy_farm_exposure(rho: TFN, g_to: TFN, sus_to: TFN) -> TFN:
    """Arc biosecurity exposure entering farm j: R_tilde = 100 * rho * g_j * Sus_j."""
    return rho.mul(g_to, unit_bounded=False).mul(sus_to, unit_bounded=False).scale(100.0)


def fuzzy_farm_accumulate(rho: TFN, s_to: TFN) -> TFN:
    """Bounded algebraic-sum accumulation upon departing farm j: rho (+) s_j."""
    return rho.algebraic_sum(s_to)


def fuzzy_wash_attenuate(rho: TFN, delta_w: TFN) -> TFN:
    """Imperfect C&D wash attenuation at active station w: delta_w * rho."""
    return rho.mul(delta_w, unit_bounded=True)


def fuzzy_depot_exposure(rho: TFN) -> TFN:
    """Depot-return arc exposure for clean truck (z = 0): 100 * rho."""
    return TFN(L=100.0 * rho.L, M=100.0 * rho.M, R=100.0 * rho.R, unit_bounded=False)


# ---------------------------------------------------------------------------
# Standardized Fuzzy Parameter Presets (SVNS & Canonical Ch.4 TFN)
# ---------------------------------------------------------------------------


def make_svns_fuzzy_spec(regime: str = "moderate_epistemic", alpha_default: float = 0.80) -> dict[str, Any]:
    """Build multi-expert SVNS uncertainty presets with varying indeterminacy & conflict."""
    if regime == "consensus_low_spread":
        return {
            "alpha_default": alpha_default,
            "spread_factor": 0.40,
            "sc_tfn": [0.15, 0.15, 0.15],
            "s": {
                "high": {"experts_svns": [[0.72, 0.14, 0.28], [0.70, 0.16, 0.30]]},
                "med":  {"experts_svns": [[0.32, 0.14, 0.68], [0.30, 0.16, 0.70]]},
                "low":  {"experts_svns": [[0.24, 0.12, 0.76], [0.22, 0.14, 0.78]]},
            },
            "g": {
                "high": {"experts_svns": [[0.85, 0.14, 0.15], [0.83, 0.15, 0.17]]},
                "med":  {"experts_svns": [[0.49, 0.14, 0.51], [0.47, 0.16, 0.53]]},
                "low":  {"experts_svns": [[0.29, 0.12, 0.71], [0.27, 0.14, 0.73]]},
            },
            "sus": {
                "high": {"experts_svns": [[0.90, 0.12, 0.10], [0.88, 0.14, 0.12]]},
                "med":  {"experts_svns": [[0.62, 0.14, 0.38], [0.60, 0.15, 0.40]]},
                "low":  {"experts_svns": [[0.42, 0.12, 0.58], [0.40, 0.14, 0.60]]},
            },
            "wash_eta": {
                "default": {"experts_svns": [[0.76, 0.14, 0.24], [0.74, 0.15, 0.26]]},
            },
        }
    if regime == "moderate_epistemic":
        return {
            "alpha_default": alpha_default,
            "spread_factor": 0.50,
            "sc_tfn": [0.13, 0.15, 0.17],
            "s": {
                "high": {"experts_svns": [[0.74, 0.20, 0.26], [0.68, 0.24, 0.32]]},
                "med":  {"experts_svns": [[0.35, 0.20, 0.65], [0.29, 0.22, 0.71]]},
                "low":  {"experts_svns": [[0.27, 0.18, 0.73], [0.23, 0.20, 0.77]]},
            },
            "g": {
                "high": {"experts_svns": [[0.86, 0.18, 0.14], [0.80, 0.22, 0.20]]},
                "med":  {"experts_svns": [[0.52, 0.18, 0.48], [0.46, 0.20, 0.54]]},
                "low":  {"experts_svns": [[0.32, 0.16, 0.68], [0.26, 0.18, 0.74]]},
            },
            "sus": {
                "high": {"experts_svns": [[0.92, 0.14, 0.08], [0.86, 0.18, 0.14]]},
                "med":  {"experts_svns": [[0.65, 0.18, 0.35], [0.59, 0.20, 0.41]]},
                "low":  {"experts_svns": [[0.45, 0.16, 0.55], [0.39, 0.18, 0.61]]},
            },
            "wash_eta": {
                "default": {"experts_svns": [[0.78, 0.18, 0.22], [0.72, 0.20, 0.28]]},
            },
        }
    if regime == "high_conflict_svns":
        return {
            "alpha_default": alpha_default,
            "spread_factor": 0.60,
            "sc_tfn": [0.12, 0.15, 0.18],
            "s": {
                "high": {"experts_svns": [[0.78, 0.22, 0.22], [0.64, 0.28, 0.36]]},
                "med":  {"experts_svns": [[0.38, 0.22, 0.62], [0.26, 0.26, 0.74]]},
                "low":  {"experts_svns": [[0.29, 0.20, 0.71], [0.21, 0.24, 0.79]]},
            },
            "g": {
                "high": {"experts_svns": [[0.89, 0.20, 0.11], [0.77, 0.24, 0.23]]},
                "med":  {"experts_svns": [[0.55, 0.20, 0.45], [0.43, 0.24, 0.57]]},
                "low":  {"experts_svns": [[0.34, 0.18, 0.66], [0.24, 0.22, 0.76]]},
            },
            "sus": {
                "high": {"experts_svns": [[0.94, 0.16, 0.06], [0.84, 0.20, 0.16]]},
                "med":  {"experts_svns": [[0.68, 0.20, 0.32], [0.56, 0.24, 0.44]]},
                "low":  {"experts_svns": [[0.48, 0.18, 0.52], [0.36, 0.22, 0.64]]},
            },
            "wash_eta": {
                "default": {"experts_svns": [[0.80, 0.20, 0.20], [0.68, 0.24, 0.32]]},
            },
        }
    raise ValueError(f"Unknown SVNS uncertainty regime {regime!r}")


def canonical_ch4_tfn_fuzzy_spec(alpha_default: float = 0.80) -> dict[str, Any]:
    """Exact Chapter 4 Table 4.4 Triangular Fuzzy Numbers packaged for Late-Defuzzification.

    Notice delta_h = (0.15, 0.25, 0.35) corresponds via Theorem 9 duality to
    eta = (0.65, 0.75, 0.85), preserving U_{0.80}(delta_h) = 0.270 identically.
    """
    return {
        "alpha_default": alpha_default,
        "spread_factor": 0.50,
        "sc_tfn": [0.150, 0.150, 0.150],
        "s": {
            "high": {"tfn": [0.60, 0.70, 0.90]},
            "med":  {"tfn": [0.20, 0.30, 0.45]},
            "low":  {"tfn": [0.15, 0.25, 0.40]},
        },
        "g": {
            "high": {"tfn": [0.70, 0.85, 0.95]},
            "med":  {"tfn": [0.35, 0.48, 0.60]},
            "low":  {"tfn": [0.18, 0.28, 0.40]},
        },
        "sus": {
            "high": {"tfn": [0.80, 0.90, 0.98]},
            "med":  {"tfn": [0.50, 0.62, 0.75]},
            "low":  {"tfn": [0.30, 0.42, 0.55]},
        },
        "wash_eta": {
            "default": {"delta_tfn": [0.15, 0.25, 0.35]},
        },
    }
