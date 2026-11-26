"""Package the ASTRO-MEM deliverable into a single zip with SHA256SUMS."""
import hashlib
import os
import shutil
import zipfile
from pathlib import Path

SRC = Path("ASTRO_MEM_SPECTRAL_GLIAL_20261126")
OUT = Path("packs/ASTRO_MEM_SPECTRAL_GLIAL_20261126.zip")
OUT.parent.mkdir(exist_ok=True)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


# 1) refresh SHA256SUMS (excluding itself)
rows = []
for p in sorted(SRC.rglob("*")):
    if p.is_file() and p.name != "SHA256SUMS":
        rows.append("%s  %s" % (sha(p), p.relative_to(SRC).as_posix()))
(SRC / "SHA256SUMS").write_text("\n".join(rows) + "\n", encoding="utf-8")
print("hashed %d files" % len(rows))

# 2) zip
if OUT.exists():
    OUT.unlink()
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for p in sorted(SRC.rglob("*")):
        if p.is_file():
            z.write(p, str(Path(SRC.name) / p.relative_to(SRC)))

with zipfile.ZipFile(OUT) as z:
    bad = z.testzip()
    names = z.namelist()
print("zip: %s  %.1f KB  files=%d  testzip=%s" %
      (OUT, OUT.stat().st_size / 1024, len(names), bad or "OK"))
print("sha256:", hashlib.sha256(OUT.read_bytes()).hexdigest())
