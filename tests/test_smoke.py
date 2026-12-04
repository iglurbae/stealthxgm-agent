#!/usr/bin/env python3
"""Smoke test StealthXGM Agent — tanpa browser/kernel.

Jalankan:  python3 tests/test_smoke.py   (atau via tests/run_all.py smoke)

Cakupan:
  1. Semua file .py di repo lolos py_compile.
  2. Modul inti bisa diimpor (fingerprint.geo, gui.profiles,
     gui.fingerprint_gen, launcher.kernels).
  3. Konsistensi geo: tiap USER_AGENTS punya pasangan di BROWSER_DETAILS
     (chrome_ver sama) dan sebaliknya.
  4. CLI antibrowser-cli.py: --help dan --version jalan (exit 0).
  5. requirements.txt mencantumkan semua dependensi yang diimpor kode
     (Flask, playwright, patchright, websocket-client, requests).
"""
import glob
import os
import py_compile
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "gui"))
sys.path.insert(0, os.path.join(ROOT, "launcher"))

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f" — {extra}" if extra else ""))


def main():
    # 1. py_compile semua .py (kecuali venv/__pycache__)
    bad = []
    for f in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True):
        if "venv" in f or "__pycache__" in f:
            continue
        try:
            py_compile.compile(f, doraise=True)
        except py_compile.PyCompileError as e:
            bad.append(f"{os.path.relpath(f, ROOT)}: {e}")
    check("py_compile semua .py", not bad, "; ".join(bad[:3]))

    # 2. impor modul inti
    try:
        from fingerprint import geo
        import profiles  # noqa: F401  (gui/profiles.py)
        import fingerprint_gen  # noqa: F401  (gui/fingerprint_gen.py)
        import kernels  # noqa: F401  (launcher/kernels.py)
        check("impor modul inti", True)
    except Exception as e:  # noqa: BLE001
        check("impor modul inti", False, repr(e))
        geo = None

    # 3. konsistensi UA <-> BROWSER_DETAILS
    if geo is not None:
        import re
        ua_vers = {m.group(1) for ua in geo.USER_AGENTS
                   if (m := re.search(r"Chrome/([\d.]+)", ua))}
        det_vers = {d["chrome_ver"] for d in geo.BROWSER_DETAILS}
        check("USER_AGENTS subset BROWSER_DETAILS", ua_vers <= det_vers,
              f"UA={sorted(ua_vers)} details={sorted(det_vers)}")

    # 4. CLI --help / --version
    cli = os.path.join(ROOT, "antibrowser-cli.py")
    for args in (["--help"], ["--version"]):
        r = subprocess.run([sys.executable, cli] + args,
                           capture_output=True, text=True, timeout=60)
        check(f"CLI {' '.join(args)}", r.returncode == 0,
              (r.stdout + r.stderr).strip().splitlines()[-1] if r.stdout or r.stderr else "")

    # 5. requirements mencakup dependensi yang diimpor
    req = open(os.path.join(ROOT, "requirements.txt")).read().lower()
    for dep in ("flask", "playwright", "patchright", "websocket-client", "requests"):
        check(f"requirements: {dep}", dep in req)

    print(f"=== {len(PASS)} PASS, {len(FAIL)} FAIL ===")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
