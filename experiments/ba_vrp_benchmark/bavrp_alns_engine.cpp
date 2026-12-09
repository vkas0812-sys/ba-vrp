// Biosecurity-Aware Adaptive Large Neighborhood Search & Exact-DP Wash-Station Engine (C++17)
// Unified solver for Fixed-Station BA-VRP (y_w = y_bar) across:
//   - Track L1: Single-depot Contamination-Memory VRP (n = 12, 35, 55; crisp & in-solver TFN)
//   - Track L2: Full Chapter 4 (G1)-(G9) Multi-Depot, Multi-Compartment, TW, Zone, Road-Access,
//               Multi-Trip, Outsourced-Fleet BA-VRP (n = 12, 100, 150, 200; crisp & in-solver TFN)
// Build: g++ -O3 -std=c++17 -Wall -Wextra -Werror bavrp_alns_engine.cpp -o bavrp_alns_bin

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {

using Clock = std::chrono::steady_clock;
constexpr int MAX_W_PER_TRIP = 2;
constexpr int MAX_DP_BUCKET = 8;
constexpr int BIG_UNASSIGNED_PEN = 1000000;

struct TruckSpec {
    int id;
    int home_depot;
    int vtype;
    int qp_cap;
    int qa_cap;
    int qb_cap;
    int qtot_cap;
    int allowed_small;
    int fixed_fee;
    int max_trips;
};

struct Problem {
    int nn = 0;
    int n_farms = 0;
    int n_active_ws = 0;
    int n_trucks = 0;
    int hor = 0;
    int ws_cap = 0;
    int w_max = 2;
    int c_max_cross = 999;
    int t_reload = 0;

    int fuzzy_mode = 0; // -1: crisp, 0: post_alpha, 1: three_cut, 2: credibility
    double alpha = 0.80;
    double dL = 0.0;
    double dR = 0.0;
    double beta = 0.90;

    std::vector<int> active_ws;       // size n_active_ws -> node id
    std::vector<int> node_to_ws_idx;  // size nn -> 0..n_active_ws-1 or -1
    std::vector<int> farm_nodes;      // size n_farms -> node id
    std::vector<int> node_to_farm;    // size nn -> 0..n_farms-1 or -1

    std::vector<int> qp, qa, qb;
    std::vector<int> tw_a, tw_b, tau;
    std::vector<int> zone, small_only, high_flag;

    std::vector<TruckSpec> trucks;
    std::vector<int> CST, TT;
    std::vector<double> DEC;
    std::vector<double> S_L, S_M, S_R;
    std::vector<double> GS_L, GS_M, GS_R;
    double sc = 0.15;
    double dH_L = 0.25, dH_M = 0.25, dH_R = 0.25;

    inline double eval_eff(double omL, double omM, double omR) const noexcept {
        if (fuzzy_mode < 0) return omM;
        if (fuzzy_mode == 0) return alpha * omM + (1.0 - alpha) * omR;
        if (fuzzy_mode == 1) return std::max({omL + dL, omM, omR - dR});
        if (beta >= 0.5) return (2.0 - 2.0 * beta) * omM + (2.0 * beta - 1.0) * omR;
        return (1.0 - 2.0 * beta) * omL + 2.0 * beta * omM;
    }
};

struct DPState {
    int cost;
    int tm;
    double rhoL, rhoM, rhoR;
    double omL, omM, omR;
    uint8_t dirty;
    uint8_t cross;
    int16_t w1, g1;
    int16_t w2, g2;
};

struct DecodedTrip {
    bool feasible = false;
    int cost = 0;
    int t_start = 0;
    int t_end = 0;
    int min_dur = 0;
    double omL = 0.0, omM = 0.0, omR = 0.0, eff_om = 0.0;
    int nw = 0;
    int w_idx[2] = {-1, -1};
    std::vector<int> farms; // 0..n_farms-1 indices
    std::vector<int> path;  // actual node IDs [home, ..., home]
};

inline bool dp_dominates(const Problem& pb, const DPState& a, const DPState& b) noexcept {
    if (a.cost > b.cost || a.tm > b.tm || a.dirty > b.dirty || a.cross > b.cross) return false;
    // If either used a specific wash station that might constrain duplicate usage at nw=1, only dominate if same w1 or w1==-1
    if (a.w1 != b.w1 && a.w1 >= 0) return false;
    if (pb.fuzzy_mode < 0) {
        return a.rhoM <= b.rhoM + 1e-11 && a.omM <= b.omM + 1e-11;
    }
    return a.rhoL <= b.rhoL + 1e-11 && a.rhoM <= b.rhoM + 1e-11 && a.rhoR <= b.rhoR + 1e-11 &&
           a.omL <= b.omL + 1e-11 && a.omM <= b.omM + 1e-11 && a.omR <= b.omR + 1e-11;
}

inline void insert_dp_bucket(const Problem& pb, std::array<DPState, MAX_DP_BUCKET>& bkt, int& sz, const DPState& cand) noexcept {
    for (int i = 0; i < sz; ++i) {
        if (dp_dominates(pb, bkt[i], cand)) return;
    }
    int out = 0;
    for (int i = 0; i < sz; ++i) {
        if (!dp_dominates(pb, cand, bkt[i])) {
            bkt[out++] = bkt[i];
        }
    }
    if (out < MAX_DP_BUCKET) {
        bkt[out++] = cand;
    } else {
        // Replace worst cost+time state if cand is better
        int worst = 0;
        for (int i = 1; i < MAX_DP_BUCKET; ++i) {
            if (bkt[i].cost > bkt[worst].cost || (bkt[i].cost == bkt[worst].cost && bkt[i].tm > bkt[worst].tm)) {
                worst = i;
            }
        }
        if (cand.cost < bkt[worst].cost || (cand.cost == bkt[worst].cost && cand.tm < bkt[worst].tm)) {
            bkt[worst] = cand;
        }
        out = MAX_DP_BUCKET;
    }
    sz = out;
}

// Exact evaluation of a fully specified node path [home, ..., home] (for benchmark & validator parity check)
bool evaluate_explicit_path(
    const Problem& pb,
    const TruckSpec& tk,
    int t_start,
    const std::vector<int>& path,
    double eps,
    DecodedTrip& out
) {
    out.feasible = false;
    const int n = static_cast<int>(path.size());
    if (n < 3 || path.front() != tk.home_depot || path.back() != tk.home_depot) return false;
    int lp = 0, la = 0, lb = 0;
    int tm = t_start;
    int cost = tk.fixed_fee;
    int min_dur = 0;
    double rhoL = pb.sc, rhoM = pb.sc, rhoR = pb.sc;
    double omL = 0.0, omM = 0.0, omR = 0.0;
    int dirty = 0, cross = 0, nw = 0;
    out.farms.clear();
    out.w_idx[0] = out.w_idx[1] = -1;

    for (int i = 0; i + 1 < n; ++i) {
        int a = path[i];
        int b = path[i + 1];
        if (a == b) return false;
        int step_tt = pb.tau[a] + pb.TT[a * pb.nn + b];
        min_dur += step_tt;
        int arr = tm + step_tt;
        cost += pb.CST[a * pb.nn + b];
        if (pb.zone[a] > 0 && pb.zone[b] > 0 && pb.zone[a] != pb.zone[b]) {
            ++cross;
            if (cross > pb.c_max_cross) return false;
        }
        double dec = pb.DEC[a * pb.nn + b];
        int fi = pb.node_to_farm[b];
        int wi = pb.node_to_ws_idx[b];
        if (fi >= 0) {
            if (arr > pb.tw_b[b]) return false;
            tm = std::max(arr, pb.tw_a[b]);
            if (pb.small_only[b] && !tk.allowed_small) return false;
            lp += pb.qp[b]; la += pb.qa[b]; lb += pb.qb[b];
            if (lp > tk.qp_cap || la > tk.qa_cap || lb > tk.qb_cap || (lp + la + lb) > tk.qtot_cap) return false;
            double rrL = rhoL * dec, rrM = rhoM * dec, rrR = rhoR * dec;
            omL = std::max(omL, 100.0 * rrL * pb.GS_L[b]);
            omM = std::max(omM, 100.0 * rrM * pb.GS_M[b]);
            omR = std::max(omR, 100.0 * rrR * pb.GS_R[b]);
            rhoL = pb.S_L[b] + (1.0 - pb.S_L[b]) * rrL;
            rhoM = pb.S_M[b] + (1.0 - pb.S_M[b]) * rrM;
            rhoR = pb.S_R[b] + (1.0 - pb.S_R[b]) * rrR;
            if (pb.high_flag[b]) dirty = 1;
            out.farms.push_back(fi);
        } else if (wi >= 0) {
            if (i + 1 == n - 1) return false;
            if (nw >= pb.w_max) return false;
            if (arr > pb.tw_b[b]) return false;
            tm = std::max(arr, pb.tw_a[b]);
            rhoL *= dec * pb.dH_L;
            rhoM *= dec * pb.dH_M;
            rhoR *= dec * pb.dH_R;
            dirty = 0;
            out.w_idx[nw] = wi;
            ++nw;
        } else if (b == tk.home_depot && i + 1 == n - 1) {
            if (dirty) return false;
            if (arr > pb.hor) return false;
            tm = arr;
            rhoL *= dec; rhoM *= dec; rhoR *= dec;
            omL = std::max(omL, 100.0 * rhoL);
            omM = std::max(omM, 100.0 * rhoM);
            omR = std::max(omR, 100.0 * rhoR);
        } else {
            return false;
        }
    }
    double eff = pb.eval_eff(omL, omM, omR);
    if (eff > eps + 1e-9 || out.farms.empty()) return false;
    out.feasible = true;
    out.cost = cost;
    out.t_start = t_start;
    out.t_end = tm;
    out.min_dur = min_dur;
    out.omL = omL; out.omM = omM; out.omR = omR; out.eff_om = eff;
    out.nw = nw;
    out.path = path;
    return true;
}

// Fast stack-allocated Exact DP Wash-Station Inserter over farm sequence fseq[0..L-1]
bool decode_trip_dp(
    const Problem& pb,
    const TruckSpec& tk,
    int t_start,
    const int* fseq,
    int L,
    double eps,
    const int* rem_ws,
    bool use_wash_dp,
    uint64_t& dp_call_counter,
    DecodedTrip* out_trip // if nullptr, returns feasibility + cost/eff check only; if non-null, populates full trip
) {
    ++dp_call_counter;
    if (L <= 0) return false;
    const int nn = pb.nn;

    // O(L) capacity & road-access screen
    int lp = 0, la = 0, lb = 0;
    for (int i = 0; i < L; ++i) {
        int fn = pb.farm_nodes[fseq[i]];
        if (pb.small_only[fn] && !tk.allowed_small) return false;
        lp += pb.qp[fn];
        la += pb.qa[fn];
        lb += pb.qb[fn];
    }
    if (lp > tk.qp_cap || la > tk.qa_cap || lb > tk.qb_cap || (lp + la + lb) > tk.qtot_cap) {
        return false;
    }

    // Step 0: home_depot -> fseq[0]
    const int home = tk.home_depot;
    const int f0 = pb.farm_nodes[fseq[0]];
    const int arr0 = t_start + pb.tau[home] + pb.TT[home * nn + f0];
    if (arr0 > pb.tw_b[f0]) return false;
    const int tm0 = std::max(arr0, pb.tw_a[f0]);
    const double dec0 = pb.DEC[home * nn + f0];
    const double rrL0 = pb.sc * dec0, rrM0 = pb.sc * dec0, rrR0 = pb.sc * dec0;
    const double rL0 = 100.0 * rrL0 * pb.GS_L[f0];
    const double rM0 = 100.0 * rrM0 * pb.GS_M[f0];
    const double rR0 = 100.0 * rrR0 * pb.GS_R[f0];
    if (pb.eval_eff(rL0, rM0, rR0) > eps + 1e-9) return false;

    std::array<std::array<DPState, MAX_DP_BUCKET>, MAX_W_PER_TRIP + 1> cur_bkt, nxt_bkt;
    std::array<int, MAX_W_PER_TRIP + 1> cur_sz{1, 0, 0}, nxt_sz{0, 0, 0};

    cur_bkt[0][0] = DPState{
        tk.fixed_fee + pb.CST[home * nn + f0],
        tm0,
        pb.S_L[f0] + (1.0 - pb.S_L[f0]) * rrL0,
        pb.S_M[f0] + (1.0 - pb.S_M[f0]) * rrM0,
        pb.S_R[f0] + (1.0 - pb.S_R[f0]) * rrR0,
        rL0, rM0, rR0,
        static_cast<uint8_t>(pb.high_flag[f0] ? 1 : 0),
        0,
        -1, -1, -1, -1
    };

    const int wlim = std::min(pb.w_max, MAX_W_PER_TRIP);

    for (int i = 0; i + 1 < L; ++i) {
        nxt_sz = {0, 0, 0};
        const int u = pb.farm_nodes[fseq[i]];
        const int v = pb.farm_nodes[fseq[i + 1]];
        const int zu = pb.zone[u], zv = pb.zone[v];
        const uint8_t cr_uv = (zu > 0 && zv > 0 && zu != zv) ? 1 : 0;
        const int tt_uv = pb.tau[u] + pb.TT[u * nn + v];
        const int cst_uv = pb.CST[u * nn + v];
        const double dec_uv = pb.DEC[u * nn + v];

        // Nearest available wash station for myopic ablation (use_wash_dp == false)
        int best_myopic_wi = -1;
        if (!use_wash_dp) {
            int best_wc = std::numeric_limits<int>::max();
            for (int wi = 0; wi < pb.n_active_ws; ++wi) {
                if (rem_ws[wi] <= 0) continue;
                int w = pb.active_ws[wi];
                int wc = pb.CST[u * nn + w] + pb.CST[w * nn + v];
                if (wc < best_wc) {
                    best_wc = wc;
                    best_myopic_wi = wi;
                }
            }
        }

        for (int nw = 0; nw <= wlim; ++nw) {
            for (int si = 0; si < cur_sz[nw]; ++si) {
                const DPState& st = cur_bkt[nw][si];

                // Option A: Direct u -> v
                bool direct_ok = false;
                if (st.cross + cr_uv <= pb.c_max_cross) {
                    int arr_v = st.tm + tt_uv;
                    if (arr_v <= pb.tw_b[v]) {
                        double rrL = st.rhoL * dec_uv, rrM = st.rhoM * dec_uv, rrR = st.rhoR * dec_uv;
                        double oL = std::max(st.omL, 100.0 * rrL * pb.GS_L[v]);
                        double oM = std::max(st.omM, 100.0 * rrM * pb.GS_M[v]);
                        double oR = std::max(st.omR, 100.0 * rrR * pb.GS_R[v]);
                        if (pb.eval_eff(oL, oM, oR) <= eps + 1e-9) {
                            direct_ok = true;
                            if (use_wash_dp || st.dirty == 0) {
                                DPState ns = st;
                                ns.cost += cst_uv;
                                ns.tm = std::max(arr_v, pb.tw_a[v]);
                                ns.rhoL = pb.S_L[v] + (1.0 - pb.S_L[v]) * rrL;
                                ns.rhoM = pb.S_M[v] + (1.0 - pb.S_M[v]) * rrM;
                                ns.rhoR = pb.S_R[v] + (1.0 - pb.S_R[v]) * rrR;
                                ns.omL = oL; ns.omM = oM; ns.omR = oR;
                                if (pb.high_flag[v]) ns.dirty = 1;
                                ns.cross = static_cast<uint8_t>(st.cross + cr_uv);
                                insert_dp_bucket(pb, nxt_bkt[nw], nxt_sz[nw], ns);
                            }
                        }
                    }
                }

                // Option B: Via active wash station u -> w -> v
                if (nw < wlim) {
                    int wi_begin = 0, wi_end = pb.n_active_ws;
                    if (!use_wash_dp) {
                        // Myopic ablation: only wash right after dirty farm or when direct fails, using nearest station
                        if ((st.dirty == 0 && direct_ok) || best_myopic_wi < 0) {
                            wi_begin = 0; wi_end = 0;
                        } else {
                            wi_begin = best_myopic_wi;
                            wi_end = best_myopic_wi + 1;
                        }
                    }
                    for (int wi = wi_begin; wi < wi_end; ++wi) {
                        int need = 1 + (st.w1 == wi ? 1 : 0);
                        if (rem_ws[wi] < need) continue;
                        int w = pb.active_ws[wi];
                        int zw = pb.zone[w];
                        uint8_t cr_w = static_cast<uint8_t>(
                            ((zu > 0 && zw > 0 && zu != zw) ? 1 : 0) +
                            ((zw > 0 && zv > 0 && zw != zv) ? 1 : 0)
                        );
                        if (st.cross + cr_w > pb.c_max_cross) continue;
                        int arr_w = st.tm + pb.tau[u] + pb.TT[u * nn + w];
                        if (arr_w > pb.tw_b[w]) continue;
                        int tm_w = std::max(arr_w, pb.tw_a[w]);
                        int arr_v = tm_w + pb.tau[w] + pb.TT[w * nn + v];
                        if (arr_v > pb.tw_b[v]) continue;

                        double dec_uw = pb.DEC[u * nn + w];
                        double dec_wv = pb.DEC[w * nn + v];
                        double rwL = st.rhoL * dec_uw * pb.dH_L * dec_wv;
                        double rwM = st.rhoM * dec_uw * pb.dH_M * dec_wv;
                        double rwR = st.rhoR * dec_uw * pb.dH_R * dec_wv;
                        double oL = std::max(st.omL, 100.0 * rwL * pb.GS_L[v]);
                        double oM = std::max(st.omM, 100.0 * rwM * pb.GS_M[v]);
                        double oR = std::max(st.omR, 100.0 * rwR * pb.GS_R[v]);
                        if (pb.eval_eff(oL, oM, oR) > eps + 1e-9) continue;

                        DPState ns = st;
                        ns.cost += pb.CST[u * nn + w] + pb.CST[w * nn + v];
                        ns.tm = std::max(arr_v, pb.tw_a[v]);
                        ns.rhoL = pb.S_L[v] + (1.0 - pb.S_L[v]) * rwL;
                        ns.rhoM = pb.S_M[v] + (1.0 - pb.S_M[v]) * rwM;
                        ns.rhoR = pb.S_R[v] + (1.0 - pb.S_R[v]) * rwR;
                        ns.omL = oL; ns.omM = oM; ns.omR = oR;
                        ns.dirty = static_cast<uint8_t>(pb.high_flag[v] ? 1 : 0);
                        ns.cross = static_cast<uint8_t>(st.cross + cr_w);
                        if (nw == 0) {
                            ns.w1 = static_cast<int16_t>(wi);
                            ns.g1 = static_cast<int16_t>(i);
                        } else {
                            ns.w2 = static_cast<int16_t>(wi);
                            ns.g2 = static_cast<int16_t>(i);
                        }
                        insert_dp_bucket(pb, nxt_bkt[nw + 1], nxt_sz[nw + 1], ns);
                    }
                }
            }
        }
        cur_bkt = nxt_bkt;
        cur_sz = nxt_sz;
        if (cur_sz[0] + cur_sz[1] + cur_sz[2] == 0) return false;
    }

    // Final step: u = fseq[L-1] -> home_depot
    const int u = pb.farm_nodes[fseq[L - 1]];
    const int zu = pb.zone[u], zh = pb.zone[home];
    const uint8_t cr_uh = (zu > 0 && zh > 0 && zu != zh) ? 1 : 0;

    bool found = false;
    int best_cost = std::numeric_limits<int>::max();
    double best_eff = 1e18;
    int best_tm = std::numeric_limits<int>::max();
    double best_oL = 0.0, best_oM = 0.0, best_oR = 0.0;
    int16_t bw1 = -1, bg1 = -1, bw2 = -1, bg2 = -1;
    int bnw = 0;

    int best_myopic_end_wi = -1;
    if (!use_wash_dp) {
        int best_wc = std::numeric_limits<int>::max();
        for (int wi = 0; wi < pb.n_active_ws; ++wi) {
            if (rem_ws[wi] <= 0) continue;
            int w = pb.active_ws[wi];
            int wc = pb.CST[u * nn + w] + pb.CST[w * nn + home];
            if (wc < best_wc) {
                best_wc = wc;
                best_myopic_end_wi = wi;
            }
        }
    }

    auto consider_close = [&](int c, double eff, int tm_end, double oL, double oM, double oR,
                              int nw_used, int16_t w1, int16_t g1, int16_t w2, int16_t g2) {
        if (!found || c < best_cost || (c == best_cost && (eff < best_eff - 1e-9 || (std::abs(eff - best_eff) <= 1e-9 && tm_end < best_tm)))) {
            found = true;
            best_cost = c;
            best_eff = eff;
            best_tm = tm_end;
            best_oL = oL; best_oM = oM; best_oR = oR;
            bnw = nw_used;
            bw1 = w1; bg1 = g1; bw2 = w2; bg2 = g2;
        }
    };

    for (int nw = 0; nw <= wlim; ++nw) {
        for (int si = 0; si < cur_sz[nw]; ++si) {
            const DPState& st = cur_bkt[nw][si];

            // Direct return (only if clean)
            bool direct_ok = false;
            if (st.dirty == 0 && st.cross + cr_uh <= pb.c_max_cross) {
                int tm_end = st.tm + pb.tau[u] + pb.TT[u * nn + home];
                if (tm_end <= pb.hor) {
                    double dec_uh = pb.DEC[u * nn + home];
                    double oL = std::max(st.omL, 100.0 * st.rhoL * dec_uh);
                    double oM = std::max(st.omM, 100.0 * st.rhoM * dec_uh);
                    double oR = std::max(st.omR, 100.0 * st.rhoR * dec_uh);
                    double eff = pb.eval_eff(oL, oM, oR);
                    if (eff <= eps + 1e-9) {
                        direct_ok = true;
                        consider_close(st.cost + pb.CST[u * nn + home], eff, tm_end, oL, oM, oR,
                                       nw, st.w1, st.g1, st.w2, st.g2);
                    }
                }
            }

            // Wash before return
            if (nw < wlim) {
                int wi_begin = 0, wi_end = pb.n_active_ws;
                if (!use_wash_dp) {
                    if ((st.dirty == 0 && direct_ok) || best_myopic_end_wi < 0) {
                        wi_begin = 0; wi_end = 0;
                    } else {
                        wi_begin = best_myopic_end_wi;
                        wi_end = best_myopic_end_wi + 1;
                    }
                }
                for (int wi = wi_begin; wi < wi_end; ++wi) {
                    int need = 1 + (st.w1 == wi ? 1 : 0);
                    if (rem_ws[wi] < need) continue;
                    int w = pb.active_ws[wi];
                    int zw = pb.zone[w];
                    uint8_t cr_w = static_cast<uint8_t>(
                        ((zu > 0 && zw > 0 && zu != zw) ? 1 : 0) +
                        ((zw > 0 && zh > 0 && zw != zh) ? 1 : 0)
                    );
                    if (st.cross + cr_w > pb.c_max_cross) continue;
                    int arr_w = st.tm + pb.tau[u] + pb.TT[u * nn + w];
                    if (arr_w > pb.tw_b[w]) continue;
                    int tm_w = std::max(arr_w, pb.tw_a[w]);
                    int tm_end = tm_w + pb.tau[w] + pb.TT[w * nn + home];
                    if (tm_end > pb.hor) continue;

                    double dec_uw = pb.DEC[u * nn + w];
                    double dec_wh = pb.DEC[w * nn + home];
                    double oL = std::max(st.omL, 100.0 * st.rhoL * dec_uw * pb.dH_L * dec_wh);
                    double oM = std::max(st.omM, 100.0 * st.rhoM * dec_uw * pb.dH_M * dec_wh);
                    double oR = std::max(st.omR, 100.0 * st.rhoR * dec_uw * pb.dH_R * dec_wh);
                    double eff = pb.eval_eff(oL, oM, oR);
                    if (eff > eps + 1e-9) continue;

                    int16_t w1 = st.w1, g1 = st.g1, w2 = st.w2, g2 = st.g2;
                    if (nw == 0) { w1 = static_cast<int16_t>(wi); g1 = static_cast<int16_t>(L - 1); }
                    else { w2 = static_cast<int16_t>(wi); g2 = static_cast<int16_t>(L - 1); }
                    consider_close(st.cost + pb.CST[u * nn + w] + pb.CST[w * nn + home], eff, tm_end,
                                   oL, oM, oR, nw + 1, w1, g1, w2, g2);
                }
            }
        }
    }

    if (!found) return false;
    if (out_trip != nullptr) {
        out_trip->feasible = true;
        out_trip->cost = best_cost;
        out_trip->t_start = t_start;
        out_trip->t_end = best_tm;
        out_trip->omL = best_oL;
        out_trip->omM = best_oM;
        out_trip->omR = best_oR;
        out_trip->eff_om = best_eff;
        out_trip->nw = bnw;
        out_trip->w_idx[0] = bw1;
        out_trip->w_idx[1] = bw2;
        out_trip->farms.assign(fseq, fseq + L);
        out_trip->path.clear();
        out_trip->path.reserve(L + bnw + 2);
        out_trip->path.push_back(home);
        for (int i = 0; i < L; ++i) {
            out_trip->path.push_back(pb.farm_nodes[fseq[i]]);
            if (bg1 == i && bw1 >= 0) out_trip->path.push_back(pb.active_ws[bw1]);
            if (bg2 == i && bw2 >= 0) out_trip->path.push_back(pb.active_ws[bw2]);
        }
        out_trip->path.push_back(home);
        int md = 0;
        for (size_t i = 0; i + 1 < out_trip->path.size(); ++i) {
            int a = out_trip->path[i], b = out_trip->path[i + 1];
            md += pb.tau[a] + pb.TT[a * nn + b];
        }
        out_trip->min_dur = md;
    }
    return true;
}

// =========================================================================================
// SKYLINE ROUTE POOL & FULL SOLUTION STRUCTURES
// =========================================================================================

using BitMask256 = std::array<uint64_t, 4>;

struct PoolKey {
    int home_depot;
    int vtype;
    BitMask256 fmask;
    bool operator==(const PoolKey& o) const noexcept {
        return home_depot == o.home_depot && vtype == o.vtype && fmask == o.fmask;
    }
};

struct PoolKeyHash {
    size_t operator()(const PoolKey& k) const noexcept {
        uint64_t h = static_cast<uint64_t>(k.home_depot * 31 + k.vtype);
        for (int i = 0; i < 4; ++i) {
            h ^= k.fmask[i] + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
        }
        return static_cast<size_t>(h);
    }
};

struct PoolRoute {
    int home_depot;
    int vtype;
    int allowed_small;
    int cost;
    int min_dur;
    int t_end_at_zero;
    double omL, omM, omR, eff_om;
    BitMask256 fmask;
    std::vector<int> farms;
    std::vector<int> path;
};

class SkylinePool {
public:
    explicit SkylinePool(const Problem& pb) : pb_(pb) {
        buckets_.reserve(4096);
    }

    void record_trip(const TruckSpec& tk, const DecodedTrip& tr) {
        if (!tr.feasible || tr.farms.empty()) return;
        // Re-evaluate trip departing at t_start = 0 so single-trip & SP-MILP pool attributes are canonical
        DecodedTrip tr0;
        if (!evaluate_explicit_path(pb_, tk, 0, tr.path, 1e9, tr0)) return;

        BitMask256 m{0, 0, 0, 0};
        for (int f : tr0.farms) {
            if (f < 256) m[f >> 6] |= (1ULL << (f & 63));
        }
        PoolKey key{tk.home_depot, tk.vtype, m};
        auto& vec = buckets_[key];
        for (const auto& ex : vec) {
            if (ex.cost <= tr0.cost && ex.t_end_at_zero <= tr0.t_end &&
                ex.eff_om <= tr0.eff_om + 1e-9 && ex.path == tr0.path) {
                return;
            }
            if (ex.cost <= tr0.cost && ex.t_end_at_zero <= tr0.t_end &&
                ex.omL <= tr0.omL + 1e-9 && ex.omM <= tr0.omM + 1e-9 && ex.omR <= tr0.omR + 1e-9) {
                // Check if identical wash stations used (if ex uses subset of washes, ex dominates)
                if (tr0.nw == 0 || ex.path == tr0.path) return;
            }
        }
        if (vec.size() >= 4) {
            // Replace only if strictly better cost or strictly better eff_om than worst in bucket
            int replace_idx = -1;
            for (int i = 0; i < static_cast<int>(vec.size()); ++i) {
                if (tr0.cost <= vec[i].cost && tr0.t_end <= vec[i].t_end_at_zero &&
                    tr0.eff_om <= vec[i].eff_om + 1e-9) {
                    replace_idx = i;
                    break;
                }
            }
            if (replace_idx < 0) {
                if (tr0.cost < vec[0].cost) replace_idx = 0;
                else if (tr0.eff_om < vec.back().eff_om - 1e-6) replace_idx = static_cast<int>(vec.size()) - 1;
            }
            if (replace_idx >= 0) {
                vec[replace_idx] = PoolRoute{
                    tk.home_depot, tk.vtype, tk.allowed_small,
                    tr0.cost, tr0.min_dur, tr0.t_end,
                    tr0.omL, tr0.omM, tr0.omR, tr0.eff_om,
                    m, tr0.farms, tr0.path
                };
            }
            return;
        }
        vec.push_back(PoolRoute{
            tk.home_depot, tk.vtype, tk.allowed_small,
            tr0.cost, tr0.min_dur, tr0.t_end,
            tr0.omL, tr0.omM, tr0.omR, tr0.eff_om,
            m, tr0.farms, tr0.path
        });
    }

    std::vector<PoolRoute> export_routes(size_t max_routes = 12000) const {
        std::vector<PoolRoute> all;
        all.reserve(buckets_.size() * 2);
        for (const auto& kv : buckets_) {
            for (const auto& r : kv.second) all.push_back(r);
        }
        std::sort(all.begin(), all.end(), [](const PoolRoute& a, const PoolRoute& b) {
            if (a.cost != b.cost) return a.cost < b.cost;
            return a.eff_om < b.eff_om;
        });
        if (all.size() > max_routes) all.resize(max_routes);
        return all;
    }

private:
    const Problem& pb_;
    std::unordered_map<PoolKey, std::vector<PoolRoute>, PoolKeyHash> buckets_;
};

struct Solution {
    std::vector<std::vector<DecodedTrip>> truck_trips; // size n_trucks
    std::vector<int> ws_used;                          // size n_active_ws
    std::vector<int> unassigned;                       // farm indices 0..n_farms-1
    int total_cost = 0;
    double omL = 0.0, omM = 0.0, omR = 0.0, eff_om = 0.0;

    void recompute_aggregates(const Problem& pb) {
        total_cost = 0;
        omL = omM = omR = 0.0;
        std::fill(ws_used.begin(), ws_used.end(), 0);
        for (int k = 0; k < pb.n_trucks; ++k) {
            for (const auto& tr : truck_trips[k]) {
                total_cost += tr.cost;
                omL = std::max(omL, tr.omL);
                omM = std::max(omM, tr.omM);
                omR = std::max(omR, tr.omR);
                for (int j = 0; j < tr.nw; ++j) {
                    if (tr.w_idx[j] >= 0) ++ws_used[tr.w_idx[j]];
                }
            }
        }
        eff_om = pb.eval_eff(omL, omM, omR);
    }

    inline int64_t penalized_obj() const noexcept {
        return static_cast<int64_t>(total_cost) +
               static_cast<int64_t>(unassigned.size()) * BIG_UNASSIGNED_PEN;
    }
};

class ParetoArchive {
public:
    void try_add(const Problem& pb, const Solution& s, SkylinePool& pool) {
        if (!s.unassigned.empty()) return;
        for (int k = 0; k < pb.n_trucks; ++k) {
            for (const auto& tr : s.truck_trips[k]) {
                pool.record_trip(pb.trucks[k], tr);
            }
        }
        for (const auto& ex : front_) {
            if (ex.total_cost <= s.total_cost && ex.eff_om <= s.eff_om + 1e-6) return;
        }
        std::vector<Solution> kept;
        kept.reserve(front_.size() + 1);
        for (auto& ex : front_) {
            if (!(s.total_cost <= ex.total_cost && s.eff_om <= ex.eff_om + 1e-6)) {
                kept.push_back(std::move(ex));
            }
        }
        kept.push_back(s);
        std::sort(kept.begin(), kept.end(), [](const Solution& a, const Solution& b) {
            if (a.total_cost != b.total_cost) return a.total_cost < b.total_cost;
            return a.eff_om < b.eff_om;
        });
        front_ = std::move(kept);
    }

    const std::vector<Solution>& front() const noexcept { return front_; }

private:
    std::vector<Solution> front_;
};

// =========================================================================================
// TRUCK CHAIN RE-DECODER & INSERTION / DESTROY / LOCAL SEARCH OPERATORS
// =========================================================================================

// Re-decode all trips on truck k from trip index `start_m` onward, given remaining ws slots BEFORE truck k's trips[start_m..end]
bool redecode_truck_from(
    const Problem& pb,
    int k,
    int start_m,
    const std::vector<std::vector<int>>& farm_seqs,
    double eps,
    const std::vector<int>& base_ws_used, // ws_used of all OTHER trucks + trips[0..start_m-1] of truck k
    bool use_wash_dp,
    uint64_t& dp_calls,
    std::vector<DecodedTrip>& out_trips
) {
    const TruckSpec& tk = pb.trucks[k];
    const int n_tr = static_cast<int>(farm_seqs.size());
    if (n_tr > tk.max_trips) return false;

    std::vector<int> rem_ws(pb.n_active_ws);
    for (int w = 0; w < pb.n_active_ws; ++w) {
        rem_ws[w] = pb.ws_cap - base_ws_used[w];
        if (rem_ws[w] < 0) return false;
    }

    int t_avail = (start_m == 0) ? 0 : (out_trips[start_m - 1].t_end + pb.t_reload);
    out_trips.resize(n_tr);
    for (int m = start_m; m < n_tr; ++m) {
        if (t_avail > pb.hor) return false;
        DecodedTrip dt;
        if (!decode_trip_dp(pb, tk, t_avail, farm_seqs[m].data(), static_cast<int>(farm_seqs[m].size()),
                            eps, rem_ws.data(), use_wash_dp, dp_calls, &dt)) {
            return false;
        }
        for (int j = 0; j < dt.nw; ++j) {
            if (dt.w_idx[j] >= 0) {
                --rem_ws[dt.w_idx[j]];
                if (rem_ws[dt.w_idx[j]] < 0) return false;
            }
        }
        t_avail = dt.t_end + pb.t_reload;
        out_trips[m] = std::move(dt);
    }
    return true;
}

struct InsertCand {
    bool ok = false;
    int delta_cost = std::numeric_limits<int>::max();
    double new_trip_eff = 1e18;
    int k = -1;
    int m = -1;
    int pos = -1;
    bool open_new_trip = false;
};

// Evaluate best insertion of farm `fi` onto truck `k`
InsertCand best_insertion_on_truck(
    const Problem& pb,
    const Solution& sol,
    int k,
    int fi,
    double eps,
    bool use_wash_dp,
    uint64_t& dp_calls
) {
    InsertCand best;
    const TruckSpec& tk = pb.trucks[k];
    const int fn = pb.farm_nodes[fi];
    if (pb.small_only[fn] && !tk.allowed_small) return best;

    const auto& cur_trips = sol.truck_trips[k];
    const int n_tr = static_cast<int>(cur_trips.size());
    int old_truck_cost = 0;
    for (const auto& t : cur_trips) old_truck_cost += t.cost;

    // Base ws_used excluding truck k
    std::vector<int> base_ws = sol.ws_used;
    for (const auto& t : cur_trips) {
        for (int j = 0; j < t.nw; ++j) if (t.w_idx[j] >= 0) --base_ws[t.w_idx[j]];
    }

    std::vector<std::vector<int>> seqs(n_tr);
    for (int m = 0; m < n_tr; ++m) seqs[m] = cur_trips[m].farms;

    std::vector<int> prefix_ws = base_ws;
    std::vector<DecodedTrip> trial_trips = cur_trips;

    // 1. Insert into existing trip m at position pos
    for (int m = 0; m < n_tr; ++m) {
        // Quick load check on trip m
        int lp = pb.qp[fn], la = pb.qa[fn], lb = pb.qb[fn];
        for (int ef : seqs[m]) {
            int efn = pb.farm_nodes[ef];
            lp += pb.qp[efn]; la += pb.qa[efn]; lb += pb.qb[efn];
        }
        if (lp <= tk.qp_cap && la <= tk.qa_cap && lb <= tk.qb_cap && (lp + la + lb) <= tk.qtot_cap) {
            const int L = static_cast<int>(seqs[m].size());
            for (int pos = 0; pos <= L; ++pos) {
                seqs[m].insert(seqs[m].begin() + pos, fi);
                trial_trips.resize(n_tr);
                for (int p = 0; p < m; ++p) trial_trips[p] = cur_trips[p];
                if (redecode_truck_from(pb, k, m, seqs, eps, prefix_ws, use_wash_dp, dp_calls, trial_trips)) {
                    int new_c = 0;
                    double pk_eff = 0.0;
                    for (const auto& t : trial_trips) {
                        new_c += t.cost;
                        pk_eff = std::max(pk_eff, t.eff_om);
                    }
                    int dc = new_c - old_truck_cost;
                    if (!best.ok || dc < best.delta_cost || (dc == best.delta_cost && pk_eff < best.new_trip_eff)) {
                        best = InsertCand{true, dc, pk_eff, k, m, pos, false};
                    }
                }
                seqs[m].erase(seqs[m].begin() + pos);
            }
        }
        for (int j = 0; j < cur_trips[m].nw; ++j) {
            if (cur_trips[m].w_idx[j] >= 0) ++prefix_ws[cur_trips[m].w_idx[j]];
        }
    }

    // 2. Append a brand-new trip at end of truck k (if < max_trips)
    if (n_tr < tk.max_trips) {
        seqs.push_back({fi});
        trial_trips = cur_trips;
        if (redecode_truck_from(pb, k, n_tr, seqs, eps, prefix_ws, use_wash_dp, dp_calls, trial_trips)) {
            int new_c = 0;
            for (const auto& t : trial_trips) new_c += t.cost;
            int dc = new_c - old_truck_cost;
            double pk_eff = trial_trips.back().eff_om;
            if (!best.ok || dc < best.delta_cost || (dc == best.delta_cost && pk_eff < best.new_trip_eff)) {
                best = InsertCand{true, dc, pk_eff, k, n_tr, 0, true};
            }
        }
    }
    return best;
}

void apply_insertion(
    const Problem& pb,
    Solution& sol,
    int fi,
    const InsertCand& ic,
    double eps,
    bool use_wash_dp,
    uint64_t& dp_calls
) {
    int k = ic.k;
    auto& cur_trips = sol.truck_trips[k];
    std::vector<int> base_ws = sol.ws_used;
    for (int m = ic.m; m < static_cast<int>(cur_trips.size()); ++m) {
        for (int j = 0; j < cur_trips[m].nw; ++j) {
            if (cur_trips[m].w_idx[j] >= 0) --base_ws[cur_trips[m].w_idx[j]];
        }
    }
    std::vector<std::vector<int>> seqs(cur_trips.size());
    for (size_t m = 0; m < cur_trips.size(); ++m) seqs[m] = cur_trips[m].farms;
    if (ic.open_new_trip) {
        seqs.push_back({fi});
    } else {
        seqs[ic.m].insert(seqs[ic.m].begin() + ic.pos, fi);
    }
    bool ok = redecode_truck_from(pb, k, ic.m, seqs, eps, base_ws, use_wash_dp, dp_calls, cur_trips);
    if (!ok) {
        sol.unassigned.push_back(fi);
    }
    sol.recompute_aggregates(pb);
}

// Regret-k / Greedy repair over sol.unassigned
void repair_solution(
    const Problem& pb,
    Solution& sol,
    int repair_op, // 0: greedy best cost, 1: regret-2 biosecure, 2: regret-3 tight-TW priority
    double eps,
    bool use_wash_dp,
    std::mt19937_64& rng,
    uint64_t& dp_calls
) {
    std::vector<int> pool = std::move(sol.unassigned);
    sol.unassigned.clear();
    if (pool.empty()) return;

    if (repair_op == 2) {
        std::sort(pool.begin(), pool.end(), [&](int a, int b) {
            int na = pb.farm_nodes[a], nb = pb.farm_nodes[b];
            if (pb.small_only[na] != pb.small_only[nb]) return pb.small_only[na] > pb.small_only[nb];
            int span_a = pb.tw_b[na] - pb.tw_a[na], span_b = pb.tw_b[nb] - pb.tw_a[nb];
            if (span_a != span_b) return span_a < span_b;
            return pb.high_flag[na] > pb.high_flag[nb];
        });
    } else {
        std::shuffle(pool.begin(), pool.end(), rng);
    }

    const int M = static_cast<int>(pool.size());
    const int K = pb.n_trucks;
    std::vector<uint8_t> alive(M, 1);
    int rem_cnt = M;

    std::vector<uint8_t> truck_active(K, 0);
    std::vector<int> active_list;
    active_list.reserve(K);
    std::vector<std::vector<InsertCand>> cache(M, std::vector<InsertCand>(K));

    auto update_active_trucks = [&](bool full_recompute) {
        std::vector<uint8_t> next_active(K, 0);
        std::vector<std::pair<int, int>> seen_empty;
        active_list.clear();
        for (int k = 0; k < K; ++k) {
            if (!sol.truck_trips[k].empty()) {
                next_active[k] = 1;
                active_list.push_back(k);
            } else {
                std::pair<int, int> ck{pb.trucks[k].home_depot, pb.trucks[k].vtype};
                if (std::find(seen_empty.begin(), seen_empty.end(), ck) == seen_empty.end()) {
                    seen_empty.push_back(ck);
                    next_active[k] = 1;
                    active_list.push_back(k);
                }
            }
        }
        for (int k : active_list) {
            if (full_recompute || !truck_active[k]) {
                for (int u = 0; u < M; ++u) {
                    if (alive[u]) {
                        cache[u][k] = best_insertion_on_truck(pb, sol, k, pool[u], eps, use_wash_dp, dp_calls);
                    }
                }
            }
        }
        truck_active = std::move(next_active);
    };

    update_active_trucks(true);

    while (rem_cnt > 0) {
        const int max_scan = (repair_op == 2) ? 16 : M;
        int scanned = 0;
        int first_alive = -1;
        int pick_u = -1;
        InsertCand pick_cand;
        double best_score = -1e18;

        for (int u = 0; u < M && scanned < max_scan; ++u) {
            if (!alive[u]) continue;
            if (first_alive < 0) first_alive = u;
            ++scanned;

            int fi = pool[u];
            int c1 = std::numeric_limits<int>::max();
            int c2 = std::numeric_limits<int>::max();
            int c3 = std::numeric_limits<int>::max();
            InsertCand best_fi;

            for (int k : active_list) {
                const InsertCand& ic = cache[u][k];
                if (!ic.ok) continue;
                if (ic.delta_cost < c1 || (ic.delta_cost == c1 && ic.new_trip_eff < best_fi.new_trip_eff)) {
                    c3 = c2;
                    c2 = c1;
                    c1 = ic.delta_cost;
                    best_fi = ic;
                } else if (ic.delta_cost < c2) {
                    c3 = c2;
                    c2 = ic.delta_cost;
                } else if (ic.delta_cost < c3) {
                    c3 = ic.delta_cost;
                }
            }

            if (!best_fi.ok) continue;

            double score = 0.0;
            int fn = pb.farm_nodes[fi];
            double bonus = (pb.small_only[fn] ? 250.0 : 0.0) + (pb.high_flag[fn] ? 40.0 : 0.0);
            if (repair_op == 0) {
                score = -static_cast<double>(c1) + bonus - 0.02 * best_fi.new_trip_eff;
            } else if (repair_op == 1) {
                double reg2 = (c2 < std::numeric_limits<int>::max() / 2) ? static_cast<double>(c2 - c1) : 1200.0;
                score = reg2 - 0.35 * static_cast<double>(c1) + bonus - 0.05 * best_fi.new_trip_eff;
            } else {
                double reg3 = ((c2 < std::numeric_limits<int>::max() / 2) ? static_cast<double>(c2 - c1) : 900.0) +
                              ((c3 < std::numeric_limits<int>::max() / 2) ? 0.5 * static_cast<double>(c3 - c1) : 450.0);
                score = reg3 - 0.25 * static_cast<double>(c1) + bonus * 2.0;
            }

            if (pick_u < 0 || score > best_score) {
                best_score = score;
                pick_u = u;
                pick_cand = best_fi;
            }
        }

        if (pick_u < 0) {
            sol.unassigned.push_back(pool[first_alive]);
            alive[first_alive] = 0;
            --rem_cnt;
        } else {
            alive[pick_u] = 0;
            --rem_cnt;
            std::vector<int> prev_ws = sol.ws_used;
            apply_insertion(pb, sol, pool[pick_u], pick_cand, eps, use_wash_dp, dp_calls);
            if (rem_cnt == 0) break;

            bool ws_tight_changed = false;
            for (int w = 0; w < pb.n_active_ws; ++w) {
                int r_old = pb.ws_cap - prev_ws[w];
                int r_new = pb.ws_cap - sol.ws_used[w];
                if (r_old != r_new && (r_old < 2 || r_new < 2)) {
                    ws_tight_changed = true;
                    break;
                }
            }
            if (ws_tight_changed) {
                update_active_trucks(true);
            } else {
                int ck_mod = pick_cand.k;
                for (int u = 0; u < M; ++u) {
                    if (alive[u]) {
                        cache[u][ck_mod] = best_insertion_on_truck(pb, sol, ck_mod, pool[u], eps, use_wash_dp, dp_calls);
                    }
                }
                update_active_trucks(false);
            }
        }
    }
}

// Helper: remove a set of marked farms (size n_farms bool vector) from `sol` and redecode affected trucks
bool remove_marked_farms(
    const Problem& pb,
    Solution& sol,
    const std::vector<uint8_t>& remove_flag,
    double eps,
    bool use_wash_dp,
    uint64_t& dp_calls
) {
    Solution backup = sol;
    for (int f = 0; f < pb.n_farms; ++f) {
        if (remove_flag[f]) {
            if (std::find(sol.unassigned.begin(), sol.unassigned.end(), f) == sol.unassigned.end()) {
                sol.unassigned.push_back(f);
            }
        }
    }

    for (int k = 0; k < pb.n_trucks; ++k) {
        bool touched = false;
        for (const auto& tr : sol.truck_trips[k]) {
            for (int f : tr.farms) if (remove_flag[f]) { touched = true; break; }
            if (touched) break;
        }
        if (!touched) continue;

        std::vector<int> base_ws = sol.ws_used;
        for (const auto& tr : sol.truck_trips[k]) {
            for (int j = 0; j < tr.nw; ++j) if (tr.w_idx[j] >= 0) --base_ws[tr.w_idx[j]];
        }

        std::vector<std::vector<int>> new_seqs;
        for (const auto& tr : sol.truck_trips[k]) {
            std::vector<int> nf;
            for (int f : tr.farms) if (!remove_flag[f]) nf.push_back(f);
            if (!nf.empty()) new_seqs.push_back(std::move(nf));
        }
        std::vector<DecodedTrip> new_trips;
        if (!new_seqs.empty()) {
            if (!redecode_truck_from(pb, k, 0, new_seqs, eps, base_ws, use_wash_dp, dp_calls, new_trips)) {
                // Rare case: removing a farm shifted arrival earlier or broke something -> strip entire truck k to unassigned!
                for (const auto& seq : new_seqs) {
                    for (int f : seq) sol.unassigned.push_back(f);
                }
                new_trips.clear();
            }
        }
        sol.truck_trips[k] = std::move(new_trips);
        sol.recompute_aggregates(pb);
    }
    return true;
}

void destroy_solution(
    const Problem& pb,
    Solution& sol,
    int destroy_op, // 0: PeakOmega, 1: DirtyChainShaw, 2: WashDecongest, 3: WorstCost, 4: RouteElim/Random
    int q_remove,
    double eps,
    bool use_wash_dp,
    std::mt19937_64& rng,
    uint64_t& dp_calls
) {
    std::vector<uint8_t> rem(pb.n_farms, 0);
    int picked = 0;

    if (destroy_op == 0) {
        // D1: Regime-Adaptive Biosecurity Bottleneck / Redundant-Wash Removal
        struct TripRef { double prio; int k; int m; };
        std::vector<TripRef> trefs;
        const bool risk_binding = (sol.eff_om >= 0.80 * eps);
        for (int k = 0; k < pb.n_trucks; ++k) {
            for (int m = 0; m < static_cast<int>(sol.truck_trips[k].size()); ++m) {
                const auto& tr = sol.truck_trips[k][m];
                double sc_p = risk_binding
                    ? tr.eff_om
                    : (static_cast<double>(tr.cost) / std::max<size_t>(1, tr.farms.size()) + 45.0 * tr.nw);
                trefs.push_back({sc_p, k, m});
            }
        }
        std::sort(trefs.begin(), trefs.end(), [](const TripRef& a, const TripRef& b) { return a.prio > b.prio; });
        for (const auto& trf : trefs) {
            if (picked >= q_remove) break;
            const auto& fvec = sol.truck_trips[trf.k][trf.m].farms;
            for (int f : fvec) {
                if (!rem[f]) {
                    rem[f] = 1;
                    if (++picked >= q_remove) break;
                }
            }
        }
    } else if (destroy_op == 1) {
        // D2: Biosecurity-Aware Shaw Removal
        std::uniform_int_distribution<int> ufarm(0, pb.n_farms - 1);
        int seed_f = ufarm(rng);
        rem[seed_f] = 1;
        picked = 1;
        int sn = pb.farm_nodes[seed_f];
        std::vector<std::pair<double, int>> rel;
        rel.reserve(pb.n_farms);
        for (int f = 0; f < pb.n_farms; ++f) {
            if (f == seed_f) continue;
            int fn = pb.farm_nodes[f];
            double dist_score = static_cast<double>(pb.CST[sn * pb.nn + fn]);
            double tw_diff = 0.25 * std::abs(pb.tw_a[sn] - pb.tw_a[fn]);
            double tier_pen = (pb.high_flag[sn] == pb.high_flag[fn]) ? 0.0 : 45.0;
            double zone_pen = (pb.zone[sn] == pb.zone[fn]) ? 0.0 : 30.0;
            rel.push_back({dist_score + tw_diff + tier_pen + zone_pen, f});
        }
        std::sort(rel.begin(), rel.end());
        std::uniform_real_distribution<double> u01(0.0, 1.0);
        while (picked < q_remove && !rel.empty()) {
            double r = std::pow(u01(rng), 3.0);
            int idx = std::min<int>(static_cast<int>(r * rel.size()), static_cast<int>(rel.size()) - 1);
            rem[rel[idx].second] = 1;
            rel.erase(rel.begin() + idx);
            ++picked;
        }
    } else if (destroy_op == 2) {
        // D3: Wash-Slot Congestion Decongestor
        std::vector<int> congested_ws;
        for (int wi = 0; wi < pb.n_active_ws; ++wi) {
            if (sol.ws_used[wi] >= pb.ws_cap - 1) congested_ws.push_back(wi);
        }
        if (!congested_ws.empty()) {
            std::shuffle(congested_ws.begin(), congested_ws.end(), rng);
            for (int cwi : congested_ws) {
                for (int k = 0; k < pb.n_trucks && picked < q_remove; ++k) {
                    for (const auto& tr : sol.truck_trips[k]) {
                        if (tr.w_idx[0] == cwi || tr.w_idx[1] == cwi) {
                            for (int f : tr.farms) {
                                if (!rem[f]) {
                                    rem[f] = 1;
                                    if (++picked >= q_remove) break;
                                }
                            }
                        }
                        if (picked >= q_remove) break;
                    }
                }
            }
        }
    } else if (destroy_op == 3) {
        // D4: Worst-Cost / Outsourced-Fee Savings Removal
        std::vector<std::pair<double, int>> savings;
        savings.reserve(pb.n_farms);
        for (int k = 0; k < pb.n_trucks; ++k) {
            const double fee_share = static_cast<double>(pb.trucks[k].fixed_fee);
            for (const auto& tr : sol.truck_trips[k]) {
                const int L = static_cast<int>(tr.farms.size());
                for (int i = 0; i < L; ++i) {
                    int f = tr.farms[i];
                    int fn = pb.farm_nodes[f];
                    int prev_n = (i == 0) ? pb.trucks[k].home_depot : pb.farm_nodes[tr.farms[i - 1]];
                    int next_n = (i + 1 == L) ? pb.trucks[k].home_depot : pb.farm_nodes[tr.farms[i + 1]];
                    double detour = pb.CST[prev_n * pb.nn + fn] + pb.CST[fn * pb.nn + next_n] - pb.CST[prev_n * pb.nn + next_n];
                    savings.push_back({detour + fee_share / std::max(1, L), f});
                }
            }
        }
        std::sort(savings.begin(), savings.end(), [](const auto& a, const auto& b) { return a.first > b.first; });
        std::uniform_real_distribution<double> u01(0.0, 1.0);
        while (picked < q_remove && !savings.empty()) {
            double r = std::pow(u01(rng), 2.5);
            int idx = std::min<int>(static_cast<int>(r * savings.size()), static_cast<int>(savings.size()) - 1);
            rem[savings[idx].second] = 1;
            savings.erase(savings.begin() + idx);
            ++picked;
        }
    } else {
        // D5: Whole-Trip Elimination (prioritizing Outsourced / sparse trips) + Random fill
        std::vector<std::pair<double, std::pair<int, int>>> trip_list;
        for (int k = 0; k < pb.n_trucks; ++k) {
            for (int m = 0; m < static_cast<int>(sol.truck_trips[k].size()); ++m) {
                double prio = static_cast<double>(pb.trucks[k].fixed_fee * 10) -
                              100.0 * static_cast<double>(sol.truck_trips[k][m].farms.size());
                trip_list.push_back({prio, {k, m}});
            }
        }
        if (!trip_list.empty()) {
            std::sort(trip_list.begin(), trip_list.end(), [](const auto& a, const auto& b) { return a.first > b.first; });
            std::uniform_int_distribution<int> utop(0, std::min<int>(3, static_cast<int>(trip_list.size()) - 1));
            auto [tk, tm] = trip_list[utop(rng)].second;
            for (int f : sol.truck_trips[tk][tm].farms) {
                if (!rem[f]) {
                    rem[f] = 1;
                    ++picked;
                }
            }
        }
    }

    // Top up randomly if picked < q_remove
    if (picked < q_remove) {
        std::vector<int> avail;
        for (int f = 0; f < pb.n_farms; ++f) if (!rem[f]) avail.push_back(f);
        std::shuffle(avail.begin(), avail.end(), rng);
        for (int f : avail) {
            rem[f] = 1;
            if (++picked >= q_remove) break;
        }
    }

    remove_marked_farms(pb, sol, rem, eps, use_wash_dp, dp_calls);
}

// Fast intra-trip 2-opt & inter-trip Relocate local search on feasible incumbent
void intensify_local_search(
    const Problem& pb,
    Solution& sol,
    double eps,
    bool use_wash_dp,
    uint64_t& dp_calls,
    ParetoArchive& archive,
    SkylinePool& pool
) {
    if (!sol.unassigned.empty()) return;

    // 1. Intra-trip 2-opt & Relocate
    for (int k = 0; k < pb.n_trucks; ++k) {
        auto& ctrips = sol.truck_trips[k];
        if (ctrips.empty()) continue;
        std::vector<int> base_ws = sol.ws_used;
        for (const auto& t : ctrips) {
            for (int j = 0; j < t.nw; ++j) if (t.w_idx[j] >= 0) --base_ws[t.w_idx[j]];
        }
        std::vector<std::vector<int>> seqs(ctrips.size());
        for (size_t m = 0; m < ctrips.size(); ++m) seqs[m] = ctrips[m].farms;

        for (size_t m = 0; m < ctrips.size(); ++m) {
            const int L = static_cast<int>(seqs[m].size());
            if (L < 2) continue;
            bool improved = true;
            while (improved) {
                improved = false;
                int cur_c = 0;
                for (const auto& t : ctrips) cur_c += t.cost;
                for (int i = 0; i < L - 1 && !improved; ++i) {
                    for (int j = i + 1; j < L && !improved; ++j) {
                        std::reverse(seqs[m].begin() + i, seqs[m].begin() + j + 1);
                        std::vector<DecodedTrip> trial = ctrips;
                        std::vector<int> pws = base_ws;
                        for (size_t p = 0; p < m; ++p) {
                            for (int wj = 0; wj < ctrips[p].nw; ++wj) if (ctrips[p].w_idx[wj] >= 0) ++pws[ctrips[p].w_idx[wj]];
                        }
                        if (redecode_truck_from(pb, k, static_cast<int>(m), seqs, eps, pws, use_wash_dp, dp_calls, trial)) {
                            int nc = 0;
                            for (const auto& t : trial) nc += t.cost;
                            if (nc < cur_c) {
                                ctrips = std::move(trial);
                                sol.recompute_aggregates(pb);
                                archive.try_add(pb, sol, pool);
                                improved = true;
                                break;
                            }
                        }
                        std::reverse(seqs[m].begin() + i, seqs[m].begin() + j + 1);
                    }
                }
            }
        }
    }

    // 2. Granular Single-pass Inter-trip Relocate (prioritizing Outsourced & high-detour farms)
    for (int k1 = pb.n_trucks - 1; k1 >= 0; --k1) {
        if (sol.truck_trips[k1].empty()) continue;
        const int fee1 = pb.trucks[k1].fixed_fee;
        for (int m1 = static_cast<int>(sol.truck_trips[k1].size()) - 1; m1 >= 0; --m1) {
            if (m1 >= static_cast<int>(sol.truck_trips[k1].size())) continue;
            std::vector<int> fcopy = sol.truck_trips[k1][m1].farms;
            const int L1 = static_cast<int>(fcopy.size());
            for (int idx1 = 0; idx1 < L1; ++idx1) {
                int fi = fcopy[idx1];
                int fn = pb.farm_nodes[fi];
                int prv = (idx1 == 0) ? pb.trucks[k1].home_depot : pb.farm_nodes[fcopy[idx1 - 1]];
                int nxt_n = (idx1 + 1 == L1) ? pb.trucks[k1].home_depot : pb.farm_nodes[fcopy[idx1 + 1]];
                int approx_gain = pb.CST[prv * pb.nn + fn] + pb.CST[fn * pb.nn + nxt_n] - pb.CST[prv * pb.nn + nxt_n]
                                  + ((L1 == 1) ? fee1 : 0);
                if (pb.n_farms >= 25 && approx_gain <= 6 && fee1 == 0) continue;

                Solution cand = sol;
                std::vector<uint8_t> rem(pb.n_farms, 0);
                rem[fi] = 1;
                remove_marked_farms(pb, cand, rem, eps, use_wash_dp, dp_calls);
                if (cand.unassigned.size() != 1) continue;
                int saved_cost = sol.total_cost - cand.total_cost;
                if (saved_cost <= 0) continue;
                cand.unassigned.clear();

                InsertCand best_ic;
                for (int k2 = 0; k2 < pb.n_trucks; ++k2) {
                    if (k2 == k1 && cand.truck_trips[k2].empty() && fee1 == pb.trucks[k2].fixed_fee) continue;
                    if (cand.truck_trips[k2].empty()) {
                        if (pb.trucks[k2].fixed_fee >= fee1 && L1 > 1) continue;
                        if (k2 > 0 && cand.truck_trips[k2 - 1].empty() &&
                            pb.trucks[k2].home_depot == pb.trucks[k2 - 1].home_depot &&
                            pb.trucks[k2].vtype == pb.trucks[k2 - 1].vtype) {
                            continue;
                        }
                    } else if (pb.n_farms >= 30) {
                        // Granular spatial filter on n>=30 instances: require at least one farm on k2 within saved_cost + 45
                        bool close_enough = false;
                        for (const auto& t2 : cand.truck_trips[k2]) {
                            for (int ef : t2.farms) {
                                if (pb.CST[fn * pb.nn + pb.farm_nodes[ef]] <= saved_cost + 45) {
                                    close_enough = true;
                                    break;
                                }
                            }
                            if (close_enough) break;
                        }
                        if (!close_enough) continue;
                    }
                    InsertCand ic = best_insertion_on_truck(pb, cand, k2, fi, eps, use_wash_dp, dp_calls);
                    if (ic.ok && ic.delta_cost < saved_cost && (!best_ic.ok || ic.delta_cost < best_ic.delta_cost)) {
                        best_ic = ic;
                    }
                }
                if (best_ic.ok && cand.total_cost + best_ic.delta_cost < sol.total_cost) {
                    apply_insertion(pb, cand, fi, best_ic, eps, use_wash_dp, dp_calls);
                    if (cand.unassigned.empty() && cand.total_cost < sol.total_cost) {
                        sol = std::move(cand);
                        archive.try_add(pb, sol, pool);
                        break; // trip m1 modified; move to next trip cleanly
                    }
                }
            }
        }
    }
}

// Re-validate and transition an incumbent solution `src` to a tighter `new_eps` cap:
// Any trip violating `new_eps` (or unable to redecode under `new_eps`) has its farms moved to `unassigned` for targeted repair!
Solution project_solution_to_eps(
    const Problem& pb,
    const Solution& src,
    double new_eps,
    bool use_wash_dp,
    uint64_t& dp_calls
) {
    Solution dst;
    dst.truck_trips.resize(pb.n_trucks);
    dst.ws_used.assign(pb.n_active_ws, 0);
    dst.unassigned = src.unassigned;

    for (int k = 0; k < pb.n_trucks; ++k) {
        std::vector<std::vector<int>> kept_seqs;
        for (const auto& tr : src.truck_trips[k]) {
            kept_seqs.push_back(tr.farms);
            std::vector<DecodedTrip> trial;
            if (redecode_truck_from(pb, k, 0, kept_seqs, new_eps, dst.ws_used, use_wash_dp, dp_calls, trial)) {
                dst.truck_trips[k] = std::move(trial);
            } else {
                kept_seqs.pop_back();
                for (int f : tr.farms) dst.unassigned.push_back(f);
            }
        }
        for (const auto& tr : dst.truck_trips[k]) {
            for (int j = 0; j < tr.nw; ++j) if (tr.w_idx[j] >= 0) ++dst.ws_used[tr.w_idx[j]];
        }
    }
    dst.recompute_aggregates(pb);
    return dst;
}

} // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    Problem pb;
    int mode = 0; // -1: bench_eval, 0: full BA-ALNS
    int seed = 42;
    int iters_per_eps = 400;
    int use_wash_dp_int = 1;
    int use_peak_destroy_int = 1;
    int emit_pool_int = 1;
    int n_eps = 0;

    if (!(std::cin >> mode >> pb.nn >> pb.n_farms >> pb.n_active_ws >> pb.n_trucks
                   >> pb.hor >> pb.ws_cap >> pb.w_max >> pb.c_max_cross >> pb.t_reload
                   >> pb.fuzzy_mode >> pb.alpha >> pb.dL >> pb.dR >> pb.beta
                   >> seed >> iters_per_eps >> use_wash_dp_int >> use_peak_destroy_int >> emit_pool_int >> n_eps)) {
        return 0;
    }

    std::vector<double> eps_grid(n_eps);
    for (int i = 0; i < n_eps; ++i) std::cin >> eps_grid[i];

    pb.active_ws.resize(pb.n_active_ws);
    pb.node_to_ws_idx.assign(pb.nn, -1);
    for (int i = 0; i < pb.n_active_ws; ++i) {
        std::cin >> pb.active_ws[i];
        pb.node_to_ws_idx[pb.active_ws[i]] = i;
    }

    pb.farm_nodes.resize(pb.n_farms);
    pb.node_to_farm.assign(pb.nn, -1);
    for (int i = 0; i < pb.n_farms; ++i) {
        std::cin >> pb.farm_nodes[i];
        pb.node_to_farm[pb.farm_nodes[i]] = i;
    }

    pb.qp.resize(pb.nn); pb.qa.resize(pb.nn); pb.qb.resize(pb.nn);
    pb.tw_a.resize(pb.nn); pb.tw_b.resize(pb.nn); pb.tau.resize(pb.nn);
    pb.zone.resize(pb.nn); pb.small_only.resize(pb.nn); pb.high_flag.resize(pb.nn);
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.qp[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.qa[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.qb[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.tw_a[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.tw_b[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.tau[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.zone[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.small_only[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.high_flag[i];

    pb.trucks.resize(pb.n_trucks);
    for (int k = 0; k < pb.n_trucks; ++k) {
        auto& tk = pb.trucks[k];
        std::cin >> tk.id >> tk.home_depot >> tk.vtype
                 >> tk.qp_cap >> tk.qa_cap >> tk.qb_cap >> tk.qtot_cap
                 >> tk.allowed_small >> tk.fixed_fee >> tk.max_trips;
    }

    const int n2 = pb.nn * pb.nn;
    pb.CST.resize(n2); pb.TT.resize(n2); pb.DEC.resize(n2);
    for (int i = 0; i < n2; ++i) std::cin >> pb.CST[i];
    for (int i = 0; i < n2; ++i) std::cin >> pb.TT[i];
    for (int i = 0; i < n2; ++i) std::cin >> pb.DEC[i];

    pb.S_L.resize(pb.nn); pb.S_M.resize(pb.nn); pb.S_R.resize(pb.nn);
    pb.GS_L.resize(pb.nn); pb.GS_M.resize(pb.nn); pb.GS_R.resize(pb.nn);
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.S_L[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.S_M[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.S_R[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.GS_L[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.GS_M[i];
    for (int i = 0; i < pb.nn; ++i) std::cin >> pb.GS_R[i];
    std::cin >> pb.sc >> pb.dH_L >> pb.dH_M >> pb.dH_R;

    // -------------------------------------------------------------------------------------
    // MODE -1: LOOP 1 GATE 1 EXACT PARITY & THROUGHPUT MICROBENCHMARK
    // -------------------------------------------------------------------------------------
    if (mode == -1) {
        int n_queries = 0, n_bench_reps = 250000;
        std::cin >> n_queries >> n_bench_reps;
        std::vector<int> rem_ws(pb.n_active_ws, pb.ws_cap);
        uint64_t dp_calls = 0;
        std::vector<std::pair<int, std::vector<int>>> bench_seqs;

        std::cout << std::fixed << std::setprecision(10);
        for (int q = 0; q < n_queries; ++q) {
            int qtype = 0, tk_idx = 0, t_st = 0, len = 0;
            double q_eps = 100.0;
            std::cin >> qtype >> tk_idx >> t_st >> q_eps >> len;
            std::vector<int> seq(len);
            for (int i = 0; i < len; ++i) std::cin >> seq[i];
            DecodedTrip dt;
            bool ok = false;
            if (qtype == 0) {
                ok = evaluate_explicit_path(pb, pb.trucks[tk_idx], t_st, seq, q_eps, dt);
            } else {
                ok = decode_trip_dp(pb, pb.trucks[tk_idx], t_st, seq.data(), len, q_eps,
                                    rem_ws.data(), use_wash_dp_int != 0, dp_calls, &dt);
                bench_seqs.push_back({tk_idx, seq});
            }
            std::cout << "EVAL " << q << " " << (ok ? 1 : 0) << " "
                      << dt.cost << " " << dt.omL << " " << dt.omM << " " << dt.omR << " "
                      << dt.eff_om << " " << dt.t_end << " " << dt.path.size();
            for (int nd : dt.path) std::cout << " " << nd;
            std::cout << "\n";
        }

        if (bench_seqs.empty()) {
            bench_seqs.push_back({0, {0, std::min(1, pb.n_farms - 1), std::min(2, pb.n_farms - 1)}});
        }
        dp_calls = 0;
        const double bench_eps = eps_grid.empty() ? 50.0 : eps_grid[0];
        const auto tb0 = Clock::now();
        volatile int sink = 0;
        DecodedTrip tmp;
        for (int r = 0; r < n_bench_reps; ++r) {
            const auto& item = bench_seqs[r % bench_seqs.size()];
            bool ok = decode_trip_dp(pb, pb.trucks[item.first], 0, item.second.data(),
                                     static_cast<int>(item.second.size()), bench_eps,
                                     rem_ws.data(), true, dp_calls, nullptr);
            sink += ok ? 1 : 0;
        }
        const double ms = std::chrono::duration<double, std::milli>(Clock::now() - tb0).count();
        const double rps = (ms > 0.0) ? (static_cast<double>(n_bench_reps) * 1000.0 / ms) : 0.0;
        std::cout << "BENCH " << n_bench_reps << " " << std::setprecision(3) << ms << " "
                  << std::setprecision(1) << rps << " " << sink << "\n";
        return 0;
    }

    // -------------------------------------------------------------------------------------
    // MODE 0: FULL BIOSECURITY-AWARE ALNS + EPS-CONTINUATION PARETO SWEEP
    // -------------------------------------------------------------------------------------
    const auto t_start_all = Clock::now();
    std::mt19937_64 rng(static_cast<uint64_t>(seed));
    const bool use_wash_dp = (use_wash_dp_int != 0);
    const bool use_peak_destroy = (use_peak_destroy_int != 0);

    ParetoArchive archive;
    SkylinePool pool(pb);
    uint64_t dp_calls = 0;
    uint64_t total_iters = 0;

    // Sort trucks so Internal_Small & Internal_Large appear before Outsourced
    std::sort(pb.trucks.begin(), pb.trucks.end(), [](const TruckSpec& a, const TruckSpec& b) {
        if (a.fixed_fee != b.fixed_fee) return a.fixed_fee < b.fixed_fee;
        if (a.allowed_small != b.allowed_small) return a.allowed_small > b.allowed_small;
        return a.id < b.id;
    });

    // Build initial empty solution with all farms unassigned
    Solution cur;
    cur.truck_trips.resize(pb.n_trucks);
    cur.ws_used.assign(pb.n_active_ws, 0);
    cur.unassigned.resize(pb.n_farms);
    std::iota(cur.unassigned.begin(), cur.unassigned.end(), 0);

    const int n_d_ops = 5;
    const int n_r_ops = 3;
    std::array<double, 5> d_weights{1.2, 1.2, 1.0, 1.1, 1.0};
    if (!use_peak_destroy) {
        d_weights[0] = 0.0; // disable PeakOmega
        d_weights[2] = 0.0; // disable WashDecongest
    }
    std::array<double, 3> r_weights{1.0, 1.4, 1.3};

    auto pick_roulette = [&](const double* w, int n) -> int {
        double s = 0.0;
        for (int i = 0; i < n; ++i) s += w[i];
        std::uniform_real_distribution<double> u(0.0, s);
        double x = u(rng), acc = 0.0;
        for (int i = 0; i < n; ++i) {
            acc += w[i];
            if (x <= acc && w[i] > 0.0) return i;
        }
        for (int i = n - 1; i >= 0; --i) if (w[i] > 0.0) return i;
        return 0;
    };

    const int q_min = std::max(2, std::min(4, pb.n_farms / 6));
    const int q_max = std::max(q_min + 1, std::min(22, static_cast<int>(std::round(0.24 * pb.n_farms))));
    std::uniform_int_distribution<int> u_q(q_min, q_max);
    std::uniform_real_distribution<double> u01(0.0, 1.0);

    for (int e_idx = 0; e_idx < n_eps; ++e_idx) {
        const double eps = eps_grid[e_idx];

        // Warm-start from best archive solution closest to eps, or project current incumbent
        if (e_idx == 0) {
            // Multi-try initial construction (pick best of 3 constructive repairs)
            Solution best_init;
            int64_t best_init_obj = std::numeric_limits<int64_t>::max();
            for (int r_op : {2, 1, 0}) {
                Solution s0 = cur;
                repair_solution(pb, s0, r_op, eps, use_wash_dp, rng, dp_calls);
                archive.try_add(pb, s0, pool);
                if (s0.penalized_obj() < best_init_obj) {
                    best_init_obj = s0.penalized_obj();
                    best_init = std::move(s0);
                }
            }
            cur = std::move(best_init);
            intensify_local_search(pb, cur, eps, use_wash_dp, dp_calls, archive, pool);
        } else {
            // Pick best already-feasible archive solution under eps if available, else project closest archive solution
            const Solution* best_seed = nullptr;
            for (const auto& as : archive.front()) {
                if (as.eff_om <= eps + 1e-6) {
                    best_seed = &as;
                    break; // archive is sorted by cost ascending!
                }
            }
            if (best_seed != nullptr) {
                cur = *best_seed;
            } else if (!archive.front().empty()) {
                // Pick archive solution with lowest eff_om to project & repair
                cur = project_solution_to_eps(pb, archive.front().back(), eps, use_wash_dp, dp_calls);
                repair_solution(pb, cur, 2, eps, use_wash_dp, rng, dp_calls);
                archive.try_add(pb, cur, pool);
            } else {
                cur = project_solution_to_eps(pb, cur, eps, use_wash_dp, dp_calls);
                repair_solution(pb, cur, 2, eps, use_wash_dp, rng, dp_calls);
                archive.try_add(pb, cur, pool);
            }
        }

        Solution best_at_eps = cur;
        double temp = std::max(15.0, 0.035 * static_cast<double>(std::max(200, cur.total_cost)));
        const double cool = std::pow(0.05, 1.0 / std::max(10, iters_per_eps));

        std::array<double, 5> d_score{0, 0, 0, 0, 0};
        std::array<int, 5> d_cnt{0, 0, 0, 0, 0};
        std::array<double, 3> r_score{0, 0, 0};
        std::array<int, 3> r_cnt{0, 0, 0};

        int stag = 0;
        for (int it = 0; it < iters_per_eps; ++it) {
            ++total_iters;
            int dop = pick_roulette(d_weights.data(), n_d_ops);
            int rop = pick_roulette(r_weights.data(), n_r_ops);
            int q = u_q(rng);

            Solution cand = cur;
            destroy_solution(pb, cand, dop, q, eps, use_wash_dp, rng, dp_calls);
            repair_solution(pb, cand, rop, eps, use_wash_dp, rng, dp_calls);

            ++d_cnt[dop];
            ++r_cnt[rop];
            double reward = 0.0;

            if (cand.unassigned.empty()) {
                size_t prev_arch = archive.front().size();
                archive.try_add(pb, cand, pool);
                if (archive.front().size() > prev_arch) reward = std::max(reward, 6.0);
            }

            int64_t c_obj = cand.penalized_obj();
            int64_t cur_obj = cur.penalized_obj();
            int64_t best_obj = best_at_eps.penalized_obj();

            if (c_obj < best_obj || (c_obj == best_obj && cand.eff_om < best_at_eps.eff_om - 1e-6)) {
                intensify_local_search(pb, cand, eps, use_wash_dp, dp_calls, archive, pool);
                best_at_eps = cand;
                cur = std::move(cand);
                reward = 10.0;
                stag = 0;
            } else if (c_obj < cur_obj) {
                cur = std::move(cand);
                reward = std::max(reward, 4.0);
                stag = 0;
            } else {
                double diff = static_cast<double>(c_obj - cur_obj);
                if (diff < 50000.0 && u01(rng) < std::exp(-diff / std::max(0.5, temp))) {
                    cur = std::move(cand);
                    reward = std::max(reward, 1.0);
                }
                ++stag;
            }

            d_score[dop] += reward;
            r_score[rop] += reward;
            temp *= cool;

            if ((it + 1) % 40 == 0) {
                for (int i = 0; i < n_d_ops; ++i) {
                    if (!use_peak_destroy && (i == 0 || i == 2)) continue;
                    if (d_cnt[i] > 0) {
                        d_weights[i] = std::max(0.15, 0.80 * d_weights[i] + 0.20 * (d_score[i] / d_cnt[i] + 0.2));
                    }
                    d_score[i] = 0.0; d_cnt[i] = 0;
                }
                for (int i = 0; i < n_r_ops; ++i) {
                    if (r_cnt[i] > 0) {
                        r_weights[i] = std::max(0.15, 0.80 * r_weights[i] + 0.20 * (r_score[i] / r_cnt[i] + 0.2));
                    }
                    r_score[i] = 0.0; r_cnt[i] = 0;
                }
            }

            if (stag >= 65 && best_at_eps.unassigned.empty()) {
                cur = best_at_eps;
                stag = 0;
            }
        }

        if (best_at_eps.unassigned.empty()) {
            intensify_local_search(pb, best_at_eps, eps, use_wash_dp, dp_calls, archive, pool);
        }
    }

    // Active risk-squeezing polish from lowest-risk archive solution to uncover extreme low-Omega knee
    if (!archive.front().empty()) {
        Solution low_s = archive.front().back();
        for (int squeeze = 0; squeeze < 3; ++squeeze) {
            double target_eps = low_s.eff_om - 0.15;
            if (target_eps <= 2.0) break;
            Solution cand = project_solution_to_eps(pb, low_s, target_eps, use_wash_dp, dp_calls);
            repair_solution(pb, cand, 2, target_eps, use_wash_dp, rng, dp_calls);
            for (int it = 0; it < std::max(30, iters_per_eps / 4) && !cand.unassigned.empty(); ++it) {
                ++total_iters;
                int dop = use_peak_destroy ? (it % 5) : (1 + (it % 3));
                destroy_solution(pb, cand, dop, u_q(rng), target_eps, use_wash_dp, rng, dp_calls);
                repair_solution(pb, cand, it % 3, target_eps, use_wash_dp, rng, dp_calls);
            }
            if (cand.unassigned.empty()) {
                intensify_local_search(pb, cand, target_eps, use_wash_dp, dp_calls, archive, pool);
                low_s = archive.front().back();
            } else {
                break;
            }
        }
    }

    const double elapsed_ms = std::chrono::duration<double, std::milli>(Clock::now() - t_start_all).count();
    const auto exported_pool = (emit_pool_int != 0) ? pool.export_routes() : std::vector<PoolRoute>{};

    std::cout << std::fixed << std::setprecision(6);
    std::cout << "STATS " << std::setprecision(2) << elapsed_ms << " "
              << total_iters << " " << dp_calls << " "
              << archive.front().size() << " " << exported_pool.size() << "\n";

    std::cout << std::setprecision(6);
    for (size_t s_idx = 0; s_idx < archive.front().size(); ++s_idx) {
        const auto& s = archive.front()[s_idx];
        int n_trucks_used = 0, n_trips = 0;
        for (int k = 0; k < pb.n_trucks; ++k) {
            if (!s.truck_trips[k].empty()) {
                ++n_trucks_used;
                n_trips += static_cast<int>(s.truck_trips[k].size());
            }
        }
        std::cout << "FRONT " << s_idx << " " << s.total_cost << " "
                  << s.eff_om << " " << s.omL << " " << s.omM << " " << s.omR << " "
                  << n_trucks_used << " " << n_trips << "\n";
        for (int k = 0; k < pb.n_trucks; ++k) {
            if (s.truck_trips[k].empty()) continue;
            int orig_tid = pb.trucks[k].id;
            std::cout << "SCHED " << s_idx << " " << orig_tid << " " << s.truck_trips[k].size() << "\n";
            for (const auto& tr : s.truck_trips[k]) {
                std::cout << "TRIP " << s_idx << " " << orig_tid << " " << tr.path.size();
                for (int nd : tr.path) std::cout << " " << nd;
                std::cout << "\n";
            }
        }
    }

    if (emit_pool_int != 0) {
        for (size_t r_idx = 0; r_idx < exported_pool.size(); ++r_idx) {
            const auto& r = exported_pool[r_idx];
            std::cout << "POOL " << r_idx << " " << r.home_depot << " " << r.vtype << " "
                      << r.allowed_small << " " << r.cost << " " << r.eff_om << " "
                      << r.omL << " " << r.omM << " " << r.omR << " "
                      << r.min_dur << " " << r.t_end_at_zero << " "
                      << r.farms.size();
            for (int fi : r.farms) std::cout << " " << fi;
            std::cout << " " << r.path.size();
            for (int nd : r.path) std::cout << " " << nd;
            std::cout << "\n";
        }
    }

    return 0;
}
