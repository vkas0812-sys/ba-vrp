# List of Symbols

| Symbol | Definition |
| :--- | :--- |
| $V, V_{\text{depot}}, V_{\text{farm}}$ | Physical node set, feed-mill depot set, and customer livestock farm set |
| $V_{\text{low}}, V_{\text{med}}, V_{\text{high}}$ | Low (`F1`), Medium (`F2`), and High (`F3`, "red") biosecurity risk farm tiers |
| $V_{\text{small}}$ | Rural-road farms accessible only by small-class vehicles |
| $W, \bar{W}, \bar{y}_w$ | Candidate C&D wash-station set, fixed active subset, and exogenous operational indicator ($\bar{y}_w \in \{0, 1\}$) |
| $N_{\text{virt}}, \mathcal{W}_w^{\text{slot}}, w^{(s)}$ | Virtual node set duplicating C&D wash stations into indexed visit-slot copies $w^{(s)} \in \mathcal{W}_w^{\text{slot}}$ ($s = 1, \dots, \text{ws\_cap}$) |
| $K, T, M_{\text{veh}}$ | Physical truck fleet, daily trip slots per truck, and virtual vehicle trips ($K \times T$) |
| $\mathcal{R}, \mathcal{R}_{\text{sky}}$ | Set of elementary biosecure routes and non-dominated route skyline pool |
| $d_{ij}, c_{ij}, t_{ij}$ | Distance, travel cost, and travel time along directed arc $(i, j)$ |
| $c_{\text{wash}}, F_{\text{out}}$ | On-route C&D wash service fee and fixed outsourced-trip dispatch surcharge |
| $Q_m^c, Q_m^{\text{total}}, q_i^c$ | Compartment and total capacities of trip $m$, and farm $i$ demand in compartment $c$ |
| $[a_i, b_i], \tau_i, t_{\text{reload}}, H$ | Farm service time window, stop duration, inter-trip depot reload buffer, and shift horizon |
| $\text{ws\_cap}, w_{\max}, C_{\max}^{\text{cross}}$ | Per-station daily wash slot cap, maximum washes per route, and biosecurity zone-crossing cap |
| $(T, I, F)$ | Single-Valued Neutrosophic Set truth, indeterminacy, and falsity memberships in $[0, 1]^3$ |
| $\tilde{z} = (z^L, z^M, z^R)$ | Triangular Fuzzy Number with lower, modal, and upper bounds |
| $U_\alpha(\tilde{z}), \alpha$ | Conservative right $\alpha$-cut reduction $z^R - \alpha(z^R - z^M)$ at confidence parameter $\alpha \in [0, 1]$ |
| $s_i, g_i, \text{Sus}_j$ | Crisp right-$\alpha$-cut viral load leaving farm $i$, shedding factor, and receiving-farm susceptibility |
| $s_{\text{clean}}, \delta_h, \lambda$ | Clean depot baseline load ($0.150$), imperfect C&D residual fraction at station $h$, and distance decay rate ($0.005\text{ km}^{-1}$) |
| $\rho_i^m, z_i^m, \oplus$ | Continuous vehicle contamination state ($\rho \in [0, 1]$), dirty-depot flag ($z \in \{0, 1\}$), and bounded algebraic sum $\rho \oplus s = s + (1 - s)\rho$ |
| $R_{ij}(\rho), \omega_r$ | Path-dependent arc biosecurity exposure risk and peak arc risk of elementary route $r$ |
| $x_{ij}^m, x_r$ | Binary arc-flow variable for trip $m$ and binary Set-Partitioning route-selection variable for route $r$ |
| $a_{ir}, w_{hr}, M_r$ | Farm coverage indicator, station-$h$ wash count, and visited-farm bitmask of route $r$ |
| $Z_{\text{cost}}, \Omega, \varepsilon, \Omega_{\max}$ | Total daily logistics cost, peak arc biosecurity risk ($\max_r \omega_r x_r$), risk ceiling, and maximum veterinary risk bound |
| $[\Omega_L, \Omega_M, \Omega_R]$ | Ex-post 3-point TFN risk interval auditing pre-MIP defuzzification spread |
