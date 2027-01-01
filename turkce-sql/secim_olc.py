import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from olc import sorular
from turkce_sql import TurkceSQL

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
arac = TurkceSQL()
liste = sorular()
with ThreadPoolExecutor(3) as h:
    sonuc = list(h.map(lambda s: arac.secici.sec(s["soru"]), liste))
Path("secilen.json").write_text(json.dumps(
    {s["no"]: r[0] for s, r in zip(liste, sonuc)}, ensure_ascii=False), encoding="utf-8")
cevapli = [(s, r) for s, r in zip(liste, sonuc) if s["sql"]]
eksik = []
for s, (secilen, _) in cevapli:
    gerek = {a for a in arac.sozluk.tablolar if re.search(r"\b%s\b" % a, s["sql"])}
    if not gerek <= set(secilen):
        eksik.append((s["no"], sorted(gerek - set(secilen))))
print("tablolar tam:", len(cevapli) - len(eksik), "/", len(cevapli), "eksik:", eksik)
print("ortalama tablo: %.1f  1000 soruda %.3f CR" % (
    sum(len(r[0]) for r in sonuc) / len(liste), 1000 * sum(r[1]["kredi"] for r in sonuc) / len(liste)))
