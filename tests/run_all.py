#!/usr/bin/env python3
"""
Test suite runner (P-16, Fase 2 P1).

Jalankan:  python3 tests/run_all.py [filter]
  tanpa argumen: semua tests/test_*.py
  dengan filter: hanya file yang namanya mengandung filter
    (mis. `python3 tests/run_all.py p10` = hanya test_p10_watchdog.py)

Tiap file test adalah script mandiri (keluar 0 bila lolos) yang mencetak
baris `=== N PASS, M FAIL ===` di akhir; runner merangkumnya.
Live stealth check TIDAK di sini (bukan test_*.py) — jalankan terpisah:
  python3 tests/live_stealth_check.py  (lihat docs/LIVE-STEALTH-SCHEDULE.md)
"""
import glob
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    flt = sys.argv[1] if len(sys.argv) > 1 else ""
    files = sorted(glob.glob(os.path.join(HERE, "test_*.py")))
    if flt:
        files = [f for f in files if flt in os.path.basename(f)]
    if not files:
        print(f"tidak ada test yang cocok: {flt!r}")
        return 1
    print(f"=== StealthXGM test suite: {len(files)} file ===")
    total_pass = total_fail = 0
    rows = []
    for f in files:
        name = os.path.basename(f)
        t0 = time.monotonic()
        try:
            r = subprocess.run([sys.executable, f],
                               capture_output=True, text=True, timeout=600)
            out = r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            rows.append((name, None, None, "TIMEOUT", time.monotonic() - t0))
            total_fail += 1
            continue
        m = re.findall(r"=== (\d+) PASS, (\d+) FAIL ===", out)
        if m:
            p, fa = int(m[-1][0]), int(m[-1][1])
        elif re.search(r"ALL P-\d+ TESTS PASS", out) and r.returncode == 0:
            # format lama P0: baris "PASS ...: ..." + "ALL P-XX TESTS PASS"
            # (nomor tidak selalu ada — "PASS 5b:", "PASS <nama>: ...").
            p = len(re.findall(r"^PASS\b", out, re.M))
            fa = 0
        else:
            p, fa = 0, 1  # tidak ada baris ringkasan = gagal
        total_pass += p
        total_fail += fa
        status = "PASS" if fa == 0 and r.returncode == 0 else "FAIL"
        rows.append((name, p, fa, status, time.monotonic() - t0))
        if status == "FAIL":
            tail = "\n".join(out.strip().splitlines()[-8:])
            print(f"--- {name} GAGAL ---\n{tail}\n")
    print(f"\n{'file':28} {'pass':>5} {'fail':>5}  {'waktu':>6}  status")
    for name, p, fa, status, dt in rows:
        ps = "-" if p is None else str(p)
        fs = "-" if fa is None else str(fa)
        print(f"{name:28} {ps:>5} {fs:>5}  {dt:5.1f}s  {status}")
    print(f"\n=== TOTAL: {total_pass} PASS, {total_fail} FAIL ===")
    return 0 if total_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
