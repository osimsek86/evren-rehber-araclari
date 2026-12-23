import sys
import time
from pathlib import Path

import numpy as np
import requests

from belge_sor import ADRES, BASLIK, sor


def vektor(metinler):
    v = []
    for i in range(0, len(metinler), 32):
        for deneme in range(6):
            r = requests.post(ADRES.replace("chat/completions", "embeddings"), headers=BASLIK, timeout=300,
                              json={"model": "qwen3-embedding-8b", "input": metinler[i:i + 32]})
            if r.status_code not in (429, 503):
                break
            time.sleep(30)
        r.raise_for_status()
        v += [d["embedding"] for d in r.json()["data"]]
    v = np.array(v)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


yol = Path(sys.argv[1])
parcalar = [""]
for paragraf in yol.read_text(encoding="utf-8").split("\n\n"):
    if parcalar[-1] and len(parcalar[-1]) + len(paragraf) > 800:
        parcalar.append("")
    parcalar[-1] = (parcalar[-1] + "\n\n" + paragraf).strip()

kayit = yol.with_suffix(".npy")
if not kayit.exists():
    np.save(kayit, vektor(parcalar))
V = np.load(kayit)
print(f"{len(parcalar)} parça")
for soru in sys.argv[2:]:
    sira = np.argsort(-(V @ vektor([soru])[0]))[:5]
    sor("\n\n".join(parcalar[i] for i in sira), soru)
