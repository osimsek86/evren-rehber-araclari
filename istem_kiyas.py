import concurrent.futures as cf
import csv, os, random, re, sys, time
from collections import Counter, defaultdict
import requests

URL = "https://evren-llmapi.ssyz.org.tr/v1/chat/completions"
SON, ISCI, SABIR = " Son satıra CEVAP: yazıp yalnız cevabı ekle.", 3, 900

def sor(model, metin):
    bekle, basla = 2, time.time()
    while True:
        try:
            r = requests.post(URL, headers=BASLIK, timeout=300, json={"model": model, "max_tokens": 8000, "messages": [{"role": "user", "content": metin}]})
            if r.ok:
                j = r.json()
                return j["choices"][0]["message"]["content"] or "", float(j["usage"].get("evren", {}).get("credits_charged_cr", 0)), r.headers.get("X-Evren-Resolved-Model") or model
            if r.status_code in (401, 403):
                sys.exit("Anahtar kabul edilmedi. EVREN_LLM_KEY değerini kontrol edin.")
            if r.status_code != 429 and r.status_code < 500:
                sys.exit(f"İstek reddedildi ({r.status_code}): {r.text[:200]}")
            neden = str(r.status_code)
        except (requests.RequestException, ValueError, KeyError, IndexError):
            neden = "yarım kalan cevap ya da bağlantı"
        if time.time() - basla > SABIR:
            sys.exit(f"{SABIR // 60} dakikadır cevap alınamıyor (son hata: {neden}). Biraz sonra yeniden deneyin.")
        time.sleep(bekle + random.random())
        bekle = min(bekle * 2, 60)

def kucuk(t):
    return t.replace("I", "ı").replace("İ", "i").lower()

def sayi(t):
    m = re.findall(r"-?\d[\d.,]*", t)
    if not m:
        return None
    v = m[-1].rstrip(".,")
    if "," in v and "." in v:
        v = v.replace(".", "").replace(",", ".") if v.rindex(",") > v.rindex(".") else v.replace(",", "")
    elif "," in v:
        v = v.replace(",", ".") if len(v.split(",")[-1]) != 3 or len(v.split(",")[0]) > 3 else v.replace(",", "")
    elif v.count(".") > 1 or "." in v and len(v.split(".")[-1]) == 3:
        a, b = v.rsplit(".", 1)
        v = a.replace(".", "") + (b if len(b) == 3 else "." + b)
    try:
        return float(v)
    except ValueError:
        return None

def dogru_mu(cevap, dogru):
    p = re.split(r"CEVAP\s*:?\**\s*", cevap)
    c = p[-1].strip().strip("*`").strip() if len(p) > 1 else ([""] + [s for s in cevap.splitlines() if s.strip()])[-1]
    c = c.splitlines()[0].strip("*`. ") if c else ""
    if re.fullmatch(r"\d\d:\d\d", dogru):
        m = re.search(r"(\d{1,2})[.:](\d\d)", c)
        return bool(m) and "%02d:%s" % (int(m[1]), m[2]) == dogru
    if re.fullmatch(r"-?[\d.]+", dogru):
        olasi = [sayi(c)] + [float(x.replace(",", ".")) for x in re.findall(r"(?<![\d.,])\d{1,3}[.,]\d{3}(?![\d.,])", c)[-1:]]
        return any(v is not None and abs(v - float(dogru)) < 0.011 for v in olasi)
    return kucuk(dogru) in kucuk(c) and len(c) < 40

if len(sys.argv) < 3 or not all("{soru}" in a for a in sys.argv[1:3]):
    sys.exit('Kullanım: python istem_kiyas.py "{soru}" "{soru} Adım adım düşün." [model]')
anahtar = os.environ.get("EVREN_LLM_KEY", "").strip()
if not anahtar or not anahtar.isascii():
    sys.exit("EVREN_LLM_KEY boş ya da geçersiz. Önce kendi anahtarınızı yazın.")
BASLIK = {"Authorization": "Bearer " + anahtar}
yazis, model = sys.argv[1:3], sys.argv[3] if len(sys.argv) > 3 else "qwen3-vl-30b"
sorular = list(csv.DictReader(open("istem-sorular.csv", encoding="utf-8-sig")))
isler = [(i, k) for i in range(len(sorular)) for k in (0, 1)]
random.Random(1).shuffle(isler)
sonuc, kredi, yazan = {}, 0, [Counter(), Counter()]
havuz = cf.ThreadPoolExecutor(ISCI)
gelecek = {havuz.submit(sor, model, yazis[k].replace("{soru}", sorular[i]["soru"]) + SON): (i, k) for i, k in isler}
try:
    for n, f in enumerate(cf.as_completed(gelecek), 1):
        (i, k), (cevap, kr, ad) = gelecek[f], f.result()
        sonuc[i, k] = dogru_mu(cevap, sorular[i]["dogru"])
        kredi += kr
        yazan[k][ad] += 1
        if n % 40 == 0:
            print(f"{n}/{len(isler)}", flush=True)
except BaseException as e:
    print(str(e) or "Durduruldu.", flush=True)
    os._exit(1)
for k in (0, 1):
    print(f"{yazis[k]}\n  {len(sorular)} soruda {sum(sonuc[i, k] for i in range(len(sorular)))} doğru ({', '.join(f'{a} {b}' for a, b in yazan[k].most_common())})")
grup = defaultdict(list)
for i, x in enumerate(sorular):
    grup[x["kalip"]].append(100 * (sonuc[i, 1] - sonuc[i, 0]))
fark = [sum(v) / len(v) for v in grup.values()]
r = random.Random(1)
d = sorted(sum(r.choices(fark, k=len(fark))) / len(fark) for _ in range(4000))
print(f"{len(fark)} kalıbın {sum(v > 0 for v in fark)} tanesi iyileşti, {sum(v < 0 for v in fark)} tanesi kötüleşti")
print(f"Fark {sum(fark) / len(fark):+.1f} puan, şansla oynayabileceği aralık {d[100]:+.1f} ile {d[-101]:+.1f} arası, {kredi:.2f} kredi")
print("Aralık sıfırı içeriyorsa iki yazış arasında fark var diyemezsiniz.")
