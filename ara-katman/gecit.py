import asyncio
import hashlib
import json
import os
import random
import re
import secrets
from collections import Counter, deque
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter as saat, time as epok

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import ClientDisconnect
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

HESAP = "hesap"
KOVALAR = ("1", "2", "5", "10", "20", "40", "80", "160", "320", "640", "+Inf")
SAYACLAR = {"istek_toplam": "counter", "yedek_toplam": "counter", "sure_saniye": "histogram"}
METIN_ALANLARI = {"content", "reasoning_content", "reasoning", "text", "arguments"}
GECEN_BASLIKLAR = {"content-type", "retry-after", "x-request-id", "x-evren-request-id"}
KAYIT = ("istenen", "cevaplayan", "girdi", "onbellek", "cikti", "kredi", "deneme", "durum")
KESIN = {"daily_token_limit_exceeded", "execution_unknown", "kuyruk_suresi", "gunluk_tavan"}
YER_TUTUCU = re.compile(r"\[[A-Z]{4,7}-(\d+)\]")
YARIM_TUTUCU = re.compile(r"\[([A-Z]{0,7}|[A-Z]{4,7}-\d*)$")
KURALLAR = {
    "EPOSTA": r"(?<![\w.+%-])[\w.+%-]{1,64}@(?:[\w-]{1,63}\.)+[a-z]{2,24}",
    "IBAN": r"(?<!\w)TR(?:[ .-]?\d){24}",
    "KART": r"[2-9]\d{3}([ -]?)\d{4}\2\d{4}\2\d{4}|3[47]\d\d([ -]?)\d{6}\3\d{5}",
    "TCKN": r"[1-9](?:[ .-]?\d){10}",
    "TELEFON": r"(?:(?:(?:\+|00)?90|0)[ .-]?)?\(?[2-58]\d\d\)?[ .-]?\d{3}(?:[ .-]?\d\d){2}",
}
SAGLAMALAR = {
    "EPOSTA": lambda r, yazi: True,
    "IBAN": lambda r, yazi: int("".join(map(str, [*r[2:], 2927, *r[:2]]))) % 97 == 1,
    "KART": lambda r, yazi: sum(r[-1::-2] + [sum(divmod(2 * x, 10)) for x in r[-2::-2]]) % 10 == 0,
    "TCKN": lambda r, yazi: [(7 * sum(r[:9:2]) - sum(r[1:8:2])) % 10, sum(r[:10]) % 10] == r[9:],
    "TELEFON": lambda r, yazi: yazi[0] in "+0(5" or yazi[:2] == "90" or not yazi.isdigit(),
}


def gez(dugum, islev, alan=""):
    if isinstance(dugum, dict):
        return {ad: gez(alt, islev, ad) for ad, alt in dugum.items()}
    if isinstance(dugum, list):
        return [gez(alt, islev, alan) for alt in dugum]
    return islev(dugum, alan) if isinstance(dugum, str) and alan in METIN_ALANLARI else dugum


class Maske:
    def __init__(self, ham):
        self.taban = max(map(int, YER_TUTUCU.findall(ham)), default=0)
        self.yerler, self.asillar, self.kalan = {}, {}, {}

    def ort(self, metin, alan=""):
        for tur, kalip in KURALLAR.items():
            ham, metin, son = metin, "", 0
            for aday in re.finditer(rf"(?<!\d)(?=({kalip})(?!\d))", ham, re.IGNORECASE):
                rakamlar = [int(harf) for harf in aday[1] if harf.isdigit()]
                if aday.start() >= son and SAGLAMALAR[tur](rakamlar, aday[1]):
                    metin += ham[son : aday.start()] + self.yer_tutucu(tur, aday[1])
                    son = aday.end(1)
            metin += ham[son:]
        return metin

    def yer_tutucu(self, tur, deger):
        sade = deger.lower() if tur == "EPOSTA" else re.sub(r"\D", "", deger)
        sira = self.taban + 1 + sum(ayni == tur for ayni, _ in self.yerler)
        kimlik = tur, sade[-10:] if tur == "TELEFON" else sade
        yer = self.yerler.setdefault(kimlik, f"[{tur}-{sira}]")
        self.asillar.setdefault(yer, deger)
        return yer

    def ac(self, metin, alan, son):
        metin = self.kalan.pop(alan, "") + metin
        if not son and (yarim := YARIM_TUTUCU.search(metin)):
            metin, self.kalan[alan] = metin[: yarim.start()], yarim[0]
        return YER_TUTUCU.sub(lambda e: self.asillar.get(e[0], e[0]), metin)


class Cevap(Exception):
    def __init__(self, durum, icerik, basliklar):
        self.durum, self.icerik, self.basliklar = durum, icerik, basliklar
        self.kod, self.evren = None, {}
        with suppress(ValueError, KeyError, TypeError, AttributeError):
            hata = json.loads(icerik)["error"]
            self.kod, self.evren = hata.get("code"), hata.get("evren") or {}


def ret(durum, kod, mesaj, bekle=0):
    hata = {"message": mesaj, "type": "gecit_error", "param": None, "code": kod}
    basliklar = {"retry-after": str(int(bekle) + 1)} if bekle else {}
    return Cevap(durum, json.dumps({"error": hata}, ensure_ascii=False).encode(), basliklar)


class Istek:
    def __init__(self, uygulama, govde, baslik, ayar):
        self.uygulama, self.oncelik = uygulama["ad"], uygulama["oncelik"]
        self.toplu, self.tavan = self.oncelik == "toplu", uygulama["gunluk_token"]
        self.istenen = re.fullmatch(r"[\w./:-]{1,100}", govde["model"], re.ASCII)[0]
        mesajlar, yedek = govde["messages"], ayar["yedek"]
        ham = json.dumps([mesajlar, govde.get("tools")], ensure_ascii=False)
        metin, gorsel = re.subn(r'data:[^"]{64,}', "", ham)
        self.girdi_tahmini = int(len(metin) / 3.2) + gorsel * ayar["gorsel_tahmini"]
        self.en_cok = max(0, int(govde.get("max_tokens") or ayar["cikti_tahmini"]))
        self.tahmin = min(self.girdi_tahmini + self.en_cok, ayar["pencere_token"] // 4)
        zincir = self.istenen in yedek and baslik.get("x-yedek") != "kapali"
        self.modeller = yedek[yedek.index(self.istenen) :] if zincir else [self.istenen]
        self.kimlik = f"{self.uygulama} {baslik.get('idempotency-key') or secrets.token_hex(16)} "
        self.maske = Maske(ham) if uygulama["maske"] else None
        mesajlar = gez(mesajlar, self.maske.ort) if self.maske else mesajlar
        self.govde, secenek = {**govde, "messages": mesajlar}, govde.get("stream_options") or {}
        self.akis, self.kullanim_istendi = bool(govde.get("stream")), secenek.get("include_usage")
        if self.akis:
            self.govde["stream_options"] = {**secenek, "include_usage": True}
        self.varis, self.erken, self.kullanim, self.bekleme, self.durum = saat(), {}, {}, 0.0, 500
        self.girdi = self.onbellek = self.cikti = self.kredi = self.parca = self.deneme = 0
        self.cevaplayan = self.son_kod = self.sonda = self.basladi = self.bitti = None


class Denetim:
    def __init__(self, ayar):
        self.ayar, self.s, self.taban = ayar, ayar["sureler"], ayar["es_zamanli"]
        self.kuyruk, self.acik, self.paylar, self.zamanlayici = set(), set(), {}, None
        self.ardisik, self.acik_kadar, self.yazilan = Counter(), Counter(), deque()
        self.tavan, self.disarida, self.son_toplu, self.ortalama = ayar["pencere_token"], 0, 0, 5
        self.hizlar, self.gidisler, self.ciktilar = {}, Counter(), {"canli": 300, "toplu": 300}

    def sinir(self, ad=HESAP):
        pay, an = self.paylar.get(ad, (self.taban, 0.0))
        acilan = 1 + int((saat() - an - self.s["pay"]) // self.s["pay_adimi"])
        return min(self.taban, pay + max(0, acilan))

    def sonuc(self, i, iyi):
        if i.sonda or not self.acik_kadar[i.model]:
            self.ardisik[i.model] = 0 if iyi else self.ardisik[i.model] + 1
            acilsin = self.ardisik[i.model] >= self.ayar["kesici_esigi"]
            self.acik_kadar[i.model] = saat() + self.s["kesici"] if acilsin else 0.0

    def pencere(self):
        while self.yazilan and self.yazilan[0][0] <= saat() - self.s["pencere"]:
            self.yazilan.popleft()
        yazilan, ayrilan = sum(n for _, n in self.yazilan), sum(k.tahmin for k in self.acik)
        return {"yazilan": yazilan, "ayrilan": ayrilan, "disarida": self.disarida}

    def tasan(self, i):
        dolu = sum(self.pencere().values())
        return dolu and dolu + i.tahmin - self.ayar["pencere_payi"][i.oncelik] * self.tavan

    def acilis(self, i, ad):
        return max(i.erken.get(ad, 0), self.acik_kadar[HESAP], self.acik_kadar[ad])

    def uygun(self, i, ad):
        ayni = [k for k in self.acik if k.model == ad]
        sonda_var = self.acik_kadar[ad] and any(k.sonda for k in ayni)
        return self.acilis(i, ad) <= saat() and len(ayni) < self.sinir(ad) and not sonda_var

    def beklenen(self, i):
        return max(40, i.parca, min(i.en_cok, self.ciktilar[i.oncelik]))

    def sn_token(self, ad):
        olculen = self.hizlar.get(ad, self.s["sn_token"])
        yaslar = [(saat() - k.verilis) / self.beklenen(k) for k in self.acik if k.model == ad]
        return sum(max(olculen, yas) for yas in (0, *yaslar)) / (1 + len(yaslar))

    def hizi_olc(self, i):
        eski, sure = self.hizlar.get(i.model, self.s["sn_token"]), saat() - i.verilis
        yeni = sure / max(40, i.cikti) if i.bitti else max(eski, sure / self.beklenen(i))
        self.hizlar[i.model] = (eski + yeni) / 2
        if i.bitti:
            self.ciktilar[i.oncelik] += 0.2 * (i.cikti - self.ciktilar[i.oncelik])

    def model_sec(self, i):
        uygunlar = [ad for ad in i.modeller if self.uygun(i, ad)] or [""]
        ilk, sureler = uygunlar[0], {ad: self.sn_token(ad) * self.beklenen(i) for ad in uygunlar}
        hizli = next((ad for ad in uygunlar if sureler[ad] < sureler[ilk] / 2), ilk)
        bos = not any(k.model == ilk for k in self.acik)
        yokla = bos and saat() - self.gidisler[ilk] > self.s["yoklama"]
        return ilk if i.toplu or yokla or sureler[ilk] <= self.s["yavas_canli"] else hizli

    def sec(self):
        yer, canli_yeri = self.sinir(), self.ayar["es_zamanli"] - self.ayar["toplu_yer"]
        toplu_dolu = sum(k.toplu for k in self.acik) >= max(1, yer - canli_yeri)
        ilk = min((k.varis for k in self.kuyruk if k.toplu), default=saat())
        yukselt = saat() - max(ilk, self.son_toplu) > self.s["yukselme"]
        for i in sorted(self.kuyruk, key=lambda k: (k.toplu != yukselt, k.varis)):
            if i.izin.done() or (i.toplu and toplu_dolu):
                continue
            i.model = self.model_sec(i)
            if i.model and self.tasan(i) <= 0:
                return i
            if i.model and not i.toplu:
                break
            toplu_dolu = toplu_dolu or bool(i.model)
        return None

    def dagit(self, birakan=None):
        self.acik.discard(birakan)
        self.kuyruk.discard(birakan)
        while len(self.acik) < self.sinir() and (i := self.sec()):
            self.kuyruk.discard(i)
            self.acik.add(i)
            i.verilis, i.sonda = saat(), bool(self.acik_kadar[i.model])
            self.gidisler[i.model] = i.verilis
            self.son_toplu = i.verilis if i.toplu else self.son_toplu
            i.izin.set_result(True)
        if self.zamanlayici:
            self.zamanlayici.cancel()
        self.zamanlayici = asyncio.get_running_loop().call_later(self.s["nabiz"], self.dagit)

    async def yer_al(self, i):
        bas, i.izin = saat(), asyncio.get_running_loop().create_future()
        kalan = self.s["bekleme_" + i.oncelik] - i.bekleme
        acilis = min(self.acilis(i, ad) for ad in i.modeller) - bas
        self.kuyruk.add(i)
        self.dagit()
        try:
            async with asyncio.timeout(kalan if acilis < kalan else 0):
                await i.izin
        except TimeoutError:
            sira = sum(k.toplu <= i.toplu for k in self.kuyruk) * self.ortalama / self.sinir()
            bekle = max(sira, acilis, self.s["pencere"] * self.tasan(i) / self.tavan)
            raise ret(503, "kuyruk_suresi", f"Sıra gelmedi, son hata: {i.son_kod}", bekle) from None
        finally:
            i.bekleme += saat() - bas


class Gecit:
    def __init__(self, ayar, anahtar):
        self.ayar, self.s, self.denetim = ayar, ayar["sureler"], Denetim(ayar)
        self.uygulamalar = {u["ozet"]: u for u in ayar["uygulamalar"]}
        self.sayac, self.gunluk, self.kayit = Counter(), Counter(), Path(ayar["kayit"])
        self.kayit.mkdir(parents=True, exist_ok=True)
        basliklar = {"Authorization": f"Bearer {anahtar}", "Content-Type": "application/json"}
        sure = httpx.Timeout(None, connect=10)
        self.evren = httpx.AsyncClient(base_url=ayar["evren"], headers=basliklar, timeout=sure)

    def uygulama(self):
        okunan = {"/v1/models": self.modeller, "/durum": self.olcumler, "/metrics": self.olcumler}
        okunan["/saglik"] = lambda _: JSONResponse({"durum": "iyi"})
        yollar = [Route(yol, islev) for yol, islev in okunan.items()]
        yollar.append(Route("/v1/chat/completions", self.sohbet, methods=["POST"]))
        cevapla = {Cevap: lambda _, c: Response(c.icerik, c.durum, c.basliklar, "application/json")}
        return Starlette(routes=yollar, lifespan=self.omur, exception_handlers=cevapla)

    @asynccontextmanager
    async def omur(self, _):
        async with self.evren, asyncio.TaskGroup() as grup:
            izleyici = grup.create_task(self.kotayi_izle())
            yield
            izleyici.cancel()

    async def kotayi_izle(self):
        d = self.denetim
        while True:
            biz, d.disarida = d.pencere()["yazilan"], d.disarida * 0.95
            with suppress(Exception):
                kota = (await self.evren.get("quota", timeout=10)).raise_for_status().json()
                d.disarida = max(0, kota["used_tokens"] - biz)
                d.tavan = min(self.ayar["pencere_token"], kota["cap"])
                d.taban = min(self.ayar["es_zamanli"], kota["concurrency_limit"])
            await asyncio.sleep(self.s["kota_okuma"])

    def kim(self, istek):
        anahtar = istek.headers.get("authorization", "").partition(" ")[2].strip()
        if uygulama := self.uygulamalar.get(hashlib.sha256(anahtar.encode()).hexdigest()):
            return uygulama
        raise ret(401, "gecersiz_anahtar", "Uygulama anahtarı geçersiz")

    async def modeller(self, istek):
        self.kim(istek)
        y = await self.evren.get("models", timeout=30)
        return Response(y.content, y.status_code, media_type="application/json")

    async def sohbet(self, istek):
        try:
            i = Istek(self.kim(istek), await istek.json(), istek.headers, self.ayar)
        except (ClientDisconnect, ValueError, KeyError, TypeError, AttributeError):
            raise ret(400, "gecersiz_govde", "model ya da messages okunamadı") from None
        return lambda *asgi: self.karsila(i, *asgi)

    async def karsila(self, i, kapsam, al, gonder):
        async def bekci():
            while (await al())["type"] != "http.disconnect":
                pass
            if not i.bitti:
                raise ClientDisconnect

        try:
            async with asyncio.TaskGroup() as grup:
                kopus = grup.create_task(bekci())
                await self.yurut(i, gonder)
                kopus.cancel()
        except* ClientDisconnect:
            i.durum = 499
        finally:
            self.kapat(i)

    async def yurut(self, i, gonder):
        d = self.denetim
        while not i.basladi:
            try:
                taahhut = sum(k.tahmin for k in d.acik | d.kuyruk if k.uygulama == i.uygulama)
                if self.gunluk[epok() // 86400, i.uygulama] + taahhut + i.tahmin > i.tavan:
                    raise ret(429, "gunluk_tavan", "Günlük tavan doldu", 86400 - epok() % 86400)
                await d.yer_al(i)
                await self.dene(i, gonder)
            except Cevap as c:
                yinelenecek = i.bitti or (not i.basladi and self.yinele(i, c))
                d.dagit(birakan=i)
                if not yinelenecek:
                    i.durum = 502 if i.basladi else c.durum
                    await self.yaz(i, gonder, c.icerik, True, c.basliklar)

    async def dene(self, i, gonder):
        i.deneme, tampon, ust = i.deneme + 1, b"", self.s["cevap"]
        govde = json.dumps({**i.govde, "model": i.model}, ensure_ascii=False).encode()
        baslik = {"Idempotency-Key": hashlib.sha256(i.kimlik.encode() + govde).hexdigest()}
        istek = self.evren.stream("POST", "chat/completions", content=govde, headers=baslik)
        try:
            async with asyncio.timeout(ust) as sure, istek as y:
                if y.status_code != 200:
                    raise Cevap(y.status_code, await y.aread(), y.headers)
                async for ham in y.aiter_bytes():
                    *satirlar, tampon = (tampon + ham).split(b"\n") if i.akis else [tampon + ham]
                    for veri in (s[5:].strip() for s in satirlar if s.startswith(b"data:")):
                        await self.isle(i, veri, y.headers, gonder)
                        sure.reschedule(asyncio.get_running_loop().time() + (1 if i.bitti else ust))
                if not i.bitti:
                    await self.isle(i, tampon.removeprefix(b"data:").strip(), y.headers, gonder)
        except (TimeoutError, httpx.HTTPError, ValueError):
            raise ret(504, "cevap_alinamadi", "EVREN'den tam bir cevap alınamadı") from None

    async def isle(self, i, veri, basliklar, gonder):
        parca = {} if veri == b"[DONE]" else json.loads(veri)
        if "error" in parca:
            raise Cevap(503, veri, {})
        if not i.cevaplayan:
            self.denetim.sonuc(i, True)
        i.kullanim, i.parca = parca.get("usage") or i.kullanim, i.parca + 1
        son = not parca or not i.akis
        if i.maske and parca:
            parca = gez(parca, lambda metin, alan: i.maske.ac(metin, alan, son))
            veri = json.dumps(parca, ensure_ascii=False).encode()
        if son or parca.get("choices") or i.kullanim_istendi:
            i.durum, i.cevaplayan = 200, i.model
            await self.yaz(i, gonder, veri, son, basliklar)

    async def yaz(self, i, gonder, veri, son, basliklar):
        if not i.basladi:
            i.basladi = True
            ek = {"content-type": "application/json", "x-gecit-model": i.cevaplayan or ""}
            ek |= {"x-gecit-deneme": str(i.deneme), "x-gecit-bekleme-ms": f"{1e3 * i.bekleme:.0f}"}
            gecen = {ad: deger for ad, deger in basliklar.items() if ad in GECEN_BASLIKLAR}
            ham = [(ad.encode(), deger.encode()) for ad, deger in {**ek, **gecen}.items()]
            await gonder({"type": "http.response.start", "status": i.durum, "headers": ham})
        i.bitti, veri = son, b"data: %b\n\n" % veri if i.akis and i.cevaplayan else veri
        await gonder({"type": "http.response.body", "body": veri, "more_body": not son})

    def yinele(self, i, c):
        d, bekle = self.denetim, self.bekleme(i, c)
        if c.kod in KESIN or (c.durum == 500 and i.deneme > 2):
            return False
        i.son_kod, suruyor = c.kod or c.durum, c.kod in ("conflict", "idempotency_conflict")
        if c.durum < 500 and c.durum != 429 and not suruyor:
            i.modeller.remove(i.model)
            return i.model != i.istenen and bool(i.modeller)
        if c.durum > 500:
            d.sonuc(i, False)
        if suruyor or (c.kod == "cevap_alinamadi" and not i.akis):
            i.modeller = [i.model]
        genel = c.evren.get("limit_scope") in ("account", "fair_share_total")
        if pay := c.evren.get("concurrency_limit"):
            bizim = sum(genel or k.model == i.model for k in d.acik)
            d.paylar[HESAP if genel else i.model] = max(1, min(pay, bizim - 1)), saat()
        if c.kod in ("token_rate_limit_exceeded", "rate_limit_exceeded"):
            d.acik_kadar[HESAP] = saat() + bekle
        i.erken |= dict.fromkeys(i.modeller if genel else [i.model], saat() + bekle)
        return True

    def bekleme(self, i, c):
        birim, sonra = self.s["geri_cekilme"], c.evren.get("resets_at")
        sure = float(re.match(r"[\d.]*", c.basliklar.get("retry-after", ""))[0] or 0)
        if sonra and not sure:
            sure = min(60 * birim, datetime.fromisoformat(sonra).timestamp() - epok())
        return max(birim, sure or birim * min(15, 2**i.deneme)) * random.uniform(1, 1.25)

    def kapat(self, i):
        d, sure, simdi = self.denetim, saat() - i.varis, datetime.now(timezone.utc)
        acikti = i in d.acik
        d.acik.discard(i)
        if i.cevaplayan:
            k = i.kullanim or {"prompt_tokens": i.girdi_tahmini, "completion_tokens": i.parca}
            i.girdi, i.cikti = k.get("prompt_tokens") or 0, k.get("completion_tokens") or 0
            i.onbellek = (k.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
            i.kredi = float((k.get("evren") or {}).get("credits_charged_cr") or 0)
            kota = round(i.girdi - 0.97 * i.onbellek + i.cikti)
            d.yazilan.append((saat(), kota))
            self.gunluk[epok() // 86400, i.uygulama] += kota
            d.ortalama += 0.1 * (sure - i.bekleme - d.ortalama)
        if acikti:
            d.hizi_olc(i)
        d.dagit(birakan=i)
        satir = {"zaman": simdi.isoformat(timespec="milliseconds"), "uygulama": i.uygulama}
        satir |= {"kuyruk_ms": round(1e3 * i.bekleme), "sure_ms": round(1e3 * sure)}
        satir |= {ad: getattr(i, ad) for ad in KAYIT}
        with open(self.kayit / f"{simdi:%Y-%m-%d}.jsonl", "a", encoding="utf-8") as dosya:
            dosya.write(json.dumps(satir, ensure_ascii=False) + "\n")
        etiket = f'uygulama="{i.uygulama}",model="{i.cevaplayan or "yok"}",durum="{i.durum}"'
        self.sayac[f"gecit_istek_toplam{{{etiket}}}"] += 1
        self.sayac["gecit_yedek_toplam"] += i.cevaplayan not in (None, i.istenen)
        ad, oncelik = "gecit_sure_saniye", f'oncelik="{i.oncelik}"'
        for kova in KOVALAR:
            self.sayac[f'{ad}_bucket{{{oncelik},le="{kova}"}}'] += sure <= float(kova)
        self.sayac.update({f"{ad}_sum{{{oncelik}}}": sure, f"{ad}_count{{{oncelik}}}": 1})

    async def olcumler(self, istek):
        d, modeller = self.denetim, sorted({*self.ayar["yedek"], *self.denetim.paylar} - {HESAP})
        olcum = {
            "kuyruk": {ad: sum(k.oncelik == ad for k in d.kuyruk) for ad in ("canli", "toplu")},
            "acik_istek": {ad: sum(k.model == ad for k in d.acik) for ad in modeller},
            "sinir": {ad: d.sinir(ad) for ad in (HESAP, *modeller)},
            "devre": {ad: (d.acik_kadar[ad] > 0) + (d.acik_kadar[ad] > saat()) for ad in modeller},
            "pencere_doluluk": {ad: round(n / d.tavan, 4) for ad, n in d.pencere().items()},
        }
        if istek.url.path == "/durum":
            return JSONResponse(olcum)
        yazi = [f"# TYPE gecit_{ad} {tur}" for ad, tur in SAYACLAR.items()]
        yazi += [f"{seri} {n}" for seri, n in self.sayac.items()]
        yazi += [f'gecit_{ad}{{ad="{k}"}} {n}' for ad, dal in olcum.items() for k, n in dal.items()]
        return Response("\n".join(yazi) + "\n", media_type="text/plain; version=0.0.4")


def ayar_oku(yol=Path(__file__).with_name("ayar.json")):
    ayar, olcek = json.loads(Path(yol).read_text("utf-8")), float(os.environ.get("OLCEK", 1))
    ayar["sureler"] = {ad: sure * olcek for ad, sure in ayar["sureler"].items()}
    return ayar | {"evren": os.environ.get("EVREN_ADRES", ayar["evren"])}


if __name__ == "__main__":
    ayarlar, evren_anahtari = ayar_oku(), os.environ.get("EVREN_LLM_KEY", "").strip()
    if not re.fullmatch(r"[\w-]+", evren_anahtari):
        raise SystemExit("EVREN_LLM_KEY ortam değişkeni boş ya da bozuk")
    uvicorn.run(Gecit(ayarlar, evren_anahtari).uygulama(), **ayarlar["sunucu"])
