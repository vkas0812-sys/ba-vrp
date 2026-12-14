// Exact C++17 ESPPRC Pricer for BA-VRP Contamination-Memory Model with:
// 1. Exact Completion-Slack Time Clamping
// 2. Active Wash-Station Mask (supports both Fixed-Station VRP and Full 10-Station LRP)
// 3. EXACT State-Space-Robust 3-Farm Subset-Row Cut Duals (Jepsen et al. 2008 / Vuong & Ngo 2026 regret_bound.py):
//    Since buckets already index the exact 12-bit visited farm mask `nm`, any 3-farm SR cut
//    sum_{r: |M_r cap T| >= 2} x_r <= 1 (dual psi_t <= 0) simply subtracts psi_t (i.e. adds -psi_t >= 0 to rc)
//    at the exact step where |M cap T| transitions from 1 to 2 — ZERO extra state dimensions!
// Build: g++ -O3 -std=c++17 -shared -fPIC ch4_sr_price.cpp -o libch4srprice.so

#include <algorithm>
#include <cstdint>
#include <set>
#include <vector>

namespace {
constexpr int NN = 23;
constexpr int MAXP = 20;
constexpr int ODD_FARM_MASK  = 0b010101010101;
constexpr int EVEN_FARM_MASK = 0b101010101010;
} // namespace

extern "C" int64_t price_sr_cpp(
    const double* DEC, const int64_t* CST, const int64_t* TT, const int64_t* QF,
    const double* S, const double* GS, const int64_t* HIGH,
    const int64_t* ws_closed,          // length 23: 1 if wash station h is closed, 0 if open
    const double* pi,                  // length 23: farm duals (1..12)
    const double* mu,                  // length 23: station duals (13..22, <= 0)
    double sig,                        // vehicle dual (<= 0)
    int64_t n_sr,                      // number of active 3-farm Subset-Row cuts
    const int64_t* sr_masks,           // length n_sr: 12-bit farm triple masks
    const double* sr_duals,            // length n_sr: LP marginals psi_t <= 0
    double eps, double sc, double dH,
    int exact, int64_t HOR, int64_t CAP, int64_t beam, int64_t wcap, int64_t maxcols,
    double* out_rc, int64_t* out_paths, int64_t* n_out
) {
    int64_t max_tt = 0;
    for (int i = 0; i < NN * NN; ++i) if (TT[i] > max_tt) max_tt = TT[i];

    auto eff_time = [&](int64_t tm, int64_t mask, int64_t load, int64_t nw) -> int64_t {
        int64_t odd_rem = std::min((CAP - load) / 15, (int64_t)(6 - __builtin_popcount((unsigned)(mask & ODD_FARM_MASK))));
        int64_t even_rem = 6 - __builtin_popcount((unsigned)(mask & EVEN_FARM_MASK));
        int64_t wash_rem = std::max<int64_t>(0, wcap - nw);
        int64_t safe = HOR - (odd_rem + even_rem + wash_rem + 1) * max_tt;
        return (tm <= safe) ? 0 : tm;
    };

    // Precompute for each (old_mask_check, farm b) or fast loop over n_sr (n_sr <= 40, ultra fast!)
    std::vector<double> Prc, Prho;
    std::vector<int64_t> Pload, Ptm, Peff, Pd, Pnode, Pmask, Pnw, Ppar, Pnext;
    Prc.reserve(1 << 15); Prho.reserve(1 << 15);
    auto push = [&](double rc, double rho, int64_t l, int64_t t, int64_t ef, int64_t d, int64_t nd, int64_t m, int64_t w, int64_t par, int64_t nx) {
        Prc.push_back(rc); Prho.push_back(rho); Pload.push_back(l); Ptm.push_back(t); Peff.push_back(ef);
        Pd.push_back(d); Pnode.push_back(nd); Pmask.push_back(m); Pnw.push_back(w); Ppar.push_back(par); Pnext.push_back(nx);
        return (int64_t)Prc.size() - 1;
    };

    std::vector<int64_t> head(NN * 4096 * 3, -1);
    push(0.0 - sig, sc, 0, 0, 0, 0, 0, 0, 0, -1, -1);
    std::vector<int64_t> front{0}, nxt;
    std::vector<double> orc;
    std::vector<int64_t> opar;

    while (!front.empty()) {
        nxt.clear();
        for (int64_t li : front) {
            double rc = Prc[li], rho = Prho[li];
            int64_t load = Pload[li], tm = Ptm[li], dirty = Pd[li], node = Pnode[li], mask = Pmask[li], nw = Pnw[li];
            if (node != 0 && dirty == 0) {
                double r0 = rho * DEC[node * NN + 0] * 100.0;
                int64_t t2 = tm + TT[node * NN + 0];
                if (r0 <= eps + 1e-9 && t2 <= HOR) {
                    double rc2 = rc + (double)CST[node * NN + 0];
                    if (rc2 < -1e-6 && mask != 0) {
                        orc.push_back(rc2);
                        opar.push_back(li);
                    }
                }
            }
            // Extend to farms 1..12
            for (int b = 1; b <= 12; ++b) {
                int64_t bit = 1LL << (b - 1);
                if (mask & bit) continue;
                int64_t l2 = load + QF[b];
                if (l2 > CAP) continue;
                int64_t t2 = tm + TT[node * NN + b];
                if (t2 + TT[b * NN + 0] > HOR) continue;
                double rr = rho * DEC[node * NN + b];
                if (100.0 * rr * GS[b] > eps + 1e-9) continue;

                double nrc = rc + (double)CST[node * NN + b] - pi[b];
                // Exact 3-Farm Subset-Row dual penalty when entering the 2nd farm of triple T!
                for (int64_t s = 0; s < n_sr; ++s) {
                    int64_t tm_s = sr_masks[s];
                    if ((tm_s & bit) && __builtin_popcountll((unsigned long long)(mask & tm_s)) == 1) {
                        nrc -= sr_duals[s]; // sr_duals[s] <= 0, so -sr_duals[s] >= 0
                    }
                }
                double nrho = S[b] + (1.0 - S[b]) * rr;
                int64_t nd = dirty | HIGH[b];
                int64_t nm = mask | bit;
                int64_t ef2 = eff_time(t2, nm, l2, nw);
                int64_t key = (b * 4096 + nm) * 3 + nw;

                bool dom = false;
                for (int64_t o = head[key]; o >= 0; o = Pnext[o]) {
                    if (Prc[o] <= nrc + 1e-9 && Pload[o] <= l2 && Peff[o] <= ef2 && Prho[o] <= nrho + 1e-12 && Pd[o] <= nd) {
                        dom = true; break;
                    }
                }
                if (dom) continue;
                int64_t prev = -1;
                for (int64_t o = head[key]; o >= 0;) {
                    int64_t nx = Pnext[o];
                    if (nrc <= Prc[o] + 1e-9 && l2 <= Pload[o] && ef2 <= Peff[o] && nrho <= Prho[o] + 1e-12 && nd <= Pd[o]) {
                        if (prev < 0) head[key] = nx;
                        else Pnext[prev] = nx;
                    } else prev = o;
                    o = nx;
                }
                int64_t id = push(nrc, nrho, l2, t2, ef2, nd, b, nm, nw, li, head[key]);
                head[key] = id;
                nxt.push_back(id);
            }
            // Extend to open wash stations 13..22
            if (nw < wcap && node >= 1 && node <= 12) {
                for (int h = 13; h <= 22; ++h) {
                    if (ws_closed[h]) continue;
                    int64_t t2 = tm + TT[node * NN + h];
                    if (t2 + TT[h * NN + 0] > HOR) continue;
                    double nrc = rc + (double)CST[node * NN + h] - mu[h];
                    double nrho = rho * DEC[node * NN + h] * dH;
                    int64_t nnw = nw + 1;
                    int64_t ef2 = eff_time(t2, mask, load, nnw);
                    int64_t key = (h * 4096 + mask) * 3 + nnw;

                    bool dom = false;
                    for (int64_t o = head[key]; o >= 0; o = Pnext[o]) {
                        if (Prc[o] <= nrc + 1e-9 && Pload[o] <= load && Peff[o] <= ef2 && Prho[o] <= nrho + 1e-12 && Pd[o] <= 0) {
                            dom = true; break;
                        }
                    }
                    if (dom) continue;
                    int64_t prev = -1;
                    for (int64_t o = head[key]; o >= 0;) {
                        int64_t nx = Pnext[o];
                        if (nrc <= Prc[o] + 1e-9 && load <= Pload[o] && ef2 <= Peff[o] && nrho <= Prho[o] + 1e-12 && 0 <= Pd[o]) {
                            if (prev < 0) head[key] = nx;
                            else Pnext[prev] = nx;
                        } else prev = o;
                        o = nx;
                    }
                    int64_t id = push(nrc, nrho, load, t2, ef2, 0, h, mask, nnw, li, head[key]);
                    head[key] = id;
                    nxt.push_back(id);
                }
            }
        }
        if (!exact) {
            std::stable_sort(nxt.begin(), nxt.end(), [&](int64_t a, int64_t b) { return Prc[a] < Prc[b]; });
            if ((int64_t)nxt.size() > beam) nxt.resize(beam);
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
        if (seen.insert(paths[k]).second) {
            out_rc[m] = orc[k];
            for (int j = 0; j < MAXP; ++j) out_paths[m * MAXP + j] = j < (int)paths[k].size() ? paths[k][j] : -1;
            ++m;
        }
        if (m >= maxcols) break;
    }
    *n_out = m;
    return (int64_t)Prc.size();
}
