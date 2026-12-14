// Standalone C++17 Symmetry-Broken Bitmask Pareto-Profile Cover Join
// Direct generalization of Vuong & Ngo (2026) exact.cpp + allocation_cover.cpp:
// Given any finite route pool {(id, mask, wuse[0..k-1], cost, omega)}, computes the
// 100% EXACT Pareto frontier (total_cost, bottleneck_omega) in ONE pass over 2^12 masks!
// Build: g++ -O3 -std=c++17 join_only.cpp -o join_only_bin

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <unordered_map>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n_ws, nveh, n_routes;
    if (!(std::cin >> n_ws >> nveh >> n_routes)) return 1;
    constexpr int NFARMS = 12;
    constexpr int FULL_MASK = (1 << NFARMS) - 1;

    std::vector<int> p3(n_ws + 1, 1);
    for (int i = 0; i < n_ws; ++i) p3[i + 1] = p3[i] * 3;

    struct FastRoute {
        int id;
        int mask;
        int cost;
        double omega;
        std::array<int, 10> wuse{};
    };

    std::array<std::vector<FastRoute>, NFARMS> by_first;
    for (int i = 0; i < n_routes; ++i) {
        FastRoute fr;
        std::cin >> fr.id >> fr.mask >> fr.cost >> fr.omega;
        bool ok = true;
        for (int s = 0; s < n_ws; ++s) {
            std::cin >> fr.wuse[s];
            if (fr.wuse[s] > 2) ok = false;
        }
        if (ok && fr.mask > 0 && fr.mask <= FULL_MASK) {
            by_first[__builtin_ctz(fr.mask)].push_back(fr);
        }
    }

    const auto t0 = std::chrono::steady_clock::now();

    // Skyline-compress identical (mask, wcode) before joining!
    int sky_kept = 0;
    for (int f = 0; f < NFARMS; ++f) {
        std::map<std::pair<int, int>, std::vector<FastRoute>> grp;
        for (const auto& fr : by_first[f]) {
            int code = 0;
            for (int s = 0; s < n_ws; ++s) code += fr.wuse[s] * p3[s];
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

    std::vector<std::unordered_map<int, std::vector<CoverEntry>>> dp(FULL_MASK + 1);
    dp[0][0].push_back({0, 0.0, 0, {}});

    for (int mask = 0; mask < FULL_MASK; ++mask) {
        if (dp[mask].empty()) continue;
        int anchor = __builtin_ctz(FULL_MASK ^ mask);
        const auto& routes_here = by_first[anchor];
        for (const auto& [scode, sky] : dp[mask]) {
            std::array<int, 10> cur_w{};
            int tmp = scode;
            for (int s = 0; s < n_ws; ++s) { cur_w[s] = tmp % 3; tmp /= 3; }

            for (const auto& fr : routes_here) {
                if (mask & fr.mask) continue;
                int ncode = scode;
                bool ok = true;
                for (int s = 0; s < n_ws; ++s) {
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
