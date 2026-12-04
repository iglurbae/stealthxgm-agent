import sys, tempfile, os, json, zipfile, io, stat
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "gui"))
tmp = tempfile.mkdtemp()
import extension_manager as em
em.LIB_DIR = os.path.join(tmp, "extensions")
em.EXT_DB = os.path.join(tmp, "extensions.json")
em.ASSIGN_DB = os.path.join(tmp, "profile_extensions.json")

MANIFEST = json.dumps({"manifest_version": 3, "name": "TestExt", "version": "1.0",
                       "description": "t", "permissions": ["storage", "tabs"],
                       "host_permissions": ["https://*.example.com/*"]})

def make_zip(path, members):
    with zipfile.ZipFile(path, "w") as z:
        for name, data, *extra in members:
            if extra and extra[0] == "symlink":
                zi = zipfile.ZipInfo(name)
                zi.external_attr = (0o120000 | 0o777) << 16
                z.writestr(zi, data)
            else:
                z.writestr(name, data)

def make_crx(zip_bytes):
    return b"Cr24" + (3).to_bytes(4, "little") + (0).to_bytes(4, "little") + zip_bytes

evil1 = f"p05_evil_probe1_{os.getpid()}.txt"
evil2 = f"p05_evil_probe2_{os.getpid()}.txt"
for p in (f"/tmp/{evil1}", f"/tmp/{evil2}"):
    assert not os.path.exists(p), f"setup: {p} already exists!"

# 1. traversal ../
z1 = os.path.join(tmp, "evil1.zip")
make_zip(z1, [("../" + evil1, "PWNED"), ("manifest.json", MANIFEST)])
try:
    em.add_zip(z1)
    raise AssertionError("traversal zip NOT rejected!")
except ValueError as e:
    assert "ditolak" in str(e), f"unexpected error: {e}"
assert not os.path.exists(f"/tmp/{evil1}"), "TRAVERSAL WROTE FILE!"
assert em.list_extensions() == [], "evil extension registered!"
print("PASS 1: ../ traversal ditolak, tidak ada file tertulis, tidak ter-register")

# 2. absolute path
z2 = os.path.join(tmp, "evil2.zip")
make_zip(z2, [(f"/tmp/{evil2}", "PWNED"), ("manifest.json", MANIFEST)])
try:
    em.add_zip(z2)
    raise AssertionError("absolute-path zip NOT rejected!")
except ValueError as e:
    assert "ditolak" in str(e)
assert not os.path.exists(f"/tmp/{evil2}"), "ABS PATH WROTE FILE!"
print("PASS 2: path absolut ditolak")

# 3. symlink member
z3 = os.path.join(tmp, "evil3.zip")
make_zip(z3, [("manifest.json", MANIFEST), ("link", "/etc/passwd", "symlink")])
try:
    em.add_zip(z3)
    raise AssertionError("symlink zip NOT rejected!")
except ValueError as e:
    assert "ditolak" in str(e)
print("PASS 3: member symlink ditolak")

# 4. benign zip with permissions
z4 = os.path.join(tmp, "good.zip")
make_zip(z4, [("manifest.json", MANIFEST), ("bg.js", "console.log(1);")])
info = em.add_zip(z4, filename="good.zip")
assert info["permissions"] == ["storage", "tabs"], f"permissions: {info.get('permissions')}"
assert info["host_permissions"] == ["https://*.example.com/*"], f"host_permissions: {info.get('host_permissions')}"
assert os.path.isfile(os.path.join(info["path"], "manifest.json")), "manifest not extracted"
assert os.path.isfile(os.path.join(info["path"], "bg.js")), "bg.js not extracted"
print("PASS 4: zip benign sukses, permissions+host_permissions tersimpan & terekstrak")

# 5. malicious CRX v3
zb = io.BytesIO()
with zipfile.ZipFile(zb, "w") as z:
    z.writestr("../" + evil1, "PWNED")
    z.writestr("manifest.json", MANIFEST)
crx_evil = os.path.join(tmp, "evil.crx")
open(crx_evil, "wb").write(make_crx(zb.getvalue()))
try:
    em.add_crx(crx_evil)
    raise AssertionError("traversal CRX NOT rejected!")
except ValueError as e:
    assert "ditolak" in str(e)
assert not os.path.exists(f"/tmp/{evil1}"), "CRX TRAVERSAL WROTE FILE!"
print("PASS 5: CRX traversal ditolak")

# 6. benign CRX v3
zb2 = io.BytesIO()
with zipfile.ZipFile(zb2, "w") as z:
    z.writestr("manifest.json", MANIFEST)
crx_good = os.path.join(tmp, "good.crx")
open(crx_good, "wb").write(make_crx(zb2.getvalue()))
info2 = em.add_crx(crx_good, filename="good.crx")
assert info2["permissions"] == ["storage", "tabs"]
print("PASS 6: CRX benign sukses + permissions tersimpan")

# 7. code checks
src = open(os.path.join(ROOT, "gui", "extension_manager.py")).read()
assert ".extractall(" not in src, "extractall() call masih ada!"
assert "mktemp(" not in src, "mktemp masih ada!"
assert "_safe_extractall" in src and "mkstemp" in src
html = open(os.path.join(ROOT, "gui", "templates", "index.html")).read()
assert "Izin:" in html and "host_permissions" in html, "frontend tidak tampilkan izin"
print("PASS 7: extractall/mktemp hilang, mkstemp+_safe_extractall ada, frontend tampilkan izin")
print("ALL P-05 TESTS PASS")
