import asyncio
import hashlib
import json
import os
import random
import uuid
from collections import Counter, deque
from contextlib import suppress
from datetime import datetime, timezone
from time import perf_counter as saat, time as epok

import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Route

DEEPSEEK, QWEN, GEMMA = "deepseek-v4.1-flash", "qwen3.8-flash-next", "gemma-4-26b-moe"
HIZLAR = {DEEPSEEK: 70, QWEN: 110, GEMMA: 90, "qwen3-vl-30b": 80}


class Akis(StreamingResponse):
    def __init__(self, uretim):
        super().__init__(uretim.akis(), media_type="text/event-stream")
        self.uretim = uretim

    async def __call__(self, *asgi):
        try:
            await super().__call__(*asgi)
        finally:
            self.uretim.kapat()


class Uretim:
    def __init__(self, s, govde, kayit):
        self.sunucu, self.kayit, self.model = s, kayit, govde["model"]
        metin, self.kimlik = json.dumps(govde["messages"], ensure_ascii=False), uuid.uuid4().hex
        zar, self.soru = random.Random(metin), str(govde["messages"][-1]["content"])
        self.girdi, self.onbellek = round(len(metin) / 3.2), s.onbellekten(metin)
        self.cikti = max(1, round((govde.get("max_tokens") or 1024) * zar.uniform(0.3, 1)))
        olcek, self.uretilen = s.olcek * s.ariza(self.model, "yavas", 1), 0
        self.ilk = zar.uniform(0.6, 1.8) + self.girdi / 20000 + s.ariza(self.model, "gecikme")
        self.yazi = (self.soru + "\n" + "Deneme sunucusu cevabı. " * self.cikti)[: self.cikti * 4]
        self.ilk, self.hiz = self.ilk * olcek, HIZLAR[self.model] / olcek

    def zarf(self, tur, secimler, son):
        zarf = {"id": self.kimlik, "object": tur, "created": int(epok()), "model": self.model}
        kullanim = {"prompt_tokens": self.girdi, "completion_tokens": self.uretilen}
        kullanim["prompt_tokens_details"] = {"cached_tokens": self.onbellek}
        kullanim["evren"] = {"credits_charged_cr": f"{(self.girdi + self.uretilen) * 2e-6:.6f}"}
        return {**zarf, "choices": secimler, "usage": kullanim if son else None}

    async def tamam(self):
        await asyncio.sleep(self.ilk + self.cikti / self.hiz)
        self.uretilen = self.cikti
        secim = {"index": 0, "message": {"role": "assistant", "content": self.yazi}}
        secim["finish_reason"] = "stop"
        self.kayit["yanit"] = self.zarf("chat.completion", [secim], True)
        self.kapat()

    def olay(self, *secimler):
        zarf = self.zarf("chat.completion.chunk", secimler, not secimler)
        return f"data: {json.dumps(zarf, ensure_ascii=False)}\n\n"

    async def akis(self):
        bas, kes = saat() + self.ilk, self.sunucu.ariza(self.model, "kes", self.cikti)
        while self.uretilen < self.cikti:
            await asyncio.sleep(max(1 / self.hiz, bas - saat()))
            while self.uretilen < min(self.cikti, 1 + (saat() - bas) * self.hiz):
                if self.uretilen >= kes:
                    raise ConnectionError("deneme arızası: akış kesildi")
                yazi = self.yazi[4 * self.uretilen : 4 * self.uretilen + 4]
                self.uretilen += 1
                yield self.olay({"index": 0, "delta": {"content": yazi}, "finish_reason": None})
        yield self.olay({"index": 0, "delta": {}, "finish_reason": "stop"})
        yield self.olay() + "data: [DONE]\n\n"

    def kapat(self):
        s, self.kayit["suruyor"] = self.sunucu, False
        kota = round(self.girdi - 0.97 * self.onbellek + self.uretilen)
        s.acik[self.model] -= 1
        s.yazilan.append((saat(), kota))
        s.gunluk_kalan -= kota
        s.uretimler[self.soru] += 1
        s.acildi.set()
        s.acildi = asyncio.Event()


class DenemeSunucusu:
    def __init__(self, olcek=1.0):
        self.olcek, self.sinir, self.tavan, self.en_cok_acik = olcek, 8, 2_500_000, 0
        self.acildi, self.zar, self.gunluk_kalan = asyncio.Event(), random.Random(1), 25_000_000
        self.acik, self.hatalar, self.uretimler, self.istekler = Counter(), Counter(), Counter(), []
        self.yazilan, self.onekler, self.anahtarlar, self.arizalar = deque(), set(), {}, []

    def ariza_ver(self, model="*", bas=0, sure=1e9, **ayar):
        bas = saat() + bas * self.olcek
        self.arizalar.append({**ayar, "model": model, "bas": bas, "son": bas + sure * self.olcek})

    def ariza(self, model, ad, yoksa=0):
        acik = (a for a in self.arizalar if ad in a and a["bas"] <= saat() < a["son"])
        return next((a[ad] for a in acik if a["model"] in (model, "*")), yoksa)

    def pencere(self):
        while self.yazilan and self.yazilan[0][0] <= saat() - 300 * self.olcek:
            self.yazilan.popleft()
        return sum(token for _, token in self.yazilan)

    def onbellekten(self, metin):
        ozet, bulunan = hashlib.sha256(), 0
        for n in range(0, len(metin) - 1023, 1024):
            ozet.update(metin[n : n + 1024].encode())
            bulunan = n + 1024 if ozet.hexdigest() in self.onekler else bulunan
            self.onekler.add(ozet.hexdigest())
        return round(bulunan / 3.2)

    def hata(self, durum, kod, mesaj, sonra=0, **evren):
        self.hatalar[kod] += 1
        an = datetime.fromtimestamp(epok() + sonra * self.olcek, timezone.utc)
        evren["resets_at"] = an.isoformat().replace("+00:00", "Z")
        hata = {"message": mesaj, "type": "api_error", "param": None, "code": kod, "evren": evren}
        baslik = {"Retry-After": f"{sonra * self.olcek:g}"} if sonra == 15 else None
        return JSONResponse({"error": {**hata, "request_id": str(uuid.uuid4())}}, durum, baslik)

    def dolu(self, model):
        toplam, pay = self.ariza("*", "toplam_pay", 99), self.ariza(model, "pay", 99)
        if self.acik.total() >= self.sinir:
            return "concurrency_limit_exceeded", self.sinir, "account"
        if self.acik.total() >= toplam:
            return "fair_share_limit_exceeded", toplam, "fair_share_total"
        return ("fair_share_limit_exceeded", pay, "fair_share") if self.acik[model] >= pay else None

    async def yer_bekle(self, model):
        if self.gunluk_kalan <= 0:
            return self.hata(429, "daily_token_limit_exceeded", "Günlük token limitiniz aşıldı.")
        if self.pencere() >= self.tavan:
            sonra = min(60, 300 - (saat() - self.yazilan[0][0]) / self.olcek)
            return self.hata(429, "token_rate_limit_exceeded", "Token limitiniz aşıldı.", sonra)
        if self.zar.random() < self.ariza(model, "oran"):
            await asyncio.sleep(5.5 * self.olcek)
            return self.hata(503, "model_capacity_exhausted", "Model şu anda dolu.", 15)
        son = saat() + 6 * self.olcek
        while neden := self.dolu(model):
            if saat() >= son:
                ek = {"concurrency_limit": neden[1], "limit_scope": neden[2]}
                return self.hata(429, neden[0], f"Aynı anda en çok {neden[1]} istek.", 15, **ek)
            with suppress(TimeoutError):
                await asyncio.wait_for(self.acildi.wait(), son - saat())
        self.acik[model] += 1
        self.en_cok_acik = max(self.en_cok_acik, self.acik.total())
        return None

    async def sohbet(self, istek):
        ham, kimlik = await istek.body(), istek.headers.get("authorization", "")
        anahtar, govde = istek.headers.get("idempotency-key") or uuid.uuid4().hex, json.loads(ham)
        kayit = {"ham": ham, "suruyor": False, "yanit": None}
        kayit, model = self.anahtarlar.setdefault(anahtar, kayit), govde.get("model")
        self.istekler.append({"govde": govde, "kimlik": kimlik, "anahtar": anahtar})
        durum = self.ariza(model, "durum")
        for red, *ayrinti in (
            (not kimlik.startswith("Bearer evren_llm_"), 401, "unauthorized", "Geçersiz anahtar"),
            (kayit["ham"] != ham, 409, "conflict", "aynı Idempotency-Key farklı gövdeyle geldi"),
            (kayit["suruyor"], 409, "idempotency_conflict", "bu anahtarla bir istek işleniyor"),
            (model not in HIZLAR, 404, "model_not_found", "model bulunamadı"),
            (durum, durum, "deneme_arizasi", "istenen durum kodu"),
        ):
            if red:
                return self.hata(*ayrinti)
        if kayit["yanit"]:
            return JSONResponse(kayit["yanit"])
        kayit["suruyor"] = True
        if red := await self.yer_bekle(model):
            kayit["suruyor"] = False
            return red
        uretim = Uretim(self, govde, kayit)
        if govde.get("stream"):
            return Akis(uretim)
        await uretim.tamam()
        return JSONResponse(kayit["yanit"])

    async def modeller(self, _):
        return JSONResponse({"object": "list", "data": [{"id": ad} for ad in HIZLAR]})

    async def kota(self, _):
        kota = {"used_tokens": self.pencere(), "cap": self.tavan, "concurrency_limit": self.sinir}
        return JSONResponse({**kota, "daily_remaining_tokens": self.gunluk_kalan})

    async def yonet(self, istek):
        if istek.method == "POST":
            self.ariza_ver(**await istek.json())
        return JSONResponse({"en_cok_acik": self.en_cok_acik, "hatalar": self.hatalar})

    def uygulama(self):
        yollar = [Route("/v1/chat/completions", self.sohbet, methods=["POST"])]
        yollar += [Route("/v1/models", self.modeller), Route("/v1/quota", self.kota)]
        return Starlette(routes=[*yollar, Route("/yonet", self.yonet, methods=["GET", "POST"])])


if __name__ == "__main__":
    uygulama = DenemeSunucusu(float(os.environ.get("OLCEK", 1))).uygulama()
    uvicorn.run(uygulama, port=8100, log_level="warning", timeout_graceful_shutdown=1)
