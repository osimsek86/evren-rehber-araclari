import csv, json, os, re, sys, time
import requests

URL = "https://evren-llmapi.ssyz.org.tr/v1/chat/completions"
BASLIK = {"Authorization": "Bearer " + os.environ["EVREN_LLM_KEY"]}
ISTEM = json.load(open("istemler.json", encoding="utf-8"))
SORULAR = list(csv.DictReader(open("sorular.csv", encoding="utf-8-sig", newline="")))
ISLER = list(dict.fromkeys(s["is"] for s in SORULAR))

def sade(m):
    m = str(m).replace("I", "ı").replace("İ", "i").lower()
    return " ".join(m.split()).strip(" .\"'`*")

def sayi(m):
    m = re.findall(r"-?\d[\d.,]*", m)[-1].rstrip(".,")
    if re.fullmatch(r"-?[1-9]\d{0,2}(\.\d{3})+", m):
        return float(m.replace(".", ""))
    tam, nokta, kesir = m.replace(",", ".").rpartition(".")
    return float(tam.replace(".", "") + nokta + kesir)

def dogru(cevap, beklenen, olcut):
    try:
        if olcut == "json":
            c = json.loads(re.search(r"\{.*\}", cevap, re.S).group())
            return all(sade(c.get(a)) == sade(b) for a, b in json.loads(beklenen).items())
        if olcut == "sayi":
            return abs(sayi(cevap) - sayi(beklenen)) < 0.01
        son = sade(cevap.strip().splitlines()[-1])
        return sade(beklenen) in son if olcut == "icerir" else sade(beklenen) == son
    except (AttributeError, IndexError, ValueError):
        return False

def sor(model, s):
    mesaj = [{"role": "system", "content": ISTEM[s["is"]]}, {"role": "user", "content": s["soru"]}]
    govde = {"model": model, "messages": mesaj, "temperature": 0, "max_tokens": 800, "thinking": False}
    for bekle in (5, 15, 30, 60, 120, 0):
        r = requests.post(URL, headers=BASLIK, json=govde, timeout=180)
        if r.status_code not in (429, 503):
            break
        time.sleep(bekle)
    r.raise_for_status()
    j = r.json()
    return j["choices"][0]["message"]["content"] or "", float(j["usage"]["evren"]["credits_charged_cr"])

print(f"{'model':<21}" + "".join(f"{i:>9}" for i in ISLER) + "   toplam    kredi")
with open("sonuclar.csv", "w", encoding="utf-8-sig", newline="") as f:
    yaz = csv.writer(f)
    yaz.writerow(["model", "no", "dogru", "beklenen", "cevap"])
    for model in sys.argv[1:]:
        c = [sor(model, s) for s in SORULAR]
        d = [dogru(x[0], s["beklenen"], s["olcut"]) for x, s in zip(c, SORULAR)]
        puan = "".join(f"{sum(b for b, s in zip(d, SORULAR) if s['is'] == i):>9}" for i in ISLER)
        print(f"{model:<21}{puan}{sum(d):>9}{sum(x[1] for x in c):>9.4f}")
        yaz.writerows([model, s["no"], int(b), s["beklenen"], x[0]] for s, b, x in zip(SORULAR, d, c))
        f.flush()
