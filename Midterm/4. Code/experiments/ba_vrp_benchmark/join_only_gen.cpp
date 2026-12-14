// Generalized Standalone C++17 Sparse Layered Symmetry-Broken Bitmask Pareto-Profile Cover Join
// Supports arbitrary n_farms (1..24), n_ws (0..12), ws_cap, and exact remaining-vehicle pruning.
// Build: g++ -O3 -std=c++17 -Wall -Wextra -Werror join_only_gen.cpp -o join_only_gen_bin

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <unordered_map>
#include <utility>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n_farms = 0, n_ws = 0, nveh = 0, ws_cap = 2, cap = 0, n_routes = 0;
    if (!(std::cin >> n_farms >> n_ws >> nveh >> ws_cap >> cap >> n_routes)) return 1;
    if (n_farms < 1 || n_farms > 24 || n_ws < 0 || n_ws > 12 || ws_cap < 1) return 2;

    const uint32_t FULL_MASK = (1u << n_farms) - 1u;
    std::vector<int> QF(n_farms + 1, 0);
    int total_demand = 0;
    for (int f = 1; f <= n_farms; ++f) {
        std::cin >> QF[f];
        total_demand += QF[f];
    }

    const int base = ws_cap + 1;
    std::vector<int> pbase(n_ws + 1, 1);
    for (int i = 0; i < n_ws; ++i) pbase[i + 1] = pbase[i] * base;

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
    for (int i = 0; i < n_routes; ++i) {
        FastRoute fr;
        std::cin >> fr.id >> fr.mask >> fr.cost >> fr.omega;
        bool ok = true;
        for (int s = 0; s < n_ws; ++s) {
            std::cin >> fr.wuse[s];
            if (fr.wuse[s] > ws_cap) ok = false;
        }
        if (ok && fr.mask > 0u && fr.mask <= FULL_MASK) {
            fr.pop = __builtin_popcount(fr.mask);
            fr.dem = 0;
            uint32_t tm = fr.mask;
            while (tm) {
                int b = __builtin_ctz(tm);
                fr.dem += QF[b + 1];
                tm &= (tm - 1u);
            }
            by_first[__builtin_ctz(fr.mask)].push_back(fr);
        }
    }

    const auto t0 = std::chrono::steady_clock::now();

    int sky_kept = 0;
    for (int f = 0; f < n_farms; ++f) {
        std::map<std::pair<uint32_t, int>, std::vector<FastRoute>> grp;
        for (const auto& fr : by_first[f]) {
            int code = 0;
            for (int s = 0; s < n_ws; ++s) code += fr.wuse[s] * pbase[s];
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
                    ++sky_kept;
                }
            }
        }
    }

    struct CoverEntry {
        int cost;
        double omega;
        int n_routes;
        std::vector<int> route_ids;
    };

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
                for (int s = 0; s < n_ws; ++s) {
                    cur_w[s] = tmp % base;
                    tmp /= base;
                }

                for (const auto& fr : routes_here) {
                    if (mask & fr.mask) continue;
                    int ncode = scode;
                    bool ok = true;
                    for (int s = 0; s < n_ws; ++s) {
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
    std::vector<CoverEntry> global_pareto;
    double min_om = 1e18;
    for (auto& ce : all_full) {
        if (ce.omega < min_om - 1e-11) {
            global_pareto.push_back(std::move(ce));
            min_om = global_pareto.back().omega;
        }
    }
    double join_ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();

    std::cout << std::fixed << std::setprecision(6);
    std::cout << "JOIN_STATS " << sky_kept << " " << join_ms << " " << global_pareto.size() << "\n";
    for (const auto& ce : global_pareto) {
        std::cout << "PARETO " << ce.cost << " " << ce.omega << " " << ce.n_routes;
        for (int rid : ce.route_ids) std::cout << " " << rid;
        std::cout << "\n";
    }
    return 0;
}
