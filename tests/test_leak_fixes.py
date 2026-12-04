#!/usr/bin/env python3
"""Test perbaikan leak F1-F20 (audit 2026-12-04) — tanpa browser/kernel.

Jalankan:  python3 tests/test_leak_fixes.py   (atau via tests/run_all.py leak)

Cakupan (7 cek dari laporan audit):
  1. Cakupan TZ: semua timezone di _COUNTRY_GEO ada di _TZ_TO_LOCALE
     dan _TZ_DISP (F8).
  2. Cache versi Chrome keyed by path binary (F7).
  3. build_launch_args mengandung flag WebRTC (F1) + --window-size (F13).
  4. Worker JS mengandung patch devicePixelRatio, gpu, storage,
     performance.memory (F4/F5).
  5. Feature flag dihormati: fp_fonts=False -> section fonts tidak ada
     di spoof_js maupun build_fingerprint_js (F10).
  6. resolve_kernel_chrome melewati entry engine="firefox" (F14).
  7. Noise AnalyserNode deterministik: jalur noise memakai _noiseAt
     (fungsi murni seed+indeks), bukan rnd() sekuensial (F3).
"""
import os
import shutil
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
    from fingerprint.geo import _COUNTRY_GEO, auto_identity
    from fingerprint._core import _TZ_TO_LOCALE, spoof_js, spoof_js_worker
    from fingerprint.navigator import section_datetostring

    # 1. Cakupan TZ (F8)
    _dts = section_datetostring()
    _missing_loc = [tz for (tz, _l, _la, _lo) in _COUNTRY_GEO.values()
                    if tz not in _TZ_TO_LOCALE]
    _missing_disp = [tz for (tz, _l, _la, _lo) in _COUNTRY_GEO.values()
                     if f"'{tz}'" not in _dts]
    check("1. semua TZ _COUNTRY_GEO ada di _TZ_TO_LOCALE",
          not _missing_loc, f"hilang: {_missing_loc}")
    check("1. semua TZ _COUNTRY_GEO ada di _TZ_DISP",
          not _missing_disp, f"hilang: {_missing_disp}")
    check("1. Europe/Warsaw -> pl-PL (F8)",
          _TZ_TO_LOCALE.get("Europe/Warsaw") == "pl-PL"
          and "'Europe/Warsaw': 'Central European Standard Time'" in _dts)

    # 2. Cache versi per-path (F7)
    import launcher as _launcher
    _calls = []

    class _FakeRun:
        def __init__(self, out):
            self.stdout = out

    def _fake_run(argv, **kw):
        _calls.append(argv[0])
        ver = "152.0.7977.82" if "152" in argv[0] else "156.0.8078.4"
        return _FakeRun(f"Google Chrome for Testing {ver}")

    _orig_run = _launcher.subprocess.run
    _launcher._REAL_CHROME_VERSION_CACHE.clear()
    _launcher.subprocess.run = _fake_run
    try:
        v1 = _launcher.get_real_chrome_version("/fake/chrome-152/chrome")
        v2 = _launcher.get_real_chrome_version("/fake/chrome-156/chrome")
        v1b = _launcher.get_real_chrome_version("/fake/chrome-152/chrome")
    finally:
        _launcher.subprocess.run = _orig_run
        _launcher._REAL_CHROME_VERSION_CACHE.clear()
    check("2. versi per-path berbeda (152 vs 156)",
          v1 == "152.0.7977.82" and v2 == "156.0.8078.4", f"{v1} / {v2}")
    check("2. panggilan kedua path sama = cache (subprocess 2x)",
          v1b == v1 and len(_calls) == 2, f"calls={_calls}")

    # 3. Flag WebRTC + window-size (F1/F13)
    _profile = {"id": "test-leak-fixes", "name": "test-leak-fixes",
                "fingerprint": {}}
    try:
        _args, _udd, _note = _launcher.build_launch_args(
            _profile, 19999, "/fake/chrome", True,
            proxy_resolved=(None, "test"), window_size=(1366, 768))
    finally:
        shutil.rmtree(os.path.join(_launcher.BROWSER_PROFILES_DIR,
                                   "test-leak-fixes"), ignore_errors=True)
    check("3. flag --force-webrtc-ip-handling-policy=disable_non_proxied_udp",
          "--force-webrtc-ip-handling-policy=disable_non_proxied_udp" in _args)
    check("3. --window-size=1366,768 dari vp",
          "--window-size=1366,768" in _args)

    # 4. Worker JS patches (F4/F5)
    _ident, _tz, _loc, _lat, _lon = auto_identity("id")
    _wjs = spoof_js_worker(_ident, timezone=_tz, locale=_loc, seed=42)
    for _need in ("devicePixelRatio", "'gpu'", "'storage'", "performance",
                  "jsHeapSizeLimit", "Not-A.Brand"):
        check(f"4. worker JS mengandung {_need}", _need in _wjs)

    # 5. Feature flag dihormati (F10)
    _js_off = spoof_js(_ident, timezone=_tz, locale=_loc,
                       features={"fp_fonts": False}, seed=42)
    _js_on = spoof_js(_ident, timezone=_tz, locale=_loc,
                      features={"fp_fonts": True}, seed=42)
    _marker = "Font spoof via document.fonts.check"
    check("5. fp_fonts=False -> section fonts TIDAK ada", _marker not in _js_off)
    check("5. fp_fonts=True -> section fonts ada", _marker in _js_on)
    # Lewat launcher (filter falsy lama): False eksplisit harus dihormati.
    _prof = {"id": "test-leak-fixes", "name": "test-leak-fixes",
             "fingerprint": {"features": {"fp_fonts": False},
                             "identity": dict(_ident),
                             "timezone": _tz, "locale": _loc}}
    try:
        _bjs, _bident = _launcher.build_fingerprint_js(_prof)
    finally:
        shutil.rmtree(os.path.join(_launcher.BROWSER_PROFILES_DIR,
                                   "test-leak-fixes"), ignore_errors=True)
    check("5. build_fingerprint_js menghormati fp_fonts=False (F10)",
          _marker not in _bjs)

    # 6. Guard Firefox (F14)
    import kernels as _kernels
    _orig_gk, _orig_gd = _kernels.get_kernel, _kernels.get_default_kernel
    _ff = {"id": "firefox-1", "engine": "firefox", "path": __file__}
    _cr = {"id": "chromium-1", "engine": "chromium", "path": __file__}
    try:
        _kernels.get_kernel = lambda kid: _ff
        _kernels.get_default_kernel = lambda: _ff
        r_ff = _kernels.resolve_kernel_chrome({"kernel": "firefox-1"})
        _kernels.get_kernel = lambda kid: _cr
        _kernels.get_default_kernel = lambda: None
        r_cr = _kernels.resolve_kernel_chrome({"kernel": "chromium-1"})
    finally:
        _kernels.get_kernel, _kernels.get_default_kernel = _orig_gk, _orig_gd
    check("6. resolve_kernel_chrome melewati engine=firefox",
          r_ff is None, f"hasil: {r_ff}")
    check("6. resolve_kernel_chrome menerima engine=chromium",
          r_cr == __file__, f"hasil: {r_cr}")
    try:
        _kernels.register_kernel(__file__, engine="firefox")
        _reg_ok = False
    except ValueError:
        _reg_ok = True
    check("6. register_kernel menolak engine=firefox", _reg_ok)

    # 7. Noise deterministik (F3)
    _js = spoof_js(_ident, timezone=_tz, locale=_loc, seed=42)
    check("7. noise() memakai _noiseAt (fungsi murni)",
          "arr[i] += _noiseAt(i) * eps" in _js)
    check("7. getByteTimeDomainData memakai _noiseAt, bukan rnd()",
          "_noiseAt(i) * 1.5" in _js and "rnd() * 1.5" not in _js)
    check("7. _noiseAt terdefinisi dari seed+indeks",
          "seed ^ (i * 2654435761)" in _js)

    print(f"\n=== {len(PASS)} PASS, {len(FAIL)} FAIL ===")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
