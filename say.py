import csv
import os
import sys
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw

if len(sys.argv) < 3 or "EVREN_API_KEY" not in os.environ:
    sys.exit("kullanım: python say.py SURUM_KIMLIGI KLASOR, EVREN_API_KEY de tanımlı olmalı")
ADRES = "https://api.ssyz.org.tr/api/v1/inference/predict"
BASLIK = {"X-API-Key": os.environ["EVREN_API_KEY"]}
surum, klasor = sys.argv[1], Path(sys.argv[2])
fotolar = sorted(p for p in klasor.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
if not fotolar:
    sys.exit(f"{klasor} içinde fotoğraf yok")
cikti = klasor / "sayilan"
cikti.mkdir(exist_ok=True)
toplam = 0
with open(cikti / "sayim.csv", "w", newline="", encoding="utf-8-sig") as f:
    tablo = csv.writer(f, delimiter=";")
    tablo.writerow(("fotoğraf", "sayı"))
    for yol in fotolar:
        veri = yol.read_bytes()
        for bekle in (5, 20, 60, 0):
            try:
                r = requests.post(ADRES, headers=BASLIK, files={"file": (yol.name, veri)},
                                  data={"model_version_id": surum, "confidence_threshold": 0.25}, timeout=120)
                if r.status_code not in (429, 503):
                    break
                hata = f"{r.status_code} {r.text[:200]}"
            except requests.RequestException as h:
                hata = f"bağlantı kurulamadı: {h}"[:300]
            time.sleep(bekle)
        else:
            sys.exit(f"{yol.name}: {hata}")
        if not r.ok:
            sys.exit(f"{yol.name}: {r.status_code} {r.text[:200]}")
        kutular = r.json()["predictions"]
        resim = Image.open(yol).convert("RGB")
        cizim = ImageDraw.Draw(resim)
        for k in kutular:
            x1, y1, x2, y2 = k["bbox"]
            cizim.rectangle((x1 * resim.width, y1 * resim.height, x2 * resim.width, y2 * resim.height), outline="yellow", width=2)
        resim.save(cikti / f"{yol.stem}.jpg", quality=90)
        tablo.writerow((yol.name, len(kutular)))
        toplam += len(kutular)
        print(f"{len(kutular):5}  {yol.name}")
print(f"{toplam:5}  toplam, {len(fotolar)} fotoğraf")
