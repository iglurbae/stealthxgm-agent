"""Extra stealth patches (WebRTC block, iframe patch).

Extracted from fingerprint.py — logic unchanged.
"""
from ._common import _fon
from .network import spoof_js_webrtc_block


def spoof_js_iframe_patch() -> str:
    """DIHAPUS (F2, 2026-12-04) — patch ini SALAH di dalam iframe.

    Override window.top/parent -> window, frameElement -> null, dan
    window.length -> 0 dulu jalan di SEMUA frame (extension all_frames +
    add_init_script per-frame). Di dalam iframe asli, `top === self` dan
    `length === 0` padahal ada iframe adalah bohong yang bisa dicek situs
    (AUDIT M-10; juga bisa merusak situs/CAPTCHA). Konsistensi realm
    iframe sudah ditangani trap toString cross-realm
    (fingerprint/navigator.py section_tostring_trap), jadi tidak ada
    pengganti yang dibutuhkan. Fungsi dipertahankan sebagai no-op untuk
    kompatibilitas API/flag fp_iframe_patch.
    """
    return ""




def spoof_js_extra(features=None) -> str:
    """Generate JS patch tambahan (WebRTC block + iframe patch).

    Args:
        features: dict feature flags. None → semua ON (backward compatible).
            - fp_webrtc_block: block RTCPeerConnection (default True)
            - fp_iframe_patch: patch iframe detection (default True)

    Returns:
        str JS siap inject via add_init_script (SETELAH spoof_js utama).
    """
    _F = lambda fid: _fon(features, fid)
    parts = []
    if _F("fp_webrtc_block"):
        parts.append(spoof_js_webrtc_block())
    if _F("fp_iframe_patch"):
        parts.append(spoof_js_iframe_patch())
    return "\n".join(parts)


