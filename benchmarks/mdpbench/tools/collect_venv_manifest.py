#!/usr/bin/env python3
"""Collect the mdpbench venv manifest (freeze, key versions, pip check).

Writes:
  manifests/venv_mdpbench_freeze.txt
  manifests/venv_mdpbench_key_versions.json
  logs/eval_ready/venv_summary.txt
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv-mdpbench" / "Scripts" / "python.exe"
UV = Path(r"C:\Users\AMD\AppData\Local\Microsoft\WinGet\Links\uv.exe")
KEY_PACKAGES = [
    "numpy", "pandas", "scipy", "scikit-image", "Pillow", "lxml", "matplotlib",
    "PyYAML", "python-Levenshtein", "apted", "beautifulsoup4", "evaluate",
    "datasets", "pyarrow", "mmeval", "func-timeout", "tabulate", "tqdm",
    "loguru", "pylatexenc", "opencv-python-headless", "notebook",
]


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")


def main() -> int:
    if not PY.is_file():
        print(f"ERROR: venv python not found: {PY}")
        return 1

    freeze = run([str(UV), "pip", "freeze", "--python", str(PY)])
    if freeze.returncode != 0:
        print(freeze.stdout)
        print(freeze.stderr)
        return 1
    freeze_text = "\n".join(line for line in freeze.stdout.splitlines() if line.strip()) + "\n"
    (ROOT / "manifests").mkdir(exist_ok=True)
    freeze_path = ROOT / "manifests" / "venv_mdpbench_freeze.txt"
    freeze_path.write_text(freeze_text, encoding="utf-8", newline="\n")

    installed = {}
    for line in freeze_text.splitlines():
        if "==" in line:
            name, version = line.split("==", 1)
            installed[name.lower()] = version
    packages = {name: installed.get(name.lower()) for name in KEY_PACKAGES}
    missing = [name for name, version in packages.items() if version is None]

    pip_check = run([str(UV), "pip", "check", "--python", str(PY)])
    check_text = (pip_check.stdout + pip_check.stderr).strip()
    python_version = run([str(PY), "-V"]).stdout.strip() or run([str(PY), "-V"]).stderr.strip()
    uv_version = (run([str(UV), "--version"]).stdout or "").strip()
    freeze_sha = hashlib.sha256(freeze_text.encode("utf-8")).hexdigest()

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "python": str(PY),
        "python_version": python_version,
        "uv": str(UV),
        "uv_version": uv_version,
        "freeze_file": str(freeze_path),
        "freeze_sha256": freeze_sha,
        "package_count": len(installed),
        "key_packages": packages,
        "missing_key_packages": missing,
        "pip_check_ok": pip_check.returncode == 0,
        "pip_check_output": check_text,
        "platform": platform.platform(),
    }
    (ROOT / "manifests" / "venv_mdpbench_key_versions.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    lines = [
        "MDPBench evaluation venv (.venv-mdpbench)",
        "generated_at: " + summary["generated_at"],
        "python_version: " + python_version,
        "uv_version: " + uv_version,
        "packages: " + str(len(installed)),
        "freeze: " + str(freeze_path) + " sha256=" + freeze_sha,
        "pip_check_ok: " + str(summary["pip_check_ok"]) + " (" + check_text.replace("\n", " | ") + ")",
        "",
        "key packages:",
    ]
    lines += [f"  {name}=={version}" for name, version in packages.items()]
    (ROOT / "logs" / "eval_ready" / "venv_summary.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
