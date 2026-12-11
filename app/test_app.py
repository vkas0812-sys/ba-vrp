#!/usr/bin/env python3
"""End-to-end integration tests for the BA-VRP Interactive Web App & REST API.

Starts the real ThreadingHTTPServer on an ephemeral localhost port and exercises
all three live C++17 solver tiers + independent validators + verification endpoints.
"""
from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request

from app.server import create_server


class TestBaVrpWebApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def _get(self, path: str) -> tuple[int, bytes, str]:
        with self.opener.open(f"{self.base}{path}", timeout=30) as resp:
            return resp.status, resp.read(), resp.headers.get("Content-Type", "")

    def _post_json(self, path: str, payload: dict) -> tuple[int, dict]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self.opener.open(req, timeout=60) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_health_and_static_assets(self) -> None:
        code, body, ctype = self._get("/api/health")
        self.assertEqual(code, 200)
        self.assertIn("application/json", ctype)
        self.assertEqual(json.loads(body)["status"], "ok")

        for asset, expect_ct in (("/", "text/html"), ("/static/app.js", "javascript"), ("/static/styles.css", "text/css")):
            sc, raw, ct = self._get(asset)
            self.assertEqual(sc, 200)
            self.assertIn(expect_ct, ct)
            self.assertGreater(len(raw), 500)

    def test_catalog_engines_and_lean_declarations(self) -> None:
        code, body, _ = self._get("/api/catalog")
        self.assertEqual(code, 200)
        cat = json.loads(body)
        self.assertEqual(cat["engines_ready"], 11)
        self.assertEqual(cat["engines_total"], 11)
        self.assertGreaterEqual(cat["lean_declaration_count"], 23)
        self.assertGreaterEqual(len(cat["canonical_scenarios"]), 5)
        self.assertGreaterEqual(len(cat["largescale_instances"]), 8)

    def test_canonical_static_exact_14_points(self) -> None:
        code, res = self._post_json(
            "/api/solve/canonical",
            {
                "mode": "static",
                "scenario": "notebook_baseline",
                "active_ws": [15, 22],
                "eps_max": 58.0,
            },
        )
        self.assertEqual(code, 200)
        self.assertTrue(res["all_verified"])
        self.assertEqual(res["n_pareto"], 14)
        self.assertIsNotNone(res["m0_baseline"]["cost"])
        self.assertTrue(all(pt["verified"] for pt in res["frontier"]))

    def test_canonical_memory_and_alpha_cut(self) -> None:
        code, res = self._post_json(
            "/api/solve/canonical",
            {
                "mode": "memory",
                "scenario": "notebook_baseline",
                "use_alpha_cut": True,
                "alpha": 0.50,
                "active_ws": [13, 18, 20],
                "eps_max": 58.0,
            },
        )
        self.assertEqual(code, 200)
        self.assertTrue(res["all_verified"])
        self.assertGreater(res["n_pareto"], 0)
        first = res["frontier"][0]
        self.assertIsNotNone(first["tfn_spread"])
        self.assertGreater(len(first["routes"][0]["steps"]), 2)

    def test_full_ch4_g1_g9_insolver_credibility(self) -> None:
        code, res = self._post_json(
            "/api/solve/full-ch4",
            {
                "eps": 35.0,
                "fuzzy_mode": 2,
                "alpha": 0.80,
                "beta": 0.90,
                "c_max_cross": 2,
                "active_ws": [13, 14, 15],
            },
        )
        self.assertEqual(code, 200)
        self.assertTrue(res["feasible"])
        self.assertTrue(res["verified"], msg=f"Violations: {res.get('violations')}")
        self.assertGreater(res["n_trips"], 0)
        self.assertLessEqual(res["eff_om"], 35.0 + 1e-6)

    def test_largescale_n100_evo_hgs_lns_9c(self) -> None:
        code, res = self._post_json(
            "/api/solve/largescale",
            {
                "instance_id": "vrp9_n100_01",
                "budget_s": 1.2,
                "alpha": 0.80,
                "seed": 42,
            },
        )
        self.assertEqual(code, 200)
        self.assertTrue(res["all_verified"])
        self.assertEqual(res["milp_calls"], 0)
        self.assertEqual(res["n_farms"], 100)
        self.assertGreater(res["n_pareto"], 0)

    def test_validation_guards_and_ref_verify(self) -> None:
        code, err = self._post_json("/api/solve/largescale", {"instance_id": "../../etc/passwd"})
        self.assertEqual(code, 400)
        self.assertIn("Invalid", err["error"])

        code2, ver = self._post_json("/api/verify", {"suite": "ref_sync"})
        self.assertEqual(code2, 200)
        self.assertTrue(ver["ok"], msg=ver)


if __name__ == "__main__":
    unittest.main()
