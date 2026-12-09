// In-Solver Fuzzy-TFN BA-VRP Exact Engine (`A2-Fuzzy-InSolver`)
// Propagates full Triangular Fuzzy Numbers (rho_L, rho_M, rho_R) & (omega_L, omega_M, omega_R)
// directly inside ESPPRC labeling and sparse layered symmetry-broken bitmask Pareto join.
//
// Supported fuzzy_mode values:
//   0 = post_alpha  : U_alpha(omega~) = alpha * omega_M + (1 - alpha) * omega_R  (post-defuzz right alpha-cut)
//   1 = three_cut   : max(omega_L + dL, omega_M, omega_R - dR)                   (Lean 4 Theorem 19 3-component cut)
//   2 = credibility : Cr(omega~ <= eps) >= beta -> (2 - 2*beta)*omega_M + (2*beta - 1)*omega_R  (beta in [0.5, 1])
//
// Build: g++ -O3 -std=c++17 -Wall -Wextra -Werror bavrp_fuzzy_engine.cpp -o bavrp_fuzzy_engine_bin

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;

double elapsed_ms(Clock::time_point start) {
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

struct Label {
    int cost;
    int load;
    int tm;
    int eff_tm;
    double rhoL;
    double rhoM;
    double rhoR;
    double omL;
    double omM;
    double omR;
    double eff_om;
    int dirty;
    int node;
    uint32_t mask;
    int nw;
    int wcode;
    int parent;
    int next_in_bucket;
    bool dominated;
};

struct SkyRoute {
    uint32_t mask;
    int wcode;
    int cost;
    double omL;
    double omM;
    double omR;
    double eff_om;
    std::vector<int> path;
};

struct CoverEntry {
    int cost;
    double omL;
    double omM;
    double omR;
    double eff_om;
    int n_routes;
    std::vector<int> route_ids;
};

inline uint64_t pack_label_key(int node, uint32_t mask, int wcode) {
    return (static_cast<uint64_t>(node) << 44)
         | (static_cast<uint64_t>(mask) << 20)
         | static_cast<uint64_t>(wcode);
}

inline uint64_t pack_mw_key(uint32_t mask, int wcode) {
    return (static_cast<uint64_t>(mask) << 20) | static_cast<uint64_t>(wcode);
}
} // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n_farms = 0, n_ws = 0, hor = 0, cap = 0, nveh = 0;
    int wcap = 0, ws_cap = 2, allow_depot_wash = 0, run_fixed_join = 0;
    int fuzzy_mode = 0;
    double alpha = 0.80, dL = 0.0, dR = 0.0, beta = 0.90, eps_max = 150.0;
    std::uint64_t max_labels = 0;

    if (!(std::cin >> n_farms >> n_ws >> hor >> cap >> nveh
                   >> wcap >> ws_cap >> allow_depot_wash >> run_fixed_join
                   >> fuzzy_mode >> alpha >> dL >> dR >> beta
                   >> eps_max >> max_labels)) {
        return 1;
    }
    if (n_farms < 1 || n_farms > 24 || n_ws < 0 || n_ws > 12 || ws_cap < 1) {
        std::cerr << "Invalid dimensions: n_farms=" << n_farms << " n_ws=" << n_ws << "\n";
        return 2;
    }

    auto eval_eff_omega = [&](double omL, double omM, double omR) -> double {
        if (fuzzy_mode == 0) {
            return alpha * omM + (1.0 - alpha) * omR;
        }
        if (fuzzy_mode == 1) {
            return std::max(omL + dL, std::max(omM, omR - dR));
        }
        // fuzzy_mode == 2: credibility chance constraint Cr(omega~ <= eps) >= beta
        if (beta >= 0.5) {
            return (2.0 - 2.0 * beta) * omM + (2.0 * beta - 1.0) * omR;
        }
        return (1.0 - 2.0 * beta) * omL + 2.0 * beta * omM;
    };

    const int NN = 1 + n_farms + n_ws;
    const uint32_t FULL_MASK = (1u << n_farms) - 1u;

    int n_active_ws = 0;
    std::cin >> n_active_ws;
    std::vector<int> active_ws(n_active_ws);
    std::vector<int> ws_to_local(NN, -1);
    for (int i = 0; i < n_active_ws; ++i) {
        std::cin >> active_ws[i];
        if (active_ws[i] >= 0 && active_ws[i] < NN) {
            ws_to_local[active_ws[i]] = i;
        }
    }

    std::vector<int> QF(NN, 0);
    for (int i = 0; i < NN; ++i) std::cin >> QF[i];

    std::vector<int> CST(NN * NN, 0), TT(NN * NN, 0);
    int max_tt_edge = 0;
    for (int i = 0; i < NN * NN; ++i) std::cin >> CST[i];
    for (int i = 0; i < NN; ++i) {
        for (int j = 0; j < NN; ++j) {
            int v = 0;
            std::cin >> v;
            TT[i * NN + j] = v;
            if (i != j && v > max_tt_edge) max_tt_edge = v;
        }
    }

    std::vector<double> DEC(NN * NN, 1.0);
    for (int i = 0; i < NN * NN; ++i) std::cin >> DEC[i];

    std::vector<double> S_L(NN, 0.0), S_M(NN, 0.0), S_R(NN, 0.0);
    std::vector<double> GS_L(NN, 0.0), GS_M(NN, 0.0), GS_R(NN, 0.0);
    std::vector<int> HIGH(NN, 0);
    for (int i = 0; i < NN; ++i) std::cin >> S_L[i];
    for (int i = 0; i < NN; ++i) std::cin >> S_M[i];
    for (int i = 0; i < NN; ++i) std::cin >> S_R[i];
    for (int i = 0; i < NN; ++i) std::cin >> GS_L[i];
    for (int i = 0; i < NN; ++i) std::cin >> GS_M[i];
    for (int i = 0; i < NN; ++i) std::cin >> GS_R[i];
    for (int i = 0; i < NN; ++i) std::cin >> HIGH[i];

    double sc = 0.15, dH_L = 0.15, dH_M = 0.25, dH_R = 0.35;
    std::cin >> sc >> dH_L >> dH_M >> dH_R;

    const auto t_price_start = Clock::now();

    const int base = ws_cap + 1;
    std::vector<int> pbase(n_active_ws + 1, 1);
    for (int i = 0; i < n_active_ws; ++i) pbase[i + 1] = pbase[i] * base;

    std::vector<std::pair<int, uint32_t>> pos_farms;
    uint32_t zero_dem_mask = 0u;
    int total_demand = 0;
    for (int f = 1; f <= n_farms; ++f) {
        total_demand += QF[f];
        if (QF[f] == 0) {
            zero_dem_mask |= (1u << (f - 1));
        } else {
            pos_farms.emplace_back(QF[f], 1u << (f - 1));
        }
    }
    std::sort(pos_farms.begin(), pos_farms.end(),
              [](const auto& a, const auto& b) { return a.first < b.first; });

    auto compute_eff_tm = [&](int tm, uint32_t mask, int load, int nw) -> int {
        int rem_cap = cap - load;
        int max_rem_farms = __builtin_popcount(zero_dem_mask & (~mask));
        int acc = 0;
        for (const auto& [q, bit] : pos_farms) {
            if (mask & bit) continue;
            if (acc + q > rem_cap) break;
            acc += q;
            ++max_rem_farms;
        }
        int wash_rem = std::max(0, wcap - nw);
        int max_rem_edges = max_rem_farms + wash_rem + 1;
        int safe_threshold = hor - max_rem_edges * max_tt_edge;
        return (tm <= safe_threshold) ? 0 : tm;
    };

    const std::uint64_t n_w_states = static_cast<std::uint64_t>(pbase[n_active_ws]);
    const std::uint64_t n_mw_states = (1ULL << n_farms) * n_w_states;
    const std::uint64_t n_dense_keys = static_cast<std::uint64_t>(NN) * n_mw_states;
    const bool use_dense = (n_dense_keys <= 20000000ULL);

    std::vector<int> dense_head;
    std::vector<int> dense_completed;
    std::unordered_map<uint64_t, int> head;
    std::unordered_map<uint64_t, int> completed_head;
    if (use_dense) {
        dense_head.assign(static_cast<std::size_t>(n_dense_keys), -1);
        dense_completed.assign(static_cast<std::size_t>(n_mw_states), -1);
    } else {
        head.reserve(1 << 16);
        completed_head.reserve(1 << 14);
    }

    auto get_head = [&](int node, uint32_t mask, int wc) -> int {
        if (use_dense) {
            std::size_t idx = (static_cast<std::size_t>(node) * n_mw_states)
                            + (static_cast<std::size_t>(mask) * n_w_states + static_cast<std::size_t>(wc));
            return dense_head[idx];
        }
        auto it = head.find(pack_label_key(node, mask, wc));
        return (it == head.end()) ? -1 : it->second;
    };
    auto set_head = [&](int node, uint32_t mask, int wc, int val) -> void {
        if (use_dense) {
            std::size_t idx = (static_cast<std::size_t>(node) * n_mw_states)
                            + (static_cast<std::size_t>(mask) * n_w_states + static_cast<std::size_t>(wc));
            dense_head[idx] = val;
        } else {
            head[pack_label_key(node, mask, wc)] = val;
        }
    };
    auto get_comp = [&](uint32_t mask, int wc) -> int {
        if (use_dense) {
            std::size_t idx = static_cast<std::size_t>(mask) * n_w_states + static_cast<std::size_t>(wc);
            return dense_completed[idx];
        }
        auto it = completed_head.find(pack_mw_key(mask, wc));
        return (it == completed_head.end()) ? -1 : it->second;
    };
    auto set_comp = [&](uint32_t mask, int wc, int val) -> void {
        if (use_dense) {
            std::size_t idx = static_cast<std::size_t>(mask) * n_w_states + static_cast<std::size_t>(wc);
            dense_completed[idx] = val;
        } else {
            completed_head[pack_mw_key(mask, wc)] = val;
        }
    };

    std::vector<Label> pool;
    pool.reserve(1 << 18);
    double init_eff = eval_eff_omega(0.0, 0.0, 0.0);
    pool.push_back({0, 0, 0, 0, sc, sc, sc, 0.0, 0.0, 0.0, init_eff, 0, 0, 0u, 0, 0, -1, -1, false});

    std::vector<int> front{0}, nxt;
    std::uint64_t total_labels = 1, raw_routes = 0;
    bool hit_label_limit = false;

    auto dominates = [&](const Label& a, const Label& b) -> bool {
        if (a.cost > b.cost || a.load > b.load || a.eff_tm > b.eff_tm || a.dirty > b.dirty) return false;
        if (a.omL > b.omL + 1e-11 || a.omM > b.omM + 1e-11 || a.omR > b.omR + 1e-11) return false;
        if (a.rhoL > b.rhoL + 1e-12 || a.rhoM > b.rhoM + 1e-12 || a.rhoR > b.rhoR + 1e-12) return false;
        return true;
    };

    auto completed_dominates = [&](const Label& a, int c2, double omL2, double omM2, double omR2, double eff2) -> bool {
        if (a.cost > c2) return false;
        if (fuzzy_mode == 1) {
            return a.eff_om <= eff2 + 1e-11;
        }
        if (fuzzy_mode == 2 && beta < 0.5) {
            return a.omL <= omL2 + 1e-11 && a.omM <= omM2 + 1e-11;
        }
        return a.omM <= omM2 + 1e-11 && a.omR <= omR2 + 1e-11;
    };

    while (!front.empty() && !hit_label_limit) {
        nxt.clear();
        for (int li : front) {
            if (pool[li].dominated) continue;
            const Label cur = pool[li];

            // Close route to depot 0
            if (cur.node != 0 && cur.mask != 0u && cur.dirty == 0) {
                int t2 = cur.tm + TT[cur.node * NN + 0];
                if (t2 <= hor) {
                    double dec0 = DEC[cur.node * NN + 0];
                    double rL0 = 100.0 * cur.rhoL * dec0;
                    double rM0 = 100.0 * cur.rhoM * dec0;
                    double rR0 = 100.0 * cur.rhoR * dec0;
                    double omL2 = std::max(cur.omL, rL0);
                    double omM2 = std::max(cur.omM, rM0);
                    double omR2 = std::max(cur.omR, rR0);
                    double eff2 = eval_eff_omega(omL2, omM2, omR2);
                    if (eff2 <= eps_max + 1e-9) {
                        int c2 = cur.cost + CST[cur.node * NN + 0];
                        int bucket_head = get_comp(cur.mask, cur.wcode);
                        bool dom = false;
                        for (int o = bucket_head; o >= 0; o = pool[o].next_in_bucket) {
                            if (completed_dominates(pool[o], c2, omL2, omM2, omR2, eff2)) {
                                dom = true;
                                break;
                            }
                        }
                        if (!dom) {
                            int prev = -1;
                            for (int o = bucket_head; o >= 0;) {
                                int nx = pool[o].next_in_bucket;
                                bool o_dom = false;
                                if (c2 <= pool[o].cost) {
                                    if (fuzzy_mode == 1) {
                                        o_dom = (eff2 <= pool[o].eff_om + 1e-11);
                                    } else if (fuzzy_mode == 2 && beta < 0.5) {
                                        o_dom = (omL2 <= pool[o].omL + 1e-11 && omM2 <= pool[o].omM + 1e-11);
                                    } else {
                                        o_dom = (omM2 <= pool[o].omM + 1e-11 && omR2 <= pool[o].omR + 1e-11);
                                    }
                                }
                                if (o_dom) {
                                    pool[o].dominated = true;
                                    if (prev < 0) bucket_head = nx;
                                    else pool[prev].next_in_bucket = nx;
                                } else {
                                    prev = o;
                                }
                                o = nx;
                            }
                            int end_id = static_cast<int>(pool.size());
                            pool.push_back({c2, cur.load, t2, t2, 0.0, 0.0, 0.0,
                                            omL2, omM2, omR2, eff2, 0, 0,
                                            cur.mask, cur.nw, cur.wcode, li, bucket_head, false});
                            set_comp(cur.mask, cur.wcode, end_id);
                        }
                        ++raw_routes;
                    }
                }
            }

            // Extend to farms 1..n_farms
            for (int b = 1; b <= n_farms; ++b) {
                uint32_t bit = 1u << (b - 1);
                if (cur.mask & bit) continue;
                int l2 = cur.load + QF[b];
                if (l2 > cap) continue;
                int t2 = cur.tm + TT[cur.node * NN + b];
                if (t2 + TT[b * NN + 0] > hor) continue;

                double dec = DEC[cur.node * NN + b];
                double rrL = cur.rhoL * dec;
                double rrM = cur.rhoM * dec;
                double rrR = cur.rhoR * dec;

                double rL = 100.0 * rrL * GS_L[b];
                double rM = 100.0 * rrM * GS_M[b];
                double rR = 100.0 * rrR * GS_R[b];

                double omL2 = std::max(cur.omL, rL);
                double omM2 = std::max(cur.omM, rM);
                double omR2 = std::max(cur.omR, rR);
                double eff2 = eval_eff_omega(omL2, omM2, omR2);
                if (eff2 > eps_max + 1e-9) continue;

                double nrhoL = S_L[b] + (1.0 - S_L[b]) * rrL;
                double nrhoM = S_M[b] + (1.0 - S_M[b]) * rrM;
                double nrhoR = S_R[b] + (1.0 - S_R[b]) * rrR;

                int ndirty = cur.dirty | HIGH[b];
                int c2 = cur.cost + CST[cur.node * NN + b];
                uint32_t nmask = cur.mask | bit;
                int eff_tm2 = compute_eff_tm(t2, nmask, l2, cur.nw);
                Label cand{c2, l2, t2, eff_tm2, nrhoL, nrhoM, nrhoR, omL2, omM2, omR2, eff2,
                           ndirty, b, nmask, cur.nw, cur.wcode, li, -1, false};

                int bucket_head = get_head(b, nmask, cur.wcode);
                bool dom = false;
                for (int o = bucket_head; o >= 0; o = pool[o].next_in_bucket) {
                    if (dominates(pool[o], cand)) { dom = true; break; }
                }
                if (dom) continue;

                int prev = -1;
                for (int o = bucket_head; o >= 0;) {
                    int nx = pool[o].next_in_bucket;
                    if (dominates(cand, pool[o])) {
                        pool[o].dominated = true;
                        if (prev < 0) bucket_head = nx;
                        else pool[prev].next_in_bucket = nx;
                    } else {
                        prev = o;
                    }
                    o = nx;
                }
                cand.next_in_bucket = bucket_head;
                int new_id = static_cast<int>(pool.size());
                pool.push_back(cand);
                set_head(b, nmask, cur.wcode, new_id);
                nxt.push_back(new_id);
                ++total_labels;
                if (max_labels > 0 && total_labels >= max_labels) {
                    hit_label_limit = true;
                    break;
                }
            }
            if (hit_label_limit) break;

            // Extend to active wash stations
            bool can_wash = (cur.nw < wcap)
                         && (allow_depot_wash ? true : (cur.node >= 1 && cur.node <= n_farms));
            if (can_wash) {
                for (int h : active_ws) {
                    if (cur.node == h) continue;
                    int t2 = cur.tm + TT[cur.node * NN + h];
                    if (t2 + TT[h * NN + 0] > hor) continue;

                    int s_loc = ws_to_local[h];
                    int cnt = (cur.wcode / pbase[s_loc]) % base;
                    if (cnt >= ws_cap) continue;
                    int nwcode = cur.wcode + pbase[s_loc];

                    double dec = DEC[cur.node * NN + h];
                    double nrhoL = cur.rhoL * dec * dH_L;
                    double nrhoM = cur.rhoM * dec * dH_M;
                    double nrhoR = cur.rhoR * dec * dH_R;
                    int c2 = cur.cost + CST[cur.node * NN + h];
                    int eff_tm2 = compute_eff_tm(t2, cur.mask, cur.load, cur.nw + 1);
                    Label cand{c2, cur.load, t2, eff_tm2, nrhoL, nrhoM, nrhoR,
                               cur.omL, cur.omM, cur.omR, cur.eff_om,
                               0, h, cur.mask, cur.nw + 1, nwcode, li, -1, false};

                    int bucket_head = get_head(h, cur.mask, nwcode);
                    bool dom = false;
                    for (int o = bucket_head; o >= 0; o = pool[o].next_in_bucket) {
                        if (dominates(pool[o], cand)) { dom = true; break; }
                    }
                    if (dom) continue;

                    int prev = -1;
                    for (int o = bucket_head; o >= 0;) {
                        int nx = pool[o].next_in_bucket;
                        if (dominates(cand, pool[o])) {
                            pool[o].dominated = true;
                            if (prev < 0) bucket_head = nx;
                            else pool[prev].next_in_bucket = nx;
                        } else {
                            prev = o;
                        }
                        o = nx;
                    }
                    cand.next_in_bucket = bucket_head;
                    int new_id = static_cast<int>(pool.size());
                    pool.push_back(cand);
                    set_head(h, cur.mask, nwcode, new_id);
                    nxt.push_back(new_id);
                    ++total_labels;
                    if (max_labels > 0 && total_labels >= max_labels) {
                        hit_label_limit = true;
                        break;
                    }
                }
            }
        }
        front.swap(nxt);
    }

    std::vector<SkyRoute> sky_routes;
    if (use_dense) {
        for (std::size_t idx = 0; idx < dense_completed.size(); ++idx) {
            for (int end_id = dense_completed[idx]; end_id >= 0; end_id = pool[end_id].next_in_bucket) {
                const Label& L = pool[end_id];
                std::vector<int> p;
                for (int x = end_id; x >= 0; x = pool[x].parent) p.push_back(pool[x].node);
                std::reverse(p.begin(), p.end());
                sky_routes.push_back({L.mask, L.wcode, L.cost, L.omL, L.omM, L.omR, L.eff_om, std::move(p)});
            }
        }
    } else {
        std::vector<std::pair<uint64_t, int>> completed_items(completed_head.begin(), completed_head.end());
        std::sort(completed_items.begin(), completed_items.end(),
                  [](const auto& a, const auto& b) { return a.first < b.first; });
        for (const auto& [mw_key, bhead] : completed_items) {
            (void)mw_key;
            for (int end_id = bhead; end_id >= 0; end_id = pool[end_id].next_in_bucket) {
                const Label& L = pool[end_id];
                std::vector<int> p;
                for (int x = end_id; x >= 0; x = pool[x].parent) p.push_back(pool[x].node);
                std::reverse(p.begin(), p.end());
                sky_routes.push_back({L.mask, L.wcode, L.cost, L.omL, L.omM, L.omR, L.eff_om, std::move(p)});
            }
        }
    }
    double pricing_ms = elapsed_ms(t_price_start);

    double join_ms = 0.0;
    std::vector<CoverEntry> global_pareto;

    if (run_fixed_join) {
        const auto t_join_start = Clock::now();
        struct FastRoute {
            int id;
            uint32_t mask;
            int pop;
            int dem;
            int cost;
            double omL;
            double omM;
            double omR;
            double eff_om;
            std::array<int, 12> wuse{};
        };

        std::vector<std::vector<FastRoute>> by_first(n_farms);
        for (int rid = 0; rid < static_cast<int>(sky_routes.size()); ++rid) {
            const auto& sr = sky_routes[rid];
            FastRoute fr;
            fr.id = rid;
            fr.mask = sr.mask;
            fr.pop = __builtin_popcount(sr.mask);
            fr.dem = 0;
            uint32_t tmp_m = sr.mask;
            while (tmp_m) {
                int bit_i = __builtin_ctz(tmp_m);
                fr.dem += QF[bit_i + 1];
                tmp_m &= (tmp_m - 1u);
            }
            fr.cost = sr.cost;
            fr.omL = sr.omL;
            fr.omM = sr.omM;
            fr.omR = sr.omR;
            fr.eff_om = sr.eff_om;
            int tmp = sr.wcode;
            for (int s = 0; s < n_active_ws; ++s) {
                fr.wuse[s] = tmp % base;
                tmp /= base;
            }
            by_first[__builtin_ctz(sr.mask)].push_back(fr);
        }

        // Exact skyline filter per (mask, wcode) inside each anchor bucket
        for (int f = 0; f < n_farms; ++f) {
            std::map<std::pair<uint32_t, int>, std::vector<FastRoute>> grp;
            for (const auto& fr : by_first[f]) {
                int code = 0;
                for (int s = 0; s < n_active_ws; ++s) code += fr.wuse[s] * pbase[s];
                grp[{fr.mask, code}].push_back(fr);
            }
            by_first[f].clear();
            for (auto& [_, vec] : grp) {
                std::sort(vec.begin(), vec.end(), [](const FastRoute& a, const FastRoute& b) {
                    if (a.cost != b.cost) return a.cost < b.cost;
                    if (a.eff_om != b.eff_om) return a.eff_om < b.eff_om;
                    return a.omR < b.omR;
                });
                std::vector<FastRoute> kept;
                for (const auto& fr : vec) {
                    bool dom = false;
                    for (const auto& o : kept) {
                        if (o.cost <= fr.cost) {
                            if (fuzzy_mode == 1) {
                                if (o.eff_om <= fr.eff_om + 1e-11) { dom = true; break; }
                            } else if (fuzzy_mode == 2 && beta < 0.5) {
                                if (o.omL <= fr.omL + 1e-11 && o.omM <= fr.omM + 1e-11) { dom = true; break; }
                            } else {
                                if (o.omM <= fr.omM + 1e-11 && o.omR <= fr.omR + 1e-11) { dom = true; break; }
                            }
                        }
                    }
                    if (!dom) kept.push_back(fr);
                }
                for (const auto& fr : kept) by_first[f].push_back(fr);
            }
        }

        using StateMap = std::unordered_map<uint32_t, std::unordered_map<int, std::vector<CoverEntry>>>;
        std::vector<StateMap> layers(n_farms + 1);
        layers[0][0u][0].push_back({0, 0.0, 0.0, 0.0, init_eff, 0, {}});

        auto mask_demand = [&](uint32_t m) -> int {
            int d = 0;
            while (m) {
                int b = __builtin_ctz(m);
                d += QF[b + 1];
                m &= (m - 1u);
            }
            return d;
        };

        auto cover_dom = [&](const CoverEntry& a, int nc, double nomL, double nomM, double nomR, double neff, int nr) -> bool {
            if (a.cost > nc) return false;
            if (nveh < n_farms && a.n_routes > nr) return false;
            if (fuzzy_mode == 1) {
                return a.eff_om <= neff + 1e-11;
            }
            if (fuzzy_mode == 2 && beta < 0.5) {
                return a.omL <= nomL + 1e-11 && a.omM <= nomM + 1e-11;
            }
            return a.omM <= nomM + 1e-11 && a.omR <= nomR + 1e-11;
        };

        for (int pop = 0; pop < n_farms; ++pop) {
            for (const auto& [mask, scode_map] : layers[pop]) {
                int anchor = __builtin_ctz(FULL_MASK ^ mask);
                const auto& routes_here = by_first[anchor];
                if (routes_here.empty()) continue;
                int cur_dem = (cap > 0 && total_demand > 0) ? mask_demand(mask) : 0;

                for (const auto& [scode, sky] : scode_map) {
                    std::array<int, 12> cur_w{};
                    int tmp = scode;
                    for (int s = 0; s < n_active_ws; ++s) {
                        cur_w[s] = tmp % base;
                        tmp /= base;
                    }

                    for (const auto& fr : routes_here) {
                        if (mask & fr.mask) continue;
                        int ncode = scode;
                        bool ok = true;
                        for (int s = 0; s < n_active_ws; ++s) {
                            if (cur_w[s] + fr.wuse[s] > ws_cap) { ok = false; break; }
                            ncode += fr.wuse[s] * pbase[s];
                        }
                        if (!ok) continue;

                        uint32_t nmask = mask | fr.mask;
                        int npop = pop + fr.pop;
                        int rem_dem = total_demand - (cur_dem + fr.dem);
                        int min_rem_veh = (cap > 0 && rem_dem > 0) ? ((rem_dem + cap - 1) / cap) : 0;
                        if (nmask != FULL_MASK && min_rem_veh == 0) min_rem_veh = 1;

                        auto& target = layers[npop][nmask][ncode];
                        for (const auto& ce : sky) {
                            int nr = ce.n_routes + 1;
                            if (nr + min_rem_veh > nveh) continue;
                            int nc = ce.cost + fr.cost;
                            double nomL = std::max(ce.omL, fr.omL);
                            double nomM = std::max(ce.omM, fr.omM);
                            double nomR = std::max(ce.omR, fr.omR);
                            double neff = eval_eff_omega(nomL, nomM, nomR);
                            if (neff > eps_max + 1e-9) continue;

                            bool dom = false;
                            for (const auto& o : target) {
                                if (cover_dom(o, nc, nomL, nomM, nomR, neff, nr)) {
                                    dom = true;
                                    break;
                                }
                            }
                            if (dom) continue;

                            target.erase(std::remove_if(target.begin(), target.end(), [&](const CoverEntry& o) {
                                if (nc > o.cost) return false;
                                if (nveh < n_farms && nr > o.n_routes) return false;
                                if (fuzzy_mode == 1) return neff <= o.eff_om + 1e-11;
                                if (fuzzy_mode == 2 && beta < 0.5) return nomL <= o.omL + 1e-11 && nomM <= o.omM + 1e-11;
                                return nomM <= o.omM + 1e-11 && nomR <= o.omR + 1e-11;
                            }), target.end());
                            auto rids = ce.route_ids;
                            rids.push_back(fr.id);
                            target.push_back({nc, nomL, nomM, nomR, neff, nr, std::move(rids)});
                        }
                    }
                }
            }
            StateMap().swap(layers[pop]);
        }

        std::vector<CoverEntry> all_full;
        auto it_full = layers[n_farms].find(FULL_MASK);
        if (it_full != layers[n_farms].end()) {
            for (auto& [scode, sky] : it_full->second) {
                (void)scode;
                for (auto& ce : sky) all_full.push_back(std::move(ce));
            }
        }
        std::sort(all_full.begin(), all_full.end(), [](const CoverEntry& a, const CoverEntry& b) {
            if (a.cost != b.cost) return a.cost < b.cost;
            if (a.eff_om != b.eff_om) return a.eff_om < b.eff_om;
            return a.omR < b.omR;
        });
        double min_eff = 1e18;
        for (auto& ce : all_full) {
            if (ce.eff_om < min_eff - 1e-11) {
                global_pareto.push_back(std::move(ce));
                min_eff = global_pareto.back().eff_om;
            }
        }
        join_ms = elapsed_ms(t_join_start);
    }

    std::cout << std::fixed << std::setprecision(6);
    std::cout << "STATS " << total_labels << " " << raw_routes << " " << sky_routes.size()
              << " " << pricing_ms << " " << join_ms << " " << global_pareto.size()
              << " " << (hit_label_limit ? 0 : 1) << "\n";
    for (const auto& ce : global_pareto) {
        std::cout << "PARETO " << ce.cost << " " << ce.eff_om << " "
                  << ce.omL << " " << ce.omM << " " << ce.omR << " " << ce.n_routes;
        for (int rid : ce.route_ids) std::cout << " " << rid;
        std::cout << "\n";
    }
    for (int rid = 0; rid < static_cast<int>(sky_routes.size()); ++rid) {
        const auto& sr = sky_routes[rid];
        std::cout << "ROUTE " << rid << " " << sr.mask << " " << sr.wcode << " "
                  << sr.cost << " " << sr.eff_om << " "
                  << sr.omL << " " << sr.omM << " " << sr.omR << " " << sr.path.size();
        for (int v : sr.path) std::cout << " " << v;
        std::cout << "\n";
    }
    return 0;
}
