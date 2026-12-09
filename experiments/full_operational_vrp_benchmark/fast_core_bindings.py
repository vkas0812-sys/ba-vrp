#!/usr/bin/env python3
"""ctypes Bindings for `libvrp9c_fast.so` (Zero-Bitwidth-Limit 9C + Late-Defuzz C++17 Core).

Auto-compiles `vrp9c_fast_core.cpp` into `libvrp9c_fast.so` on first import if missing or stale.
"""
from __future__ import annotations

import ctypes
from pathlib import Path
import subprocess
from typing import Any

from route_engine_9c import PreparedInstance, RouteCol

HERE = Path(__file__).resolve().parent
CPP_PATH = HERE / "vrp9c_fast_core.cpp"
SO_PATH = HERE / "libvrp9c_fast.so"
MAX_ROUTE_LEN = 64


def _ensure_lib() -> ctypes.CDLL:
    if (not SO_PATH.exists()) or (CPP_PATH.stat().st_mtime > SO_PATH.stat().st_mtime):
        subprocess.run(
            [
                "g++",
                "-O3",
                "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-shared",
                "-fPIC",
                str(CPP_PATH),
                "-o",
                str(SO_PATH),
            ],
            check=True,
        )
    lib = ctypes.CDLL(str(SO_PATH))

    lib.vrp9c_create_ctx.restype = ctypes.c_void_p
    lib.vrp9c_create_ctx.argtypes = [
        ctypes.c_int,  # n_nodes
        ctypes.c_int,  # n_depots
        ctypes.c_int,  # n_farms
        ctypes.c_int,  # n_active_ws
        ctypes.c_int,  # n_vtypes
        ctypes.c_int,  # horizon
        ctypes.c_double,  # reload_time
        ctypes.c_double,  # wash_fee
        ctypes.c_double,  # wash_time
        ctypes.c_double,  # service_time
        ctypes.c_double,  # lambda_decay
        ctypes.c_int,  # ws_cap
        ctypes.c_int,  # max_washes_per_trip
        ctypes.c_int,  # max_crossings
        ctypes.c_int,  # max_trips_per_vehicle
        ctypes.c_int,  # enable_gis_uplift
        ctypes.c_double,  # gis_uplift_coeff
        ctypes.c_double,  # alpha
        ctypes.POINTER(ctypes.c_double),  # sc_tfn3
        ctypes.POINTER(ctypes.c_int),     # node_kind
        ctypes.POINTER(ctypes.c_int),     # node_subidx
        ctypes.POINTER(ctypes.c_int),     # node_zone
        ctypes.POINTER(ctypes.c_uint8),   # zone_is_high
        ctypes.POINTER(ctypes.c_double),  # tw_open
        ctypes.POINTER(ctypes.c_double),  # tw_close
        ctypes.POINTER(ctypes.c_double),  # dist_float
        ctypes.POINTER(ctypes.c_double),  # dist_int
        ctypes.POINTER(ctypes.c_int),     # farm_node_id
        ctypes.POINTER(ctypes.c_double),  # f_qp
        ctypes.POINTER(ctypes.c_double),  # f_qa
        ctypes.POINTER(ctypes.c_double),  # f_qb
        ctypes.POINTER(ctypes.c_double),  # f_qnet
        ctypes.POINTER(ctypes.c_uint8),   # f_is_high
        ctypes.POINTER(ctypes.c_uint8),   # f_allowed_mask
        ctypes.POINTER(ctypes.c_double),  # f_s3
        ctypes.POINTER(ctypes.c_double),  # f_g3
        ctypes.POINTER(ctypes.c_double),  # f_sus3
        ctypes.POINTER(ctypes.c_int),     # ws_node_id
        ctypes.POINTER(ctypes.c_double),  # w_delta3
        ctypes.POINTER(ctypes.c_double),  # v_cap_p
        ctypes.POINTER(ctypes.c_double),  # v_cap_a
        ctypes.POINTER(ctypes.c_double),  # v_cap_b
        ctypes.POINTER(ctypes.c_double),  # v_cap_tot
        ctypes.POINTER(ctypes.c_double),  # v_fixed_cost
    ]

    lib.vrp9c_free_ctx.restype = None
    lib.vrp9c_free_ctx.argtypes = [ctypes.c_void_p]

    lib.vrp9c_eval_trip.restype = ctypes.c_int
    lib.vrp9c_eval_trip.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_int),
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
    ]

    lib.vrp9c_vehicle_best_insertions.restype = ctypes.c_int
    lib.vrp9c_vehicle_best_insertions.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,  # depot
        ctypes.c_int,  # vtype
        ctypes.c_int,  # farm
        ctypes.c_int,  # old_n_trips
        ctypes.POINTER(ctypes.c_int),     # old_flat_routes
        ctypes.POINTER(ctypes.c_int),     # old_route_lens
        ctypes.POINTER(ctypes.c_double),  # old_trip_costs
        ctypes.POINTER(ctypes.c_int),     # old_trip_wuse_flat
        ctypes.POINTER(ctypes.c_int),     # ws_rem
        ctypes.c_double,  # cur_omM
        ctypes.c_double,  # cur_omR
        ctypes.c_double,  # eps_cap
        ctypes.c_int,     # mode
        ctypes.c_double,  # new_trip_penalty
        ctypes.c_double,  # zone_cross_penalty
        ctypes.c_double,  # prewash_high_bias
        ctypes.POINTER(ctypes.c_int),     # top_ws
        ctypes.c_int,     # n_top_ws
        ctypes.POINTER(ctypes.c_double),  # out_best2_scores
        ctypes.POINTER(ctypes.c_double),  # out_best2_costs
        ctypes.POINTER(ctypes.c_double),  # out_best2_omdefs
        ctypes.POINTER(ctypes.c_int),     # out_best2_tidx
        ctypes.POINTER(ctypes.c_int),     # out_best2_lens
        ctypes.POINTER(ctypes.c_int),     # out_best2_routes_flat
    ]

    lib.vrp9c_polish_trip.restype = ctypes.c_int
    lib.vrp9c_polish_trip.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.POINTER(ctypes.c_int),
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
    ]

    lib.vrp9c_beam_price_subset.restype = ctypes.c_int
    lib.vrp9c_beam_price_subset.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_double),
        ctypes.POINTER(ctypes.c_int),
        ctypes.c_double,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_int),
    ]
    return lib


_LIB: ctypes.CDLL | None = None


def get_lib() -> ctypes.CDLL:
    global _LIB
    if _LIB is None:
        _LIB = _ensure_lib()
    return _LIB


class FastVrp9cEngine:
    """Managed C++17 context & Python-friendly fast wrappers for one PreparedInstance."""

    def __init__(self, p: PreparedInstance, alpha: float = 0.80) -> None:
        self.lib = get_lib()
        self.p = p
        self.alpha = float(alpha)
        if p.n_active_ws > 32:
            raise ValueError(f"C++ fast core supports up to 32 active stations, got {p.n_active_ws}")

        all_nodes = p.depots + p.farms + p.wash_stations
        self.n_nodes = max(all_nodes) + 1
        self.farm_bit_by_node: dict[int, int] = {
            f: (1 << p.farm_to_idx[f]) for f in p.farms
        }
        self.ws_set = set(p.active_stations)
        self.farm_set = set(p.farms)

        node_kind = [-1] * self.n_nodes
        node_subidx = [-1] * self.n_nodes
        node_zone = [0] * self.n_nodes
        tw_open = [0.0] * self.n_nodes
        tw_close = [0.0] * self.n_nodes

        for di, d in enumerate(p.depots):
            node_kind[d] = 0
            node_subidx[d] = di
        for fi, f in enumerate(p.farms):
            node_kind[f] = 1
            node_subidx[f] = fi
        for wi, w in enumerate(p.active_stations):
            node_kind[w] = 2
            node_subidx[w] = wi
        for u in all_nodes:
            node_zone[u] = p.zones[u]
            tw_open[u] = p.tw_open[u]
            tw_close[u] = p.tw_close[u]

        max_z = max([0] + list(node_zone) + list(p.high_density_zones))
        zone_is_high = [1 if z in p.high_density_zones else 0 for z in range(max_z + 1)]

        nn = self.n_nodes * self.n_nodes
        dist_float = [0.0] * nn
        dist_int = [0.0] * nn
        for a in all_nodes:
            base = a * self.n_nodes
            for b in all_nodes:
                dist_float[base + b] = float(p.dist_float[(a, b)])
                dist_int[base + b] = float(p.dist_int[(a, b)])

        f_s3: list[float] = []
        f_g3: list[float] = []
        f_sus3: list[float] = []
        f_qp: list[float] = []
        f_qa: list[float] = []
        f_qb: list[float] = []
        f_qnet: list[float] = []
        f_is_high: list[int] = []
        f_allowed: list[int] = []
        for f in p.farms:
            f_qp.append(float(p.q_piglet[f]))
            f_qa.append(float(p.q_adult[f]))
            f_qb.append(float(p.q_backhaul[f]))
            f_qnet.append(float(p.q_net[f]))
            f_is_high.append(1 if f in p.high_farms else 0)
            mask_vt = 0
            for vt in p.allowed_types[f]:
                mask_vt |= (1 << vt)
            f_allowed.append(mask_vt)
            f_s3.extend(p.fuzzy_prof["S_tfn"][f].as_tuple())
            f_g3.extend(p.fuzzy_prof["g_tfn"][f].as_tuple())
            f_sus3.extend(p.fuzzy_prof["Sus_tfn"][f].as_tuple())

        w_delta3: list[float] = []
        for w in p.active_stations:
            w_delta3.extend(p.fuzzy_prof["delta_tfn"][w].as_tuple())

        v_cap_p = [0.0] * 3
        v_cap_a = [0.0] * 3
        v_cap_b = [0.0] * 3
        v_cap_tot = [0.0] * 3
        v_fixed = [0.0] * 3
        for (_, vt), spec in p.group_specs.items():
            v_cap_p[vt] = float(spec["cap_piglet"])
            v_cap_a[vt] = float(spec["cap_adult"])
            v_cap_b[vt] = float(spec["cap_backhaul"])
            v_cap_tot[vt] = float(spec["cap_total"])
            v_fixed[vt] = float(spec["fixed_cost_per_trip"])

        sc3 = (ctypes.c_double * 3)(*p.sc_tfn.as_tuple())
        self._ptr = self.lib.vrp9c_create_ctx(
            self.n_nodes,
            len(p.depots),
            p.n_farms,
            p.n_active_ws,
            3,
            int(p.horizon),
            float(p.reload_time),
            float(p.wash_fee),
            float(p.wash_time),
            float(p.service_time),
            float(p.lambda_decay),
            int(p.ws_cap),
            int(p.max_washes_per_trip),
            int(p.max_crossings),
            int(p.max_trips_per_vehicle),
            1 if p.enable_gis_risk_uplift else 0,
            float(p.gis_uplift_coeff),
            self.alpha,
            sc3,
            (ctypes.c_int * self.n_nodes)(*node_kind),
            (ctypes.c_int * self.n_nodes)(*node_subidx),
            (ctypes.c_int * self.n_nodes)(*node_zone),
            (ctypes.c_uint8 * len(zone_is_high))(*zone_is_high),
            (ctypes.c_double * self.n_nodes)(*tw_open),
            (ctypes.c_double * self.n_nodes)(*tw_close),
            (ctypes.c_double * nn)(*dist_float),
            (ctypes.c_double * nn)(*dist_int),
            (ctypes.c_int * p.n_farms)(*p.farms),
            (ctypes.c_double * p.n_farms)(*f_qp),
            (ctypes.c_double * p.n_farms)(*f_qa),
            (ctypes.c_double * p.n_farms)(*f_qb),
            (ctypes.c_double * p.n_farms)(*f_qnet),
            (ctypes.c_uint8 * p.n_farms)(*f_is_high),
            (ctypes.c_uint8 * p.n_farms)(*f_allowed),
            (ctypes.c_double * (3 * p.n_farms))(*f_s3),
            (ctypes.c_double * (3 * p.n_farms))(*f_g3),
            (ctypes.c_double * (3 * p.n_farms))(*f_sus3),
            (ctypes.c_int * p.n_active_ws)(*p.active_stations),
            (ctypes.c_double * (3 * p.n_active_ws))(*w_delta3),
            (ctypes.c_double * 3)(*v_cap_p),
            (ctypes.c_double * 3)(*v_cap_a),
            (ctypes.c_double * 3)(*v_cap_b),
            (ctypes.c_double * 3)(*v_cap_tot),
            (ctypes.c_double * 3)(*v_fixed),
        )

        # Reusable output buffers to eliminate per-call allocation overhead
        self._out_m7 = (ctypes.c_double * 7)()
        self._out_cross = ctypes.c_int()
        self._out_wuse = (ctypes.c_int * 32)()

        self._b2_scores = (ctypes.c_double * 2)()
        self._b2_costs = (ctypes.c_double * 2)()
        self._b2_omdefs = (ctypes.c_double * 2)()
        self._b2_tidx = (ctypes.c_int * 2)()
        self._b2_lens = (ctypes.c_int * 2)()
        self._b2_rts = (ctypes.c_int * (2 * MAX_ROUTE_LEN))()

        self._pol_len = ctypes.c_int()
        self._pol_rt = (ctypes.c_int * MAX_ROUTE_LEN)()

    def __del__(self) -> None:
        ptr = getattr(self, "_ptr", None)
        if ptr:
            self.lib.vrp9c_free_ctx(ptr)
            self._ptr = None

    def eval_trip(self, depot: int, vtype: int, route: tuple[int, ...] | list[int]) -> RouteCol | None:
        rt = tuple(int(x) for x in route)
        rlen = len(rt)
        if rlen < 3 or rlen > MAX_ROUTE_LEN:
            return None
        rt_arr = (ctypes.c_int * rlen)(*rt)
        ok = self.lib.vrp9c_eval_trip(
            self._ptr, depot, vtype, rt_arr, rlen, self._out_m7, ctypes.byref(self._out_cross), self._out_wuse
        )
        if not ok:
            return None
        farms: list[int] = []
        fmask = 0
        fset = self.farm_set
        fbit = self.farm_bit_by_node
        for u in rt[1:-1]:
            if u in fset:
                farms.append(u)
                fmask |= fbit[u]
        wuse = tuple(int(self._out_wuse[wi]) for wi in range(self.p.n_active_ws))
        return RouteCol(
            route=rt,
            depot=depot,
            vtype=vtype,
            group_key=(depot, vtype),
            farm_mask=fmask,
            farms=tuple(farms),
            wuse=wuse,
            cost=float(self._out_m7[0]),
            omega_tfn=(float(self._out_m7[1]), float(self._out_m7[2]), float(self._out_m7[3])),
            omega_defuzz=float(self._out_m7[4]),
            min_end_time=float(self._out_m7[5]),
            max_dep_time=float(self._out_m7[6]),
            crossings=int(self._out_cross.value),
        )

    def vehicle_best_insertions(
        self,
        depot: int,
        vtype: int,
        farm: int,
        vcols: list[RouteCol],
        ws_rem: list[int],
        cur_omM: float,
        cur_omR: float,
        eps_cap: float,
        mode_id: int,
        new_trip_penalty: float,
        zone_cross_penalty: float,
        prewash_high_bias: float,
        top_ws: list[int],
    ) -> list[tuple[float, float, float, int | None, tuple[int, ...]]]:
        """Return up to 2 best moves: (score, cost, om_defuzz, tidx_or_None, route_tuple)."""
        n_t = len(vcols)
        flat_rts: list[int] = []
        lens: list[int] = []
        costs: list[float] = []
        wuse_flat: list[int] = []
        for col in vcols:
            flat_rts.extend(col.route)
            lens.append(len(col.route))
            costs.append(col.cost)
            wuse_flat.extend(col.wuse)

        c_flat = (ctypes.c_int * max(1, len(flat_rts)))(*flat_rts) if flat_rts else (ctypes.c_int * 1)(0)
        c_lens = (ctypes.c_int * max(1, n_t))(*lens) if lens else (ctypes.c_int * 1)(0)
        c_costs = (ctypes.c_double * max(1, n_t))(*costs) if costs else (ctypes.c_double * 1)(0.0)
        c_wflat = (ctypes.c_int * max(1, len(wuse_flat)))(*wuse_flat) if wuse_flat else (ctypes.c_int * 1)(0)
        c_wrem = (ctypes.c_int * self.p.n_active_ws)(*ws_rem)
        c_topws = (ctypes.c_int * max(1, len(top_ws)))(*top_ws) if top_ws else (ctypes.c_int * 1)(0)

        cnt = self.lib.vrp9c_vehicle_best_insertions(
            self._ptr,
            depot,
            vtype,
            farm,
            n_t,
            c_flat,
            c_lens,
            c_costs,
            c_wflat,
            c_wrem,
            cur_omM,
            cur_omR,
            eps_cap,
            mode_id,
            new_trip_penalty,
            zone_cross_penalty,
            prewash_high_bias,
            c_topws,
            len(top_ws),
            self._b2_scores,
            self._b2_costs,
            self._b2_omdefs,
            self._b2_tidx,
            self._b2_lens,
            self._b2_rts,
        )
        out: list[tuple[float, float, float, int | None, tuple[int, ...]]] = []
        for k in range(cnt):
            rlen = int(self._b2_lens[k])
            base = k * MAX_ROUTE_LEN
            rt = tuple(int(self._b2_rts[base + i]) for i in range(rlen))
            ti = int(self._b2_tidx[k])
            out.append(
                (
                    float(self._b2_scores[k]),
                    float(self._b2_costs[k]),
                    float(self._b2_omdefs[k]),
                    None if ti < 0 else ti,
                    rt,
                )
            )
        return out

    def polish_trip(
        self,
        depot: int,
        vtype: int,
        vcols: list[RouteCol],
        target_tidx: int,
        ws_rem: list[int],
        other_omM: float,
        other_omR: float,
        eps_cap: float,
        risk_tie_weight: float,
        cand_ws: list[int],
    ) -> RouteCol | None:
        """Run C++17 intra-trip 2-opt, Or-opt(1,2) & Theorem-14 wash-shift/prune on one trip."""
        n_t = len(vcols)
        flat_rts: list[int] = []
        lens: list[int] = []
        for col in vcols:
            flat_rts.extend(col.route)
            lens.append(len(col.route))
        old_w = vcols[target_tidx].wuse
        c_flat = (ctypes.c_int * len(flat_rts))(*flat_rts)
        c_lens = (ctypes.c_int * n_t)(*lens)
        c_oldw = (ctypes.c_int * self.p.n_active_ws)(*old_w)
        c_wrem = (ctypes.c_int * self.p.n_active_ws)(*ws_rem)
        c_cws = (ctypes.c_int * max(1, len(cand_ws)))(*cand_ws) if cand_ws else (ctypes.c_int * 1)(0)

        changed = self.lib.vrp9c_polish_trip(
            self._ptr,
            depot,
            vtype,
            n_t,
            c_flat,
            c_lens,
            target_tidx,
            c_oldw,
            c_wrem,
            other_omM,
            other_omR,
            eps_cap,
            risk_tie_weight,
            c_cws,
            len(cand_ws),
            ctypes.byref(self._pol_len),
            self._pol_rt,
        )
        if not changed:
            return None
        rlen = int(self._pol_len.value)
        rt = tuple(int(self._pol_rt[i]) for i in range(rlen))
        return self.eval_trip(depot, vtype, rt)

    def beam_price_subset(
        self,
        sub_farms: list[int],
        pi_farm: dict[int, float],
        mu_ws: dict[int, float],
        sig_cnt: dict[tuple[int, int], float],
        sig_tm: dict[tuple[int, int], float],
        allowed_ws_flags: list[int],
        eps_cap: float,
        beam_width: int = 36,
        max_depth: int = 5,
        max_new_cols: int = 120,
    ) -> list[RouteCol]:
        """Run C++17 dual-guided Beam ESPPRC over an arbitrary subset of farms (n_sub <= 512)."""
        if not sub_farms:
            return []
        if len(sub_farms) > 512:
            raise ValueError(f"Subset size {len(sub_farms)} exceeds 512-bit mask capacity")

        pi_arr = [0.0] * self.n_nodes
        for f, val in pi_farm.items():
            if 0 <= f < self.n_nodes:
                pi_arr[f] = float(val)
        mu_arr = [float(mu_ws.get(w, 0.0)) for w in self.p.active_stations]
        sc_arr = [0.0] * (len(self.p.depots) * 3)
        st_arr = [0.0] * (len(self.p.depots) * 3)
        for di, d in enumerate(self.p.depots):
            for vt in range(3):
                sc_arr[di * 3 + vt] = float(sig_cnt.get((d, vt), 0.0))
                st_arr[di * 3 + vt] = float(sig_tm.get((d, vt), 0.0))

        c_sub = (ctypes.c_int * len(sub_farms))(*sub_farms)
        c_pi = (ctypes.c_double * self.n_nodes)(*pi_arr)
        c_mu = (ctypes.c_double * self.p.n_active_ws)(*mu_arr)
        c_sc = (ctypes.c_double * len(sc_arr))(*sc_arr)
        c_st = (ctypes.c_double * len(st_arr))(*st_arr)
        c_wflag = (ctypes.c_int * self.p.n_active_ws)(*allowed_ws_flags)

        out_cnt = ctypes.c_int()
        out_deps = (ctypes.c_int * max_new_cols)()
        out_vts = (ctypes.c_int * max_new_cols)()
        out_lens = (ctypes.c_int * max_new_cols)()
        out_rts = (ctypes.c_int * (max_new_cols * MAX_ROUTE_LEN))()

        n_found = self.lib.vrp9c_beam_price_subset(
            self._ptr,
            len(sub_farms),
            c_sub,
            c_pi,
            c_mu,
            c_sc,
            c_st,
            c_wflag,
            eps_cap,
            beam_width,
            max_depth,
            max_new_cols,
            ctypes.byref(out_cnt),
            out_deps,
            out_vts,
            out_lens,
            out_rts,
        )
        cols: list[RouteCol] = []
        for k in range(n_found):
            dep = int(out_deps[k])
            vt = int(out_vts[k])
            rlen = int(out_lens[k])
            base = k * MAX_ROUTE_LEN
            rt = tuple(int(out_rts[base + i]) for i in range(rlen))
            col = self.eval_trip(dep, vt, rt)
            if col is not None:
                cols.append(col)
        return cols
