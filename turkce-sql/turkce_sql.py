import argparse
import json
import math
import os
import re
import sqlite3
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

TABAN = "https://evren-llmapi.ssyz.org.tr/v1"
SECEN = "gemma-4-26b-moe"
GOMME = "qwen3-embedding-8b"
BUGUN = "2026-12-31"
SATIR_SINIRI = 1000
SURE_SINIRI = 5.0
ISLEVLER = set("""abs avg cast ceil coalesce concat count cume_dist date datetime dense_rank
first_value floor group_concat ifnull iif instr julianday lag last_value lead length like lower
ltrim max min mod nth_value ntile nullif percent_rank power printf format rank replace round
row_number rtrim sign sqrt strftime substr substring sum time total trim typeof unixepoch
upper""".split())
YONERGE = """Türkçe soruyu tek bir SQLite sorgusuna çevir. Bugünün tarihi {bugun}. \
Tarih kolonları 'YYYY-AA-GG' biçiminde metindir.

Yalnız aşağıda verilen tabloları ve kolonları kullan. Sorunun istediği bilgi bu tablolarda \
tutulmuyorsa sakın sorgu uydurma, tek satır yaz: CEVAP_YOK: eksik olan bilgi

Çıktı kuralları:
- Tek bir SELECT yaz, WITH ile başlayabilir. Sorguyu ```sql bloğuna koy, başka hiçbir şey yazma.
- Yalnız sorunun istediği sütunları seç.
- Tanım tablosu olan kodların adını göster, tanım tablosu olmayan kodları olduğu gibi bırak.
- Müşteriyi ve personeli numarasıyla göster. Ad, kimlik numarası, telefon ve e-posta okunamaz.
- Yüzdeyi 0 ile 100 arasında ver. Sayıları yuvarlama."""

SECIM = """Bir şirket veritabanının tabloları aşağıda. Soruyu cevaplayacak sorguda gerekecek \
tabloların adlarını virgülle ayırıp tek satırda yaz. Aradaki bağlantı tablolarını ve ad \
tablolarını da ekle, emin olmadığın tabloyu da yaz. Başka hiçbir şey yazma."""


class EvrenHatasi(RuntimeError):
    pass


class Evren:
    def __init__(self, anahtar=None, deneme=8):
        self.anahtar = anahtar or os.environ.get("EVREN_LLM_KEY", "").strip()
        self.deneme = deneme
        self.yerel = threading.local()

    def gonder(self, yol, govde):
        if not self.anahtar:
            raise EvrenHatasi("EVREN_LLM_KEY ortam değişkeni boş")
        if not hasattr(self.yerel, "oturum"):
            self.yerel.oturum = requests.Session()
        for i in range(self.deneme):
            try:
                y = self.yerel.oturum.post(TABAN + yol, json=govde, timeout=180,
                                           headers={"Authorization": "Bearer " + self.anahtar})
            except requests.RequestException as hata:
                son, bekle = type(hata).__name__, 3 * (i + 1)
            else:
                if y.ok:
                    return y.json()
                son = "%s %s" % (y.status_code, y.text[:300])
                if y.status_code not in (408, 409, 429, 500, 502, 503, 504) or \
                        "daily_token_limit" in y.text:
                    break
                bekle = min(60, float(y.headers.get("Retry-After") or 3 * (i + 1)))
            print("EVREN: %s, %d sn sonra yeniden" % (son[:80], bekle), file=sys.stderr)
            time.sleep(bekle)
        raise EvrenHatasi(son)

    def sohbet(self, model, mesajlar, dusunme=False, ust_sinir=1500):
        t = time.time()
        y = self.gonder("/chat/completions", {
            "model": model, "messages": mesajlar, "temperature": 0, "thinking": dusunme,
            "max_tokens": 12000 if dusunme else ust_sinir})
        k = y.get("usage") or {}
        return {"metin": y["choices"][0]["message"].get("content") or "",
                "bitis": y["choices"][0].get("finish_reason"), "sure": round(time.time() - t, 2),
                "girdi": k.get("prompt_tokens", 0), "cikti": k.get("completion_tokens", 0),
                "onbellek": (k.get("prompt_tokens_details") or {}).get("cached_tokens") or 0,
                "kredi": float((k.get("evren") or {}).get("credits_charged_cr") or 0)}

    def gomme(self, metinler):
        v = []
        for i in range(0, len(metinler), 32):
            y = self.gonder("/embeddings", {"model": GOMME, "input": metinler[i:i + 32]})
            v += [e["embedding"] for e in sorted(y["data"], key=lambda e: e["index"])]
        return v


class Sozluk:
    def __init__(self, yol="sozluk.json"):
        self.tablolar = {t["ad"]: t for t in json.loads(Path(yol).read_text(encoding="utf-8"))}
        self.komsu = {ad: set() for ad in self.tablolar}
        self.acik, self.hedef, self.deger = set(), set(), {}
        for ad, t in self.tablolar.items():
            for k in t["kolonlar"]:
                if not k["kisisel"]:
                    self.acik.add((ad, k["ad"]))
                if k["bag"]:
                    diger = k["bag"].split(".")[0]
                    self.hedef.add(diger)
                    self.komsu[ad].add(diger)
                    self.komsu[diger].add(ad)

    def degerleri_oku(self, vt, en_cok=30):
        for ad in sorted(self.hedef):
            if vt.calistir("SELECT COUNT(*) FROM " + ad)["satirlar"][0][0] > en_cok:
                continue
            for k in self.tablolar[ad]["kolonlar"]:
                if k["tip"] == "TEXT" and not k["tarih"] and not k["kisisel"]:
                    satirlar = vt.calistir("SELECT DISTINCT %s FROM %s" % (k["ad"], ad))["satirlar"]
                    self.deger[ad, k["ad"]] = " | ".join(str(s[0]) for s in satirlar)

    def sema(self, adlar, aciklamali=True, degerler=True):
        satirlar = []
        for ad in adlar:
            t = self.tablolar[ad]
            if not aciklamali:
                satirlar.append("%s(%s)" % (ad, ", ".join(
                    k["ad"] + " " + k["tip"] for k in t["kolonlar"])))
                continue
            satirlar.append("%s: %s" % (ad, t["aciklama"]))
            for k in t["kolonlar"]:
                bag = " -> " + k["bag"] if k["bag"] else ""
                deger = self.deger.get((ad, k["ad"])) if degerler else None
                ek = ", ".join(x for x in ("anahtar" if k["pk"] else "", k["aciklama"],
                                           "okunamaz" if k["kisisel"] else "",
                                           "değerler: " + deger if deger else "") if x)
                satirlar.append("  %s %s%s%s" % (k["ad"], k["tip"], bag, ", " + ek if ek else ""))
        return "\n".join(satirlar)

    def yol(self, bas, son):
        onceki, kuyruk = {bas: None}, deque([bas])
        while kuyruk:
            ad = kuyruk.popleft()
            if ad == son:
                yol = []
                while ad:
                    yol.append(ad)
                    ad = onceki[ad]
                return yol[::-1]
            for k in sorted(self.komsu[ad]):
                if k not in onceki:
                    onceki[k] = ad
                    kuyruk.append(k)
        return []

    def tamamla(self, adlar, en_uzun=4):
        secilen = list(adlar)
        for i, a in enumerate(adlar):
            for b in adlar[i + 1:]:
                yol = self.yol(a, b)
                if 2 < len(yol) <= en_uzun:
                    secilen += [x for x in yol if x not in secilen]
        for ad in list(secilen):
            for k in self.tablolar[ad]["kolonlar"]:
                if k["bag"] and k["bag"].split(".")[0] not in secilen:
                    secilen.append(k["bag"].split(".")[0])
        return secilen


class TabloSecici:
    def __init__(self, evren, sozluk, kurallar, model=SECEN):
        self.evren, self.sozluk, self.model = evren, sozluk, model
        liste = "\n".join("%s: %s" % (ad, t["aciklama"]) for ad, t in sozluk.tablolar.items())
        self.yonerge = "%s\n\nİş kuralları:\n%s\n\nTablolar:\n%s" % (
            SECIM, "\n".join("- " + k for k in kurallar), liste)

    def sec(self, soru):
        y = self.evren.sohbet(self.model, [{"role": "system", "content": self.yonerge},
                                           {"role": "user", "content": soru}], ust_sinir=300)
        adlar = [a for a in dict.fromkeys(re.findall(r"[A-Z][A-Z_]+", y["metin"]))
                 if a in self.sozluk.tablolar]
        return self.sozluk.tamamla(adlar), y


class OrnekDefteri:
    def __init__(self, evren, yol="ornekler.txt"):
        self.evren = evren
        self.ornekler = [b.split("\n", 1) for b in
                         Path(yol).read_text(encoding="utf-8").strip().split("\n\n")]
        self.v = evren.gomme([soru for soru, _ in self.ornekler])

    def yakin(self, soru, adet=3):
        v = self.evren.gomme([soru])[0]
        puan = [sum(a * b for a, b in zip(v, x)) / math.hypot(*x) for x in self.v]
        sira = sorted(range(len(puan)), key=puan.__getitem__, reverse=True)
        return [self.ornekler[i] for i in sira[:adet]]


class SaltOkunur:
    def __init__(self, yol, sozluk):
        self.yol, self.sozluk = Path(yol).resolve().as_uri() + "?mode=ro", sozluk
        vt = sqlite3.connect(self.yol, uri=True)
        adlar = {ad for ad, in vt.execute("SELECT name FROM sqlite_master")}
        vt.close()
        sistem = {"sqlite_master", "sqlite_schema", "sqlite_temp_master", "sqlite_temp_schema"}
        self.yabanci = (adlar | sistem) - set(sozluk.tablolar)

    def _izin(self, islem, a, b, *_):
        if islem in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
            return sqlite3.SQLITE_OK
        if islem == sqlite3.SQLITE_FUNCTION and b.lower() in ISLEVLER:
            return sqlite3.SQLITE_OK
        if islem == sqlite3.SQLITE_READ:
            if (a, b) in self.sozluk.acik or (not b and a not in self.yabanci):
                return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    def calistir(self, sql):
        if re.search(r"\b(natural|using)\b", sql, re.I):
            raise sqlite3.DatabaseError("NATURAL ve USING kapalı, tabloları ON ile bağla")
        vt = sqlite3.connect(self.yol, uri=True)
        try:
            vt.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 10_000)
            vt.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 100)
            vt.set_authorizer(self._izin)
            bitis = time.monotonic() + SURE_SINIRI
            vt.set_progress_handler(lambda: time.monotonic() > bitis, 1_000)
            imlec = vt.execute(sql)
            satirlar = imlec.fetchmany(SATIR_SINIRI + 1)
            kolonlar = [k[0] for k in imlec.description or []]
            return {"kolonlar": kolonlar, "satirlar": satirlar[:SATIR_SINIRI],
                    "kesildi": len(satirlar) > SATIR_SINIRI}
        finally:
            vt.close()


def sorguyu_al(metin):
    duz = re.sub(r"(```\w*\s*)+", "```", metin)
    bloklar = [b.strip().rstrip(";").strip() for b in duz.split("```")]
    sorgular = [b for b in bloklar if re.match(r"(select|with)\b", b, re.I)]
    yok = re.search(r"^\W*CEVAP_YOK\W*(.*)", metin, re.M)
    if yok or (sorgular and "CEVAP_YOK" in sorgular[-1]):
        return None, yok.group(1).strip() if yok else ""
    return sorgular[-1] if sorgular else None, None


def bos_mu(sonuc):
    return not sonuc["satirlar"] or all(d is None for s in sonuc["satirlar"] for d in s)


def yakin(a, b):
    if isinstance(a, str) and isinstance(b, str):
        return a.strip() == b.strip()
    try:
        a, b = (float(re.sub(r"^(\d{4})-(\d{2})$", r"\1\2", x) if isinstance(x, str) else x)
                for x in (a, b))
    except (TypeError, ValueError):
        return a is None and b is None
    return abs(a - b) <= max(0.006, 1e-6 * abs(a))


def satirlar_ayni(dogru, gelen):
    kalan = list(gelen)
    for s in dogru:
        for i, g in enumerate(kalan):
            if all(yakin(x, y) for x, y in zip(s, g)):
                del kalan[i]
                break
        else:
            return False
    return True


def eslesmeler(uyan, sutunlar, secilen=()):
    if len(secilen) == len(uyan):
        yield secilen
        return
    denenen = set()
    for j in uyan[len(secilen)]:
        if j not in secilen and sutunlar[j] not in denenen:
            denenen.add(sutunlar[j])
            yield from eslesmeler(uyan, sutunlar, (*secilen, j))


def ayni(dogru, gelen):
    if len(dogru) != len(gelen) or not dogru or len(gelen[0]) < len(dogru[0]):
        return False
    uyan = [[j for j in range(len(gelen[0]))
             if satirlar_ayni([(s[i],) for s in dogru], [(g[j],) for g in gelen])]
            for i in range(len(dogru[0]))]
    return any(satirlar_ayni(dogru, [tuple(g[j] for j in sira) for g in gelen])
               for sira in eslesmeler(uyan, list(zip(*gelen))))


class TurkceSQL:
    def __init__(self, vt="kurum.db", sozluk="sozluk.json", kurallar="kurallar.txt", evren=None):
        self.evren = evren or Evren()
        self.sozluk = Sozluk(sozluk)
        self.kurallar = Path(kurallar).read_text(encoding="utf-8").strip().splitlines()
        self.vt = SaltOkunur(vt, self.sozluk)
        self.sozluk.degerleri_oku(self.vt)
        self.secici = TabloSecici(self.evren, self.sozluk, self.kurallar)
        self._defter = None

    @property
    def defter(self):
        if self._defter is None:
            self._defter = OrnekDefteri(self.evren)
        return self._defter

    def mesajlar(self, soru, tablolar, aciklamali=True, kurallar=True, degerler=True, ornekler=()):
        parca = [YONERGE.format(bugun=BUGUN)]
        if kurallar:
            parca.append("İş kuralları:\n" + "\n".join("- " + k for k in self.kurallar))
        parca.append("Tablolar:\n" + self.sozluk.sema(tablolar, aciklamali, degerler))
        onayli = "".join("Soru: %s\n```sql\n%s\n```\n\n" % tuple(o) for o in ornekler)
        if onayli:
            soru = "Benzer sorular için onaylı sorgular:\n\n%sSoru: %s" % (onayli, soru)
        return [{"role": "system", "content": "\n\n".join(parca)},
                {"role": "user", "content": soru}]

    def dene(self, metin):
        sql, neden = sorguyu_al(metin)
        if not sql:
            return {"sql": None, "cevap_yok": neden}
        try:
            return {"sql": sql, "sonuc": self.vt.calistir(sql)}
        except (sqlite3.Error, sqlite3.Warning) as hata:
            return {"sql": sql, "hata": str(hata)}

    @staticmethod
    def itiraz(d):
        if "hata" in d:
            return "Sorgu çalışmadı: %s. Düzeltip yalnız yeni sorguyu yaz." % d["hata"]
        if d["sql"] and bos_mu(d["sonuc"]):
            return ("Sorgu çalıştı ama sonuç boş döndü. Süzgeçteki kodları ve tarihleri sözlükle "
                    "karşılaştır, yanlışsa düzelt. Yalnız sorguyu yaz.")
        return None

    def cevapla(self, model, mesajlar, onarma=2, dusunme=False, ilk=None):
        kredi = sure = 0
        for tur in range(onarma + 1):
            y = ilk if ilk and not tur else self.evren.sohbet(model, mesajlar, dusunme)
            d = self.dene(y["metin"])
            kredi, sure = kredi + y["kredi"], sure + y["sure"]
            d.update(tur=tur, kredi=kredi, sure=sure, metin=y["metin"])
            itiraz = self.itiraz(d)
            if not itiraz:
                break
            mesajlar = mesajlar + [{"role": "assistant", "content": y["metin"]},
                                   {"role": "user", "content": itiraz}]
        return d

    def sor(self, soru, model="deepseek-v4.1-flash", secim=False, ornek=3, onarma=2,
            dusunme=False):
        tablolar = self.secici.sec(soru)[0] if secim else list(self.sozluk.tablolar)
        ornekler = self.defter.yakin(soru, ornek) if ornek else ()
        mesajlar = self.mesajlar(soru, tablolar, ornekler=ornekler)
        d = self.cevapla(model, mesajlar, onarma, dusunme)
        return dict(d, tablolar=tablolar, model=model)

    def dene_sor(self, soru, model, **ek):
        try:
            return self.sor(soru, model, **ek)
        except EvrenHatasi as hata:
            return {"sql": None, "cevap_yok": None, "model": model, "ulasilamadi": str(hata)}

    def capraz(self, soru, modeller=("deepseek-v4.1-flash", "gemma-4-26b-moe"), dusun=False, **ek):
        if ek.get("ornek", 3):
            self.defter
        with ThreadPoolExecutor(2) as h:
            a = h.submit(self.dene_sor, soru, modeller[0], **ek)
            b = h.submit(self.dene_sor, soru, modeller[1], dusunme=dusun, **ek)
        a, b = a.result(), b.result()
        if a.get("sonuc") and b.get("sonuc"):
            p, q = a["sonuc"]["satirlar"], b["sonuc"]["satirlar"]
            tam = not (bos_mu(a["sonuc"]) or a["sonuc"]["kesildi"] or b["sonuc"]["kesildi"])
            uyustu = tam and (ayni(p, q) or ayni(q, p))
        else:
            uyustu = a.get("cevap_yok") is not None and b.get("cevap_yok") is not None
        return uyustu, a, b


def yazdir(d):
    if "ulasilamadi" in d:
        print("== %s cevap vermedi: %s" % (d["model"], d["ulasilamadi"][:200]))
        return
    print("== %s, %.1f sn, %.4f CR" % (d["model"], d["sure"], d["kredi"]))
    if not d["sql"]:
        yok = d["cevap_yok"]
        print("Modelden sorgu çıkmadı" if yok is None else "Bu bilgi veride yok. " + yok)
        return
    print(d["sql"] + "\n")
    if "hata" in d:
        print("Çalışmadı:", d["hata"])
        return
    s = d["sonuc"]
    print(" | ".join(s["kolonlar"]))
    for satir in s["satirlar"][:30]:
        print(" | ".join("%.2f" % x if isinstance(x, float) else str(x) for x in satir))
    if len(s["satirlar"]) > 30:
        ek = "satırdan çok" if s["kesildi"] else "satır"
        print("... toplam", len(s["satirlar"]), ek)
    if s["satirlar"] == [(0,)]:
        print("Sonuç 0, süzgeçteki ad ve kodlara bakın")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser()
    a.add_argument("soru")
    a.add_argument("--model", default="deepseek-v4.1-flash")
    a.add_argument("--denetleyen", default="gemma-4-26b-moe")
    a.add_argument("--tek", action="store_true", help="ikinci modele sorma")
    a.add_argument("--dusun", action="store_true", help="ikinci model düşünerek cevaplasın")
    a.add_argument("--tablo-sec", action="store_true", help="tam şema yerine seçilmiş tablolar")
    s = a.parse_args()
    arac = TurkceSQL()
    if s.tek:
        yazdir(arac.sor(s.soru, s.model, s.tablo_sec))
    else:
        uyustu, bir, iki = arac.capraz(s.soru, (s.model, s.denetleyen), s.dusun,
                                       secim=s.tablo_sec)
        yazdir(bir)
        if uyustu:
            print("\nİKİ MODEL AYNI SONUCU BULDU")
        else:
            print("\nSONUÇLAR AYRIŞTI YA DA BOŞ, SORGUYA ELLE BAKIN\n")
            yazdir(iki)
