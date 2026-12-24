import concurrent.futures as cf
import json, os, sys, time
import numpy as np
import pandas as pd
import requests
from sklearn.linear_model import LogisticRegression

URL = "https://evren-llmapi.ssyz.org.tr/v1"
ANAHTAR = {"Authorization": "Bearer " + os.environ["EVREN_LLM_KEY"]}
MODEL, GOMME, YAKIN, SAKLA, ISCI, DENEME = "deepseek-v4.1-flash", "qwen3-embedding-8b", 15, 100, 3, 8
YOL = {"orneksiz": "örneksiz", "yakin": "en yakın örneklerle", "kucuk": "küçük sınıflandırıcı"}
kredi = []

def istek(yol, govde):
    bekle = 2
    for _ in range(DENEME):
        try:
            r = requests.post(URL + yol, json=govde, headers=ANAHTAR, timeout=180)
            if r.status_code < 500 and r.status_code != 429:
                r.raise_for_status()
                j = r.json()
                kredi.append(float(j["usage"].get("evren", {}).get("credits_charged_cr", 0)))
                return j
            neden, ara = f"HTTP {r.status_code}", r.headers.get("Retry-After", "")
            bekle = max(bekle, int(ara) if ara.isdigit() else 0)
        except (requests.ConnectionError, requests.Timeout) as e:
            neden = type(e).__name__
        print(f"{neden}, {bekle} sn bekleyip tekrar deniyorum", flush=True)
        time.sleep(bekle)
        bekle = min(bekle * 2, 60)
    return None

def gom(metinler):
    parca = [metinler[i:i + 64] for i in range(0, len(metinler), 64)]
    yanit = [istek("/embeddings", {"model": GOMME, "input": p, "dimensions": 1024}) for p in parca]
    if None in yanit:
        raise SystemExit("Gömme alınamadı, biraz sonra yeniden çalıştırın")
    v = np.array([e["embedding"] for y in yanit for e in sorted(y["data"], key=lambda e: e["index"])], dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)

def sor(metin, ornekler):
    istem = "Metni aşağıdaki sınıflardan birine koy.\n\nSınıflar:\n" + "\n".join(f"- {s}: {t}" if t else f"- {s}" for s, t in SINIF.items())
    if ornekler:
        istem += "\n\nÖrnekler:\n" + "\n".join(f"{m} => {e}" for m, e in ornekler)
    sema = {"type": "object", "properties": {"sinif": {"type": "string", "enum": list(SINIF)}}, "required": ["sinif"], "additionalProperties": False}
    j = istek("/chat/completions", {"model": MODEL, "thinking": False, "temperature": 0, "max_tokens": 60,
              "messages": [{"role": "user", "content": istem + "\n\nMetin: " + metin}],
              "response_format": {"type": "json_schema", "json_schema": {"name": "sinif", "strict": True, "schema": sema}}})
    try:
        return json.loads(j["choices"][0]["message"]["content"])["sinif"]
    except (ValueError, TypeError, KeyError):
        return "elle bak"

def etiketle(yol, yeni, havuz):
    if yol == "orneksiz":
        ornekler = [[] for _ in yeni]
    else:
        G, H = gom(yeni), gom(havuz["metin"].tolist())
        if yol == "kucuk":
            return LogisticRegression(C=20, max_iter=400).fit(H, havuz["etiket"]).predict(G).tolist()
        ornekler = [[(havuz["metin"][j], havuz["etiket"][j]) for j in np.argsort(-s)[:YAKIN][::-1]] for s in G @ H.T]
    with cf.ThreadPoolExecutor(ISCI) as h:
        return list(h.map(sor, yeni, ornekler))

def oku(dosya, sayfa, sutunlar):
    t = pd.read_excel(dosya, sheet_name=sayfa).rename(columns={"sınıf": "sinif"})
    t = t.dropna(subset=sutunlar).fillna("").astype(str)
    return t.drop_duplicates(sutunlar[0]).reset_index(drop=True)

if len(sys.argv) < 2 or len(sys.argv) > 3 and sys.argv[3] not in YOL:
    raise SystemExit("Kullanım: python sinifla.py ornekler.xlsx [yeni.xlsx orneksiz|yakin|kucuk]")
ornek = oku(sys.argv[1], 0, ["metin", "etiket"])
SINIF = {s: "" for s in sorted(set(ornek["etiket"]))}
with pd.ExcelFile(sys.argv[1]) as f:
    if "sınıflar" in f.sheet_names:
        SINIF.update(oku(f, "sınıflar", ["sinif"])[["sinif", "tarif"]].to_numpy().tolist())

if len(sys.argv) == 2:
    karisik = ornek.sample(frac=1, random_state=1).reset_index(drop=True)
    n = min(SAKLA, len(karisik) // 3)
    sinama, havuz = karisik[:n], karisik[n:].reset_index(drop=True)
    print(f"{n} metni sakladım, {len(havuz)} örnek kaldı, {len(SINIF)} sınıf var", flush=True)
    for yol, ad in YOL.items():
        kredi.clear()
        dogru = sum(a == b for a, b in zip(etiketle(yol, sinama["metin"].tolist(), havuz), sinama["etiket"]))
        print(f"{yol} ({ad}): {n} metinde {dogru} doğru, {sum(kredi):.4f} CR", flush=True)
else:
    yol = sys.argv[3] if len(sys.argv) > 3 else "yakin"
    yeni = pd.read_excel(sys.argv[2]).dropna(subset=["metin"])
    yeni["etiket"] = etiketle(yol, yeni["metin"].astype(str).tolist(), ornek)
    yeni.to_excel("etiketli.xlsx", index=False)
    print(yeni["etiket"].value_counts().to_string(), f"\netiketli.xlsx yazıldı, {sum(kredi):.4f} CR")
