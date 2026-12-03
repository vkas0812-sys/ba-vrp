"""Verbatim port of ch4_notebook.ipynb code cells 16 (risk matrix), 20 (OR-Tools LRP), 22 (k-sweep), 24 (details), 26 (C_facility).
Only change: parameters (farm_params, s_clean, delta_H) are passed in instead of globals; no logic edits."""
import itertools, numpy as np
from ortools.constraint_solver import routing_enums_pb2, pywrapcp
NB_FARM_PARAMS = {'high': {'s': 0.740, 'g': 0.870, 'sus': 0.916}, 'med': {'s': 0.330, 'g': 0.520, 'sus': 0.670},
                  'low': {'s': 0.280, 'g': 0.320, 'sus': 0.470}}
NB_S_CLEAN, NB_DELTA_H, LAMBDA = 0.150, 0.250, 0.005
nodes_category = {0: 'depot'}
for i in [3, 6, 9, 12]: nodes_category[i] = 'high'
for i in [2, 4, 10]: nodes_category[i] = 'med'
for i in [1, 5, 7, 8, 11]: nodes_category[i] = 'low'
for i in range(13, 23): nodes_category[i] = 'wash'
coords = {0: (50, 50), 1: (20, 30), 2: (80, 20), 3: (10, 80), 4: (90, 70), 5: (30, 10), 6: (70, 90), 7: (15, 60), 8: (85, 40),
          9: (40, 85), 10: (60, 15), 11: (25, 75), 12: (75, 85), 13: (35, 45), 14: (65, 55), 15: (45, 65), 16: (55, 35),
          17: (25, 40), 18: (75, 60), 19: (30, 70), 20: (70, 30), 21: (20, 85), 22: (80, 80)}
dist_matrix = np.array([[np.hypot(coords[i][0]-coords[j][0], coords[i][1]-coords[j][1]) for j in range(23)] for i in range(23)])

def risk_matrices(fp=NB_FARM_PARAMS, s_clean=NB_S_CLEAN, delta_H=NB_DELTA_H):
    n = 23; P = np.zeros((n, n)); R = np.zeros((n, n), dtype=int); F = ['high', 'med', 'low']
    for i in range(n):
        for j in range(n):
            if i == j: continue
            ci, cj = nodes_category.get(i, 'low'), nodes_category.get(j, 'low'); d = dist_matrix[i][j]
            if ci == 'high' and cj == 'depot': p = max(0.95*np.exp(-LAMBDA*d), 0.85)
            elif ci in F and cj in F: p = fp[ci]['s']*fp[ci]['g']*fp[cj]['sus']*np.exp(-LAMBDA*d)
            elif ci in F and cj == 'wash': p = fp[ci]['s']*fp[ci]['g']*delta_H*np.exp(-LAMBDA*d)
            elif ci == 'wash' and cj in F: p = s_clean*delta_H*fp[cj]['sus']*np.exp(-LAMBDA*d)
            elif ci == 'wash' and cj == 'depot': p = s_clean*delta_H*np.exp(-LAMBDA*d)
            elif ci == 'depot' and cj in F: p = s_clean*fp[cj]['sus']*np.exp(-LAMBDA*d)
            else: p = 0.05*np.exp(-LAMBDA*d)
            P[i, j] = p; R[i, j] = int(np.round(p*100))
    return P, R

FARMS = list(range(1, 13)); WASH_STATIONS = list(range(13, 23)); DEPOT_NODES = [0]
V2P = {0: 0}; v = 1
for f in FARMS: V2P[v] = f; v += 1
for w in WASH_STATIONS:
    for _ in range(2): V2P[v] = w; v += 1
NV = len(V2P); NUM_VEHICLES = 10
DEM = {'piglet': {}, 'adult': {}, 'backhaul': {}}
for v, p in V2P.items():
    DEM['piglet'][v] = 15 if (p in FARMS and p % 2 == 1) else 0
    DEM['adult'][v] = 10 if (p in FARMS and p % 2 == 0) else 0
    DEM['backhaul'][v] = 5 if p in {2, 5, 8, 11} else 0
CAPS = [40]*NUM_VEHICLES

def solve_lrp_for_subset(R, active_wash_nodes, eps=50, return_details=False):
    manager = pywrapcp.RoutingIndexManager(NV, NUM_VEHICLES, [0]*NUM_VEHICLES, [0]*NUM_VEHICLES)
    routing = pywrapcp.RoutingModel(manager); inactive = set(WASH_STATIONS) - set(active_wash_nodes)
    def dist_cb(a, b):
        pf, pt = V2P[manager.IndexToNode(a)], V2P[manager.IndexToNode(b)]
        if pf == pt: return 0
        if pt in inactive or pf in inactive: return 999999
        if R[pf][pt] > eps: return 999999
        d = int(dist_matrix[pf][pt]); return d + 30 if pt in WASH_STATIONS else d
    routing.SetArcCostEvaluatorOfAllVehicles(routing.RegisterTransitCallback(dist_cb))
    pi = routing.RegisterUnaryTransitCallback(lambda i: DEM['piglet'][manager.IndexToNode(i)])
    routing.AddDimensionWithVehicleCapacity(pi, 0, CAPS, True, 'Piglet_Compartment')
    def time_cb(a, b):
        pf, pt = V2P[manager.IndexToNode(a)], V2P[manager.IndexToNode(b)]
        if pf == pt: return 0
        t = int(dist_matrix[pf][pt])
        if pf in WASH_STATIONS: t += 20
        if pt not in DEPOT_NODES and pt not in WASH_STATIONS: t += 10
        return t
    routing.AddDimension(routing.RegisterTransitCallback(time_cb), 30, 800, False, 'Time')
    for vn in range(1, 13): routing.AddDisjunction([manager.NodeToIndex(vn)], 100000)
    sp = pywrapcp.DefaultRoutingSearchParameters()
    sp.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC; sp.time_limit.seconds = 1
    sol = routing.SolveWithParameters(sp)
    if not sol: return None
    total = 0; mx = 0; routes = []
    for vid in range(NUM_VEHICLES):
        idx = routing.Start(vid); nodes = []; rd = 0; rmx = 0
        while not routing.IsEnd(idx):
            n = manager.IndexToNode(idx); nx = sol.Value(routing.NextVar(idx)); nn = manager.IndexToNode(nx)
            p1, p2 = V2P[n], V2P[nn]; nodes.append(p1)
            if p1 != p2:
                d = int(dist_matrix[p1][p2]) + (30 if p2 in WASH_STATIONS else 0); rd += d; total += d
                rmx = max(rmx, R[p1][p2]); mx = max(mx, R[p1][p2])
            idx = nx
        nodes.append(V2P[manager.IndexToNode(idx)])
        cl = [nodes[0]]
        for x in nodes[1:]:
            if x != cl[-1]: cl.append(x)
        if len(cl) > 2: routes.append({'vehicle_id': vid, 'route': cl, 'distance': rd, 'max_risk': int(rmx)})
    served = sorted({x for r in routes for x in r['route'] if x in FARMS})
    if return_details:
        return {'routing_cost': total, 'max_risk': int(mx), 'num_vehicles_used': len(routes), 'routes': routes,
                'active_wash_stations': list(active_wash_nodes), 'farms_served': served}
    return {'routing_cost': total, 'max_risk': int(mx), 'n_served': len(served)}

def k_sweep(R, eps=50, ks=range(1, 11)):
    out = []
    for k in ks:
        best, bc = float('inf'), None
        for combo in itertools.combinations(WASH_STATIONS, k):
            r = solve_lrp_for_subset(R, combo, eps)
            if r and r['routing_cost'] < best: best, bc = r['routing_cost'], combo
        if bc: out.append({'k': k, 'best_combo': ', '.join(f'W{w-12}' for w in bc), 'best_nodes': list(bc), 'c_routing': int(best)})
    return out

def facility_sensitivity(lrp, rng=(20, 35, 48, 52, 53, 70)):
    res = []
    for c in rng:
        z, k = min((row['c_routing'] + row['k']*c, row['k']) for row in lrp)
        res.append({'c_facility': c, 'k_star': k, 'c_routing': next(r['c_routing'] for r in lrp if r['k'] == k), 'Z': z})
    return res
