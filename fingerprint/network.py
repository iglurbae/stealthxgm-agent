"""Network info, geolocation spoofing sections.

Extracted from fingerprint.py — logic unchanged.
"""


def section_network_info() -> str:
    """JS section for feature flag fp_network_info."""
    return """
  // --- Network Information API (consistent with desktop) ---
  // F6 (2026-11-08): def() di NetworkInformation.prototype / Navigator.
  // prototype (dulu di instance conn/navigator).
  try {
    const conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
    if (conn) {
      const _NIProto = Object.getPrototypeOf(conn);
      const _NI = _NIProto ? _NIProto.constructor : null;
      def(_NIProto, 'effectiveType', '4g', _NI);
      def(_NIProto, 'downlink', 10, _NI);
      def(_NIProto, 'rtt', 50, _NI);
      def(_NIProto, 'saveData', false, _NI);
    } else {
      // F11 (2026-12-04): _proto — objek fallback harus instanceof
      // NetworkInformation (objek literal polos = instanceof gagal).
      def(Navigator.prototype, 'connection', _proto({
        effectiveType: '4g', downlink: 10, rtt: 50, saveData: false,
        onchange: null, addEventListener: function(){}, removeEventListener: function(){}
      }, 'NetworkInformation'), Navigator);
    }
  } catch(e) {}

"""


def section_geolocation() -> str:
    """JS section for feature flag fp_geolocation."""
    return """
  // --- H1 (RND 2026-11-03): Geolocation spoof ---
  // F6 (2026-11-08): _nf + definisi di Geolocation.prototype (dulu own
  // property di instance geolocation).
  // F12 (2026-12-04): callback ASYNC (Chrome asli tidak pernah sinkron —
  // timing sinkron bisa dicek), watchPosition/clearWatch ikut di-patch
  // (sebelumnya asli = posisi/error asli bocor), objek posisi _proto
  // (F11: instanceof GeolocationPosition/GeolocationCoordinates).
  (() => {
    try {
      if (navigator.geolocation) {
        const _mkPos = () => _proto({
          coords: _proto({
            // Default ke Singapore kalau tidak ada info geo
            // (caller bisa override via ident jika ada lat/lon)
            latitude: ident.geo_lat || 1.3521,
            longitude: ident.geo_lon || 103.8198, accuracy: 100,
            altitude: null, altitudeAccuracy: null,
            heading: null, speed: null
          }, 'GeolocationCoordinates'),
          timestamp: Date.now()
        }, 'GeolocationPosition');
        const _fGC = _nf(function(success, error, options) {
          if (success) setTimeout(() => { try { success(_mkPos()); } catch(e) {} }, 0);
        }, 'getCurrentPosition', 3);
        Geolocation.prototype.getCurrentPosition = _fGC;
        let _watchId = 0;
        const _fWP = _nf(function(success, error, options) {
          const _id = ++_watchId;
          if (success) setTimeout(() => { try { success(_mkPos()); } catch(e) {} }, 0);
          return _id;
        }, 'watchPosition', 3);
        Geolocation.prototype.watchPosition = _fWP;
        const _fCW = _nf(function(id) {}, 'clearWatch', 1);
        Geolocation.prototype.clearWatch = _fCW;
      }
    } catch(e) {}
  })();

"""




def spoof_js_webrtc_block() -> str:
    """Block WebRTC IP leak — website bisa baca IP asli via RTCPeerConnection.

    F1 (2026-12-04): throw-block RTCPeerConnection DIHAPUS. Konstruktor
    pengganti berupa fungsi polos yang melempar Error adalah tell (Chrome
    asli selalu punya RTCPeerConnection yang bekerja; fungsi polos juga
    gagal cek gaya queryLies). Kebocoran IP kini ditangani di level
    browser oleh flag --force-webrtc-ip-handling-policy=
    disable_non_proxied_udp (launcher/launcher.py build_launch_args) —
    WebRTC tetap berfungsi, UDP hanya lewat proxy atau diblokir, tidak
    ada kandidat IP lokal. Berlaku untuk SEMUA profil termasuk mobile.
    Yang tersisa di JS: getUserMedia reject DOMException NotAllowedError
    (perilaku Chrome asli tanpa kamera/mikrofon), dipasang sebagai
    class-method di MediaDevices.prototype + __markPatched supaya
    toString()-nya native-format. Self-contained (tidak bergantung pada
    _nf scope spoof_js utama) supaya bisa ditempel juga ke jalur mobile.
    Feature flag: fp_webrtc_block (default ON).
    """
    return """
(() => {
    // getUserMedia: reject NotAllowedError (tanpa kamera/mikrofon).
    // Class-method = native-look (tidak punya prototype, tidak
    // constructible) — pola sama seperti _nf di spoof_js utama.
    try {
        if (window.MediaDevices && MediaDevices.prototype.getUserMedia) {
            const _cls = class { getUserMedia(constraints) {
                return Promise.reject(new DOMException('Permission denied', 'NotAllowedError'));
            } };
            const _fGUM = _cls.prototype.getUserMedia;
            if (window.__markPatched) window.__markPatched(_fGUM);
            MediaDevices.prototype.getUserMedia = _fGUM;
        }
    } catch(e) {}
})();
"""


if __name__ == "__main__":
    # File ini tanpa import relatif — jalan langsung tanpa bootstrap (GLM P4).
    print("=== TEST network.py (GLM P4: self-test) ===")
    _net = section_network_info()
    for _need in ("effectiveType", "'4g'", "downlink", "rtt", "saveData"):
        assert _need in _net, f"section_network_info kehilangan: {_need}"
    print(f"  section_network_info: {len(_net)} karakter, 4g/downlink/rtt/saveData ada")
    _geo = section_geolocation()
    for _need in ("getCurrentPosition", "watchPosition", "clearWatch",
                  "geo_lat", "geo_lon", "coords", "setTimeout"):
        assert _need in _geo, f"section_geolocation kehilangan: {_need}"
    print(f"  section_geolocation: {len(_geo)} karakter, getCurrentPosition async + watch/clear + geo ada")
    _rtc = spoof_js_webrtc_block()
    for _need in ("getUserMedia", "NotAllowedError", "__markPatched",
                  "MediaDevices.prototype"):
        assert _need in _rtc, f"spoof_js_webrtc_block kehilangan: {_need}"
    assert "is not supported" not in _rtc, \
        "spoof_js_webrtc_block masih throw-block RTCPeerConnection (F1)"
    print(f"  spoof_js_webrtc_block: {len(_rtc)} karakter, getUserMedia NotAllowedError + trap ada, tanpa throw-block")
    print("\n✅ network.py OK")


