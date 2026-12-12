// Generalized One-Pass Risk-Profile Pricing + Sparse Layered Symmetry-Broken Bitmask Pareto Join
// Supports arbitrary n_farms (1..24), n_ws (1..12), arbitrary positive/mixed farm demands,
// exact load-based completion-slack time clamping, exact remaining-vehicle pruning,
// and both static arc-risk (mode=0) and contamination-memory (mode=1) biosecurity models.
// Build: g++ -O3 -std=c++17 -Wall -Wextra -Werror bavrp_profile_gen.cpp -o bavrp_profile_gen_bin

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <numeric>
#include <string>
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
    double rho;
    double omega;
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
    double omega;
    std::vector<int> path;
};

struct CoverEntry {
    int cost;
    double omega;
    int n_routes;
    std::vector<int> route_ids;
};

inline uint64_t pack_label_key(int node, uint32_t mask, int wcode) {
    return (static_cast<uint64_t>(node) << 50)
         | (static_cast<uint64_t>(mask) << 20)
         | static_cast<uint64_t>(wcode);
}

inline uint64_t pack_mw_key(uint32_t mask, int wcode) {
    return (static_cast<uint64_t>(mask) << 20) | static_cast<uint64_t>(wcode);
}

// Mix packed 64-bit DP keys so zero-wcode keys (20 trailing 0 bits) do not collide
// on power-of-2 unordered_map bucket tables under libc++ identity std::hash<uint64_t>.
struct SplitMix64Hash {
    bool use_splitmix = true;
    std::size_t operator()(uint64_t x) const noexcept {
        if (!use_splitmix) {
            return static_cast<std::size_t>(x);
        }
        x += 0x9e3779b97f4a7c15ULL;
        x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
        x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
        return static_cast<std::size_t>(x ^ (x >> 31));
    }
};
} // namespace

int main(int argc, char** argv) {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    bool use_splitmix = true;
    bool use_delta_prune = true;
    for (int ai = 1; ai < argc; ++ai) {
        std::string arg(argv[ai]);
        if (arg == "--no-splitmix") {
            use_splitmix = false;
        } else if (arg == "--no-delta-prune") {
            use_delta_prune = false;
        }
    }

    int n_farms = 0, n_ws = 0, mode = 0, hor = 0, cap = 0, nveh = 0;
    int wcap = 0, ws_cap = 2, allow_depot_wash = 0, run_fixed_join = 0;
    double eps_max = 0.0;
    std::uint64_t max_labels = 0;
    if (!(std::cin >> n_farms >> n_ws >> mode >> hor >> cap >> nveh
                   >> wcap >> ws_cap >> allow_depot_wash >> run_fixed_join
                   >> eps_max >> max_labels)) {
        return 1;
    }
    if (n_farms < 1 || n_farms > 30 || n_ws < 0 || n_ws > 12 || ws_cap < 1) {
        std::cerr << "Invalid dimensions: n_farms=" << n_farms << " n_ws=" << n_ws << "\n";
        return 2;
    }
    if (run_fixed_join && n_farms > 24) {
        std::cerr << "run_fixed_join=1 requires n_farms <= 24 (got n_farms=" << n_farms << ")\n";
        return 2;
    }

    const int NN = 1 + n_farms + n_ws;
    const uint32_t FULL_MASK = static_cast<uint32_t>((1ULL << n_farms) - 1ULL);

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

    std::vector<double> Rmat, DEC, S, GS;
    std::vector<int> HIGH;
    double sc = 0.15, dH = 0.25;
    if (mode == 0) {
        Rmat.assign(NN * NN, 0.0);
        for (int i = 0; i < NN * NN; ++i) std::cin >> Rmat[i];
    } else {
        DEC.assign(NN * NN, 1.0);
        S.assign(NN, 0.0);
        GS.assign(NN, 0.0);
        HIGH.assign(NN, 0);
        for (int i = 0; i < NN * NN; ++i) std::cin >> DEC[i];
        for (int i = 0; i < NN; ++i) std::cin >> S[i];
        for (int i = 0; i < NN; ++i) std::cin >> GS[i];
        for (int i = 0; i < NN; ++i) std::cin >> HIGH[i];
        std::cin >> sc >> dH;
    }

    const auto t_price_start = Clock::now();

    // Base-(ws_cap + 1) encoding for per-active-station visit counts.
    const int base = ws_cap + 1;
    std::vector<std::uint64_t> pbase(n_active_ws + 1, 1ULL);
    for (int i = 0; i < n_active_ws; ++i) {
        pbase[i + 1] = (pbase[i] > (1ULL << 40))
            ? (1ULL << 40)
            : (pbase[i] * static_cast<std::uint64_t>(base));
    }

    // Pre-sort farms by ascending demand for exact completion-slack time clamping.
    std::vector<std::pair<int, uint32_t>> pos_farms;
    uint32_t zero_dem_mask = 0u;
    int total_demand = 0;
    bool all_nonneg_demands = true;
    for (int f = 1; f <= n_farms; ++f) {
        total_demand += QF[f];
        if (QF[f] == 0) {
            zero_dem_mask |= (1u << (f - 1));
        } else {
            if (QF[f] < 0) all_nonneg_demands = false;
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

    // Exact global fleet-slack route-load lower bound for fixed-join homogeneous fleet:
    // Any cover of <= nveh routes with total demand D satisfies sum_{i!=j} L_i <= (nveh - 1)*cap,
    // so every route j must carry L_j >= D - (nveh - 1)*cap = cap - (nveh*cap - D) = cap - delta.
    const std::int64_t delta_slack = (cap > 0 && nveh > 0)
        ? (static_cast<std::int64_t>(nveh) * cap - total_demand)
        : 0;
    const int min_route_load = (use_delta_prune && run_fixed_join && all_nonneg_demands && cap > 0 && nveh > 0 && total_demand > 0)
        ? static_cast<int>(std::max<std::int64_t>(0, static_cast<std::int64_t>(cap) - delta_slack))
        : 0;

    auto can_reach_min_load = [&](uint32_t mask, int load) -> bool {
        if (min_route_load <= 0 || load >= min_route_load) return true;
        const int rem_cap = cap - load;
        int avail = 0;
        for (const auto& [q, bit] : pos_farms) {
            if (q > rem_cap) break;
            if (mask & bit) continue;
            avail += q;
            if (load + avail >= min_route_load) return true;
        }
        return false;
    };

    const std::uint64_t n_w_states = pbase[n_active_ws];
    const std::uint64_t n_masks = (1ULL << n_farms);
    bool use_dense = false;
    std::uint64_t n_mw_states = 0;
    std::uint64_t n_dense_keys = 0;
    if (n_w_states > 0 && n_masks <= 20000000ULL / n_w_states) {
        n_mw_states = n_masks * n_w_states;
        if (n_mw_states > 0 && static_cast<std::uint64_t>(NN) <= 20000000ULL / n_mw_states) {
            n_dense_keys = static_cast<std::uint64_t>(NN) * n_mw_states;
            use_dense = (n_dense_keys <= 20000000ULL);
        }
    }
    if (!use_dense && n_w_states > (1ULL << 20)) {
        std::cerr << "wcode state space exceeds 20-bit packed key limit: n_w_states=" << n_w_states << "\n";
        return 2;
    }

    std::vector<int> dense_head;
    std::vector<int> dense_completed;
    std::unordered_map<uint64_t, int, SplitMix64Hash> head(0, SplitMix64Hash{use_splitmix});
    std::unordered_map<uint64_t, int, SplitMix64Hash> completed_head(0, SplitMix64Hash{use_splitmix});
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
    pool.push_back({0, 0, 0, 0, mode == 1 ? sc : 0.0, 0.0, 0, 0, 0u, 0, 0, -1, -1, false});

    std::vector<int> front{0}, nxt;
    std::uint64_t total_labels = 1, raw_routes = 0;
    bool hit_label_limit = false;

    auto dominates = [&](const Label& a, const Label& b) -> bool {
        if (a.cost > b.cost || a.load > b.load || a.eff_tm > b.eff_tm || a.dirty > b.dirty) return false;
        if (a.omega > b.omega + 1e-11) return false;
        if (mode == 1 && a.rho > b.rho + 1e-12) return false;
        return true;
    };

    while (!front.empty() && !hit_label_limit) {
        nxt.clear();
        for (int li : front) {
            if (pool[li].dominated) continue;
            const Label cur = pool[li];

            // Close route to depot 0
            if (cur.node != 0 && cur.mask != 0u && cur.load >= min_route_load && (mode == 0 || cur.dirty == 0)) {
                int t2 = cur.tm + TT[cur.node * NN + 0];
                if (t2 <= hor) {
                    double r0 = (mode == 0) ? Rmat[cur.node * NN + 0]
                                            : (100.0 * cur.rho * DEC[cur.node * NN + 0]);
                    if (r0 <= eps_max + 1e-9) {
                        double om2 = std::max(cur.omega, r0);
                        int c2 = cur.cost + CST[cur.node * NN + 0];
                        int bucket_head = get_comp(cur.mask, cur.wcode);
                        bool dom = false;
                        for (int o = bucket_head; o >= 0; o = pool[o].next_in_bucket) {
                            if (pool[o].cost <= c2 && pool[o].omega <= om2 + 1e-11) {
                                dom = true;
                                break;
                            }
                        }
                        if (!dom) {
                            int prev = -1;
                            for (int o = bucket_head; o >= 0;) {
                                int nx = pool[o].next_in_bucket;
                                if (c2 <= pool[o].cost && om2 <= pool[o].omega + 1e-11) {
                                    pool[o].dominated = true;
                                    if (prev < 0) bucket_head = nx;
                                    else pool[prev].next_in_bucket = nx;
                                } else {
                                    prev = o;
                                }
                                o = nx;
                            }
                            int end_id = static_cast<int>(pool.size());
                            pool.push_back({c2, cur.load, t2, t2, 0.0, om2, 0, 0,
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

                double r_arc = 0.0, nrho = 0.0;
                int ndirty = 0;
                if (mode == 0) {
                    r_arc = Rmat[cur.node * NN + b];
                } else {
                    double rr = cur.rho * DEC[cur.node * NN + b];
                    r_arc = 100.0 * rr * GS[b];
                    nrho = S[b] + (1.0 - S[b]) * rr;
                    ndirty = cur.dirty | HIGH[b];
                }
                if (r_arc > eps_max + 1e-9) continue;

                double om2 = std::max(cur.omega, r_arc);
                int c2 = cur.cost + CST[cur.node * NN + b];
                uint32_t nmask = cur.mask | bit;
                if (!can_reach_min_load(nmask, l2)) continue;
                int eff2 = compute_eff_tm(t2, nmask, l2, cur.nw);
                Label cand{c2, l2, t2, eff2, nrho, om2, ndirty, b, nmask,
                           cur.nw, cur.wcode, li, -1, false};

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
                    double r_arc = (mode == 0) ? Rmat[cur.node * NN + h] : 0.0;
                    if (r_arc > eps_max + 1e-9) continue;

                    int s_loc = ws_to_local[h];
                    int stride = static_cast<int>(pbase[s_loc]);
                    int cnt = (cur.wcode / stride) % base;
                    if (cnt >= ws_cap) continue;
                    int nwcode = cur.wcode + stride;

                    double nrho = (mode == 0) ? 0.0 : (cur.rho * DEC[cur.node * NN + h] * dH);
                    double om2 = std::max(cur.omega, r_arc);
                    int c2 = cur.cost + CST[cur.node * NN + h];
                    int eff2 = compute_eff_tm(t2, cur.mask, cur.load, cur.nw + 1);
                    Label cand{c2, cur.load, t2, eff2, nrho, om2, 0, h, cur.mask,
                               cur.nw + 1, nwcode, li, -1, false};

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

    // Fast zero-copy route streaming when run_fixed_join == 0 (avoids multi-million heap vectors for n = 20..30)
    if (!run_fixed_join) {
        std::size_t n_sky = 0;
        std::vector<std::pair<uint64_t, int>> completed_items;
        if (use_dense) {
            for (std::size_t idx = 0; idx < dense_completed.size(); ++idx) {
                for (int end_id = dense_completed[idx]; end_id >= 0; end_id = pool[end_id].next_in_bucket) {
                    ++n_sky;
                }
            }
        } else {
            completed_items.assign(completed_head.begin(), completed_head.end());
            std::sort(completed_items.begin(), completed_items.end(),
                      [](const auto& a, const auto& b) { return a.first < b.first; });
            for (const auto& [mw_key, bhead] : completed_items) {
                (void)mw_key;
                for (int end_id = bhead; end_id >= 0; end_id = pool[end_id].next_in_bucket) {
                    ++n_sky;
                }
            }
        }
        double pricing_ms = elapsed_ms(t_price_start);
        std::cout << std::fixed << std::setprecision(6);
        std::cout << "STATS " << total_labels << " " << raw_routes << " " << n_sky
                  << " " << pricing_ms << " 0.000000 0 " << (hit_label_limit ? 0 : 1) << "\n";
        int rid = 0;
        std::vector<int> p;
        auto emit_route = [&](int end_id) {
            const Label& L = pool[end_id];
            p.clear();
            for (int x = end_id; x >= 0; x = pool[x].parent) p.push_back(pool[x].node);
            std::reverse(p.begin(), p.end());
            std::cout << "ROUTE " << rid++ << " " << L.mask << " " << L.wcode << " "
                      << L.cost << " " << L.omega << " " << p.size();
            for (int v : p) std::cout << " " << v;
            std::cout << "\n";
        };
        if (use_dense) {
            for (std::size_t idx = 0; idx < dense_completed.size(); ++idx) {
                for (int end_id = dense_completed[idx]; end_id >= 0; end_id = pool[end_id].next_in_bucket) {
                    emit_route(end_id);
                }
            }
        } else {
            for (const auto& [mw_key, bhead] : completed_items) {
                (void)mw_key;
                for (int end_id = bhead; end_id >= 0; end_id = pool[end_id].next_in_bucket) {
                    emit_route(end_id);
                }
            }
        }
        return 0;
    }

    // Extract skyline routes in deterministic order (mask, wcode, cost, omega)
    std::vector<SkyRoute> sky_routes;
    if (use_dense) {
        for (std::size_t idx = 0; idx < dense_completed.size(); ++idx) {
            for (int end_id = dense_completed[idx]; end_id >= 0; end_id = pool[end_id].next_in_bucket) {
                const Label& L = pool[end_id];
                std::vector<int> p;
                for (int x = end_id; x >= 0; x = pool[x].parent) p.push_back(pool[x].node);
                std::reverse(p.begin(), p.end());
                sky_routes.push_back({L.mask, L.wcode, L.cost, L.omega, std::move(p)});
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
                sky_routes.push_back({L.mask, L.wcode, L.cost, L.omega, std::move(p)});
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
            double omega;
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
            fr.omega = sr.omega;
            int tmp = sr.wcode;
            for (int s = 0; s < n_active_ws; ++s) {
                fr.wuse[s] = tmp % base;
                tmp /= base;
            }
            by_first[__builtin_ctz(sr.mask)].push_back(fr);
        }

        for (int f = 0; f < n_farms; ++f) {
            std::map<std::pair<uint32_t, int>, std::vector<FastRoute>> grp;
            for (const auto& fr : by_first[f]) {
                int code = 0;
                for (int s = 0; s < n_active_ws; ++s) code += fr.wuse[s] * static_cast<int>(pbase[s]);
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

        // Sparse layered DP: layers[popcount(mask)][mask][scode] -> skyline of CoverEntry
        using StateMap = std::unordered_map<uint32_t, std::unordered_map<int, std::vector<CoverEntry>>>;
        std::vector<StateMap> layers(n_farms + 1);
        layers[0][0u][0].push_back({0, 0.0, 0, {}});

        auto mask_demand = [&](uint32_t m) -> int {
            int d = 0;
            while (m) {
                int b = __builtin_ctz(m);
                d += QF[b + 1];
                m &= (m - 1u);
            }
            return d;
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
                            ncode += fr.wuse[s] * static_cast<int>(pbase[s]);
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
                            double nom = std::max(ce.omega, fr.omega);

                            bool dom = false;
                            for (const auto& o : target) {
                                if (o.cost <= nc && o.omega <= nom + 1e-11
                                    && (nveh >= n_farms || o.n_routes <= nr)) {
                                    dom = true;
                                    break;
                                }
                            }
                            if (dom) continue;

                            target.erase(std::remove_if(target.begin(), target.end(), [&](const CoverEntry& o) {
                                return nc <= o.cost && nom <= o.omega + 1e-11
                                    && (nveh >= n_farms || nr <= o.n_routes);
                            }), target.end());
                            auto rids = ce.route_ids;
                            rids.push_back(fr.id);
                            target.push_back({nc, nom, nr, std::move(rids)});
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
              << " " << pricing_ms << " " << join_ms << " " << global_pareto.size()
              << " " << (hit_label_limit ? 0 : 1) << "\n";
    for (const auto& ce : global_pareto) {
        std::cout << "PARETO " << ce.cost << " " << ce.omega << " " << ce.n_routes;
        for (int rid : ce.route_ids) std::cout << " " << rid;
        std::cout << "\n";
    }
    for (int rid = 0; rid < static_cast<int>(sky_routes.size()); ++rid) {
        const auto& sr = sky_routes[rid];
        std::cout << "ROUTE " << rid << " " << sr.mask << " " << sr.wcode << " "
                  << sr.cost << " " << sr.omega << " " << sr.path.size();
        for (int v : sr.path) std::cout << " " << v;
        std::cout << "\n";
    }
    return 0;
}
