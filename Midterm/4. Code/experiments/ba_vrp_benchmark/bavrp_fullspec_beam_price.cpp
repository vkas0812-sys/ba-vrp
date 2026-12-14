// 128-bit Fixed-Station Full-Spec BA-VRP ESPPRC Beam Pricer (n <= 126 farms, G1-G9)
// Enforces all route-level Chapter 4.4 operational constraints:
//   - G1: Fixed active C&D wash stations (ws_closed[h] == 0), max washes/route (wcap)
//   - G2: Continuous contamination memory rho & peak arc risk omega <= eps
//   - G3: Hard dirty-depot blocking (dirty == 0 required on return to depot 0)
//   - G4: Dual-compartment (piglet, adult) + total payload capacities
//   - G5: Exact SINTEF service time windows [tw_ready, tw_due], service_time, wash_time, horizon HOR
//   - G6: Biosecurity zone-crossing limit (cross <= c_max_cross)
//   - G7: Truck-class road-access compatibility (farm_forbidden[b] == 0)
//   - Zero-state 128-bit 3-farm Subset-Row dual adjustments
// Build: g++ -O3 -std=c++17 -Wall -Wextra -Werror -shared -fPIC bavrp_fullspec_beam_price.cpp -o libbavrpfullspec.so

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <set>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {
constexpr int MAXP = 32;

struct Mask128 {
    uint64_t lo = 0ULL;
    uint64_t hi = 0ULL;

    bool operator==(const Mask128& o) const noexcept {
        return lo == o.lo && hi == o.hi;
    }
    bool empty() const noexcept {
        return (lo | hi) == 0ULL;
    }
    bool has_bit(int64_t idx0) const noexcept {
        if (idx0 < 64) return ((lo >> idx0) & 1ULL) != 0ULL;
        return ((hi >> (idx0 - 64)) & 1ULL) != 0ULL;
    }
    Mask128 with_bit(int64_t idx0) const noexcept {
        if (idx0 < 64) return {lo | (1ULL << idx0), hi};
        return {lo, hi | (1ULL << (idx0 - 64))};
    }
    int popcount_and(uint64_t slo, uint64_t shi) const noexcept {
        return __builtin_popcountll(lo & slo) + __builtin_popcountll(hi & shi);
    }
};

struct BucketKey {
    Mask128 mask;
    int32_t node;
    int32_t nw;
    int32_t last_z;
    bool operator==(const BucketKey& o) const noexcept {
        return mask == o.mask && node == o.node && nw == o.nw && last_z == o.last_z;
    }
};

struct BucketKeyHash {
    size_t operator()(const BucketKey& k) const noexcept {
        uint64_t h = k.mask.lo * 0x9e3779b97f4a7c15ULL;
        h ^= k.mask.hi * 0xbf58476d1ce4e5b9ULL;
        h ^= (static_cast<uint64_t>(k.node) << 16) ^ (static_cast<uint64_t>(k.nw) << 8)
             ^ static_cast<uint64_t>(k.last_z + 2);
        h ^= (h >> 33);
        return static_cast<size_t>(h);
    }
};
} // namespace

extern "C" int64_t price_fullspec_beam_128_cpp(
    int64_t n_farms, int64_t n_ws,
    const double* DEC, const int64_t* CST, const int64_t* DIST,
    const int64_t* QF, const int64_t* QP, const int64_t* QA,
    const int64_t* TW_READY, const int64_t* TW_DUE, const int64_t* SERV,
    const int64_t* ZONE, const int64_t* FARM_FORBIDDEN,
    const double* S, const double* GS, const int64_t* HIGH,
    const int64_t* ws_closed,          // length NN: 1 if y_bar_w == 0, 0 if active
    const double* pi,                  // length NN: farm cover duals (1..n_farms)
    const double* mu,                  // length NN: active wash-slot capacity duals (<= 0)
    double sig_class,                  // class fleet dual (<= 0)
    double fixed_cost,                 // class fixed dispatch cost (>= 0)
    int64_t n_sr,
    const uint64_t* sr_lo,
    const uint64_t* sr_hi,
    const double* sr_duals,
    double eps, double sc, double dH,
    int64_t HOR, int64_t WASH_TIME,
    int64_t CAP_TOT, int64_t CAP_P, int64_t CAP_A,
    int64_t C_MAX_CROSS,
    int64_t beam, int64_t wcap, int64_t maxcols, int64_t max_labels,
    double* out_rc, int64_t* out_paths, int64_t* n_out
) {
    const int64_t NN = 1 + n_farms + n_ws;

    // Precompute active neighbor lists per node to speed up tight-TW expansion
    std::vector<std::vector<int64_t>> farm_succ(NN);
    for (int64_t u = 0; u < NN; ++u) {
        farm_succ[u].reserve(static_cast<size_t>(n_farms));
        int64_t u_earliest_leave = (u == 0) ? 0 : (TW_READY[u] + SERV[u]);
        for (int64_t b = 1; b <= n_farms; ++b) {
            if (b == u || FARM_FORBIDDEN[b]) continue;
            if (QF[b] > CAP_TOT || QP[b] > CAP_P || QA[b] > CAP_A) continue;
            int64_t arr_lb = u_earliest_leave + DIST[u * NN + b];
            if (arr_lb > TW_DUE[b]) continue;
            farm_succ[u].push_back(b);
        }
    }

    std::vector<int64_t> active_ws_list;
    for (int64_t h = n_farms + 1; h <= n_farms + n_ws; ++h) {
        if (!ws_closed[h]) active_ws_list.push_back(h);
    }

    std::vector<double> Prc, Prho;
    std::vector<int64_t> Plt, Plp, Pla, Ptm, Pd, Pnode, Pnw, Pz, Pcr, Ppar, Pnext;
    std::vector<Mask128> Pmask;
    std::vector<uint8_t> Pdom;
    Prc.reserve(1 << 14);
    Prho.reserve(1 << 14);
    Pmask.reserve(1 << 14);
    Pdom.reserve(1 << 14);

    auto push = [&](double rc, double rho, int64_t lt, int64_t lp, int64_t la,
                    int64_t tm, int64_t d, int64_t nd, Mask128 m, int64_t w,
                    int64_t lz, int64_t cr, int64_t par, int64_t nx) -> int64_t {
        Prc.push_back(rc); Prho.push_back(rho);
        Plt.push_back(lt); Plp.push_back(lp); Pla.push_back(la);
        Ptm.push_back(tm); Pd.push_back(d); Pnode.push_back(nd);
        Pmask.push_back(m); Pnw.push_back(w); Pz.push_back(lz); Pcr.push_back(cr);
        Ppar.push_back(par); Pnext.push_back(nx); Pdom.push_back(0);
        return static_cast<int64_t>(Prc.size()) - 1;
    };

    std::unordered_map<BucketKey, int64_t, BucketKeyHash> head;
    head.reserve(1 << 14);
    push(fixed_cost - sig_class, sc, 0, 0, 0, 0, 0, 0, Mask128{0ULL, 0ULL}, 0, -1, 0, -1, -1);

    std::vector<int64_t> front{0}, nxt;
    std::vector<double> orc;
    std::vector<int64_t> opar;
    bool hit_limit = false;

    while (!front.empty() && !hit_limit) {
        nxt.clear();
        for (int64_t li : front) {
            if (Pdom[li]) continue;
            const double rc = Prc[li];
            const double rho = Prho[li];
            const int64_t lt = Plt[li], lp = Plp[li], la = Pla[li];
            const int64_t tm = Ptm[li], dirty = Pd[li], node = Pnode[li];
            const int64_t nw = Pnw[li], lz = Pz[li], cr = Pcr[li];
            const Mask128 mask = Pmask[li];

            // Close route to depot 0 (G3: requires dirty == 0; G2: return risk <= eps; G5: <= HOR)
            if (node != 0 && dirty == 0) {
                const int64_t t_ret = tm + DIST[node * NN + 0];
                const double r0 = rho * DEC[node * NN + 0] * 100.0;
                if (t_ret <= HOR && r0 <= eps + 1e-9 && !mask.empty()) {
                    const double rc2 = rc + static_cast<double>(CST[node * NN + 0]);
                    if (rc2 < -1e-6) {
                        orc.push_back(rc2);
                        opar.push_back(li);
                    }
                }
            }

            // Extend to eligible farms (G2, G4, G5, G6, G7, G9)
            for (int64_t b : farm_succ[node]) {
                const int64_t idx0 = b - 1;
                if (mask.has_bit(idx0)) continue;
                const int64_t lt2 = lt + QF[b];
                const int64_t lp2 = lp + QP[b];
                const int64_t la2 = la + QA[b];
                if (lt2 > CAP_TOT || lp2 > CAP_P || la2 > CAP_A) continue;

                const int64_t arr = tm + DIST[node * NN + b];
                if (arr > TW_DUE[b]) continue;
                const int64_t t_start = (arr < TW_READY[b]) ? TW_READY[b] : arr;
                const int64_t t2 = t_start + SERV[b];
                if (t2 + DIST[b * NN + 0] > HOR) continue;

                const int64_t zb = ZONE[b];
                const int64_t cr2 = (lz >= 0 && zb != lz) ? (cr + 1) : cr;
                if (cr2 > C_MAX_CROSS) continue;

                const double rr = rho * DEC[node * NN + b];
                if (100.0 * rr * GS[b] > eps + 1e-9) continue;

                double nrc = rc + static_cast<double>(CST[node * NN + b]) - pi[b];
                if (n_sr > 0) {
                    const uint64_t bit_lo = (idx0 < 64) ? (1ULL << idx0) : 0ULL;
                    const uint64_t bit_hi = (idx0 >= 64) ? (1ULL << (idx0 - 64)) : 0ULL;
                    for (int64_t s = 0; s < n_sr; ++s) {
                        if (((sr_lo[s] & bit_lo) | (sr_hi[s] & bit_hi)) != 0ULL
                            && mask.popcount_and(sr_lo[s], sr_hi[s]) == 1) {
                            nrc -= sr_duals[s];
                        }
                    }
                }

                const double nrho = S[b] + (1.0 - S[b]) * rr;
                const int64_t nd = dirty | HIGH[b];
                const Mask128 nm = mask.with_bit(idx0);

                // If farm is high-risk, verify at least one active wash station is reachable in time
                if (nd != 0) {
                    bool can_wash = false;
                    if (nw < wcap) {
                        for (int64_t h : active_ws_list) {
                            if (t2 + DIST[b * NN + h] + WASH_TIME + DIST[h * NN + 0] <= HOR) {
                                can_wash = true;
                                break;
                            }
                        }
                    }
                    if (!can_wash) continue;
                }

                BucketKey key{nm, static_cast<int32_t>(b), static_cast<int32_t>(nw), static_cast<int32_t>(zb)};
                auto it = head.find(key);
                int64_t bhead = (it == head.end()) ? -1 : it->second;
                bool dom = false;
                for (int64_t o = bhead; o >= 0; o = Pnext[o]) {
                    if (Prc[o] <= nrc + 1e-9 && Plt[o] <= lt2 && Plp[o] <= lp2 && Pla[o] <= la2
                        && Ptm[o] <= t2 && Prho[o] <= nrho + 1e-12 && Pd[o] <= nd && Pcr[o] <= cr2) {
                        dom = true;
                        break;
                    }
                }
                if (dom) continue;

                int64_t prev = -1;
                for (int64_t o = bhead; o >= 0;) {
                    int64_t nx = Pnext[o];
                    if (nrc <= Prc[o] + 1e-9 && lt2 <= Plt[o] && lp2 <= Plp[o] && la2 <= Pla[o]
                        && t2 <= Ptm[o] && nrho <= Prho[o] + 1e-12 && nd <= Pd[o] && cr2 <= Pcr[o]) {
                        Pdom[o] = 1;
                        if (prev < 0) bhead = nx;
                        else Pnext[prev] = nx;
                    } else {
                        prev = o;
                    }
                    o = nx;
                }
                int64_t id = push(nrc, nrho, lt2, lp2, la2, t2, nd, b, nm, nw, zb, cr2, li, bhead);
                head[key] = id;
                nxt.push_back(id);
                if (max_labels > 0 && static_cast<int64_t>(Prc.size()) >= max_labels) {
                    hit_limit = true;
                    break;
                }
            }
            if (hit_limit) break;

            // Extend to fixed active C&D wash stations (G1, G3, G5)
            if (nw < wcap && node >= 1 && node <= n_farms) {
                for (int64_t h : active_ws_list) {
                    const int64_t t2 = tm + DIST[node * NN + h] + WASH_TIME;
                    if (t2 + DIST[h * NN + 0] > HOR) continue;
                    const double nrc = rc + static_cast<double>(CST[node * NN + h]) - mu[h];
                    const double nrho = rho * DEC[node * NN + h] * dH;
                    const int64_t nnw = nw + 1;

                    BucketKey key{mask, static_cast<int32_t>(h), static_cast<int32_t>(nnw), static_cast<int32_t>(lz)};
                    auto it = head.find(key);
                    int64_t bhead = (it == head.end()) ? -1 : it->second;
                    bool dom = false;
                    for (int64_t o = bhead; o >= 0; o = Pnext[o]) {
                        if (Prc[o] <= nrc + 1e-9 && Plt[o] <= lt && Plp[o] <= lp && Pla[o] <= la
                            && Ptm[o] <= t2 && Prho[o] <= nrho + 1e-12 && Pd[o] <= 0 && Pcr[o] <= cr) {
                            dom = true;
                            break;
                        }
                    }
                    if (dom) continue;

                    int64_t prev = -1;
                    for (int64_t o = bhead; o >= 0;) {
                        int64_t nx = Pnext[o];
                        if (nrc <= Prc[o] + 1e-9 && lt <= Plt[o] && lp <= Plp[o] && la <= Pla[o]
                            && t2 <= Ptm[o] && nrho <= Prho[o] + 1e-12 && 0 <= Pd[o] && cr <= Pcr[o]) {
                            Pdom[o] = 1;
                            if (prev < 0) bhead = nx;
                            else Pnext[prev] = nx;
                        } else {
                            prev = o;
                        }
                        o = nx;
                    }
                    int64_t id = push(nrc, nrho, lt, lp, la, t2, 0, h, mask, nnw, lz, cr, li, bhead);
                    head[key] = id;
                    nxt.push_back(id);
                    if (max_labels > 0 && static_cast<int64_t>(Prc.size()) >= max_labels) {
                        hit_limit = true;
                        break;
                    }
                }
            }
        }
        if (hit_limit) break;

        // Beam pruning: keep top reduced-cost labels per step
        std::stable_sort(nxt.begin(), nxt.end(), [&](int64_t a, int64_t b) { return Prc[a] < Prc[b]; });
        if (static_cast<int64_t>(nxt.size()) > beam) nxt.resize(beam);
        front.swap(nxt);
    }

    const size_t no = orc.size();
    std::vector<std::vector<int64_t>> paths(no);
    for (size_t k = 0; k < no; ++k) {
        std::vector<int64_t> p;
        for (int64_t li = opar[k]; li >= 0; li = Ppar[li]) p.push_back(Pnode[li]);
        std::reverse(p.begin(), p.end());
        p.push_back(0);
        paths[k] = std::move(p);
    }
    std::vector<size_t> ord(no);
    for (size_t i = 0; i < no; ++i) ord[i] = i;
    std::sort(ord.begin(), ord.end(), [&](size_t a, size_t b) {
        if (orc[a] != orc[b]) return orc[a] < orc[b];
        return paths[a] < paths[b];
    });
    std::set<std::vector<int64_t>> seen;
    int64_t m = 0;
    for (size_t k : ord) {
        if (static_cast<int>(paths[k].size()) <= MAXP && seen.insert(paths[k]).second) {
            out_rc[m] = orc[k];
            for (int j = 0; j < MAXP; ++j) {
                out_paths[m * MAXP + j] = (j < static_cast<int>(paths[k].size())) ? paths[k][j] : -1;
            }
            ++m;
        }
        if (m >= maxcols) break;
    }
    *n_out = m;
    return static_cast<int64_t>(Prc.size());
}
