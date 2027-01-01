import argparse
import json
import sys
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from turkce_sql import EvrenHatasi, TurkceSQL, ayni, bos_mu

ADIMLAR = ("aciklamali", "kurallar", "degerler", "ornek")
AYARLAR = {ad: dict(zip(ADIMLAR, [i < n for i in range(4)]), secim=secim) for ad, n, secim in (
    ("adlar", 0, False), ("sozluk", 1, False), ("kural", 2, False), ("deger", 3, False),
    ("ornek", 4, False), ("secim", 4, True))}
ONARMA = {"onarma": "ornek", "secim-onarma": "secim"}
AYARLAR.update({ad: AYARLAR[taban] for ad, taban in ONARMA.items()})


def oku(yol):
    return [json.loads(s) for s in yol.open(encoding="utf-8")] if yol.exists() else []


def sorular(yol="sorular.txt"):
    cikti = []
    for no, blok in enumerate(Path(yol).read_text(encoding="utf-8").strip().split("\n\n"), 1):
        bas, _, sql = blok.strip().partition("\n")
        seviye, soru = bas.split("|", 1)
        cikti.append({"no": no, "seviye": seviye, "soru": soru, "sql": sql.strip()})
    return cikti


def degerlendir(arac, soru, metin, dogru):
    d = arac.dene(metin)
    if not d["sql"]:
        if d["cevap_yok"] is None:
            return "sorgu yok", d
        return "doğru" if not soru["sql"] else "çekildi", d
    if not soru["sql"]:
        return "uydurdu", d
    if "hata" in d:
        return "çalışmadı", d
    if ayni(dogru, d["sonuc"]["satirlar"]):
        return "doğru", d
    return "boş" if bos_mu(d["sonuc"]) else "yanlış", d


def topla(arac, liste, ayar, modeller, secilen, cikti, is_parcacigi):
    kilit = threading.Lock()
    var = {(k["ayar"], k["model"], k.get("soru")) for k in oku(cikti)}
    f = AYARLAR[ayar]
    ilk = {(k["model"], k.get("soru")): k for k in oku(cikti) if k["ayar"] == ONARMA.get(ayar)}
    if ayar in ONARMA and not ilk:
        raise SystemExit("Önce --ayar %s ile ölçün" % ONARMA[ayar])

    def bir(is_):
        model, s = is_
        tablolar = secilen[str(s["no"])] if f["secim"] else list(arac.sozluk.tablolar)
        ornekler = arac.defter.yakin(s["soru"]) if f["ornek"] else ()
        mesajlar = arac.mesajlar(s["soru"], tablolar, f["aciklamali"], f["kurallar"],
                                 f["degerler"], ornekler)
        try:
            if ayar in ONARMA:
                y = dict(ilk[model, s["soru"]])
                d = arac.cevapla(model, mesajlar, ilk=y)
                y.update({a: d[a] for a in ("metin", "tur", "kredi", "sure")})
            else:
                y = arac.evren.sohbet(model, mesajlar)
        except EvrenHatasi as hata:
            print(model, s["no"], hata, flush=True)
            return
        y.update(ayar=ayar, model=model, no=s["no"], soru=s["soru"],
                 an=time.strftime("%Y-%m-%d %H:%M:%S"))
        with kilit, cikti.open("a", encoding="utf-8", newline="\n") as d:
            d.write(json.dumps(y, ensure_ascii=False) + "\n")

    def sira(model):
        isler = [(model, s) for s in liste if (ayar, model, s["soru"]) not in var]
        if isler:
            bir(isler[0])
        with ThreadPoolExecutor(is_parcacigi) as h:
            list(h.map(bir, isler[1:]))

    with ThreadPoolExecutor(len(modeller)) as h:
        list(h.map(sira, modeller))


def ozet(arac, liste, cikti):
    bilgi = {s["no"]: s for s in liste}
    dogru = {s["no"]: arac.vt.calistir(s["sql"])["satirlar"] for s in liste if s["sql"]}
    tablo, yuk = defaultdict(Counter), defaultdict(Counter)
    for k in oku(cikti):
        s, ad = bilgi.get(k["no"]), (k["ayar"], k["model"])
        if not s or k.get("soru", s["soru"]) != s["soru"]:
            continue
        sonuc, _ = degerlendir(arac, s, k["metin"], dogru.get(k["no"]))
        tablo[ad][sonuc] += 1
        tablo[ad][s["seviye"] + ("+" if sonuc == "doğru" else "-")] += 1
        for a in ("girdi", "onbellek", "cikti", "kredi", "sure"):
            yuk[ad][a] += k[a]
    for ad, c in tablo.items():
        n = sum(c[s + i] for s in "KOZY" for i in "+-")
        y = yuk[ad]
        print("%-7s %-20s %3d/%d  %s | %s | girdi %d önbellek %d çıktı %d | 1000 soru %.2f CR | %.1f sn" % (
            *ad, c["doğru"], n, " ".join("%s %d/%d" % (s, c[s + "+"], c[s + "+"] + c[s + "-"]) for s in "KOZY"),
            " ".join("%s %d" % (a, c[a]) for a in ("yanlış", "boş", "çalışmadı", "çekildi", "uydurdu",
                                                "sorgu yok")),
            y["girdi"] / n, y["onbellek"] / n, y["cikti"] / n, 1000 * y["kredi"] / n, y["sure"] / n))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser()
    a.add_argument("--ayar", default="ornek", choices=list(AYARLAR))
    a.add_argument("--model", default="deepseek-v4.1-flash,qwen3.8-flash-next,gemma-4-26b-moe,qwen3-vl-30b")
    a.add_argument("--sorular", default="sorular.txt")
    a.add_argument("--soru", default="1-999")
    a.add_argument("--is", type=int, default=2, dest="parca")
    a.add_argument("--secilen", default="secilen.json")
    a.add_argument("--cikti", default="olcum.jsonl")
    a.add_argument("--yalniz-ozet", action="store_true")
    g = a.parse_args()
    arac, bas, son = TurkceSQL(), *map(int, g.soru.split("-"))
    liste = [s for s in sorular(g.sorular) if bas <= s["no"] <= son]
    if not g.yalniz_ozet:
        if AYARLAR[g.ayar]["secim"] and not Path(g.secilen).exists():
            raise SystemExit("Önce secim_olc.py çalıştırın")
        secilen = json.loads(Path(g.secilen).read_text(encoding="utf-8")) if AYARLAR[g.ayar]["secim"] else {}
        topla(arac, liste, g.ayar, g.model.split(","), secilen, Path(g.cikti), g.parca)
    ozet(arac, liste, Path(g.cikti))
