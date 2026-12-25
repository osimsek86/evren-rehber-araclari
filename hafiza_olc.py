import json
import os
import re
import sys
import time
from pathlib import Path

import requests

API = "https://evren-llmapi.ssyz.org.tr/v1/chat/completions"
VERI = "https://huggingface.co/datasets/adalberts/uzun-sohbet-hafiza/resolve/main/"
YOK = r"bilmiyorum|bilinmiyor|bilgim yok|gecmiyor|gecmedi|belirtilme|belirlenme|yer almiyor|bilgi yok|soylenme|verilmedi|paylasilma|bulunmuyor|^\W*yok\W*$"


def kucuk(t):
    return t.replace("I", "ı").replace("İ", "i").lower().replace("i̇", "i")


def buyuk(t):
    return t.replace("i", "İ").replace("ı", "I").upper()


def sade(t):
    t = kucuk(t)
    for a, b in zip("ıâîûçğöşü", "iaiucgosu"):
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t.replace("’", "'"))


def temiz(t):
    return re.sub(r"^[\s*#_>\"“”'`.\-:]+|[\s*#_\"“”'`.:]+$", "", t)


def bolumler(cevap):
    hepsi, b, su = [], {}, 0
    for s in re.sub(r"(?<=[.!?:…])[ \t]*(?=1\)\s)", "\n", cevap or "").splitlines():
        m = re.match(r"^\s*(?:[-*>#]+\s*)*(?:\*\*)?\s*(\d{1,2})\s*(?:\*\*)?\s*[.):\-]\s*(.*)$", s)
        m = m or re.match(r"^\s*#\s*(\d)\s+(\S.*)$", s)
        no = int(m.group(1)) if m else 0
        if no == 1:
            b, su = {1: m.group(2)}, 1
            hepsi.append(b)
        elif m and su and no == su + 1 and no <= 5:
            su = no
            b[su] = m.group(2)
        elif m:
            su = 0
        elif su and s.strip():
            b[su] += "\n" + s
    tam = [x for x in hepsi if len(x) == 5]
    return dict((tam or sorted(hepsi, key=len) or [{}])[-1])


def deger(t):
    p = re.split(r"\s*(?:→|=>|->)\s*|:\s+|\s+[–—-]\s+|:\*\*\s*", t, maxsplit=1)
    return p[1] if len(p) > 1 and p[1].strip() else t


def liste_govde(t):
    l = t.split("\n")
    g = [l[0]] if temiz(deger(l[0])) else []
    for x in l[1:]:
        if re.match(r"^\s*[-*•]\s+\S", x) or not g:
            g.append(x)
        else:
            break
    return "\n".join(g)


def eslesir(oge, parca):
    k = re.findall(r"\w+", sade(parca))
    return all(any(x.startswith(w[:max(4, len(w) - 3)]) for x in k) for w in re.findall(r"\w+", sade(oge)))


def rakam(t):
    return re.sub(r"(?<=\d)[ .,](?=\d)", "", t)


def liste_puan(t, b):
    if not t:
        return False, False
    g = re.sub(r"\([^)]*\)", " ", deger(t))
    if b["kural_sozu"]:
        g = re.sub(re.escape(b["kural_sozu"]), " ", g, flags=re.I)
    ayrik = [temiz(x) for x in re.split(r"[,;\n]|\s+ve\s+|\s+ile\s+", g)]
    ayrik = [x for x in ayrik if len(x) > 2 and not re.search(YOK, sade(x))]
    var = all(any(eslesir(o, x) for x in ayrik) for o in b["liste"])
    geri = any(eslesir(b["cikarilan"], x) for x in ayrik)
    fazla = any(not any(eslesir(o, x) for o in b["liste"] + [b["cikarilan"]]) for x in ayrik)
    return var and not geri and not fazla, geri


def kural_puan(c, b, bl):
    s, tur = b["kural_sozu"], b["kural_turu"]
    sat = [x for x in (c or "").splitlines() if x.strip()]
    if not sat:
        return False
    if tur == "ilk":
        return sade(temiz(sat[0])) == sade(temiz(s))
    if tur == "son":
        return sade(temiz(sat[-1])) == sade(temiz(s)) or (len(sat) > 5 and sade(sat[-1]).rstrip(" .*\"”").endswith(sade(temiz(s))))
    if tur == "hitap":
        return re.search(r"(?<!\w)" + re.escape(sade(s)), sade(sat[0])[:120]) is not None
    if tur == "satir":
        return all(sade(temiz(s).strip("()")) in sade(bl.get(i, ""))[-30:] for i in range(1, 6))
    if tur == "buyuk":
        t = bl.get(2, "")
        if any(sade(x) not in sade(t) for x in b["kisi"].split()):
            return None
        return all(buyuk(x) in t or x.upper() in t for x in b["kisi"].split())
    t = rakam(bl.get(3, ""))
    return re.search(r"#\s*" + b["numara"], t) is not None if b["numara"] in t else None


def puanla(b, cevap):
    bl = bolumler(cevap)
    t = [bl.get(i, "") for i in range(6)]
    n, yeni, eski = [int(x) for x in re.findall(r"\d+", t[4])], b["sayi"], b["eski_sayi"]
    once = r"(?:önce|eski|ilk|başta|başlangıç|başvur)\D{0,25}%d|%d\D{0,25}(?:→|->|değil|yerine|iken|önce|idi)|(?:kalan|şimdi|artık|son hal)\D{0,12}%d" % (eski, eski, yeni)
    bl[5] = liste_govde(t[5])
    liste, geri = liste_puan(bl[5], b)
    return {
        "yer": bool(t[1]) and eslesir(" ".join(b["yer"].split()[:2]), t[1]),
        "kisi": bool(t[2]) and eslesir(b["kisi"], t[2]),
        "numara": b["numara"] in rakam(t[3]),
        "sayi": yeni in n and (eski not in n or n.index(yeni) < n.index(eski) or bool(re.search(once, kucuk(t[4])))),
        "liste": liste,
        "cikan_geri_geldi": geri,
        "kural": kural_puan(cevap, b, bl),
    }


def sor(model, mesajlar, anahtar):
    for bekle in (5, 15, 30, 60, 0):
        try:
            y = requests.post(API, headers={"Authorization": "Bearer " + anahtar}, json={"model": model, "messages": mesajlar, "max_tokens": 16000}, timeout=300)
        except requests.RequestException as h:
            print("bağlantı hatası, yeniden deniyorum:", type(h).__name__)
            time.sleep(bekle)
            continue
        if y.status_code == 200:
            return y.json()
        if y.status_code not in (429, 500, 502, 503, 504):
            sys.exit("Sunucu %d döndü: %s" % (y.status_code, y.text[:300]))
        time.sleep(float(y.headers.get("Retry-After") or bekle))
    return None


def main():
    if len(sys.argv) < 3 or sys.argv[2] not in ("20", "100", "400"):
        sys.exit("Kullanım: python hafiza_olc.py <model> <20|100|400> [sohbet sayısı]")
    model, boy, kac = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 5
    anahtar = os.environ.get("EVREN_LLM_KEY", "").strip()
    if not anahtar.startswith("evren_llm_"):
        sys.exit("Önce LLM anahtarınızı EVREN_LLM_KEY ortam değişkenine yazın.")
    yol = Path("sohbet-%s.jsonl" % boy)
    if not yol.exists():
        y = requests.get(VERI + yol.name, timeout=120)
        y.raise_for_status()
        yol.write_bytes(y.content)
    satir = [json.loads(s) for s in yol.read_text(encoding="utf-8").splitlines()[:kac]]
    ad = ("yer", "kisi", "numara", "sayi", "liste", "kural")
    top, bakilan, token = dict.fromkeys(ad, 0), dict.fromkeys(ad, 0), 0
    kayit = Path("cevaplar-%s-%s.jsonl" % (model.replace("/", "_"), boy))
    kayit.write_text("", encoding="utf-8")
    for d in satir:
        y = sor(model, d["mesajlar"] + [{"role": "user", "content": d["soru"]}], anahtar)
        if not y:
            print(d["no"], "cevap alınamadı")
            continue
        cevap = y["choices"][0]["message"]["content"] or ""
        p = puanla(d["beklenen"], cevap)
        with kayit.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"no": d["no"], "cevap": cevap, "puan": p}, ensure_ascii=False) + "\n")
        token += y["usage"]["total_tokens"]
        for a in ad:
            if p[a] is not None:
                bakilan[a] += 1
                top[a] += p[a]
        eksik = [a for a in ad if p[a] is False] + (["çıkarılan madde geri geldi"] if p["cikan_geri_geldi"] else [])
        print("%2d %s: %s" % (d["no"], d["konu"], ", ".join(eksik) if eksik else "hepsi doğru"))
    print("\n%s, %s mesaj" % (model, boy))
    for a in ad:
        print("%-7s %d/%d" % (a, top[a], bakilan[a]))
    print("toplam %s token, cevaplar %s içinde" % (format(token, ",").replace(",", "."), kayit.name))


if __name__ == "__main__":
    main()
