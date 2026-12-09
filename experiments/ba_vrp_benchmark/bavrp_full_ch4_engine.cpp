// Full Chapter 4 Operational Fixed-Station BA-VRP ESPPRC Route-Skyline Pricer
// Implements all route-level Chapter 4 constraint groups (G1)-(G8) for a given (home_depot, vehicle_class):
//   G1: Fixed active C&D wash stations (active_ws), w_max, per-station visit counts (wcode)
//   G2: Peak arc biosecurity risk ceiling (Omega <= eps_max), supporting BOTH:
//         fuzzy_mode = -1 : Pre-Defuzz crisp mode (S, GS, dH)
//         fuzzy_mode =  0 : In-Solver TFN post_alpha  U_alpha(om~) = alpha*omM + (1-alpha)*omR
//         fuzzy_mode =  1 : In-Solver TFN three_cut   max(omL + dL, omM, omR - dR)
//         fuzzy_mode =  2 : In-Solver TFN credibility Cr(om~ <= eps) >= beta
//   G3: Mandatory intermediate C&D wash & dirty-depot prohibition (dirty=1 after HIGH farm)
//   G4: 3-compartment capacity (piglet, adult, backhaul) & total payload capacity
//   G5: Farm service time windows [tw_a, tw_b], stop durations tau, horizon H,
//       plus exact Savelsbergh multi-trip timing tuple (E_r, D_r, L_r)
//   G6: Biosecurity zone-crossing counter (West <-> East farm transitions <= c_max_cross)
//   G7: Rural road-access restriction (V_small farms forbidden unless allowed_small == 1)
//   G8: Home-depot & vehicle-class parameterization + gated outsourced trip fee F_out
//
// Build: g++ -O3 -std=c++17 -Wall -Wextra -Werror bavrp_full_ch4_engine.cpp -o bavrp_full_ch4_bin

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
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
    int load_p;
    int load_a;
    int load_b;
    int tm;         // earliest service start at current node (when departing depot at t=0)
    int pure_dur;   // S_j: cumulative tau + travel time without waiting
    int latest_dep; // min_{0<=m<=j}(tw_b[m] - S_m): max feasible departure delay at depot
    double rhoL;
    double rhoM;
    double rhoR;
    double omL;
    double omM;
    double omR;
    double eff_om;
    int dirty;
    int cross;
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
    int earliest_end;
    int pure_dur;
    int latest_dep;
    int cross;
    double omL;
    double omM;
    double omR;
    double eff_om;
    std::vector<int> path;
};

inline uint64_t pack_key(int node, uint32_t mask, int wcode) {
    return (static_cast<uint64_t>(node) << 44)
         | (static_cast<uint64_t>(mask) << 20)
         | static_cast<uint64_t>(wcode);
}

inline uint64_t pack_mw(uint32_t mask, int wcode) {
    return (static_cast<uint64_t>(mask) << 20) | static_cast<uint64_t>(wcode);
}
} // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int nn = 0, n_farms = 0, home_depot = 0;
    int hor = 800, q_p_cap = 0, q_a_cap = 0, q_b_cap = 0, q_tot_cap = 0;
    int allowed_small = 1, fixed_trip_fee = 0;
    int wcap = 2, ws_cap = 2, c_max_cross = 99, allow_depot_wash = 0;
    int fuzzy_mode = -1;
    double alpha = 0.80, dL = 0.0, dR = 0.0, beta = 0.90, eps_max = 150.0;
    std::uint64_t max_labels = 0;

    if (!(std::cin >> nn >> n_farms >> home_depot
                   >> hor >> q_p_cap >> q_a_cap >> q_b_cap >> q_tot_cap
                   >> allowed_small >> fixed_trip_fee
                   >> wcap >> ws_cap >> c_max_cross >> allow_depot_wash
                   >> fuzzy_mode >> alpha >> dL >> dR >> beta
                   >> eps_max >> max_labels)) {
        return 1;
    }
    if (nn < 2 || n_farms < 1 || n_farms > 24 || home_depot < 0 || home_depot >= nn) {
        std::cerr << "Invalid dimensions\n";
        return 2;
    }

    auto eval_eff_omega = [&](double omL, double omM, double omR) -> double {
        if (fuzzy_mode < 0) return omM;
        if (fuzzy_mode == 0) return alpha * omM + (1.0 - alpha) * omR;
        if (fuzzy_mode == 1) return std::max(omL + dL, std::max(omM, omR - dR));
        if (beta >= 0.5) return (2.0 - 2.0 * beta) * omM + (2.0 * beta - 1.0) * omR;
        return (1.0 - 2.0 * beta) * omL + 2.0 * beta * omM;
    };

    int n_active_ws = 0;
    std::cin >> n_active_ws;
    std::vector<int> active_ws(n_active_ws);
    std::vector<int> ws_to_local(nn, -1);
    for (int i = 0; i < n_active_ws; ++i) {
        std::cin >> active_ws[i];
        if (active_ws[i] >= 0 && active_ws[i] < nn) {
            ws_to_local[active_ws[i]] = i;
        }
    }

    std::vector<int> farm_nodes(n_farms);
    std::vector<int> node_to_farm(nn, -1);
    for (int f = 0; f < n_farms; ++f) {
        std::cin >> farm_nodes[f];
        if (farm_nodes[f] >= 0 && farm_nodes[f] < nn) {
            node_to_farm[farm_nodes[f]] = f;
        }
    }

    std::vector<int> qp(nn, 0), qa(nn, 0), qb(nn, 0);
    std::vector<int> tw_a(nn, 0), tw_b(nn, hor), tau(nn, 0);
    std::vector<int> zone(nn, 0), small_only(nn, 0), high_flag(nn, 0);

    for (int i = 0; i < nn; ++i) std::cin >> qp[i];
    for (int i = 0; i < nn; ++i) std::cin >> qa[i];
    for (int i = 0; i < nn; ++i) std::cin >> qb[i];
    for (int i = 0; i < nn; ++i) std::cin >> tw_a[i];
    for (int i = 0; i < nn; ++i) std::cin >> tw_b[i];
    for (int i = 0; i < nn; ++i) std::cin >> tau[i];
    for (int i = 0; i < nn; ++i) std::cin >> zone[i];
    for (int i = 0; i < nn; ++i) std::cin >> small_only[i];
    for (int i = 0; i < nn; ++i) std::cin >> high_flag[i];

    std::vector<int> CST(nn * nn, 0), TT(nn * nn, 0);
    std::vector<double> DEC(nn * nn, 1.0);
    for (int i = 0; i < nn * nn; ++i) std::cin >> CST[i];
    for (int i = 0; i < nn * nn; ++i) std::cin >> TT[i];
    for (int i = 0; i < nn * nn; ++i) std::cin >> DEC[i];

    std::vector<double> S_L(nn, 0.0), S_M(nn, 0.0), S_R(nn, 0.0);
    std::vector<double> GS_L(nn, 0.0), GS_M(nn, 0.0), GS_R(nn, 0.0);
    for (int i = 0; i < nn; ++i) std::cin >> S_L[i];
    for (int i = 0; i < nn; ++i) std::cin >> S_M[i];
    for (int i = 0; i < nn; ++i) std::cin >> S_R[i];
    for (int i = 0; i < nn; ++i) std::cin >> GS_L[i];
    for (int i = 0; i < nn; ++i) std::cin >> GS_M[i];
    for (int i = 0; i < nn; ++i) std::cin >> GS_R[i];

    double sc = 0.15, dH_L = 0.25, dH_M = 0.25, dH_R = 0.25;
    std::cin >> sc >> dH_L >> dH_M >> dH_R;

    const auto t_start = Clock::now();

    const int base = ws_cap + 1;
    std::vector<int> pbase(n_active_ws + 1, 1);
    for (int i = 0; i < n_active_ws; ++i) pbase[i + 1] = pbase[i] * base;

    std::unordered_map<uint64_t, int> head, completed_head;
    head.reserve(1 << 15);
    completed_head.reserve(1 << 13);

    std::vector<Label> pool;
    pool.reserve(1 << 17);
    double init_eff = eval_eff_omega(0.0, 0.0, 0.0);
    pool.push_back({
        fixed_trip_fee, 0, 0, 0,
        0, 0, hor,
        sc, sc, sc, 0.0, 0.0, 0.0, init_eff,
        0, 0, home_depot, 0u, 0, 0, -1, -1, false
    });

    std::vector<int> front{0}, nxt;
    std::uint64_t total_labels = 1, raw_routes = 0;
    bool hit_label_limit = false;

    auto dominates = [&](const Label& a, const Label& b) -> bool {
        if (a.cost > b.cost || a.load_p > b.load_p || a.load_a > b.load_a || a.load_b > b.load_b) return false;
        if (a.tm > b.tm || a.pure_dur > b.pure_dur || a.latest_dep < b.latest_dep) return false;
        if (a.dirty > b.dirty || a.cross > b.cross) return false;
        if (fuzzy_mode < 0) {
            return a.omM <= b.omM + 1e-11 && a.rhoM <= b.rhoM + 1e-12;
        }
        if (a.omL > b.omL + 1e-11 || a.omM > b.omM + 1e-11 || a.omR > b.omR + 1e-11) return false;
        if (a.rhoL > b.rhoL + 1e-12 || a.rhoM > b.rhoM + 1e-12 || a.rhoR > b.rhoR + 1e-12) return false;
        return true;
    };

    auto completed_dom = [&](const Label& a, int c2, int t2, int pd2, int ld2, int cr2,
                             double omL2, double omM2, double omR2, double eff2) -> bool {
        if (a.cost > c2 || a.tm > t2 || a.pure_dur > pd2 || a.latest_dep < ld2 || a.cross > cr2) return false;
        if (fuzzy_mode < 0 || fuzzy_mode == 1) {
            return a.eff_om <= eff2 + 1e-11;
        }
        if (fuzzy_mode == 2 && beta < 0.5) {
            return a.omL <= omL2 + 1e-11 && a.omM <= omM2 + 1e-11;
        }
        return a.omM <= omM2 + 1e-11 && a.omR <= omR2 + 1e-11;
    };

    auto completed_rev_dom = [&](int c2, int t2, int pd2, int ld2, int cr2,
                                 double omL2, double omM2, double omR2, double eff2, const Label& o) -> bool {
        if (c2 > o.cost || t2 > o.tm || pd2 > o.pure_dur || ld2 < o.latest_dep || cr2 > o.cross) return false;
        if (fuzzy_mode < 0 || fuzzy_mode == 1) {
            return eff2 <= o.eff_om + 1e-11;
        }
        if (fuzzy_mode == 2 && beta < 0.5) {
            return omL2 <= o.omL + 1e-11 && omM2 <= o.omM + 1e-11;
        }
        return omM2 <= o.omM + 1e-11 && omR2 <= o.omR + 1e-11;
    };

    while (!front.empty() && !hit_label_limit) {
        nxt.clear();
        for (int li : front) {
            if (pool[li].dominated) continue;
            const Label cur = pool[li];

            // Close route back to home_depot
            if (cur.node != home_depot && cur.mask != 0u && cur.dirty == 0) {
                int step = tau[cur.node] + TT[cur.node * nn + home_depot];
                int t2 = cur.tm + step;
                int pd2 = cur.pure_dur + step;
                int ld2 = std::min(cur.latest_dep, hor - pd2);
                if (t2 <= hor && ld2 >= 0) {
                    double dec0 = DEC[cur.node * nn + home_depot];
                    double rL0 = 100.0 * cur.rhoL * dec0;
                    double rM0 = 100.0 * cur.rhoM * dec0;
                    double rR0 = 100.0 * cur.rhoR * dec0;
                    double omL2 = std::max(cur.omL, rL0);
                    double omM2 = std::max(cur.omM, rM0);
                    double omR2 = std::max(cur.omR, rR0);
                    double eff2 = eval_eff_omega(omL2, omM2, omR2);
                    if (eff2 <= eps_max + 1e-9) {
                        int c2 = cur.cost + CST[cur.node * nn + home_depot];
                        uint64_t mw_key = pack_mw(cur.mask, cur.wcode);
                        auto itc = completed_head.find(mw_key);
                        int bhead = (itc == completed_head.end()) ? -1 : itc->second;
                        bool dom = false;
                        for (int o = bhead; o >= 0; o = pool[o].next_in_bucket) {
                            if (completed_dom(pool[o], c2, t2, pd2, ld2, cur.cross, omL2, omM2, omR2, eff2)) {
                                dom = true;
                                break;
                            }
                        }
                        if (!dom) {
                            int prev = -1;
                            for (int o = bhead; o >= 0;) {
                                int nx = pool[o].next_in_bucket;
                                if (completed_rev_dom(c2, t2, pd2, ld2, cur.cross, omL2, omM2, omR2, eff2, pool[o])) {
                                    pool[o].dominated = true;
                                    if (prev < 0) bhead = nx;
                                    else pool[prev].next_in_bucket = nx;
                                } else {
                                    prev = o;
                                }
                                o = nx;
                            }
                            int end_id = static_cast<int>(pool.size());
                            pool.push_back({
                                c2, cur.load_p, cur.load_a, cur.load_b,
                                t2, pd2, ld2,
                                0.0, 0.0, 0.0, omL2, omM2, omR2, eff2,
                                0, cur.cross, home_depot, cur.mask, cur.nw, cur.wcode, li, bhead, false
                            });
                            completed_head[mw_key] = end_id;
                        }
                        ++raw_routes;
                    }
                }
            }

            // Extend to farms (G4, G5, G6, G7)
            for (int f = 0; f < n_farms; ++f) {
                int b = farm_nodes[f];
                uint32_t bit = 1u << f;
                if (cur.mask & bit) continue;
                // G7: Rural road-access compatibility
                if (small_only[b] && !allowed_small) continue;
                // G4: Multi-compartment and total payload capacity
                int lp2 = cur.load_p + qp[b];
                int la2 = cur.load_a + qa[b];
                int lb2 = cur.load_b + qb[b];
                if (lp2 > q_p_cap || la2 > q_a_cap || lb2 > q_b_cap) continue;
                if (lp2 + la2 + lb2 > q_tot_cap) continue;
                // G6: Zone-crossing check (between West=1 and East=2)
                int add_cross = (zone[cur.node] > 0 && zone[b] > 0 && zone[cur.node] != zone[b]) ? 1 : 0;
                int cr2 = cur.cross + add_cross;
                if (cr2 > c_max_cross) continue;
                // G5: Time window [tw_a, tw_b] and horizon feasibility
                int step = tau[cur.node] + TT[cur.node * nn + b];
                int arr = cur.tm + step;
                int t2 = std::max(arr, tw_a[b]);
                if (t2 > tw_b[b]) continue;
                int ret_step = tau[b] + TT[b * nn + home_depot];
                if (t2 + ret_step > hor) continue;
                int pd2 = cur.pure_dur + step;
                int ld2 = std::min(cur.latest_dep, tw_b[b] - pd2);
                if (ld2 < 0) continue;

                // G2 & G3: Risk & contamination update
                double dec = DEC[cur.node * nn + b];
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
                int ndirty = cur.dirty | high_flag[b];
                int c2 = cur.cost + CST[cur.node * nn + b];
                uint32_t nmask = cur.mask | bit;

                Label cand{
                    c2, lp2, la2, lb2, t2, pd2, ld2,
                    nrhoL, nrhoM, nrhoR, omL2, omM2, omR2, eff2,
                    ndirty, cr2, b, nmask, cur.nw, cur.wcode, li, -1, false
                };

                uint64_t key = pack_key(b, nmask, cur.wcode);
                auto it = head.find(key);
                int bhead = (it == head.end()) ? -1 : it->second;
                bool dom = false;
                for (int o = bhead; o >= 0; o = pool[o].next_in_bucket) {
                    if (dominates(pool[o], cand)) { dom = true; break; }
                }
                if (dom) continue;

                int prev = -1;
                for (int o = bhead; o >= 0;) {
                    int nx = pool[o].next_in_bucket;
                    if (dominates(cand, pool[o])) {
                        pool[o].dominated = true;
                        if (prev < 0) bhead = nx;
                        else pool[prev].next_in_bucket = nx;
                    } else {
                        prev = o;
                    }
                    o = nx;
                }
                cand.next_in_bucket = bhead;
                int new_id = static_cast<int>(pool.size());
                pool.push_back(cand);
                head[key] = new_id;
                nxt.push_back(new_id);
                ++total_labels;
                if (max_labels > 0 && total_labels >= max_labels) {
                    hit_label_limit = true;
                    break;
                }
            }
            if (hit_label_limit) break;

            // Extend to active C&D wash stations (G1, G3, G5)
            bool can_wash = (cur.nw < wcap)
                         && (allow_depot_wash ? (cur.node != home_depot || cur.mask != 0u)
                                              : (node_to_farm[cur.node] >= 0));
            if (can_wash) {
                for (int h : active_ws) {
                    if (cur.node == h) continue;
                    int s_loc = ws_to_local[h];
                    int cnt = (cur.wcode / pbase[s_loc]) % base;
                    if (cnt >= ws_cap) continue;
                    int nwcode = cur.wcode + pbase[s_loc];

                    int step = tau[cur.node] + TT[cur.node * nn + h];
                    int arr = cur.tm + step;
                    int t2 = std::max(arr, tw_a[h]);
                    if (t2 > tw_b[h]) continue;
                    int ret_step = tau[h] + TT[h * nn + home_depot];
                    if (t2 + ret_step > hor) continue;
                    int pd2 = cur.pure_dur + step;
                    int ld2 = std::min(cur.latest_dep, tw_b[h] - pd2);
                    if (ld2 < 0) continue;

                    double dec = DEC[cur.node * nn + h];
                    double nrhoL = cur.rhoL * dec * dH_L;
                    double nrhoM = cur.rhoM * dec * dH_M;
                    double nrhoR = cur.rhoR * dec * dH_R;
                    int c2 = cur.cost + CST[cur.node * nn + h];

                    Label cand{
                        c2, cur.load_p, cur.load_a, cur.load_b, t2, pd2, ld2,
                        nrhoL, nrhoM, nrhoR, cur.omL, cur.omM, cur.omR, cur.eff_om,
                        0, cur.cross, h, cur.mask, cur.nw + 1, nwcode, li, -1, false
                    };

                    uint64_t key = pack_key(h, cur.mask, nwcode);
                    auto it = head.find(key);
                    int bhead = (it == head.end()) ? -1 : it->second;
                    bool dom = false;
                    for (int o = bhead; o >= 0; o = pool[o].next_in_bucket) {
                        if (dominates(pool[o], cand)) { dom = true; break; }
                    }
                    if (dom) continue;

                    int prev = -1;
                    for (int o = bhead; o >= 0;) {
                        int nx = pool[o].next_in_bucket;
                        if (dominates(cand, pool[o])) {
                            pool[o].dominated = true;
                            if (prev < 0) bhead = nx;
                            else pool[prev].next_in_bucket = nx;
                        } else {
                            prev = o;
                        }
                        o = nx;
                    }
                    cand.next_in_bucket = bhead;
                    int new_id = static_cast<int>(pool.size());
                    pool.push_back(cand);
                    head[key] = new_id;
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

    std::vector<std::pair<uint64_t, int>> completed_items(completed_head.begin(), completed_head.end());
    std::sort(completed_items.begin(), completed_items.end(),
              [](const auto& a, const auto& b) { return a.first < b.first; });

    std::vector<SkyRoute> sky_routes;
    for (const auto& [mw_key, bhead] : completed_items) {
        (void)mw_key;
        for (int end_id = bhead; end_id >= 0; end_id = pool[end_id].next_in_bucket) {
            const Label& L = pool[end_id];
            std::vector<int> p;
            for (int x = end_id; x >= 0; x = pool[x].parent) p.push_back(pool[x].node);
            std::reverse(p.begin(), p.end());
            sky_routes.push_back({
                L.mask, L.wcode, L.cost, L.tm, L.pure_dur, L.latest_dep, L.cross,
                L.omL, L.omM, L.omR, L.eff_om, std::move(p)
            });
        }
    }
    double pricing_ms = elapsed_ms(t_start);

    std::cout << std::fixed << std::setprecision(6);
    std::cout << "STATS " << total_labels << " " << raw_routes << " " << sky_routes.size()
              << " " << pricing_ms << " " << (hit_label_limit ? 0 : 1) << "\n";
    for (int rid = 0; rid < static_cast<int>(sky_routes.size()); ++rid) {
        const auto& sr = sky_routes[rid];
        std::cout << "ROUTE " << rid << " " << sr.mask << " " << sr.wcode << " "
                  << sr.cost << " " << sr.eff_om << " "
                  << sr.omL << " " << sr.omM << " " << sr.omR << " "
                  << sr.earliest_end << " " << sr.pure_dur << " " << sr.latest_dep << " "
                  << sr.cross << " " << sr.path.size();
        for (int v : sr.path) std::cout << " " << v;
        std::cout << "\n";
    }
    return 0;
}
