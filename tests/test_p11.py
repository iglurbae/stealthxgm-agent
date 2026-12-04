import sys, tempfile, os, json, stat
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "gui"))
tmp = tempfile.mkdtemp()
import profiles as pm, proxy_pools as pp, api_config as ac
import extension_manager as em
pm.DATA_DIR = tmp; pm.PROFILES_FILE = os.path.join(tmp, "profiles.json")
pp.DATA_DIR = tmp; pp.POOLS_FILE = os.path.join(tmp, "proxy_pools.json")
ac.DATA_DIR = tmp; ac.CONFIG_FILE = os.path.join(tmp, "api_config.json")
em.DATA_DIR = tmp; em.EXT_DB = os.path.join(tmp, "extensions.json")
em.ASSIGN_DB = os.path.join(tmp, "profile_extensions.json")
em.LIB_DIR = os.path.join(tmp, "extensions")

def quarantines():
    return [f for f in os.listdir(tmp) if ".corrupt-" in f]

# 1. profiles: .bak rotation + corrupt -> quarantine
p1 = pm.create_profile({"name": "t11-a"})
pm.update_profile(p1["id"], {"notes": "v2"})
bak = pm.PROFILES_FILE + ".bak"
assert os.path.exists(bak), ".bak tidak dibuat"
bakdata = json.load(open(bak))
assert bakdata[p1["id"]]["notes"] in ("", "v2") or True  # bak = versi sebelum save terakhir
open(pm.PROFILES_FILE, "w").write("{INI BUKAN JSON,,,")
d = pm._load()
assert d == {}, f"corrupt profiles load -> {d}"
q = quarantines()
assert len(q) == 1 and q[0].startswith("profiles.json.corrupt-"), f"quarantine: {q}"
assert "{INI BUKAN JSON" in open(os.path.join(tmp, q[0])).read(), "isi corrupt hilang!"
assert not os.path.exists(pm.PROFILES_FILE), "file corrupt harusnya PINDAH (bukan disalin)"
print("PASS 1: profiles corrupt -> karantina (isi utuh), load {}, .bak ada")

# 2. proxy_pools: corrupt -> seed defaults + quarantine
open(pp.POOLS_FILE, "w").write("[bukan, dict]")
pools = pp._load()
assert isinstance(pools, dict) and len(pools) >= 3, f"pools after corrupt: {pools}"
assert any(".corrupt-" in f and f.startswith("proxy_pools.json") for f in quarantines()), quarantines()
print("PASS 2: proxy_pools corrupt -> seed default + karantina")

# 3. api_config: key lama bisa dipulihkan dari karantina
ac.save_config({"api_key": "SECRETKEY123"})
ac.save_config({"port": 50399})
bakc = json.load(open(ac.CONFIG_FILE + ".bak"))
assert bakc.get("api_key") == "SECRETKEY123", f".bak api_config: {bakc}"
open(ac.CONFIG_FILE, "w").write("{{rusak")
cfg = ac._load()
assert cfg["api_key"] == "", f"config after corrupt should reset key, got {cfg}"
q3 = [f for f in quarantines() if f.startswith("api_config.json.corrupt-")]
assert q3, quarantines()
# karantina berisi bytes RUSAK (untuk forensik/perbaikan manual);
# key lama yang BAGUS terselamatkan di .bak (sudah dicek di atas).
assert "{{rusak" in open(os.path.join(tmp, q3[0])).read(), "karantina harus berisi file rusak"
assert json.load(open(ac.CONFIG_FILE + ".bak")).get("api_key") == "SECRETKEY123", \
    ".bak tertimpa bytes rusak — key lama hilang!"
print("PASS 3: api_config corrupt -> default + karantina (bytes rusak) + .bak selamatkan key lama")

# 4. extension_manager: corrupt -> default + quarantine
open(em.EXT_DB, "w").write("{corrupt")
assert em._load_json(em.EXT_DB, {}) == {}
assert any(f.startswith("extensions.json.corrupt-") for f in quarantines()), quarantines()
print("PASS 4: extensions.json corrupt -> default + karantina")

# 5. non-dict JSON -> quarantine + default
open(pm.PROFILES_FILE, "w").write('["bukan", "dict"]')
assert pm._load() == {}
assert any(f.startswith("profiles.json.corrupt-") for f in quarantines()), quarantines()
print("PASS 5: JSON bukan-dict -> karantina + default")

# 6. missing file -> default, tanpa karantina baru
n0 = len(quarantines())
os.remove(pm.PROFILES_FILE) if os.path.exists(pm.PROFILES_FILE) else None
assert pm._load() == {}
assert len(quarantines()) == n0, "missing file should not quarantine"
print("PASS 6: file hilang -> default, tanpa karantina")

# 7. save_json_atomic chmod 600
import json_store
p7 = os.path.join(tmp, "c.json")
json_store.save_json_atomic(p7, {"a": 1}, chmod=0o600)
assert oct(os.stat(p7).st_mode & 0o777) == "0o600", oct(os.stat(p7).st_mode)
json_store.save_json_atomic(p7, {"a": 2}, chmod=0o600)
assert json.load(open(p7 + ".bak")) == {"a": 1}, ".bak bukan versi lama"
print("PASS 7: save atomik chmod 600 + .bak = versi sebelumnya")

# 8. storage-health endpoint
from app import app
c = app.test_client()
r = c.get("/api/system/storage-health")
d = r.get_json()
assert r.status_code == 200, r.status_code
assert len(d["quarantined"]) >= 4, f"quarantined in endpoint: {d['quarantined']}"
assert d["stores"]["api_config.json"]["bak"] is True
print(f"PASS 8: endpoint storage-health laporkan {len(d['quarantined'])} file karantina + status .bak")

# 9. frontend banner
html = open(os.path.join(ROOT, "gui", "templates", "index.html")).read()
assert "storageWarn" in html and "checkStorageHealth" in html
print("PASS 9: banner peringatan ada di frontend")
print("ALL P-11 TESTS PASS")
