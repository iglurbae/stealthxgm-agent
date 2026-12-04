import sys, tempfile, os, json, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "gui"))
tmp = tempfile.mkdtemp()
import profiles as pm
pm.DATA_DIR = tmp
pm.PROFILES_FILE = os.path.join(tmp, "profiles.json")
import api_config as ac
ac.DATA_DIR = tmp
ac.CONFIG_FILE = os.path.join(tmp, "api_config.json")
ac.PID_FILE = os.path.join(tmp, "api_server.pid")

# --- 1. ensure_api_key ---
cfg0 = ac._load()
assert cfg0["api_key"] == "", "setup: key should start empty"
k1 = ac.ensure_api_key()
assert len(k1) >= 32, f"key too short: {k1}"
k2 = ac.ensure_api_key()
assert k1 == k2, "ensure not idempotent"
assert ac._load()["api_key"] == k1, "key not persisted"
print("PASS 1: ensure_api_key generates + persists + idempotent")

# --- 2. GUI Origin check ---
from app import app
assert app.config["MAX_CONTENT_LENGTH"] == 50*1024*1024, "GUI MAX_CONTENT_LENGTH wrong"
c = app.test_client()
r = c.get("/")
assert r.status_code == 200, f"GET / no headers -> {r.status_code}"
r = c.post("/api/profiles", json={"name": "t04"})
assert r.status_code == 201, f"POST no headers (automation) -> {r.status_code}"
r = c.post("/api/profiles", json={"name": "t04-evil"}, headers={"Origin": "http://evil.com"})
assert r.status_code == 403, f"POST evil Origin -> {r.status_code} (want 403)"
r = c.post("/api/profiles", json={"name": "t04-ok"}, headers={"Origin": "http://localhost"})
assert r.status_code == 201, f"POST same-origin -> {r.status_code} (want 201)"
r = c.get("/api/profiles", headers={"Referer": "http://evil.com/"})
assert r.status_code == 403, f"GET evil Referer -> {r.status_code} (want 403)"
r = c.get("/api/profiles", headers={"Referer": "http://localhost/page"})
assert r.status_code == 200, f"GET same-origin Referer -> {r.status_code} (want 200)"
print("PASS 2: GUI Origin/Referer check (allow same-origin + no-header, block cross-origin)")

# --- 3. MAX_CONTENT_LENGTH mechanism (413) ---
app.config["MAX_CONTENT_LENGTH"] = 100
r = c.post("/api/profiles", data="x"*200, content_type="application/json")
assert r.status_code == 413, f"oversize body -> {r.status_code} (want 413)"
app.config["MAX_CONTENT_LENGTH"] = 50*1024*1024
print("PASS 3: MAX_CONTENT_LENGTH enforced (413 on oversize)")

# --- 4. Local API auth enforcement (in-process) ---
import local_api as la
assert la.api.config["MAX_CONTENT_LENGTH"] == 50*1024*1024, "LocalAPI MAX_CONTENT_LENGTH wrong"
la.API_KEY = k1
c2 = la.api.test_client()
r = c2.get("/api/v1/user/nope/preview")
assert r.status_code == 401, f"LocalAPI no key -> {r.status_code} (want 401)"
r = c2.get("/api/v1/user/nope/preview", headers={"X-API-Key": k1})
assert r.status_code == 400, f"LocalAPI with key -> {r.status_code} (want 400 profile-not-found, auth passed)"
r = c2.get("/api/v1/status")
assert r.status_code == 200, "status endpoint should stay public"
la.API_KEY = ""
print("PASS 4: Local API key enforcement (401 without, passes with; /status public)")

# --- 5. start_api integration: env transport, no key in argv ---
ac.save_config({"port": 50399})
st = None
try:
    st = ac.start_api()
    assert st["ok"], f"start_api failed: {st}"
    assert st["api_key_set"] is True, "api_key_set should be True"
    pid = st["pid"]
    assert pid, "no pid in status"
    with open(f"/proc/{pid}/cmdline", "rb") as f:
        cmdline = f.read().decode(errors="replace")
    assert k1 not in cmdline, "KEY LEAKED IN ARGV!"
    assert "--api-key" not in cmdline, "--api-key still in argv!"
    # status public, no key needed
    with urllib.request.urlopen("http://127.0.0.1:50399/api/v1/status", timeout=5) as resp:
        assert resp.status == 200
    # protected route without key -> 401
    try:
        urllib.request.urlopen("http://127.0.0.1:50399/api/v1/user/nope/preview", timeout=5)
        raise AssertionError("protected route answered without key!")
    except urllib.error.HTTPError as e:
        assert e.code == 401, f"protected no-key -> {e.code} (want 401)"
    # protected route with key -> 400 (auth passed, profile missing)
    req = urllib.request.Request("http://127.0.0.1:50399/api/v1/user/nope/preview",
                                 headers={"X-API-Key": k1})
    try:
        urllib.request.urlopen(req, timeout=5)
        raise AssertionError("protected route answered 200 for missing profile?!")
    except urllib.error.HTTPError as e:
        assert e.code == 400, f"protected with-key -> {e.code} (want 400)"
    print("PASS 5: start_api real process — key via env (not in argv), auth enforced live")
finally:
    ac.stop_api()
    time.sleep(0.5)
    assert not ac.api_is_running(50399), "API process still running after stop!"
    print("PASS 5b: stop_api cleaned up, no stray process")
print("ALL P-04 TESTS PASS")
