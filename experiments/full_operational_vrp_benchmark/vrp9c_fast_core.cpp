#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <vector>

namespace {

constexpr double kEps = 1e-9;
constexpr double kOmEps = 1e-6;
constexpr int kMaxRouteLen = 64;

inline double clamp01(double x) {
    return x < 0.0 ? 0.0 : (x > 1.0 ? 1.0 : x);
}

inline double clamp_nonneg(double x) {
    return x < 0.0 ? 0.0 : x;
}

struct TFN {
    double L;
    double M;
    double R;
};

inline void clamp_tfn_unit(TFN& t) {
    t.L = clamp01(t.L);
    t.M = std::max(t.L, clamp01(t.M));
    t.R = std::max(t.M, clamp01(t.R));
}

inline void clamp_tfn_nonneg(TFN& t) {
    t.L = clamp_nonneg(t.L);
    t.M = std::max(t.L, clamp_nonneg(t.M));
    t.R = std::max(t.M, clamp_nonneg(t.R));
}

inline TFN alg_sum_unit(const TFN& a, const TFN& b) {
    TFN out{
        clamp01(a.L + b.L - a.L * b.L),
        clamp01(a.M + b.M - a.M * b.M),
        clamp01(a.R + b.R - a.R * b.R),
    };
    clamp_tfn_unit(out);
    return out;
}

inline void farm_bitset_set(uint64_t* words, int fi) {
    words[fi >> 6] |= (uint64_t(1) << (fi & 63));
}

inline bool farm_bitset_test(const uint64_t* words, int fi) {
    return (words[fi >> 6] & (uint64_t(1) << (fi & 63))) != 0;
}

struct Vrp9cContext {
    int n_nodes = 0;
    int n_depots = 0;
    int n_farms = 0;
    int n_active_ws = 0;
    int n_vtypes = 3;
    int horizon = 800;
    double horizon_f = 800.0;
    double reload_time = 30.0;
    double wash_fee = 30.0;
    double wash_time = 20.0;
    double service_time = 10.0;
    double lambda_decay = 0.005;
    int ws_cap = 3;
    int max_washes_per_trip = 2;
    int max_crossings = 2;
    int max_trips_per_vehicle = 5;
    bool enable_gis_uplift = true;
    double gis_uplift_coeff = 0.35;
    double alpha = 0.80;
    TFN sc_tfn{0.15, 0.15, 0.15};

    std::vector<int> node_kind;     // 0=depot, 1=farm, 2=active_ws, -1=invalid
    std::vector<int> node_subidx;   // depot_idx / farm_idx / ws_idx
    std::vector<int> node_zone;
    std::vector<uint8_t> zone_is_high;
    std::vector<double> tw_open;
    std::vector<double> tw_close;

    std::vector<double> dist_float;
    std::vector<double> dist_int;
    std::vector<double> decay_factor;

    // Indexed by farm_idx [0..n_farms-1]
    std::vector<int> farm_node_id;
    std::vector<double> f_qp;
    std::vector<double> f_qa;
    std::vector<double> f_qb;
    std::vector<double> f_qnet;
    std::vector<uint8_t> f_is_high;
    std::vector<uint8_t> f_allowed_mask;
    std::vector<TFN> f_s;
    std::vector<TFN> f_g;
    std::vector<TFN> f_sus;
    std::vector<TFN> f_gs;        // g * sus (non-unit-bounded product scaled? wait: keep g*sus*100!)
    std::vector<TFN> f_uplift;    // clamp01(coeff * g)

    // Indexed by ws_idx [0..n_active_ws-1]
    std::vector<int> ws_node_id;
    std::vector<TFN> w_delta;

    // Indexed by vtype [0..n_vtypes-1]
    std::vector<double> v_cap_p;
    std::vector<double> v_cap_a;
    std::vector<double> v_cap_b;
    std::vector<double> v_cap_tot;
    std::vector<double> v_fixed_cost;

    // Scratch buffers for stamp-based elementary check
    std::vector<int> stamp_buf;
    int cur_stamp = 1;
};

struct TripEvalOut {
    bool feasible = false;
    double cost = 0.0;
    double omL = 0.0;
    double omM = 0.0;
    double omR = 0.0;
    double om_defuzz = 0.0;
    double min_end_time = 0.0;
    double max_dep_time = 0.0;
    int crossings = 0;
    int wuse[32]{};
};

bool simulate_timing_cpp(const Vrp9cContext& ctx, const int* rt, int len, double dep_time, double& end_time_out) {
    int dep = rt[0];
    if (dep_time < ctx.tw_open[dep] - kEps || dep_time > ctx.tw_close[dep] + kEps) {
        return false;
    }
    double t_cur = dep_time;
    const int n_nodes = ctx.n_nodes;
    for (int i = 0; i < len - 1; ++i) {
        int a = rt[i];
        int b = rt[i + 1];
        double d_int = ctx.dist_int[a * n_nodes + b];
        double t_arr = t_cur + d_int;
        double t_start = std::max(t_arr, ctx.tw_open[b]);
        if (t_start > ctx.tw_close[b] + kEps) {
            return false;
        }
        if (i == len - 2) {
            double depot_close = std::min(ctx.tw_close[b], ctx.horizon_f);
            if (t_arr > depot_close + kEps) {
                return false;
            }
            end_time_out = t_arr;
            return true;
        }
        int kind = ctx.node_kind[b];
        double dwell = (kind == 1) ? ctx.service_time : ((kind == 2) ? ctx.wash_time : 0.0);
        t_cur = t_start + dwell;
    }
    return false;
}

bool compute_max_dep_cpp(const Vrp9cContext& ctx, const int* rt, int len, double& max_dep_out) {
    int dep_end = rt[len - 1];
    double latest_time = std::min(ctx.tw_close[dep_end], ctx.horizon_f);
    const int n_nodes = ctx.n_nodes;
    for (int i = len - 2; i >= 0; --i) {
        int a = rt[i];
        int b = rt[i + 1];
        double d_int = ctx.dist_int[a * n_nodes + b];
        double latest_start_b;
        if (i == len - 2) {
            latest_start_b = latest_time;
        } else {
            int kind = ctx.node_kind[b];
            double dwell = (kind == 1) ? ctx.service_time : ((kind == 2) ? ctx.wash_time : 0.0);
            latest_start_b = std::min(ctx.tw_close[b], latest_time - dwell);
        }
        if (latest_start_b < ctx.tw_open[b] - kEps) {
            return false;
        }
        latest_time = latest_start_b - d_int;
    }
    double latest_dep = std::min(ctx.tw_close[rt[0]], latest_time);
    if (latest_dep < ctx.tw_open[rt[0]] - kEps) {
        return false;
    }
    max_dep_out = latest_dep;
    return true;
}

void eval_trip_internal(Vrp9cContext& ctx, int depot, int vtype, const int* rt, int len, TripEvalOut& out) {
    out.feasible = false;
    if (len < 3 || len > kMaxRouteLen || rt[0] != depot || rt[len - 1] != depot) {
        return;
    }
    if (depot < 0 || depot >= ctx.n_nodes || ctx.node_kind[depot] != 0) {
        return;
    }
    if (vtype < 0 || vtype >= ctx.n_vtypes) {
        return;
    }

    const int n_ws = ctx.n_active_ws;
    std::fill(out.wuse, out.wuse + n_ws, 0);

    int stamp = ++ctx.cur_stamp;
    if (stamp >= std::numeric_limits<int>::max() - 10) {
        std::fill(ctx.stamp_buf.begin(), ctx.stamp_buf.end(), 0);
        ctx.cur_stamp = 1;
        stamp = 1;
    }

    int farm_cnt = 0;
    int washes = 0;
    double qp = 0.0, qa = 0.0, qb = 0.0, cur_net = 0.0, max_net = 0.0;
    const uint8_t vt_bit = uint8_t(1U << vtype);

    for (int i = 1; i < len - 1; ++i) {
        int u = rt[i];
        if (u < 0 || u >= ctx.n_nodes) {
            return;
        }
        int kind = ctx.node_kind[u];
        if (kind == 1) {
            int fi = ctx.node_subidx[u];
            if (ctx.stamp_buf[fi] == stamp) {
                return; // non-elementary repeat
            }
            if ((ctx.f_allowed_mask[fi] & vt_bit) == 0) {
                return; // G7 road access
            }
            ctx.stamp_buf[fi] = stamp;
            ++farm_cnt;
            qp += ctx.f_qp[fi];
            qa += ctx.f_qa[fi];
            qb += ctx.f_qb[fi];
            cur_net += ctx.f_qnet[fi];
            if (cur_net > max_net) {
                max_net = cur_net;
            }
        } else if (kind == 2) {
            ++washes;
            if (washes > ctx.max_washes_per_trip) {
                return; // G1
            }
            int wi = ctx.node_subidx[u];
            out.wuse[wi] += 1;
            if (out.wuse[wi] > ctx.ws_cap) {
                return; // G1
            }
        } else {
            return; // G1 inactive wash or G9 intermediate depot
        }
    }

    if (farm_cnt == 0) {
        return; // G9
    }
    if (qp > ctx.v_cap_p[vtype] + kEps || qa > ctx.v_cap_a[vtype] + kEps || qb > ctx.v_cap_b[vtype] + kEps) {
        return; // G4 compartment
    }
    if (qp + qa + max_net > ctx.v_cap_tot[vtype] + kEps) {
        return; // G4 dynamic onboard
    }

    const int n_nodes = ctx.n_nodes;
    int crossings = 0;
    for (int i = 0; i < len - 1; ++i) {
        int a = rt[i];
        int b = rt[i + 1];
        if (a == b) {
            return;
        }
        if (ctx.node_zone[a] != ctx.node_zone[b]) {
            ++crossings;
        }
    }
    if (crossings > ctx.max_crossings) {
        return; // G6
    }

    double min_end = 0.0, max_dep = 0.0;
    if (!simulate_timing_cpp(ctx, rt, len, ctx.tw_open[depot], min_end)) {
        return; // G5 forward TW
    }
    if (!compute_max_dep_cpp(ctx, rt, len, max_dep)) {
        return; // G5 backward TW
    }

    // End-to-end TFN propagation + G3 dirty-depot check
    TFN rho = ctx.sc_tfn;
    bool dirty = false;
    double pkL = 0.0, pkM = 0.0, pkR = 0.0;
    double travel_cost = 0.0;

    for (int i = 0; i < len - 1; ++i) {
        int a = rt[i];
        int b = rt[i + 1];
        int eidx = a * n_nodes + b;
        travel_cost += ctx.dist_int[eidx];

        double dec = ctx.decay_factor[eidx];
        rho.L *= dec;
        rho.M *= dec;
        rho.R *= dec;
        clamp_tfn_unit(rho);

        int kind_a = ctx.node_kind[a];
        if (ctx.enable_gis_uplift && kind_a == 1 &&
            (ctx.zone_is_high[ctx.node_zone[a]] || ctx.zone_is_high[ctx.node_zone[b]])) {
            int fa = ctx.node_subidx[a];
            rho = alg_sum_unit(rho, ctx.f_uplift[fa]);
        }

        int kind_b = ctx.node_kind[b];
        if (kind_b == 1) {
            int fb = ctx.node_subidx[b];
            const TFN& g_b = ctx.f_g[fb];
            const TFN& s_b = ctx.f_sus[fb];
            // Exact match to Python: rho.mul(g_to, unit_bounded=False).mul(sus_to, unit_bounded=False).scale(100.0)
            TFN r_mid{rho.L * g_b.L, rho.M * g_b.M, rho.R * g_b.R};
            clamp_tfn_nonneg(r_mid);
            TFN r_tfn{r_mid.L * s_b.L * 100.0, r_mid.M * s_b.M * 100.0, r_mid.R * s_b.R * 100.0};
            clamp_tfn_nonneg(r_tfn);

            pkL = std::max(pkL, r_tfn.L);
            pkM = std::max(pkM, r_tfn.M);
            pkR = std::max(pkR, r_tfn.R);
            pkM = std::max(pkL, pkM);
            pkR = std::max(pkM, pkR);

            rho = alg_sum_unit(rho, ctx.f_s[fb]);
            if (ctx.f_is_high[fb]) {
                dirty = true;
            }
        } else if (kind_b == 2) {
            int wb = ctx.node_subidx[b];
            const TFN& dw = ctx.w_delta[wb];
            rho.L *= dw.L;
            rho.M *= dw.M;
            rho.R *= dw.R;
            clamp_tfn_unit(rho);
            dirty = false;
        } else {
            if (dirty) {
                return; // G3 dirty depot return forbidden
            }
            TFN r_dep{100.0 * rho.L, 100.0 * rho.M, 100.0 * rho.R};
            clamp_tfn_nonneg(r_dep);
            pkL = std::max(pkL, r_dep.L);
            pkM = std::max(pkM, r_dep.M);
            pkR = std::max(pkR, r_dep.R);
            pkM = std::max(pkL, pkM);
            pkR = std::max(pkM, pkR);
        }
    }

    out.feasible = true;
    out.cost = travel_cost + ctx.wash_fee * double(washes) + ctx.v_fixed_cost[vtype];
    out.omL = pkL;
    out.omM = pkM;
    out.omR = pkR;
    out.om_defuzz = pkR - ctx.alpha * (pkR - pkM);
    out.min_end_time = min_end;
    out.max_dep_time = max_dep;
    out.crossings = crossings;
}

bool check_vehicle_schedule_clean(
    const Vrp9cContext& ctx,
    int depot,
    int old_n_trips,
    const int* old_flat_routes,
    const int* old_route_lens,
    int replace_idx, // 0..old_n_trips-1 replaces; old_n_trips appends
    const int* new_rt,
    int new_len
) {
    int total_trips = (replace_idx >= old_n_trips) ? (old_n_trips + 1) : old_n_trips;
    if (total_trips > ctx.max_trips_per_vehicle) {
        return false;
    }
    double prev_end = -1.0;
    int off = 0;
    for (int t = 0; t < total_trips; ++t) {
        const int* rt_ptr = nullptr;
        int rlen = 0;
        if (t == replace_idx) {
            rt_ptr = new_rt;
            rlen = new_len;
            if (t < old_n_trips) {
                off += old_route_lens[t];
            }
        } else {
            rt_ptr = old_flat_routes + off;
            rlen = old_route_lens[t];
            off += rlen;
        }
        double dep_t = (prev_end < 0.0) ? ctx.tw_open[depot] : std::max(ctx.tw_open[depot], prev_end + ctx.reload_time);
        double end_t = 0.0;
        if (!simulate_timing_cpp(ctx, rt_ptr, rlen, dep_t, end_t)) {
            return false;
        }
        prev_end = end_t;
    }
    return true;
}

inline bool allows_solution_constraints(
    const Vrp9cContext& ctx,
    const TripEvalOut& cand,
    const int* old_wuse,
    const int* ws_rem,
    double other_omM,
    double other_omR,
    double eps_cap
) {
    for (int wi = 0; wi < ctx.n_active_ws; ++wi) {
        int delta_w = cand.wuse[wi] - (old_wuse ? old_wuse[wi] : 0);
        if (delta_w > ws_rem[wi]) {
            return false;
        }
    }
    if (!std::isinf(eps_cap)) {
        double nM = std::max(other_omM, cand.omM);
        double nR = std::max(other_omR, cand.omR);
        double nOm = nR - ctx.alpha * (nR - nM);
        if (nOm > eps_cap + kOmEps) {
            return false;
        }
    }
    return true;
}

struct BeamState {
    double rc;
    int u;
    int len;
    int route[kMaxRouteLen];
    uint64_t mask[8];
    int n_vis;
    double qp, qa, qb, cur_net, max_net;
    int wuse[32];
    bool dirty;
    int washes;
    int crossings;
    double tm;
    double cost;
    TFN rho;
    double omM;
    double omR;
};

} // namespace

extern "C" {

void* vrp9c_create_ctx(
    int n_nodes,
    int n_depots,
    int n_farms,
    int n_active_ws,
    int n_vtypes,
    int horizon,
    double reload_time,
    double wash_fee,
    double wash_time,
    double service_time,
    double lambda_decay,
    int ws_cap,
    int max_washes_per_trip,
    int max_crossings,
    int max_trips_per_vehicle,
    int enable_gis_uplift,
    double gis_uplift_coeff,
    double alpha,
    const double* sc_tfn3,
    const int* node_kind,
    const int* node_subidx,
    const int* node_zone,
    const uint8_t* zone_is_high,
    const double* tw_open,
    const double* tw_close,
    const double* dist_float,
    const double* dist_int,
    const int* farm_node_id,
    const double* f_qp,
    const double* f_qa,
    const double* f_qb,
    const double* f_qnet,
    const uint8_t* f_is_high,
    const uint8_t* f_allowed_mask,
    const double* f_s3,
    const double* f_g3,
    const double* f_sus3,
    const int* ws_node_id,
    const double* w_delta3,
    const double* v_cap_p,
    const double* v_cap_a,
    const double* v_cap_b,
    const double* v_cap_tot,
    const double* v_fixed_cost
) {
    auto* ctx = new Vrp9cContext();
    ctx->n_nodes = n_nodes;
    ctx->n_depots = n_depots;
    ctx->n_farms = n_farms;
    ctx->n_active_ws = n_active_ws;
    ctx->n_vtypes = n_vtypes;
    ctx->horizon = horizon;
    ctx->horizon_f = double(horizon);
    ctx->reload_time = reload_time;
    ctx->wash_fee = wash_fee;
    ctx->wash_time = wash_time;
    ctx->service_time = service_time;
    ctx->lambda_decay = lambda_decay;
    ctx->ws_cap = ws_cap;
    ctx->max_washes_per_trip = max_washes_per_trip;
    ctx->max_crossings = max_crossings;
    ctx->max_trips_per_vehicle = max_trips_per_vehicle;
    ctx->enable_gis_uplift = (enable_gis_uplift != 0);
    ctx->gis_uplift_coeff = gis_uplift_coeff;
    ctx->alpha = alpha;
    ctx->sc_tfn = TFN{sc_tfn3[0], sc_tfn3[1], sc_tfn3[2]};
    clamp_tfn_unit(ctx->sc_tfn);

    ctx->node_kind.assign(node_kind, node_kind + n_nodes);
    ctx->node_subidx.assign(node_subidx, node_subidx + n_nodes);
    ctx->node_zone.assign(node_zone, node_zone + n_nodes);
    int max_z = 0;
    for (int z : ctx->node_zone) {
        if (z > max_z) max_z = z;
    }
    ctx->zone_is_high.assign(zone_is_high, zone_is_high + std::max(1, max_z + 1));
    ctx->tw_open.assign(tw_open, tw_open + n_nodes);
    ctx->tw_close.assign(tw_close, tw_close + n_nodes);

    int nn = n_nodes * n_nodes;
    ctx->dist_float.assign(dist_float, dist_float + nn);
    ctx->dist_int.assign(dist_int, dist_int + nn);
    ctx->decay_factor.resize(nn);
    for (int i = 0; i < nn; ++i) {
        ctx->decay_factor[i] = std::exp(-lambda_decay * ctx->dist_float[i]);
    }

    ctx->farm_node_id.assign(farm_node_id, farm_node_id + n_farms);
    ctx->f_qp.assign(f_qp, f_qp + n_farms);
    ctx->f_qa.assign(f_qa, f_qa + n_farms);
    ctx->f_qb.assign(f_qb, f_qb + n_farms);
    ctx->f_qnet.assign(f_qnet, f_qnet + n_farms);
    ctx->f_is_high.assign(f_is_high, f_is_high + n_farms);
    ctx->f_allowed_mask.assign(f_allowed_mask, f_allowed_mask + n_farms);
    ctx->f_s.resize(n_farms);
    ctx->f_g.resize(n_farms);
    ctx->f_sus.resize(n_farms);
    ctx->f_uplift.resize(n_farms);
    for (int i = 0; i < n_farms; ++i) {
        ctx->f_s[i] = TFN{f_s3[3 * i], f_s3[3 * i + 1], f_s3[3 * i + 2]};
        ctx->f_g[i] = TFN{f_g3[3 * i], f_g3[3 * i + 1], f_g3[3 * i + 2]};
        ctx->f_sus[i] = TFN{f_sus3[3 * i], f_sus3[3 * i + 1], f_sus3[3 * i + 2]};
        ctx->f_uplift[i] = TFN{
            clamp01(gis_uplift_coeff * ctx->f_g[i].L),
            clamp01(gis_uplift_coeff * ctx->f_g[i].M),
            clamp01(gis_uplift_coeff * ctx->f_g[i].R),
        };
        clamp_tfn_unit(ctx->f_uplift[i]);
    }

    ctx->ws_node_id.assign(ws_node_id, ws_node_id + n_active_ws);
    ctx->w_delta.resize(n_active_ws);
    for (int w = 0; w < n_active_ws; ++w) {
        ctx->w_delta[w] = TFN{w_delta3[3 * w], w_delta3[3 * w + 1], w_delta3[3 * w + 2]};
    }

    ctx->v_cap_p.assign(v_cap_p, v_cap_p + n_vtypes);
    ctx->v_cap_a.assign(v_cap_a, v_cap_a + n_vtypes);
    ctx->v_cap_b.assign(v_cap_b, v_cap_b + n_vtypes);
    ctx->v_cap_tot.assign(v_cap_tot, v_cap_tot + n_vtypes);
    ctx->v_fixed_cost.assign(v_fixed_cost, v_fixed_cost + n_vtypes);

    ctx->stamp_buf.assign(std::max(1, n_farms), 0);
    return ctx;
}

void vrp9c_free_ctx(void* ptr) {
    delete static_cast<Vrp9cContext*>(ptr);
}

int vrp9c_eval_trip(
    void* ptr,
    int depot,
    int vtype,
    const int* rt,
    int len,
    double* out_metrics7, // [cost, omL, omM, omR, om_defuzz, min_end_time, max_dep_time]
    int* out_crossings,
    int* out_wuse
) {
    auto* ctx = static_cast<Vrp9cContext*>(ptr);
    TripEvalOut out;
    eval_trip_internal(*ctx, depot, vtype, rt, len, out);
    if (!out.feasible) {
        return 0;
    }
    out_metrics7[0] = out.cost;
    out_metrics7[1] = out.omL;
    out_metrics7[2] = out.omM;
    out_metrics7[3] = out.omR;
    out_metrics7[4] = out.om_defuzz;
    out_metrics7[5] = out.min_end_time;
    out_metrics7[6] = out.max_dep_time;
    *out_crossings = out.crossings;
    for (int wi = 0; wi < ctx->n_active_ws; ++wi) {
        out_wuse[wi] = out.wuse[wi];
    }
    return 1;
}

// Evaluate all feasible insertions for a single (farm, vehicle) pair in C++!
// Returns number of valid candidate moves found (0, 1, or >=2). Outputs top-1 & top-2 scores
// plus top-1 trip replacement index (-1 -> new trip) and route sequence.
int vrp9c_vehicle_best_insertions(
    void* ptr,
    int depot,
    int vtype,
    int farm,
    int old_n_trips,
    const int* old_flat_routes,
    const int* old_route_lens,
    const double* old_trip_costs,
    const int* old_trip_wuse_flat, // old_n_trips * n_active_ws
    const int* ws_rem,             // current remaining ws_cap[wi] across whole solution
    double cur_omM,
    double cur_omR,
    double eps_cap,
    int mode, // 0=cost, 1=zone_consolidate, 2=biosecure_wash
    double new_trip_penalty,
    double zone_cross_penalty,
    double prewash_high_bias,
    const int* top_ws,
    int n_top_ws,
    double* out_best2_scores,
    double* out_best2_costs,
    double* out_best2_omdefs,
    int* out_best2_tidx,
    int* out_best2_lens,
    int* out_best2_routes_flat // size 2 * kMaxRouteLen
) {
    auto* ctx = static_cast<Vrp9cContext*>(ptr);
    if (farm < 0 || farm >= ctx->n_nodes || ctx->node_kind[farm] != 1) {
        return 0;
    }
    int fi = ctx->node_subidx[farm];
    if ((ctx->f_allowed_mask[fi] & uint8_t(1U << vtype)) == 0) {
        return 0;
    }
    const bool is_high = (ctx->f_is_high[fi] != 0);
    const int n_ws = ctx->n_active_ws;

    bool has1 = false, has2 = false;
    double b1_sc = 1e30, b1_c = 1e30, b1_om = 1e30;
    int b1_tidx = -1, b1_len = 0;
    int b1_rt[kMaxRouteLen]{};

    double b2_sc = 1e30, b2_c = 1e30, b2_om = 1e30;
    int b2_tidx = -1, b2_len = 0;
    int b2_rt[kMaxRouteLen]{};

    auto record_cand = [&](double sc, int tidx, const TripEvalOut& ev, const int* rt, int rlen) {
        if (!has1 || sc < b1_sc - 1e-9 || (std::abs(sc - b1_sc) <= 1e-9 && (ev.cost < b1_c - 1e-9 || (std::abs(ev.cost - b1_c) <= 1e-9 && ev.om_defuzz < b1_om - 1e-9)))) {
            if (has1) {
                has2 = true;
                b2_sc = b1_sc; b2_c = b1_c; b2_om = b1_om; b2_tidx = b1_tidx; b2_len = b1_len;
                std::memcpy(b2_rt, b1_rt, sizeof(int) * b1_len);
            }
            has1 = true;
            b1_sc = sc; b1_c = ev.cost; b1_om = ev.om_defuzz; b1_tidx = tidx; b1_len = rlen;
            std::memcpy(b1_rt, rt, sizeof(int) * rlen);
        } else if (!has2 || sc < b2_sc - 1e-9 || (std::abs(sc - b2_sc) <= 1e-9 && ev.cost < b2_c - 1e-9)) {
            has2 = true;
            b2_sc = sc; b2_c = ev.cost; b2_om = ev.om_defuzz; b2_tidx = tidx; b2_len = rlen;
            std::memcpy(b2_rt, rt, sizeof(int) * rlen);
        }
    };

    auto compute_score = [&](double old_cost, const TripEvalOut& ev, bool is_new_trip) -> double {
        double sc = ev.cost - old_cost;
        if (is_new_trip) sc += new_trip_penalty;
        if (mode == 1) {
            sc += zone_cross_penalty * double(ev.crossings) - (is_new_trip ? 0.0 : 4.0);
        } else if (mode == 2) {
            double dom = std::max(0.0, ev.om_defuzz - std::max(cur_omM, 0.0));
            sc += 1.5 * ev.om_defuzz + 0.5 * dom;
            if (is_high) {
                int wsum = 0;
                for (int wi = 0; wi < n_ws; ++wi) wsum += ev.wuse[wi];
                if (wsum >= 1) sc -= prewash_high_bias;
            }
        }
        return sc;
    };

    int off = 0;
    int cand_rt[kMaxRouteLen]{};
    TripEvalOut ev;

    // 1. Existing trip insertions
    for (int tidx = 0; tidx < old_n_trips; ++tidx) {
        int old_len = old_route_lens[tidx];
        const int* base_rt = old_flat_routes + off;
        const int* old_wuse = old_trip_wuse_flat + tidx * n_ws;
        double old_cost = old_trip_costs[tidx];
        off += old_len;

        if (old_len + 1 <= kMaxRouteLen) {
            for (int pos = 1; pos < old_len; ++pos) {
                for (int k = 0; k < pos; ++k) cand_rt[k] = base_rt[k];
                cand_rt[pos] = farm;
                for (int k = pos; k < old_len; ++k) cand_rt[k + 1] = base_rt[k];
                int nlen = old_len + 1;

                eval_trip_internal(*ctx, depot, vtype, cand_rt, nlen, ev);
                if (ev.feasible &&
                    allows_solution_constraints(*ctx, ev, old_wuse, ws_rem, cur_omM, cur_omR, eps_cap) &&
                    check_vehicle_schedule_clean(*ctx, depot, old_n_trips, old_flat_routes, old_route_lens, tidx, cand_rt, nlen)) {
                    record_cand(compute_score(old_cost, ev, false), tidx, ev, cand_rt, nlen);
                }

                if ((is_high || mode == 2) && n_top_ws > 0 && old_len + 2 <= kMaxRouteLen) {
                    int w_near = top_ws[0];
                    // [..., farm, w_near, ...]
                    for (int k = 0; k < pos; ++k) cand_rt[k] = base_rt[k];
                    cand_rt[pos] = farm;
                    cand_rt[pos + 1] = w_near;
                    for (int k = pos; k < old_len; ++k) cand_rt[k + 2] = base_rt[k];
                    eval_trip_internal(*ctx, depot, vtype, cand_rt, old_len + 2, ev);
                    if (ev.feasible &&
                        allows_solution_constraints(*ctx, ev, old_wuse, ws_rem, cur_omM, cur_omR, eps_cap) &&
                        check_vehicle_schedule_clean(*ctx, depot, old_n_trips, old_flat_routes, old_route_lens, tidx, cand_rt, old_len + 2)) {
                        record_cand(compute_score(old_cost, ev, false), tidx, ev, cand_rt, old_len + 2);
                    }
                    if (pos > 1) {
                        cand_rt[pos] = w_near;
                        cand_rt[pos + 1] = farm;
                        eval_trip_internal(*ctx, depot, vtype, cand_rt, old_len + 2, ev);
                        if (ev.feasible &&
                            allows_solution_constraints(*ctx, ev, old_wuse, ws_rem, cur_omM, cur_omR, eps_cap) &&
                            check_vehicle_schedule_clean(*ctx, depot, old_n_trips, old_flat_routes, old_route_lens, tidx, cand_rt, old_len + 2)) {
                            record_cand(compute_score(old_cost, ev, false), tidx, ev, cand_rt, old_len + 2);
                        }
                    }
                }
            }
        }
    }

    // 2. Open new trip on vehicle
    if (old_n_trips < ctx->max_trips_per_vehicle) {
        if (!is_high) {
            cand_rt[0] = depot; cand_rt[1] = farm; cand_rt[2] = depot;
            eval_trip_internal(*ctx, depot, vtype, cand_rt, 3, ev);
            if (ev.feasible &&
                allows_solution_constraints(*ctx, ev, nullptr, ws_rem, cur_omM, cur_omR, eps_cap) &&
                check_vehicle_schedule_clean(*ctx, depot, old_n_trips, old_flat_routes, old_route_lens, old_n_trips, cand_rt, 3)) {
                record_cand(compute_score(0.0, ev, true), -1, ev, cand_rt, 3);
            }
        }
        for (int wi = 0; wi < n_top_ws; ++wi) {
            int w = top_ws[wi];
            cand_rt[0] = depot; cand_rt[1] = farm; cand_rt[2] = w; cand_rt[3] = depot;
            eval_trip_internal(*ctx, depot, vtype, cand_rt, 4, ev);
            if (ev.feasible &&
                allows_solution_constraints(*ctx, ev, nullptr, ws_rem, cur_omM, cur_omR, eps_cap) &&
                check_vehicle_schedule_clean(*ctx, depot, old_n_trips, old_flat_routes, old_route_lens, old_n_trips, cand_rt, 4)) {
                record_cand(compute_score(0.0, ev, true), -1, ev, cand_rt, 4);
            }
        }
        if (n_top_ws >= 2) {
            cand_rt[0] = depot; cand_rt[1] = top_ws[0]; cand_rt[2] = farm; cand_rt[3] = top_ws[1]; cand_rt[4] = depot;
            eval_trip_internal(*ctx, depot, vtype, cand_rt, 5, ev);
            if (ev.feasible &&
                allows_solution_constraints(*ctx, ev, nullptr, ws_rem, cur_omM, cur_omR, eps_cap) &&
                check_vehicle_schedule_clean(*ctx, depot, old_n_trips, old_flat_routes, old_route_lens, old_n_trips, cand_rt, 5)) {
                record_cand(compute_score(0.0, ev, true), -1, ev, cand_rt, 5);
            }
        }
    }

    int cnt = (has1 ? 1 : 0) + (has2 ? 1 : 0);
    if (has1) {
        out_best2_scores[0] = b1_sc; out_best2_costs[0] = b1_c; out_best2_omdefs[0] = b1_om;
        out_best2_tidx[0] = b1_tidx; out_best2_lens[0] = b1_len;
        std::memcpy(out_best2_routes_flat, b1_rt, sizeof(int) * b1_len);
    }
    if (has2) {
        out_best2_scores[1] = b2_sc; out_best2_costs[1] = b2_c; out_best2_omdefs[1] = b2_om;
        out_best2_tidx[1] = b2_tidx; out_best2_lens[1] = b2_len;
        std::memcpy(out_best2_routes_flat + kMaxRouteLen, b2_rt, sizeof(int) * b2_len);
    }
    return cnt;
}

// Single-trip 9C + Theorem-14 Wash-Prune-Shift + Intra-Trip 2-opt/Or-opt Polisher!
// Respects multi-trip G8 schedule & global ws_rem & eps_cap.
int vrp9c_polish_trip(
    void* ptr,
    int depot,
    int vtype,
    int old_n_trips,
    const int* old_flat_routes,
    const int* old_route_lens,
    int target_tidx,
    const int* old_wuse,
    const int* ws_rem,
    double other_omM,
    double other_omR,
    double eps_cap,
    double risk_tie_weight,
    const int* cand_ws,
    int n_cand_ws,
    int* out_len,
    int* out_route
) {
    auto* ctx = static_cast<Vrp9cContext*>(ptr);
    int off = 0;
    for (int t = 0; t < target_tidx; ++t) off += old_route_lens[t];
    int cur_len = old_route_lens[target_tidx];
    if (cur_len < 3 || cur_len > kMaxRouteLen) return 0;

    int best_rt[kMaxRouteLen]{};
    std::memcpy(best_rt, old_flat_routes + off, sizeof(int) * cur_len);
    int best_len = cur_len;

    TripEvalOut best_ev;
    eval_trip_internal(*ctx, depot, vtype, best_rt, best_len, best_ev);
    if (!best_ev.feasible) return 0;

    auto is_better = [&](const TripEvalOut& cand) -> bool {
        if (!cand.feasible) return false;
        if (!allows_solution_constraints(*ctx, cand, old_wuse, ws_rem, other_omM, other_omR, eps_cap)) return false;
        double s_cand = cand.cost + risk_tie_weight * cand.om_defuzz;
        double s_best = best_ev.cost + risk_tie_weight * best_ev.om_defuzz;
        if (s_cand < s_best - 1e-6) return true;
        if (std::abs(s_cand - s_best) <= 1e-6 && cand.om_defuzz < best_ev.om_defuzz - 1e-6) return true;
        return false;
    };

    auto try_accept = [&](const int* rt, int rlen) -> bool {
        TripEvalOut ev;
        eval_trip_internal(*ctx, depot, vtype, rt, rlen, ev);
        if (!is_better(ev)) return false;
        if (!check_vehicle_schedule_clean(*ctx, depot, old_n_trips, old_flat_routes, old_route_lens, target_tidx, rt, rlen)) {
            return false;
        }
        best_ev = ev;
        best_len = rlen;
        std::memcpy(best_rt, rt, sizeof(int) * rlen);
        return true;
    };

    bool improved = true;
    int buf[kMaxRouteLen]{};

    while (improved) {
        improved = false;

        // 1. Wash station swap / Theorem-14 shift & prune
        int mid_farms[kMaxRouteLen]{};
        int n_mf = 0;
        for (int i = 1; i < best_len - 1; ++i) {
            if (ctx->node_kind[best_rt[i]] == 1) mid_farms[n_mf++] = best_rt[i];
        }

        // 1a. Try direct farms-only sequence (drops unnecessary wash if clean & <= eps)
        if (n_mf + 2 < best_len) {
            buf[0] = depot;
            for (int i = 0; i < n_mf; ++i) buf[i + 1] = mid_farms[i];
            buf[n_mf + 1] = depot;
            if (try_accept(buf, n_mf + 2)) {
                improved = true;
                continue;
            }
        }

        // 1b. Swap existing wash positions to nearer candidate stations or insert optimal wash after last high farm (Thm 14)
        for (int i = 1; i < best_len - 1; ++i) {
            if (ctx->node_kind[best_rt[i]] == 2) {
                for (int wi = 0; wi < n_cand_ws; ++wi) {
                    int w = cand_ws[wi];
                    if (w == best_rt[i]) continue;
                    std::memcpy(buf, best_rt, sizeof(int) * best_len);
                    buf[i] = w;
                    if (try_accept(buf, best_len)) {
                        improved = true;
                        break;
                    }
                }
                if (improved) break;
            }
        }
        if (improved) continue;

        // 1c. Place 1 optimal wash right after each high farm or at tail of farms (Theorem 14 post-high wash dominance)
        if (n_mf + 3 <= kMaxRouteLen) {
            for (int pos = 1; pos <= n_mf; ++pos) {
                if (pos < n_mf && ctx->f_is_high[ctx->node_subidx[mid_farms[pos - 1]]] == 0) {
                    continue;
                }
                for (int wi = 0; wi < std::min(3, n_cand_ws); ++wi) {
                    int k = 0;
                    buf[k++] = depot;
                    for (int i = 0; i < pos; ++i) buf[k++] = mid_farms[i];
                    buf[k++] = cand_ws[wi];
                    for (int i = pos; i < n_mf; ++i) buf[k++] = mid_farms[i];
                    buf[k++] = depot;
                    if (try_accept(buf, k)) {
                        improved = true;
                        break;
                    }
                }
                if (improved) break;
            }
        }
        if (improved) continue;

        // 2. Intra-trip 2-opt on interior nodes [1..best_len-2]
        for (int i = 1; i < best_len - 2 && !improved; ++i) {
            for (int j = i + 1; j < best_len - 1; ++j) {
                std::memcpy(buf, best_rt, sizeof(int) * best_len);
                std::reverse(buf + i, buf + j + 1);
                if (try_accept(buf, best_len)) {
                    improved = true;
                    break;
                }
            }
        }
        if (improved) continue;

        // 3. Intra-trip Or-opt(1) & Or-opt(2)
        for (int blk = 1; blk <= 2 && !improved; ++blk) {
            for (int i = 1; i + blk <= best_len - 1 && !improved; ++i) {
                int rem[kMaxRouteLen]{};
                int rcnt = 0;
                for (int p = 0; p < best_len; ++p) {
                    if (p < i || p >= i + blk) rem[rcnt++] = best_rt[p];
                }
                for (int ins = 1; ins < rcnt; ++ins) {
                    if (ins == i) continue;
                    int k = 0;
                    for (int p = 0; p < ins; ++p) buf[k++] = rem[p];
                    for (int p = 0; p < blk; ++p) buf[k++] = best_rt[i + p];
                    for (int p = ins; p < rcnt; ++p) buf[k++] = rem[p];
                    if (try_accept(buf, k)) {
                        improved = true;
                        break;
                    }
                }
            }
        }
    }

    if (best_len == cur_len && std::memcmp(best_rt, old_flat_routes + off, sizeof(int) * cur_len) == 0) {
        return 0;
    }
    *out_len = best_len;
    std::memcpy(out_route, best_rt, sizeof(int) * best_len);
    return 1;
}

// Fast C++17 Dual-Guided Beam ESPPRC Pricer over an arbitrary farm subset (n <= 512)
int vrp9c_beam_price_subset(
    void* ptr,
    int n_sub_farms,
    const int* sub_farms,       // node IDs of farms in subset
    const double* pi_farm_all,  // size n_nodes (indexed by farm node id)
    const double* mu_ws,        // size n_active_ws (indexed by wi)
    const double* sig_cnt,      // size n_depots * n_vtypes
    const double* sig_tm,       // size n_depots * n_vtypes
    const int* allowed_ws_flag, // size n_active_ws: 1 if station has rem cap > 0
    double eps_cap,
    int beam_width,
    int max_depth,
    int max_new_cols,
    int* out_cnt,
    int* out_depots,
    int* out_vtypes,
    int* out_lens,
    int* out_routes_flat        // size max_new_cols * kMaxRouteLen
) {
    auto* ctx = static_cast<Vrp9cContext*>(ptr);
    const int n_nodes = ctx->n_nodes;
    const int n_ws = ctx->n_active_ws;

    struct FoundCol {
        double rc;
        int depot;
        int vtype;
        int len;
        int route[kMaxRouteLen];
    };
    std::vector<FoundCol> found;
    found.reserve(max_new_cols * 4);

    // Map node_id -> local index [0..n_sub_farms-1] (-1 if not in subset)
    std::vector<int> local_fidx(n_nodes, -1);
    for (int i = 0; i < n_sub_farms; ++i) {
        int fn = sub_farms[i];
        if (fn >= 0 && fn < n_nodes && ctx->node_kind[fn] == 1) {
            local_fidx[fn] = i;
        }
    }

    std::vector<int> compat_farms;
    std::vector<std::vector<int>> adj(n_nodes);

    for (int dep = 0; dep < ctx->n_depots; ++dep) {
        for (int vt = 0; vt < ctx->n_vtypes; ++vt) {
            double d_cnt = sig_cnt[dep * ctx->n_vtypes + vt];
            double d_tm = sig_tm[dep * ctx->n_vtypes + vt];
            uint8_t vt_bit = uint8_t(1U << vt);

            compat_farms.clear();
            for (int i = 0; i < n_sub_farms; ++i) {
                int fn = sub_farms[i];
                int fi = ctx->node_subidx[fn];
                if ((ctx->f_allowed_mask[fi] & vt_bit) != 0) {
                    compat_farms.push_back(fn);
                }
            }
            if (compat_farms.empty()) continue;

            // Build top-10 candidate farm neighbors per node
            auto fill_adj = [&](int u) {
                std::vector<std::pair<double, int>> scored;
                scored.reserve(compat_farms.size());
                for (int b : compat_farms) {
                    if (b == u) continue;
                    double sc = ctx->dist_int[u * n_nodes + b] - pi_farm_all[b];
                    scored.emplace_back(sc, b);
                }
                int keep = std::min<int>(12, int(scored.size()));
                if (keep > 0) {
                    std::partial_sort(scored.begin(), scored.begin() + keep, scored.end());
                    adj[u].clear();
                    for (int k = 0; k < keep; ++k) adj[u].push_back(scored[k].second);
                } else {
                    adj[u].clear();
                }
            };

            fill_adj(dep);
            for (int fn : compat_farms) fill_adj(fn);
            for (int wi = 0; wi < n_ws; ++wi) fill_adj(ctx->ws_node_id[wi]);

            BeamState init{};
            init.rc = ctx->v_fixed_cost[vt] - d_cnt - d_tm * ctx->reload_time;
            init.u = dep;
            init.len = 1;
            init.route[0] = dep;
            std::memset(init.mask, 0, sizeof(init.mask));
            init.n_vis = 0;
            init.qp = init.qa = init.qb = init.cur_net = init.max_net = 0.0;
            std::memset(init.wuse, 0, sizeof(init.wuse));
            init.dirty = false;
            init.washes = 0;
            init.crossings = 0;
            init.tm = ctx->tw_open[dep];
            init.cost = ctx->v_fixed_cost[vt];
            init.rho = ctx->sc_tfn;
            init.omM = 0.0;
            init.omR = 0.0;

            std::vector<BeamState> beam{init};
            std::vector<BeamState> next_beam;
            next_beam.reserve(beam_width * 14);
            TripEvalOut ev;

            for (int depth = 0; depth < max_depth + ctx->max_washes_per_trip; ++depth) {
                if (beam.empty()) break;
                next_beam.clear();

                for (const BeamState& st : beam) {
                    // Try closing to depot
                    if (st.n_vis >= 1 && !st.dirty) {
                        int cand_cross = st.crossings + (ctx->node_zone[st.u] != ctx->node_zone[dep] ? 1 : 0);
                        if (cand_cross <= ctx->max_crossings && st.len + 1 <= kMaxRouteLen) {
                            int rt_close[kMaxRouteLen];
                            std::memcpy(rt_close, st.route, sizeof(int) * st.len);
                            rt_close[st.len] = dep;
                            eval_trip_internal(*ctx, dep, vt, rt_close, st.len + 1, ev);
                            if (ev.feasible && ev.om_defuzz <= eps_cap + kOmEps) {
                                double rc = ev.cost - d_cnt - d_tm * (ev.min_end_time - ctx->tw_open[dep] + ctx->reload_time);
                                for (int i = 1; i < st.len; ++i) {
                                    int nd = st.route[i];
                                    if (ctx->node_kind[nd] == 1) {
                                        rc -= pi_farm_all[nd];
                                    } else if (ctx->node_kind[nd] == 2) {
                                        rc -= mu_ws[ctx->node_subidx[nd]];
                                    }
                                }
                                if (rc < -1e-4) {
                                    FoundCol fc;
                                    fc.rc = rc;
                                    fc.depot = dep;
                                    fc.vtype = vt;
                                    fc.len = st.len + 1;
                                    std::memcpy(fc.route, rt_close, sizeof(int) * fc.len);
                                    found.push_back(fc);
                                }
                            }
                        }
                    }

                    // Expand to farms
                    if (st.n_vis < max_depth && st.len + 2 <= kMaxRouteLen) {
                        int u = st.u;
                        for (int b : adj[u]) {
                            int lidx = local_fidx[b];
                            if (lidx < 0 || farm_bitset_test(st.mask, lidx)) continue;
                            int cand_cross = st.crossings + (ctx->node_zone[u] != ctx->node_zone[b] ? 1 : 0);
                            if (cand_cross > ctx->max_crossings) continue;

                            int fb = ctx->node_subidx[b];
                            double nqp = st.qp + ctx->f_qp[fb];
                            double nqa = st.qa + ctx->f_qa[fb];
                            double nqb = st.qb + ctx->f_qb[fb];
                            if (nqp > ctx->v_cap_p[vt] + kEps || nqa > ctx->v_cap_a[vt] + kEps || nqb > ctx->v_cap_b[vt] + kEps) continue;
                            double ncur = st.cur_net + ctx->f_qnet[fb];
                            double nmax = std::max(st.max_net, ncur);
                            if (nqp + nqa + nmax > ctx->v_cap_tot[vt] + kEps) continue;

                            int eidx = u * n_nodes + b;
                            double d_int = ctx->dist_int[eidx];
                            double t_start = std::max(st.tm + d_int, ctx->tw_open[b]);
                            if (t_start > ctx->tw_close[b] + kEps) continue;
                            double ntm = t_start + ctx->service_time;
                            if (ntm + ctx->dist_int[b * n_nodes + dep] > std::min(ctx->tw_close[dep], ctx->horizon_f) + kEps) continue;

                            TFN nrho = st.rho;
                            double dec = ctx->decay_factor[eidx];
                            nrho.L *= dec; nrho.M *= dec; nrho.R *= dec;
                            clamp_tfn_unit(nrho);
                            if (ctx->enable_gis_uplift && ctx->node_kind[u] == 1 &&
                                (ctx->zone_is_high[ctx->node_zone[u]] || ctx->zone_is_high[ctx->node_zone[b]])) {
                                nrho = alg_sum_unit(nrho, ctx->f_uplift[ctx->node_subidx[u]]);
                            }
                            const TFN& gb = ctx->f_g[fb];
                            const TFN& sb = ctx->f_sus[fb];
                            TFN r_mid{nrho.L * gb.L, nrho.M * gb.M, nrho.R * gb.R};
                            clamp_tfn_nonneg(r_mid);
                            double rM = clamp_nonneg(r_mid.M * sb.M * 100.0);
                            double rR = std::max(rM, clamp_nonneg(r_mid.R * sb.R * 100.0));
                            double nomM = std::max(st.omM, rM);
                            double nomR = std::max(nomM, std::max(st.omR, rR));
                            if (nomR - ctx->alpha * (nomR - nomM) > eps_cap + kOmEps) continue;

                            nrho = alg_sum_unit(nrho, ctx->f_s[fb]);
                            BeamState ns = st;
                            ns.u = b;
                            ns.route[ns.len++] = b;
                            farm_bitset_set(ns.mask, lidx);
                            ns.n_vis += 1;
                            ns.qp = nqp; ns.qa = nqa; ns.qb = nqb;
                            ns.cur_net = ncur; ns.max_net = nmax;
                            ns.dirty = st.dirty || (ctx->f_is_high[fb] != 0);
                            ns.crossings = cand_cross;
                            ns.tm = ntm;
                            ns.cost += d_int;
                            ns.rho = nrho;
                            ns.omM = nomM;
                            ns.omR = nomR;
                            ns.rc += d_int - pi_farm_all[b] - d_tm * (ntm - st.tm);
                            next_beam.push_back(ns);
                        }
                    }

                    // Expand to active wash stations (top-3 nearest)
                    if (st.washes < ctx->max_washes_per_trip && st.n_vis >= 1 && ctx->node_kind[st.u] != 2 && st.len + 2 <= kMaxRouteLen) {
                        int u = st.u;
                        std::pair<double, int> ws_ranked[32];
                        int n_ok_w = 0;
                        for (int wi = 0; wi < n_ws; ++wi) {
                            if (allowed_ws_flag && allowed_ws_flag[wi] == 0) continue;
                            if (st.wuse[wi] >= ctx->ws_cap) continue;
                            int w = ctx->ws_node_id[wi];
                            ws_ranked[n_ok_w++] = {ctx->dist_int[u * n_nodes + w], wi};
                        }
                        std::sort(ws_ranked, ws_ranked + n_ok_w);
                        int w_lim = std::min(3, n_ok_w);
                        for (int k = 0; k < w_lim; ++k) {
                            int wi = ws_ranked[k].second;
                            int w = ctx->ws_node_id[wi];
                            int cand_cross = st.crossings + (ctx->node_zone[u] != ctx->node_zone[w] ? 1 : 0);
                            if (cand_cross > ctx->max_crossings) continue;
                            int eidx = u * n_nodes + w;
                            double d_int = ctx->dist_int[eidx];
                            double t_start = std::max(st.tm + d_int, ctx->tw_open[w]);
                            if (t_start > ctx->tw_close[w] + kEps) continue;
                            double ntm = t_start + ctx->wash_time;
                            if (ntm + ctx->dist_int[w * n_nodes + dep] > std::min(ctx->tw_close[dep], ctx->horizon_f) + kEps) continue;

                            TFN nrho = st.rho;
                            double dec = ctx->decay_factor[eidx];
                            nrho.L *= dec; nrho.M *= dec; nrho.R *= dec;
                            clamp_tfn_unit(nrho);
                            if (ctx->enable_gis_uplift && ctx->node_kind[u] == 1 &&
                                (ctx->zone_is_high[ctx->node_zone[u]] || ctx->zone_is_high[ctx->node_zone[w]])) {
                                nrho = alg_sum_unit(nrho, ctx->f_uplift[ctx->node_subidx[u]]);
                            }
                            const TFN& dw = ctx->w_delta[wi];
                            nrho.L *= dw.L; nrho.M *= dw.M; nrho.R *= dw.R;
                            clamp_tfn_unit(nrho);

                            BeamState ns = st;
                            ns.u = w;
                            ns.route[ns.len++] = w;
                            ns.wuse[wi] += 1;
                            ns.dirty = false;
                            ns.washes += 1;
                            ns.crossings = cand_cross;
                            ns.tm = ntm;
                            ns.cost += d_int + ctx->wash_fee;
                            ns.rho = nrho;
                            ns.rc += d_int + ctx->wash_fee - mu_ws[wi] - d_tm * (ntm - st.tm);
                            next_beam.push_back(ns);
                        }
                    }
                }

                std::sort(next_beam.begin(), next_beam.end(), [](const BeamState& a, const BeamState& b) {
                    return a.rc < b.rc;
                });

                beam.clear();
                for (const BeamState& cand : next_beam) {
                    bool dup = false;
                    for (const BeamState& kept : beam) {
                        if (kept.u == cand.u && kept.dirty == cand.dirty &&
                            std::memcmp(kept.mask, cand.mask, sizeof(kept.mask)) == 0 &&
                            std::memcmp(kept.wuse, cand.wuse, sizeof(int) * n_ws) == 0) {
                            dup = true;
                            break;
                        }
                    }
                    if (!dup) {
                        beam.push_back(cand);
                        if (int(beam.size()) >= beam_width) break;
                    }
                }
            }
        }
    }

    std::sort(found.begin(), found.end(), [](const FoundCol& a, const FoundCol& b) {
        return a.rc < b.rc;
    });

    int written = 0;
    for (const FoundCol& fc : found) {
        if (written >= max_new_cols) break;
        bool dup = false;
        for (int p = 0; p < written; ++p) {
            if (out_depots[p] == fc.depot && out_vtypes[p] == fc.vtype && out_lens[p] == fc.len &&
                std::memcmp(out_routes_flat + p * kMaxRouteLen, fc.route, sizeof(int) * fc.len) == 0) {
                dup = true;
                break;
            }
        }
        if (dup) continue;
        out_depots[written] = fc.depot;
        out_vtypes[written] = fc.vtype;
        out_lens[written] = fc.len;
        std::memcpy(out_routes_flat + written * kMaxRouteLen, fc.route, sizeof(int) * fc.len);
        ++written;
    }
    *out_cnt = written;
    return written;
}

} // extern "C"
