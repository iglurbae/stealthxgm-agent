import sys, tempfile, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "gui"))
import profiles as pm
tmp = tempfile.mkdtemp()
pm.DATA_DIR = tmp
pm.PROFILES_FILE = os.path.join(tmp, "profiles.json")

# 1. source profile WITH identity + cookies
src = pm.create_profile({"name": "t01-src"})
pid = src["id"]
import fingerprint_gen as fg
ident = fg.generate_random("windows", timezone="Asia/Jakarta")
pm.update_profile(pid, {"fingerprint": {**src["fingerprint"], "identity": fg.to_jsonable(ident)},
                        "cookies": [{"name": "sess", "value": "abc", "domain": ".x.com"}]})
src = pm.get_profile(pid)
assert src["fingerprint"]["identity"], "setup: identity missing"
assert src["cookies"], "setup: cookies missing"

dup = pm.duplicate_profile(pid)
assert dup is not None, "duplicate returned None"
assert dup["id"] != pid, "id not regenerated"
assert dup["cookies"] == [], f"cookies not cleared: {dup['cookies']}"
di = dup["fingerprint"].get("identity")
assert di, "duplicate has no identity (should be regenerated)"
assert di != src["fingerprint"]["identity"], "identity NOT regenerated (identical dict)"
assert di.get("_ua") != src["fingerprint"]["identity"].get("_ua") or \
       di.get("gpu_renderer") != src["fingerprint"]["identity"].get("gpu_renderer"), \
    "identity NOT regenerated (same UA+GPU)"
print("PASS 1: identity regenerated, UA differs, cookies cleared")
print("  src UA:", str(src["fingerprint"]["identity"].get("_ua"))[:70])
print("  dup UA:", str(di.get("_ua"))[:70])

# 2. source WITHOUT identity -> stays absent, cookies cleared
src2 = pm.create_profile({"name": "t01-noident"})
pm.update_profile(src2["id"], {"cookies": [{"name": "c", "value": "1"}]})
dup2 = pm.duplicate_profile(src2["id"])
assert dup2["fingerprint"].get("identity") is None, "identity appeared from nowhere"
assert dup2["cookies"] == [], "cookies not cleared (no-ident case)"
print("PASS 2: no-identity source -> no identity copied, cookies cleared")

# 3. trashed source -> None
pm.delete_profile(src2["id"])
assert pm.duplicate_profile(src2["id"]) is None, "trashed source duplicated!"
print("PASS 3: trashed source returns None")

# 4. mobile platform duplicate
src3 = pm.create_profile({"name": "t01-mob"})
pm.update_profile(src3["id"], {"fingerprint": {**src3["fingerprint"], "platform": "android",
    "identity": fg.to_jsonable(fg.generate_random("android"))}})
src3 = pm.get_profile(src3["id"])
assert src3["fingerprint"].get("identity"), "setup: mobile identity missing"
dup3 = pm.duplicate_profile(src3["id"])
assert dup3["fingerprint"]["identity"], "mobile duplicate lost identity"
assert dup3["fingerprint"]["identity"] != src3["fingerprint"]["identity"], "mobile identity copied!"
print("PASS 4: android duplicate gets fresh identity")
print("ALL P-01 TESTS PASS")
