#!/usr/bin/env python3
"""Lightweight HTTP server for the BA-VRP Interactive Defense & Partner Web App.

Zero external web-framework dependencies (uses Python stdlib ThreadingHTTPServer)
so the Docker `app` image stays slim while calling the native C++17 engines directly.

Usage:
    python3 -m app.server --host 0.0.0.0 --port 8501
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import subprocess
import sys
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.solver_service import (
    ensure_all_engines,
    get_catalog,
    run_verification,
    solve_canonical_exact,
    solve_full_ch4,
    solve_largescale_9c,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


class BaVrpRequestHandler(BaseHTTPRequestHandler):
    server_version = "BA-VRP-App/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        sys.stderr.write(f"[BA-VRP-APP] {self.address_string()} - {format % args}\n")

    def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        if length > 2_000_000:
            raise ValueError("Request payload too large.")
        raw = self.rfile.read(length).decode("utf-8")
        data = json.loads(raw) if raw.strip() else {}
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/") or "index.html"
        target = (STATIC_DIR / clean).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return
        mime, _ = mimetypes.guess_type(str(target))
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
            content_type += "; charset=utf-8"
        raw = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            if path == "/api/health":
                self._send_json({"status": "ok", "service": "ba-vrp-interactive-app"})
                return
            if path == "/api/catalog":
                self._send_json(get_catalog())
                return
            if path == "/" or path.startswith("/static/"):
                rel = "index.html" if path == "/" else path[len("/static/"):]
                self._serve_static(rel)
                return
            self._send_json({"error": f"Unknown endpoint: {path}"}, status=HTTPStatus.NOT_FOUND)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._send_json({"error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            body = self._read_json_body()
            if path == "/api/solve/canonical":
                delta_raw = body.get("delta_h_override")
                delta_h = None if (delta_raw is None or delta_raw == "") else float(delta_raw)
                res = solve_canonical_exact(
                    mode=str(body.get("mode", "memory")),
                    scenario=str(body.get("scenario", "notebook_baseline")),
                    use_alpha_cut=bool(body.get("use_alpha_cut", False)),
                    alpha=float(body.get("alpha", 0.80)),
                    delta_h_override=delta_h,
                    active_ws=body.get("active_ws"),
                    eps_max=float(body.get("eps_max", 58.0)),
                )
                self._send_json(res)
                return

            if path == "/api/solve/full-ch4":
                res = solve_full_ch4(
                    eps=float(body.get("eps", 35.0)),
                    fuzzy_mode=int(body.get("fuzzy_mode", 2)),
                    alpha=float(body.get("alpha", 0.80)),
                    beta=float(body.get("beta", 0.90)),
                    c_max_cross=int(body.get("c_max_cross", 2)),
                    active_ws=body.get("active_ws"),
                )
                self._send_json(res)
                return

            if path == "/api/solve/largescale":
                res = solve_largescale_9c(
                    instance_id=str(body.get("instance_id", "vrp9_n100_01")),
                    budget_s=float(body.get("budget_s", 2.0)),
                    alpha=float(body.get("alpha", 0.80)),
                    seed=int(body.get("seed", 42)),
                )
                self._send_json(res)
                return

            if path == "/api/verify":
                res = run_verification(str(body.get("suite", "core_tests")))
                self._send_json(res)
                return

            self._send_json({"error": f"Unknown endpoint: {path}"}, status=HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
        except subprocess.TimeoutExpired:
            self._send_json({"error": "Solver timed out; try fewer active wash stations or a smaller eps cap."}, status=HTTPStatus.GATEWAY_TIMEOUT)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._send_json({"error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)


def create_server(host: str = "0.0.0.0", port: int = 8501) -> ThreadingHTTPServer:
    ensure_all_engines()
    return ThreadingHTTPServer((host, port), BaVrpRequestHandler)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run BA-VRP interactive web app.")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8501, help="Bind port (default: 8501)")
    args = parser.parse_args()

    srv = create_server(args.host, args.port)
    print(f"BA-VRP Interactive Web App listening on http://{args.host}:{args.port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down BA-VRP Interactive Web App...", flush=True)
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
