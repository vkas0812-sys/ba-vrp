// Generalized Exact C++17 ESPPRC Pricer for BA-VRP Contamination-Memory Model
// Supports arbitrary n_farms (1..30), n_ws (1..16), sparse hash dominance buckets,
// exact load-based completion-slack time clamping, and zero-state-overhead 3-farm Subset-Row cut duals.
// Build: g++ -O3 -std=c++17 -Wall -Wextra -Werror -shared -fPIC bavrp_sr_price_gen.cpp -o libbavrpsrprice_gen.so

#include <algorithm>
#include <cstdint>
#include <set>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {
constexpr int MAXP = 32;

inline uint64_t pack_key(int64_t node, uint64_t mask, int64_t nw) {
    return (static_cast<uint64_t>(node) << 34) | (mask << 4) | static_cast<uint64_t>(nw & 15);
}
} // namespace

extern "C" int64_t price_sr_bp_gen_cpp(
    int64_t n_farms, int64_t n_ws,
    const double* DEC, const int64_t* CST, const int64_t* TT, const int64_t* QF,
    const double* S, const double* GS, const int64_t* HIGH,
    const int64_t* ws_closed,          // length NN: 1 if closed, 0 if open
    const int64_t* arc_forbid,         // length NN*NN (or nullptr): 1 if arc (u->v) forbidden
    const double* arc_dual,            // length NN*NN (or nullptr): LP marginals of x_uv >= 1 (subtracted from rc)
    const double* pi,                  // length NN: farm duals (1..n_farms)
    const double* mu,                  // length NN: station duals (n_farms+1..n_farms+n_ws, <= 0)
    double sig,                        // vehicle dual (<= 0)
    int64_t n_sr,                      // number of active 3-farm Subset-Row cuts
    const uint64_t* sr_masks,          // length n_sr: farm triple bitmasks
    const double* sr_duals,            // length n_sr: LP marginals psi_t <= 0
    double eps, double sc, double dH,
    int exact, int64_t HOR, int64_t CAP, int64_t beam, int64_t wcap, int64_t maxcols, int64_t max_labels,
    double* out_rc, int64_t* out_paths, int64_t* n_out, int64_t* out_complete
) {
    const int64_t NN = 1 + n_farms + n_ws;
    int64_t max_tt = 0;
    for (int64_t i = 0; i < NN * NN; ++i) {
        if (TT[i] > max_tt) max_tt = TT[i];
    }

    std::vector<std::pair<int64_t, uint64_t>> pos_farms;
    uint64_t zero_dem_mask = 0ULL;
    for (int64_t f = 1; f <= n_farms; ++f) {
        if (QF[f] == 0) {
            zero_dem_mask |= (1ULL << (f - 1));
        } else {
            pos_farms.emplace_back(QF[f], 1ULL << (f - 1));
        }
    }
    std::sort(pos_farms.begin(), pos_farms.end(),
              [](const auto& a, const auto& b) { return a.first < b.first; });

    auto eff_time = [&](int64_t tm, uint64_t mask, int64_t load, int64_t nw) -> int64_t {
        int64_t rem_cap = CAP - load;
        int64_t max_rem_farms = static_cast<int64_t>(__builtin_popcountll(zero_dem_mask & (~mask)));
        int64_t acc = 0;
        for (const auto& [q, bit] : pos_farms) {
            if (mask & bit) continue;
            if (acc + q > rem_cap) break;
            acc += q;
            ++max_rem_farms;
        }
        int64_t wash_rem = std::max<int64_t>(0, wcap - nw);
        int64_t safe = HOR - (max_rem_farms + wash_rem + 1) * max_tt;
        return (tm <= safe) ? 0 : tm;
    };

    std::vector<double> Prc, Prho;
    std::vector<int64_t> Pload, Ptm, Peff, Pd, Pnode, Pnw, Ppar, Pnext;
    std::vector<uint64_t> Pmask;
    std::vector<uint8_t> Pdom;
    Prc.reserve(1 << 15);
    Prho.reserve(1 << 15);
    Pmask.reserve(1 << 15);
    Pdom.reserve(1 << 15);

    auto push = [&](double rc, double rho, int64_t l, int64_t t, int64_t ef, int64_t d,
                    int64_t nd, uint64_t m, int64_t w, int64_t par, int64_t nx) -> int64_t {
        Prc.push_back(rc); Prho.push_back(rho); Pload.push_back(l); Ptm.push_back(t); Peff.push_back(ef);
        Pd.push_back(d); Pnode.push_back(nd); Pmask.push_back(m); Pnw.push_back(w);
        Ppar.push_back(par); Pnext.push_back(nx); Pdom.push_back(0);
        return static_cast<int64_t>(Prc.size()) - 1;
    };

    // Disable fast RC pruning when arc_dual is active to guarantee 100% dual soundness under >= 1 arc branching
    bool can_rc_prune = (arc_dual == nullptr);
    if (can_rc_prune) {
        for (int64_t h = n_farms + 1; h <= n_farms + n_ws; ++h) {
            if (mu[h] > 1e-9) { can_rc_prune = false; break; }
        }
        for (int64_t s = 0; s < n_sr; ++s) {
            if (sr_duals[s] > 1e-9) { can_rc_prune = false; break; }
        }
    }
    double min_ret_cost = 1e18;
    for (int64_t v = 1; v < NN; ++v) {
        double c0 = static_cast<double>(CST[v * NN + 0]);
        if (c0 < min_ret_cost) min_ret_cost = c0;
    }
    if (min_ret_cost > 1e17) min_ret_cost = 0.0;

    struct GainItem {
        double ratio;
        double gain;
        int64_t q;
        uint64_t bit;
    };
    std::vector<GainItem> pos_gains;
    std::vector<std::pair<double, uint64_t>> zero_gains;
    if (can_rc_prune) {
        for (int64_t b = 1; b <= n_farms; ++b) {
            int64_t min_in = 1000000000LL;
            for (int64_t u = 0; u < NN; ++u) {
                if (u == b) continue;
                if (arc_forbid != nullptr && arc_forbid[u * NN + b]) continue;
                int64_t cuv = CST[u * NN + b];
                if (cuv < min_in) min_in = cuv;
            }
            double g = pi[b] - static_cast<double>(min_in);
            if (g > 1e-9) {
                uint64_t bit = 1ULL << (b - 1);
                if (QF[b] <= 0) {
                    zero_gains.emplace_back(g, bit);
                } else {
                    pos_gains.push_back({g / static_cast<double>(QF[b]), g, QF[b], bit});
                }
            }
        }
        std::sort(pos_gains.begin(), pos_gains.end(),
                  [](const GainItem& a, const GainItem& b) { return a.ratio > b.ratio; });
    }

    auto max_future_gain = [&](uint64_t mask, int64_t rem_cap) -> double {
        double ub = 0.0;
        for (const auto& [g, bit] : zero_gains) {
            if (!(mask & bit)) ub += g;
        }
        int64_t r = rem_cap;
        for (const auto& it : pos_gains) {
            if (mask & it.bit) continue;
            if (r <= 0) break;
            if (it.q <= r) {
                ub += it.gain;
                r -= it.q;
            } else {
                ub += it.ratio * static_cast<double>(r);
                break;
            }
        }
        return ub;
    };

    std::unordered_map<uint64_t, int64_t> head;
    head.reserve(1 << 15);
    push(0.0 - sig, sc, 0, 0, 0, 0, 0, 0ULL, 0, -1, -1);

    std::vector<int64_t> front{0}, nxt;
    std::vector<double> orc;
    std::vector<int64_t> opar;
    bool complete = true;

    while (!front.empty()) {
        nxt.clear();
        for (int64_t li : front) {
            if (Pdom[li]) continue;
            double rc = Prc[li], rho = Prho[li];
            int64_t load = Pload[li], tm = Ptm[li], dirty = Pd[li], node = Pnode[li], nw = Pnw[li];
            uint64_t mask = Pmask[li];

            if (can_rc_prune && node != 0) {
                double best_rc_lb = rc + min_ret_cost - max_future_gain(mask, CAP - load);
                if (best_rc_lb >= -1e-6) continue;
            }

            if (node != 0 && dirty == 0 && (arc_forbid == nullptr || !arc_forbid[node * NN + 0])) {
                double r0 = rho * DEC[node * NN + 0] * 100.0;
                int64_t t2 = tm + TT[node * NN + 0];
                if (r0 <= eps + 1e-9 && t2 <= HOR) {
                    double rc2 = rc + static_cast<double>(CST[node * NN + 0])
                               - (arc_dual != nullptr ? arc_dual[node * NN + 0] : 0.0);
                    if (rc2 < -1e-6 && mask != 0ULL) {
                        orc.push_back(rc2);
                        opar.push_back(li);
                    }
                }
            }

            // Extend to farms 1..n_farms
            for (int64_t b = 1; b <= n_farms; ++b) {
                uint64_t bit = 1ULL << (b - 1);
                if (mask & bit) continue;
                if (arc_forbid != nullptr && arc_forbid[node * NN + b]) continue;
                int64_t l2 = load + QF[b];
                if (l2 > CAP) continue;
                int64_t t2 = tm + TT[node * NN + b];
                if (t2 + TT[b * NN + 0] > HOR) continue;
                double rr = rho * DEC[node * NN + b];
                if (100.0 * rr * GS[b] > eps + 1e-9) continue;

                double nrc = rc + static_cast<double>(CST[node * NN + b]) - pi[b]
                           - (arc_dual != nullptr ? arc_dual[node * NN + b] : 0.0);
                for (int64_t s = 0; s < n_sr; ++s) {
                    uint64_t tm_s = sr_masks[s];
                    if ((tm_s & bit) && __builtin_popcountll(mask & tm_s) == 1) {
                        nrc -= sr_duals[s];
                    }
                }
                double nrho = S[b] + (1.0 - S[b]) * rr;
                int64_t nd = dirty | HIGH[b];
                uint64_t nm = mask | bit;
                if (can_rc_prune && (nrc + min_ret_cost - max_future_gain(nm, CAP - l2) >= -1e-6)) {
                    continue;
                }
                int64_t ef2 = eff_time(t2, nm, l2, nw);
                uint64_t key = pack_key(b, nm, nw);

                auto it = head.find(key);
                int64_t bhead = (it == head.end()) ? -1 : it->second;
                bool dom = false;
                for (int64_t o = bhead; o >= 0; o = Pnext[o]) {
                    if (Prc[o] <= nrc + 1e-9 && Pload[o] <= l2 && Peff[o] <= ef2
                        && Prho[o] <= nrho + 1e-12 && Pd[o] <= nd) {
                        dom = true;
                        break;
                    }
                }
                if (dom) continue;

                int64_t prev = -1;
                for (int64_t o = bhead; o >= 0;) {
                    int64_t nx = Pnext[o];
                    if (nrc <= Prc[o] + 1e-9 && l2 <= Pload[o] && ef2 <= Peff[o]
                        && nrho <= Prho[o] + 1e-12 && nd <= Pd[o]) {
                        Pdom[o] = 1;
                        if (prev < 0) bhead = nx;
                        else Pnext[prev] = nx;
                    } else {
                        prev = o;
                    }
                    o = nx;
                }
                int64_t id = push(nrc, nrho, l2, t2, ef2, nd, b, nm, nw, li, bhead);
                head[key] = id;
                nxt.push_back(id);
                if (max_labels > 0 && static_cast<int64_t>(Prc.size()) >= max_labels) {
                    complete = false;
                    break;
                }
            }
            if (!complete) break;

            // Extend to open wash stations (n_farms + 1 .. n_farms + n_ws)
            if (nw < wcap && node >= 1 && node <= n_farms) {
                for (int64_t h = n_farms + 1; h <= n_farms + n_ws; ++h) {
                    if (ws_closed[h]) continue;
                    if (arc_forbid != nullptr && arc_forbid[node * NN + h]) continue;
                    int64_t t2 = tm + TT[node * NN + h];
                    if (t2 + TT[h * NN + 0] > HOR) continue;
                    double nrc = rc + static_cast<double>(CST[node * NN + h]) - mu[h]
                               - (arc_dual != nullptr ? arc_dual[node * NN + h] : 0.0);
                    if (can_rc_prune && (nrc + min_ret_cost - max_future_gain(mask, CAP - load) >= -1e-6)) {
                        continue;
                    }
                    double nrho = rho * DEC[node * NN + h] * dH;
                    int64_t nnw = nw + 1;
                    int64_t ef2 = eff_time(t2, mask, load, nnw);
                    uint64_t key = pack_key(h, mask, nnw);

                    auto it = head.find(key);
                    int64_t bhead = (it == head.end()) ? -1 : it->second;
                    bool dom = false;
                    for (int64_t o = bhead; o >= 0; o = Pnext[o]) {
                        if (Prc[o] <= nrc + 1e-9 && Pload[o] <= load && Peff[o] <= ef2
                            && Prho[o] <= nrho + 1e-12 && Pd[o] <= 0) {
                            dom = true;
                            break;
                        }
                    }
                    if (dom) continue;

                    int64_t prev = -1;
                    for (int64_t o = bhead; o >= 0;) {
                        int64_t nx = Pnext[o];
                        if (nrc <= Prc[o] + 1e-9 && load <= Pload[o] && ef2 <= Peff[o]
                            && nrho <= Prho[o] + 1e-12 && 0 <= Pd[o]) {
                            Pdom[o] = 1;
                            if (prev < 0) bhead = nx;
                            else Pnext[prev] = nx;
                        } else {
                            prev = o;
                        }
                        o = nx;
                    }
                    int64_t id = push(nrc, nrho, load, t2, ef2, 0, h, mask, nnw, li, bhead);
                    head[key] = id;
                    nxt.push_back(id);
                    if (max_labels > 0 && static_cast<int64_t>(Prc.size()) >= max_labels) {
                        complete = false;
                        break;
                    }
                }
            }
            if (!complete) break;
        }
        if (!complete) break;
        if (!exact) {
            std::stable_sort(nxt.begin(), nxt.end(), [&](int64_t a, int64_t b) { return Prc[a] < Prc[b]; });
            if (static_cast<int64_t>(nxt.size()) > beam) nxt.resize(beam);
        }
        front.swap(nxt);
    }

    size_t no = orc.size();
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
    if (out_complete != nullptr) *out_complete = (exact && complete) ? 1 : 0;
    return static_cast<int64_t>(Prc.size());
}

extern "C" int64_t price_sr_gen_cpp(
    int64_t n_farms, int64_t n_ws,
    const double* DEC, const int64_t* CST, const int64_t* TT, const int64_t* QF,
    const double* S, const double* GS, const int64_t* HIGH,
    const int64_t* ws_closed,
    const double* pi, const double* mu, double sig,
    int64_t n_sr, const uint64_t* sr_masks, const double* sr_duals,
    double eps, double sc, double dH,
    int exact, int64_t HOR, int64_t CAP, int64_t beam, int64_t wcap, int64_t maxcols, int64_t max_labels,
    double* out_rc, int64_t* out_paths, int64_t* n_out, int64_t* out_complete
) {
    return price_sr_bp_gen_cpp(
        n_farms, n_ws, DEC, CST, TT, QF, S, GS, HIGH, ws_closed,
        nullptr, nullptr,
        pi, mu, sig, n_sr, sr_masks, sr_duals, eps, sc, dH,
        exact, HOR, CAP, beam, wcap, maxcols, max_labels,
        out_rc, out_paths, n_out, out_complete
    );
}

