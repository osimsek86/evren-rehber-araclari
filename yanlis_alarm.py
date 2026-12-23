import os
import sys
from pathlib import Path

import requests

ADRES = "https://api.ssyz.org.tr/api/v1/inference/predict"
BASLIK = {"X-API-Key": os.environ["EVREN_API_KEY"]}
surum, bos_klasor, dolu_klasor = sys.argv[1:4]


def puanla(klasor):
    puan = {}
    for yol in sorted(Path(klasor).iterdir()):
        if yol.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        r = requests.post(ADRES, headers=BASLIK, files={"file": (yol.name, yol.read_bytes())},
                          data={"model_version_id": surum, "confidence_threshold": 0.05}, timeout=60)
        if not r.ok:
            sys.exit(f"{yol.name}: {r.status_code} {r.text[:200]}")
        d = r.json()
        d = d.get("data", d)
        puan[yol.name] = max((k["confidence"] for k in d["predictions"]), default=0)
    return puan or sys.exit(f"{klasor} içinde fotoğraf yok")


bos, dolu = puanla(bos_klasor), puanla(dolu_klasor)
print(f"{len(bos)} boş, {len(dolu)} dolu fotoğraf")
print("eşik   boşta alarm   dolu bulunan")
for esik in (0.10, 0.25, 0.40, 0.55, 0.70, 0.80):
    alarm = sum(p >= esik for p in bos.values())
    bulunan = sum(p >= esik for p in dolu.values())
    print(f"{esik:.2f}   {alarm:4}  %{100 * alarm / len(bos):<5.1f}  {bulunan:4}  %{100 * bulunan / len(dolu):.1f}")
print("en yüksek puanlı boş fotoğraflar")
for ad in sorted(bos, key=bos.get, reverse=True)[:5]:
    print(f"{bos[ad]:.2f}   {ad}")
