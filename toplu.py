import concurrent.futures as cf
import json, os, signal, threading, time
import pandas as pd
import requests

URL = "https://evren-llmapi.ssyz.org.tr/v1/chat/completions"
ANAHTAR = {"Authorization": "Bearer " + os.environ["EVREN_LLM_KEY"]}
GIRDI, KAYIT, CIKTI = "talepler.xlsx", "sonuc.jsonl", "talepler-sonuc.xlsx"
MODEL, GRUP, ISCI = "gemma-4-26b-moe", 10, 4
KATEGORILER = dict(pd.read_excel(GIRDI, sheet_name="kategoriler").to_numpy())
ISTEM = ("Her satırda bir numara ve bir sorun başlığı var. Her başlığı şu kategorilerden birine ayır:\n"
         + "\n".join(f"{ad}: {tanim}" for ad, tanim in KATEGORILER.items())
         + "\nBirden çok kategoriye uyan başlıkta asıl konuyu seç. Yalnız JSON döndür, anahtar satır numarası, "
         "değer kategori adı olsun. Örnek: {\"7\": \"veri\"}. Her numara bir kez geçsin.")
kilit = threading.Lock()
signal.signal(signal.SIGINT, signal.SIG_DFL)

def sor(satirlar):
    govde = {"model": MODEL, "temperature": 0, "thinking": False, "max_tokens": 30 + 40 * len(satirlar),
             "response_format": {"type": "json_object"},
             "messages": [{"role": "system", "content": ISTEM},
                          {"role": "user", "content": "\n".join(f"{no}: {metin}" for no, metin in satirlar)}]}
    bekle = 2
    while True:
        try:
            r = requests.post(URL, json=govde, headers=ANAHTAR, timeout=180)
            if r.status_code not in (429, 502, 503, 504):
                r.raise_for_status()
                return r.json()
            neden, sunucu = f"HTTP {r.status_code}", r.headers.get("Retry-After", "")
        except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError) as e:
            neden, sunucu = type(e).__name__, ""
        sure = int(sunucu) if sunucu.isdigit() else bekle
        print(f"{neden}, {sure} sn bekleyip tekrar deniyorum", flush=True)
        time.sleep(sure)
        bekle = min(bekle * 2, 60)

def isle(satirlar):
    yanit = sor(satirlar)
    try:
        cevap = json.loads(yanit["choices"][0]["message"]["content"])
        gecerli = [{"no": no, "kategori": cevap[str(no)]} for no, _ in satirlar if str(cevap.get(str(no))) in KATEGORILER]
    except (ValueError, TypeError, AttributeError):
        gecerli = []
    with kilit, open(KAYIT, "a", encoding="utf-8") as f:
        f.write("".join("\n" + json.dumps(g, ensure_ascii=False) for g in gecerli))
    return len(gecerli), float(yanit["usage"]["evren"]["credits_charged_cr"])

def bitenler():
    satirlar = open(KAYIT, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(KAYIT) else []
    return {g["no"]: g["kategori"] for g in map(json.loads, (s for s in satirlar if s.endswith("}")))}

tablo = pd.read_excel(GIRDI)
for boy in (GRUP, 1):
    biten = bitenler()
    kalan = [(no, " ".join(str(metin).split())) for no, metin in zip(tablo["no"], tablo["başlık"]) if no not in biten]
    if not kalan:
        break
    gruplar = [kalan[i:i + boy] for i in range(0, len(kalan), boy)]
    print(f"{len(biten)} satır hazır, {len(kalan)} satır {len(gruplar)} istekle gidecek", flush=True)
    toplam, havuz = 0, cf.ThreadPoolExecutor(ISCI)
    try:
        for sira, (adet, kredi) in enumerate(havuz.map(isle, gruplar), 1):
            toplam += kredi
            print(f"istek {sira}/{len(gruplar)}: {adet} satır yazıldı, toplam {toplam:.4f} CR", flush=True)
    finally:
        havuz.shutdown(cancel_futures=True)
tablo["kategori"] = tablo["no"].map(bitenler()).fillna("elle bak")
tablo.to_excel(CIKTI, index=False)
print(tablo["kategori"].value_counts().to_string())
