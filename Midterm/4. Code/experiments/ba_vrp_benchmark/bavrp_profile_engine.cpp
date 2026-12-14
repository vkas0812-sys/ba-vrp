// One-Pass Risk-Profile Pricing + Symmetry-Broken Bitmask Pareto-Profile Join
// Adapts Vuong & Ngo (2026) vrp-capacity-allocation-profiles to Bi-Objective BA-VRP / BO-BVRP-LRP.
// Includes Exact Nadir-Risk Cutoff (eps_max) + Exact Completion-Slack Time Clamping (Irnich & Desaulniers ESPPRC).
// Build: g++ -O3 -std=c++17 bavrp_profile_engine.cpp -o bavrp_profile_bin

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <unordered_map>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
constexpr int NN = 23;
constexpr int NFARMS = 12;
constexpr int FULL_MASK = (1 << NFARMS) - 1; // 4095
constexpr int ODD_FARM_MASK  = 0b010101010101; // farms 1,3,5,7,9,11 (bits 0,2,4,6,8,10)
constexpr int EVEN_FARM_MASK = 0b101010101010; // farms 2,4,6,8,10,12 (bits 1,3,5,7,9,11)

double elapsed_ms(Clock::time_point start) {
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

int encode_wash_multiset66(int nw, int w1, int w2) {
    if (nw == 0) return 0;
    if (nw == 1) return 1 + w1;
    if (w1 > w2) std::swap(w1, w2);
    int idx = 0;
    for (int a = 0; a < w1; ++a) idx += (10 - a);
    idx += (w2 - w1);
    return 11 + idx; // 0..65
}

void decode_wash_multiset66(int id, int& nw, int& w1, int& w2) {
    if (id == 0) { nw = 0; w1 = -1; w2 = -1; return; }
    if (id <= 10) { nw = 1; w1 = id - 1; w2 = -1; return; }
    nw = 2;
    int rem = id - 11;
    for (int a = 0; a < 10; ++a) {
        int len = 10 - a;
        if (rem < len) { w1 = a; w2 = a + rem; return; }
        rem -= len;
    }
}

struct Label {
    int cost;
    int load;
    int tm;       // exact travel/service time
    int eff_tm;   // clamped effective time (0 when HOR cannot possibly bind on any completion)
    double rho;
    double omega;
    int dirty;
    int node;
    int mask;
    int nw;
    int wcode;
    int w1;
    int w2;
    int parent;
    int next_in_bucket;
    bool dominated;
};

struct SkyRoute {
    int mask;
    int wcode;
    int cost;
    double omega;
    std::vector<int> path;
};

} // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int mode, hor, cap, nveh, wcap, allow_depot_wash, run_fixed_join;
    double eps_max;
    if (!(std::cin >> mode >> hor >> cap >> nveh >> wcap >> allow_depot_wash >> run_fixed_join >> eps_max)) return 1;

    int n_active_ws;
    std::cin >> n_active_ws;
    std::vector<int> active_ws(n_active_ws);
    std::array<int, NN> ws_to_local{};
    ws_to_local.fill(-1);
    for (int i = 0; i < n_active_ws; ++i) {
        std::cin >> active_ws[i];
        ws_to_local[active_ws[i]] = i;
    }

    std::array<int, NN> QF{};
    for (int i = 0; i < NN; ++i) std::cin >> QF[i];

    std::array<std::array<int, NN>, NN> CST{}, TT{};
    int max_tt_edge = 0;
    for (int i = 0; i < NN; ++i) for (int j = 0; j < NN; ++j) std::cin >> CST[i][j];
    for (int i = 0; i < NN; ++i) for (int j = 0; j < NN; ++j) {
        std::cin >> TT[i][j];
        if (i != j) max_tt_edge = std::max(max_tt_edge, TT[i][j]);
    }

    std::array<std::array<double, NN>, NN> Rmat{}, DEC{};
    std::array<double, NN> S{}, GS{};
    std::array<int, NN> HIGH{};
    double sc = 0.15, dH = 0.25;

    if (mode == 0) {
        for (int i = 0; i < NN; ++i) for (int j = 0; j < NN; ++j) std::cin >> Rmat[i][j];
    } else {
        for (int i = 0; i < NN; ++i) for (int j = 0; j < NN; ++j) std::cin >> DEC[i][j];
        for (int i = 0; i < NN; ++i) std::cin >> S[i];
        for (int i = 0; i < NN; ++i) std::cin >> GS[i];
        for (int i = 0; i < NN; ++i) std::cin >> HIGH[i];
        std::cin >> sc >> dH;
    }

    const auto t_price_start = Clock::now();

    bool use_base3 = (wcap > 2);
    std::vector<int> p3(n_active_ws + 1, 1);
    for (int i = 0; i < n_active_ws; ++i) p3[i + 1] = p3[i] * 3;
    int NW_STATES = use_base3 ? p3[n_active_ws] : 66;

    auto compute_eff_tm = [&](int tm, int mask, int load, int nw) -> int {
        int odd_rem = std::min((cap - load) / 15, 6 - __builtin_popcount(mask & ODD_FARM_MASK));
        int even_rem = 6 - __builtin_popcount(mask & EVEN_FARM_MASK);
        int wash_rem = std::max(0, wcap - nw);
        int max_rem_edges = odd_rem + even_rem + wash_rem + 1; // +1 for return to depot
        int safe_threshold = hor - max_rem_edges * max_tt_edge;
        return (tm <= safe_threshold) ? 0 : tm;
    };

    std::vector<int> head(NN * 4096 * NW_STATES, -1);
    std::vector<int> completed_head(4096 * NW_STATES, -1);
    std::vector<Label> pool;
    pool.reserve(1 << 18);

    pool.push_back({0, 0, 0, 0, mode == 1 ? sc : 0.0, 0.0, 0, 0, 0, 0, 0, -1, -1, -1, -1, false});
    std::vector<int> front{0}, nxt;
    std::uint64_t total_labels = 1, raw_routes = 0;

    auto dominates = [&](const Label& a, const Label& b) -> bool {
        if (a.cost > b.cost || a.load > b.load || a.eff_tm > b.eff_tm || a.dirty > b.dirty) return false;
        if (a.omega > b.omega + 1e-11) return false;
        if (mode == 1 && a.rho > b.rho + 1e-12) return false;
        return true;
    };

    while (!front.empty()) {
        nxt.clear();
        for (int li : front) {
            if (pool[li].dominated) continue;
            const Label cur = pool[li];
            // Close route to depot 0
            if (cur.node != 0 && cur.mask != 0 && (mode == 0 || cur.dirty == 0)) {
                int t2 = cur.tm + TT[cur.node][0];
                if (t2 <= hor) {
                    double r0 = (mode == 0) ? Rmat[cur.node][0] : (100.0 * cur.rho * DEC[cur.node][0]);
                    if (r0 <= eps_max + 1e-9) {
                        double om2 = std::max(cur.omega, r0);
                        int c2 = cur.cost + CST[cur.node][0];
                        int mw_key = cur.mask * NW_STATES + cur.wcode;
                        bool dom = false;
                        for (int o = completed_head[mw_key]; o >= 0; o = pool[o].next_in_bucket) {
                            if (pool[o].cost <= c2 && pool[o].omega <= om2 + 1e-11) { dom = true; break; }
                        }
                        if (!dom) {
                            int prev = -1;
                            for (int o = completed_head[mw_key]; o >= 0;) {
                                int nx = pool[o].next_in_bucket;
                                if (c2 <= pool[o].cost && om2 <= pool[o].omega + 1e-11) {
                                    pool[o].dominated = true;
                                    if (prev < 0) completed_head[mw_key] = nx;
                                    else pool[prev].next_in_bucket = nx;
                                } else prev = o;
                                o = nx;
                            }
                            int end_id = (int)pool.size();
                            pool.push_back({c2, cur.load, t2, t2, 0.0, om2, 0, 0, cur.mask, cur.nw, cur.wcode, cur.w1, cur.w2, li, completed_head[mw_key], false});
                            completed_head[mw_key] = end_id;
                        }
                        ++raw_routes;
                    }
                }
            }

            // Extend to farms 1..12
            for (int b = 1; b <= 12; ++b) {
                if ((cur.mask >> (b - 1)) & 1) continue;
                int l2 = cur.load + QF[b];
                if (l2 > cap) continue;
                int t2 = cur.tm + TT[cur.node][b];
                if (t2 + TT[b][0] > hor) continue;
                double r_arc = 0.0, nrho = 0.0;
                int ndirty = 0;
                if (mode == 0) {
                    r_arc = Rmat[cur.node][b];
                } else {
                    double rr = cur.rho * DEC[cur.node][b];
                    r_arc = 100.0 * rr * GS[b];
                    nrho = S[b] + (1.0 - S[b]) * rr;
                    ndirty = cur.dirty | HIGH[b];
                }
                if (r_arc > eps_max + 1e-9) continue;
                double om2 = std::max(cur.omega, r_arc);
                int c2 = cur.cost + CST[cur.node][b];
                int nmask = cur.mask | (1 << (b - 1));
                int eff2 = compute_eff_tm(t2, nmask, l2, cur.nw);
                int key = (b * 4096 + nmask) * NW_STATES + cur.wcode;
                Label cand{c2, l2, t2, eff2, nrho, om2, ndirty, b, nmask, cur.nw, cur.wcode, cur.w1, cur.w2, li, -1, false};
                bool dom = false;
                for (int o = head[key]; o >= 0; o = pool[o].next_in_bucket) {
                    if (dominates(pool[o], cand)) { dom = true; break; }
                }
                if (dom) continue;
                int prev = -1;
                for (int o = head[key]; o >= 0;) {
                    int nx = pool[o].next_in_bucket;
                    if (dominates(cand, pool[o])) {
                        pool[o].dominated = true;
                        if (prev < 0) head[key] = nx;
                        else pool[prev].next_in_bucket = nx;
                    } else prev = o;
                    o = nx;
                }
                cand.next_in_bucket = head[key];
                int new_id = (int)pool.size();
                pool.push_back(cand);
                head[key] = new_id;
                nxt.push_back(new_id);
                ++total_labels;
            }

            // Extend to active wash stations
            bool can_wash = (cur.nw < wcap) && (allow_depot_wash ? true : (cur.node >= 1 && cur.node <= 12));
            if (can_wash) {
                for (int h : active_ws) {
                    if (cur.node == h) continue;
                    int t2 = cur.tm + TT[cur.node][h];
                    if (t2 + TT[h][0] > hor) continue;
                    double r_arc = (mode == 0) ? Rmat[cur.node][h] : 0.0;
                    if (r_arc > eps_max + 1e-9) continue;
                    int s_loc = ws_to_local[h];
                    int nwcode = 0;
                    int w1_2 = cur.w1, w2_2 = cur.w2;
                    if (use_base3) {
                        int cnt = (cur.wcode / p3[s_loc]) % 3;
                        if (cnt >= 2) continue;
                        nwcode = cur.wcode + p3[s_loc];
                    } else {
                        int hw = h - 13;
                        w1_2 = (cur.nw == 0) ? hw : cur.w1;
                        w2_2 = (cur.nw == 0) ? -1 : hw;
                        nwcode = encode_wash_multiset66(cur.nw + 1, w1_2, w2_2);
                    }
                    double nrho = (mode == 0) ? 0.0 : (cur.rho * DEC[cur.node][h] * dH);
                    double om2 = std::max(cur.omega, r_arc);
                    int c2 = cur.cost + CST[cur.node][h];
                    int eff2 = compute_eff_tm(t2, cur.mask, cur.load, cur.nw + 1);
                    int key = (h * 4096 + cur.mask) * NW_STATES + nwcode;
                    Label cand{c2, cur.load, t2, eff2, nrho, om2, 0, h, cur.mask, cur.nw + 1, nwcode, w1_2, w2_2, li, -1, false};
                    bool dom = false;
                    for (int o = head[key]; o >= 0; o = pool[o].next_in_bucket) {
                        if (dominates(pool[o], cand)) { dom = true; break; }
                    }
                    if (dom) continue;
                    int prev = -1;
                    for (int o = head[key]; o >= 0;) {
                        int nx = pool[o].next_in_bucket;
                        if (dominates(cand, pool[o])) {
                            pool[o].dominated = true;
                            if (prev < 0) head[key] = nx;
                            else pool[prev].next_in_bucket = nx;
                        } else prev = o;
                        o = nx;
                    }
                    cand.next_in_bucket = head[key];
                    int new_id = (int)pool.size();
                    pool.push_back(cand);
                    head[key] = new_id;
                    nxt.push_back(new_id);
                    ++total_labels;
                }
            }
        }
        front.swap(nxt);
    }

    std::vector<SkyRoute> sky_routes;
    for (int mask = 1; mask <= FULL_MASK; ++mask) {
        for (int wc = 0; wc < NW_STATES; ++wc) {
            for (int end_id = completed_head[mask * NW_STATES + wc]; end_id >= 0; end_id = pool[end_id].next_in_bucket) {
                const Label& L = pool[end_id];
                std::vector<int> p;
                for (int x = end_id; x >= 0; x = pool[x].parent) p.push_back(pool[x].node);
                std::reverse(p.begin(), p.end());
                sky_routes.push_back({mask, wc, L.cost, L.omega, std::move(p)});
            }
        }
    }
    double pricing_ms = elapsed_ms(t_price_start);

    double join_ms = 0.0;
    struct CoverEntry {
        int cost;
        double omega;
        int n_routes;
        std::vector<int> route_ids;
    };
    std::vector<CoverEntry> global_pareto;

    if (run_fixed_join) {
        const auto t_join_start = Clock::now();
        struct FastRoute {
            int id;
            int mask;
            int cost;
            double omega;
            std::array<int, 10> wuse{};
        };
        std::array<std::vector<FastRoute>, NFARMS> by_first;
        for (int rid = 0; rid < (int)sky_routes.size(); ++rid) {
            const auto& sr = sky_routes[rid];
            FastRoute fr;
            fr.id = rid;
            fr.mask = sr.mask;
            fr.cost = sr.cost;
            fr.omega = sr.omega;
            if (use_base3) {
                int tmp = sr.wcode;
                for (int s = 0; s < n_active_ws; ++s) { fr.wuse[s] = tmp % 3; tmp /= 3; }
            } else {
                int nw = 0, w1 = 0, w2 = 0;
                decode_wash_multiset66(sr.wcode, nw, w1, w2);
                if (nw >= 1) fr.wuse[ws_to_local[w1 + 13]] += 1;
                if (nw >= 2) fr.wuse[ws_to_local[w2 + 13]] += 1;
            }
            by_first[__builtin_ctz(sr.mask)].push_back(fr);
        }

        for (int f = 0; f < NFARMS; ++f) {
            std::map<std::pair<int, int>, std::vector<FastRoute>> grp;
            for (const auto& fr : by_first[f]) {
                int code = 0;
                for (int s = 0; s < n_active_ws; ++s) code += fr.wuse[s] * p3[s];
                grp[{fr.mask, code}].push_back(fr);
            }
            by_first[f].clear();
            for (auto& [_, vec] : grp) {
                std::sort(vec.begin(), vec.end(), [](const FastRoute& a, const FastRoute& b) {
                    if (a.cost != b.cost) return a.cost < b.cost;
                    return a.omega < b.omega;
                });
                double min_om = 1e18;
                for (const auto& fr : vec) {
                    if (fr.omega < min_om - 1e-11) {
                        by_first[f].push_back(fr);
                        min_om = fr.omega;
                    }
                }
            }
        }

        std::vector<std::unordered_map<int, std::vector<CoverEntry>>> dp(FULL_MASK + 1);
        dp[0][0].push_back({0, 0.0, 0, {}});

        for (int mask = 0; mask < FULL_MASK; ++mask) {
            if (dp[mask].empty()) continue;
            int anchor = __builtin_ctz(FULL_MASK ^ mask);
            const auto& routes_here = by_first[anchor];
            for (const auto& [scode, sky] : dp[mask]) {
                std::array<int, 10> cur_w{};
                int tmp = scode;
                for (int s = 0; s < n_active_ws; ++s) { cur_w[s] = tmp % 3; tmp /= 3; }

                for (const auto& fr : routes_here) {
                    if (mask & fr.mask) continue;
                    int ncode = scode;
                    bool ok = true;
                    for (int s = 0; s < n_active_ws; ++s) {
                        if (cur_w[s] + fr.wuse[s] > 2) { ok = false; break; }
                        ncode += fr.wuse[s] * p3[s];
                    }
                    if (!ok) continue;
                    int nmask = mask | fr.mask;
                    auto& target = dp[nmask][ncode];
                    for (const auto& ce : sky) {
                        if (ce.n_routes + 1 > nveh) continue;
                        int nc = ce.cost + fr.cost;
                        double nom = std::max(ce.omega, fr.omega);
                        bool dom = false;
                        for (const auto& o : target) {
                            if (o.cost <= nc && o.omega <= nom + 1e-11 && (nveh >= 12 || o.n_routes <= ce.n_routes + 1)) {
                                dom = true; break;
                            }
                        }
                        if (dom) continue;
                        target.erase(std::remove_if(target.begin(), target.end(), [&](const CoverEntry& o) {
                            return nc <= o.cost && nom <= o.omega + 1e-11 && (nveh >= 12 || ce.n_routes + 1 <= o.n_routes);
                        }), target.end());
                        auto rids = ce.route_ids;
                        rids.push_back(fr.id);
                        target.push_back({nc, nom, ce.n_routes + 1, std::move(rids)});
                    }
                }
            }
            std::unordered_map<int, std::vector<CoverEntry>>().swap(dp[mask]);
        }

        std::vector<CoverEntry> all_full;
        for (auto& [scode, sky] : dp[FULL_MASK]) {
            for (auto& ce : sky) all_full.push_back(std::move(ce));
        }
        std::sort(all_full.begin(), all_full.end(), [](const CoverEntry& a, const CoverEntry& b) {
            if (a.cost != b.cost) return a.cost < b.cost;
            return a.omega < b.omega;
        });
        double min_om = 1e18;
        for (auto& ce : all_full) {
            if (ce.omega < min_om - 1e-11) {
                global_pareto.push_back(std::move(ce));
                min_om = global_pareto.back().omega;
            }
        }
        join_ms = elapsed_ms(t_join_start);
    }

    std::cout << std::fixed << std::setprecision(6);
    std::cout << "STATS " << total_labels << " " << raw_routes << " " << sky_routes.size()
              << " " << pricing_ms << " " << join_ms << " " << global_pareto.size() << "\n";
    for (const auto& ce : global_pareto) {
        std::cout << "PARETO " << ce.cost << " " << ce.omega << " " << ce.n_routes;
        for (int rid : ce.route_ids) std::cout << " " << rid;
        std::cout << "\n";
    }
    for (int rid = 0; rid < (int)sky_routes.size(); ++rid) {
        const auto& sr = sky_routes[rid];
        std::cout << "ROUTE " << rid << " " << sr.mask << " " << sr.wcode << " " << sr.cost << " " << sr.omega << " " << sr.path.size();
        for (int v : sr.path) std::cout << " " << v;
        std::cout << "\n";
    }
    return 0;
}
