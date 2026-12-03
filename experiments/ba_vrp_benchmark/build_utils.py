"""Auto-build helper for native C++17 pricing & Pareto-profile cover engines."""
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def ensure_native_binaries() -> None:
    targets = [
        (HERE / "bavrp_profile_engine.cpp", HERE / "bavrp_profile_bin", ["-O3", "-std=c++17", "-Wall", "-Wextra", "-Werror"]),
        (HERE / "join_only.cpp", HERE / "join_only_bin", ["-O3", "-std=c++17", "-Wall", "-Wextra", "-Werror"]),
        (HERE / "ch4_sr_price.cpp", HERE / "libch4srprice.so", ["-O3", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC"]),
    ]
    for src, out, flags in targets:
        if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
            subprocess.run(["g++", *flags, str(src), "-o", str(out)], check=True)
