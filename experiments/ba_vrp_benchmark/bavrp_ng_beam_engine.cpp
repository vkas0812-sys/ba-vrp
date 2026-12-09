// 256-bit ng-Route Beam-Guided Fuzzy ESPPRC Column Pricer (n <= 256 farms, Full Ch.4 & Track L1)
// Breaks the 64-bit uint64_t limit of bavrp_vrp_beam_price.cpp using 256-bit masks + Baldacci et al.
// (2011) ng-route neighborhood relaxation (|N_i| = ng_size) + full TFN triple propagation (rhoL, rhoM, rhoR).
// Build: g++ -O3 -std=c++17 -Wall -Wextra -Werror bavrp_ng_beam_engine.cpp -o bavrp_ng_beam_bin

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {

using Clock = std::chrono::steady_clock;
using Mask256 = std::array<uint64_t, 4>;

inline void set_bit(Mask256& m, int idx) noexcept {
    m[idx >> 6] |= (1ULL << (idx & 63));
}

inline bool test_bit(const Mask256& m, int idx) noexcept {
    return ((m[idx >> 6] >> (idx & 63)) & 1ULL) != 0ULL;
}

inline Mask256 and_or_bit(const Mask256& a, const Mask256& b, int set_idx) noexcept {
    Mask256 out{a[0] & b[0], a[1] & b[1], a[2] & b[2], a[3] & b[3]};
    out[set_idx >> 6] |= (1ULL << (set_idx & 63));
    return out;
}

inline bool is_zero(const Mask256& m) noexcept {
    return (m[0] | m[1] | m[2] | m[3]) == 0ULL;
}

struct BucketKey {
    Mask256 ng_mask;
    int32_t node;
    int32_t nw;
    bool operator==(const BucketKey& o) const noexcept {
        return node == o.node && nw == o.nw && ng_mask == o.ng_mask;
    }
};

struct BucketKeyHash {
    size_t operator()(const BucketKey& k) const noexcept {
        uint64_t h = static_cast<uint64_t>(k.node * 131 + k.nw);
        for (int i = 0; i < 4; ++i) {
            h ^= k.ng_mask[i] + 0x9e3779b97f4a7c15ULL + (h << 6) + (h >> 2);
        }
        return static_cast<size_t>(h);
    }
};

struct Label {
    double rc;
    int cost;
    int lp, la, lb;
    int tm;
    int min_dur;
    double rhoL, rhoM, rhoR;
    double omL, omM, omR;
    uint8_t dirty;
    uint8_t cross;
    int node;
    int nw;
    Mask256 ng_mask;
    Mask256 full_mask; // ensures 100% strictly elementary output paths!
    int parent;
    int next_in_bucket;
    bool dominated;
};

} // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int nn = 0, n_farms = 0, n_active_ws = 0;
    int home_depot = 0, vtype = 0, hor = 0;
    int qp_cap = 0, qa_cap = 0, qb_cap = 0, qtot_cap = 0;
    int allowed_small = 1, fixed_fee = 0;
    int w_max = 2, c_max_cross = 999;
    int fuzzy_mode = 0;
    double alpha = 0.80, dL = 0.0, dR = 0.0, beta = 0.90, eps = 50.0;
    int ng_size = 12, beam_width = 320, max_cols = 200, max_labels = 180000;
    double dual_sigma = 0.0; // class fleet dual (<= 0)

    if (!(std::cin >> nn >> n_farms >> n_active_ws
                   >> home_depot >> vtype >> hor
                   >> qp_cap >> qa_cap >> qb_cap >> qtot_cap
                   >> allowed_small >> fixed_fee
                   >> w_max >> c_max_cross
                   >> fuzzy_mode >> alpha >> dL >> dR >> beta >> eps
                   >> ng_size >> beam_width >> max_cols >> max_labels >> dual_sigma)) {
        return 0;
    }

    auto eval_eff = [&](double omL, double omM, double omR) -> double {
        if (fuzzy_mode < 0) return omM;
        if (fuzzy_mode == 0) return alpha * omM + (1.0 - alpha) * omR;
        if (fuzzy_mode == 1) return std::max({omL + dL, omM, omR - dR});
        if (beta >= 0.5) return (2.0 - 2.0 * beta) * omM + (2.0 * beta - 1.0) * omR;
        return (1.0 - 2.0 * beta) * omL + 2.0 * beta * omM;
    };

    std::vector<int> active_ws(n_active_ws);
    std::vector<double> dual_mu(n_active_ws, 0.0); // wash slot duals (<= 0)
    for (int i = 0; i < n_active_ws; ++i) std::cin >> active_ws[i];
    for (int i = 0; i < n_active_ws; ++i) std::cin >> dual_mu[i];

    std::vector<int> farm_nodes(n_farms);
    std::vector<double> dual_pi(n_farms, 0.0); // farm cover duals
    for (int i = 0; i < n_farms; ++i) std::cin >> farm_nodes[i];
    for (int i = 0; i < n_farms; ++i) std::cin >> dual_pi[i];

    std::vector<int> qp(nn), qa(nn), qb(nn), tw_a(nn), tw_b(nn), tau(nn), zone(nn), small_only(nn), high_flag(nn);
    for (int i = 0; i < nn; ++i) std::cin >> qp[i];
    for (int i = 0; i < nn; ++i) std::cin >> qa[i];
    for (int i = 0; i < nn; ++i) std::cin >> qb[i];
    for (int i = 0; i < nn; ++i) std::cin >> tw_a[i];
    for (int i = 0; i < nn; ++i) std::cin >> tw_b[i];
    for (int i = 0; i < nn; ++i) std::cin >> tau[i];
    for (int i = 0; i < nn; ++i) std::cin >> zone[i];
    for (int i = 0; i < nn; ++i) std::cin >> small_only[i];
    for (int i = 0; i < nn; ++i) std::cin >> high_flag[i];

    const int n2 = nn * nn;
    std::vector<int> CST(n2), TT(n2);
    std::vector<double> DEC(n2);
    for (int i = 0; i < n2; ++i) std::cin >> CST[i];
    for (int i = 0; i < n2; ++i) std::cin >> TT[i];
    for (int i = 0; i < n2; ++i) std::cin >> DEC[i];

    std::vector<double> S_L(nn), S_M(nn), S_R(nn), GS_L(nn), GS_M(nn), GS_R(nn);
    for (int i = 0; i < nn; ++i) std::cin >> S_L[i];
    for (int i = 0; i < nn; ++i) std::cin >> S_M[i];
    for (int i = 0; i < nn; ++i) std::cin >> S_R[i];
    for (int i = 0; i < nn; ++i) std::cin >> GS_L[i];
    for (int i = 0; i < nn; ++i) std::cin >> GS_M[i];
    for (int i = 0; i < nn; ++i) std::cin >> GS_R[i];
    double sc = 0.15, dH_L = 0.25, dH_M = 0.25, dH_R = 0.25;
    std::cin >> sc >> dH_L >> dH_M >> dH_R;

    const auto t0 = Clock::now();

    // Build ng-neighborhood bitmask for each farm index 0..n_farms-1
    std::vector<Mask256> ng_neigh(n_farms, Mask256{0, 0, 0, 0});
    const int eff_ng = std::max(4, std::min(ng_size, n_farms));
    for (int i = 0; i < n_farms; ++i) {
        int ni = farm_nodes[i];
        std::vector<std::pair<int, int>> dists;
        dists.reserve(n_farms);
        for (int j = 0; j < n_farms; ++j) {
            dists.push_back({CST[ni * nn + farm_nodes[j]], j});
        }
        std::sort(dists.begin(), dists.end());
        for (int k = 0; k < eff_ng; ++k) {
            set_bit(ng_neigh[i], dists[k].second);
        }
        set_bit(ng_neigh[i], i);
    }

    // Granular outgoing farm neighbor list (up to 36 best reduced-cost/closest farms from each node)
    const int gran_k = std::min(n_farms, std::max(28, n_farms / 2));
    std::vector<std::vector<int>> cand_farms(nn);
    for (int u = 0; u < nn; ++u) {
        std::vector<std::pair<double, int>> ord;
        ord.reserve(n_farms);
        for (int fi = 0; fi < n_farms; ++fi) {
            int b = farm_nodes[fi];
            if (b == u) continue;
            if (small_only[b] && !allowed_small) continue;
            double score = static_cast<double>(CST[u * nn + b]) - 0.85 * dual_pi[fi];
            ord.push_back({score, fi});
        }
        std::sort(ord.begin(), ord.end());
        if (static_cast<int>(ord.size()) > gran_k) ord.resize(gran_k);
        cand_farms[u].reserve(ord.size());
        for (const auto& pr : ord) cand_farms[u].push_back(pr.second);
    }

    std::unordered_map<BucketKey, int, BucketKeyHash> head;
    head.reserve(1 << 15);
    std::vector<Label> pool;
    pool.reserve(std::min(max_labels + 16, 1 << 18));

    pool.push_back(Label{
        static_cast<double>(fixed_fee) - dual_sigma, fixed_fee,
        0, 0, 0, 0, 0,
        sc, sc, sc, 0.0, 0.0, 0.0,
        0, 0, home_depot, 0,
        Mask256{0, 0, 0, 0}, Mask256{0, 0, 0, 0},
        -1, -1, false
    });

    auto dominates = [&](const Label& a, const Label& b) -> bool {
        if (a.rc > b.rc + 1e-9 || a.cost > b.cost) return false;
        if (a.lp > b.lp || a.la > b.la || a.lb > b.lb || a.tm > b.tm) return false;
        if (a.dirty > b.dirty || a.cross > b.cross) return false;
        if (fuzzy_mode < 0) {
            return a.rhoM <= b.rhoM + 1e-11 && a.omM <= b.omM + 1e-11;
        }
        return a.rhoL <= b.rhoL + 1e-11 && a.rhoM <= b.rhoM + 1e-11 && a.rhoR <= b.rhoR + 1e-11 &&
               a.omL <= b.omL + 1e-11 && a.omM <= b.omM + 1e-11 && a.omR <= b.omR + 1e-11;
    };

    struct OutCol {
        double rc;
        int cost;
        double eff_om, omL, omM, omR;
        int min_dur, t_end;
        int end_parent;
    };
    std::vector<OutCol> completed;
    completed.reserve(2048);

    std::vector<int> front{0}, nxt;
    bool hit_limit = false;

    while (!front.empty() && !hit_limit) {
        nxt.clear();
        for (int li : front) {
            if (pool[li].dominated) continue;
            const Label cur = pool[li];

            // Close back to home_depot
            if (cur.node != home_depot && !is_zero(cur.full_mask) && cur.dirty == 0) {
                uint8_t cr_end = cur.cross + ((zone[cur.node] > 0 && zone[home_depot] > 0 && zone[cur.node] != zone[home_depot]) ? 1 : 0);
                if (cr_end <= c_max_cross) {
                    int step_t = tau[cur.node] + TT[cur.node * nn + home_depot];
                    int t_end = cur.tm + step_t;
                    if (t_end <= hor) {
                        double dec0 = DEC[cur.node * nn + home_depot];
                        double oL = std::max(cur.omL, 100.0 * cur.rhoL * dec0);
                        double oM = std::max(cur.omM, 100.0 * cur.rhoM * dec0);
                        double oR = std::max(cur.omR, 100.0 * cur.rhoR * dec0);
                        double eff = eval_eff(oL, oM, oR);
                        if (eff <= eps + 1e-9) {
                            double rc_end = cur.rc + static_cast<double>(CST[cur.node * nn + home_depot]);
                            if (rc_end < -1e-5 || completed.size() < 64) {
                                completed.push_back(OutCol{
                                    rc_end,
                                    cur.cost + CST[cur.node * nn + home_depot],
                                    eff, oL, oM, oR,
                                    cur.min_dur + step_t, t_end, li
                                });
                            }
                        }
                    }
                }
            }

            // Extend to candidate farms (strictly elementary via full_mask, bucketed by ng_mask!)
            for (int fi : cand_farms[cur.node]) {
                if (test_bit(cur.full_mask, fi)) continue;
                int b = farm_nodes[fi];
                int lp2 = cur.lp + qp[b], la2 = cur.la + qa[b], lb2 = cur.lb + qb[b];
                if (lp2 > qp_cap || la2 > qa_cap || lb2 > qb_cap || (lp2 + la2 + lb2) > qtot_cap) continue;
                uint8_t cr2 = cur.cross + ((zone[cur.node] > 0 && zone[b] > 0 && zone[cur.node] != zone[b]) ? 1 : 0);
                if (cr2 > c_max_cross) continue;
                int step_t = tau[cur.node] + TT[cur.node * nn + b];
                int arr = cur.tm + step_t;
                if (arr > tw_b[b]) continue;
                int tm2 = std::max(arr, tw_a[b]);
                if (tm2 + tau[b] + TT[b * nn + home_depot] > hor && cur.nw >= w_max) continue;

                double dec = DEC[cur.node * nn + b];
                double rrL = cur.rhoL * dec, rrM = cur.rhoM * dec, rrR = cur.rhoR * dec;
                double oL = std::max(cur.omL, 100.0 * rrL * GS_L[b]);
                double oM = std::max(cur.omM, 100.0 * rrM * GS_M[b]);
                double oR = std::max(cur.omR, 100.0 * rrR * GS_R[b]);
                if (eval_eff(oL, oM, oR) > eps + 1e-9) continue;

                Label cand{
                    cur.rc + static_cast<double>(CST[cur.node * nn + b]) - dual_pi[fi],
                    cur.cost + CST[cur.node * nn + b],
                    lp2, la2, lb2, tm2, cur.min_dur + step_t,
                    S_L[b] + (1.0 - S_L[b]) * rrL,
                    S_M[b] + (1.0 - S_M[b]) * rrM,
                    S_R[b] + (1.0 - S_R[b]) * rrR,
                    oL, oM, oR,
                    static_cast<uint8_t>(cur.dirty | (high_flag[b] ? 1 : 0)),
                    cr2, b, cur.nw,
                    and_or_bit(cur.ng_mask, ng_neigh[fi], fi),
                    cur.full_mask,
                    li, -1, false
                };
                set_bit(cand.full_mask, fi);

                BucketKey key{cand.ng_mask, static_cast<int32_t>(b), static_cast<int32_t>(cur.nw)};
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
                int nid = static_cast<int>(pool.size());
                pool.push_back(cand);
                head[key] = nid;
                nxt.push_back(nid);
                if (static_cast<int>(pool.size()) >= max_labels) { hit_limit = true; break; }
            }
            if (hit_limit) break;

            // Extend to active C&D wash stations
            if (cur.node != home_depot && !is_zero(cur.full_mask) && cur.nw < w_max) {
                bool was_ws = false;
                for (int wchk : active_ws) if (wchk == cur.node) { was_ws = true; break; }
                if (!was_ws) {
                    for (int wi = 0; wi < n_active_ws; ++wi) {
                        int w = active_ws[wi];
                        uint8_t cr2 = cur.cross + ((zone[cur.node] > 0 && zone[w] > 0 && zone[cur.node] != zone[w]) ? 1 : 0);
                        if (cr2 > c_max_cross) continue;
                        int step_t = tau[cur.node] + TT[cur.node * nn + w];
                        int arr = cur.tm + step_t;
                        if (arr > tw_b[w]) continue;
                        int tm2 = std::max(arr, tw_a[w]);
                        if (tm2 + tau[w] + TT[w * nn + home_depot] > hor) continue;

                        double dec = DEC[cur.node * nn + w];
                        Label cand{
                            cur.rc + static_cast<double>(CST[cur.node * nn + w]) - dual_mu[wi],
                            cur.cost + CST[cur.node * nn + w],
                            cur.lp, cur.la, cur.lb, tm2, cur.min_dur + step_t,
                            cur.rhoL * dec * dH_L,
                            cur.rhoM * dec * dH_M,
                            cur.rhoR * dec * dH_R,
                            cur.omL, cur.omM, cur.omR,
                            0, cr2, w, cur.nw + 1,
                            cur.ng_mask, cur.full_mask,
                            li, -1, false
                        };

                        BucketKey key{cand.ng_mask, static_cast<int32_t>(w), static_cast<int32_t>(cand.nw)};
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
                        int nid = static_cast<int>(pool.size());
                        pool.push_back(cand);
                        head[key] = nid;
                        nxt.push_back(nid);
                        if (static_cast<int>(pool.size()) >= max_labels) { hit_limit = true; break; }
                    }
                }
            }
        }

        // Filter dominated & apply Beam pruning ranked by reduced cost + slight risk tie-break
        std::vector<int> live;
        live.reserve(nxt.size());
        for (int id : nxt) {
            if (!pool[id].dominated) live.push_back(id);
        }
        if (beam_width > 0 && static_cast<int>(live.size()) > beam_width) {
            std::nth_element(live.begin(), live.begin() + beam_width, live.end(), [&](int a, int b) {
                double sa = pool[a].rc + 0.05 * pool[a].rhoR * 100.0;
                double sb = pool[b].rc + 0.05 * pool[b].rhoR * 100.0;
                return sa < sb;
            });
            live.resize(beam_width);
        }
        front = std::move(live);
    }

    std::sort(completed.begin(), completed.end(), [](const OutCol& a, const OutCol& b) {
        if (std::abs(a.rc - b.rc) > 1e-6) return a.rc < b.rc;
        return a.cost < b.cost;
    });

    const double ms = std::chrono::duration<double, std::milli>(Clock::now() - t0).count();
    int n_emit = std::min(static_cast<int>(completed.size()), max_cols);
    std::cout << std::fixed << std::setprecision(6);
    std::cout << "STATS " << std::setprecision(2) << ms << " " << pool.size() << " "
              << completed.size() << " " << n_emit << "\n";

    std::cout << std::setprecision(6);
    std::vector<int> node_to_farm(nn, -1);
    for (int i = 0; i < n_farms; ++i) node_to_farm[farm_nodes[i]] = i;

    int emitted = 0;
    for (size_t ci = 0; ci < completed.size() && emitted < max_cols; ++ci) {
        const auto& col = completed[ci];
        std::vector<int> rev_path{home_depot};
        for (int cur_id = col.end_parent; cur_id >= 0; cur_id = pool[cur_id].parent) {
            rev_path.push_back(pool[cur_id].node);
        }
        std::reverse(rev_path.begin(), rev_path.end());
        std::vector<int> f_in;
        for (int nd : rev_path) {
            if (nd >= 0 && nd < nn && node_to_farm[nd] >= 0) f_in.push_back(node_to_farm[nd]);
        }
        std::cout << "COL " << emitted << " " << col.rc << " " << col.cost << " "
                  << col.eff_om << " " << col.omL << " " << col.omM << " " << col.omR << " "
                  << col.min_dur << " " << col.t_end << " " << f_in.size();
        for (int fi : f_in) std::cout << " " << fi;
        std::cout << " " << rev_path.size();
        for (int nd : rev_path) std::cout << " " << nd;
        std::cout << "\n";
        ++emitted;
    }

    return 0;
}
