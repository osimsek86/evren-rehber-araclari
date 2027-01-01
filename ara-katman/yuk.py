import argparse
import asyncio
import json
import os
import random
import sys
from collections import Counter
from time import perf_counter as saat

import httpx

OLCEK = float(os.environ.get("OLCEK", 1))
BIRIMLER = ("satın alma", "muhasebe", "insan kaynakları", "depo", "satış", "kalite", "üretim")
KONULAR = (
    "geciken sevkiyat",
    "eksik fatura",
    "bakım planı",
    "yıllık izin takvimi",
    "stok sayımı",
    "fiyat teklifi",
    "arıza kaydı",
    "sözleşme yenileme",
    "iade talebi",
    "vardiya değişikliği",
    "eğitim duyurusu",
)
ISLER = (
    "{birim} birimine {konu} için kısa bir e-posta yaz.",
    "{konu} konusunda {birim} ekibine üç maddelik özet çıkar.",
    "{birim} sorumlusuna {konu} hakkında iki cümlelik bilgi notu yaz.",
    "{konu} için {birim} birimine sorulacak dört soru yaz.",
    "{birim} toplantısında {konu} başlığında konuşulacakları sırala.",
    "{konu} yüzünden bekleyen müşteriye, {birim} adına kibar bir mesaj yaz.",
)


def karisim_oku(metin):
    oranlar = dict(parca.split("=") for parca in metin.split(","))
    return {ad: float(oran) for ad, oran in oranlar.items()}


def secenekler():
    a = argparse.ArgumentParser(description="Açık döngü yük üreticisi")
    a.add_argument("--adres", required=True, help="/v1 ile biten taban adres")
    a.add_argument("--istek", type=int, default=100)
    a.add_argument("--hiz", type=float, default=1.0, help="saniyedeki ortalama istek")
    a.add_argument("--karisim", type=karisim_oku, default="canli=0.3,toplu=0.7")
    a.add_argument("--cikti", default="yuk.jsonl")
    a.add_argument("--dogrudan", action="store_true", help="ara katman olmadan gönder")
    a.add_argument("--yineleme", type=int, default=0, help="429 ve 503'te yineleme sayısı")
    a.add_argument("--tohum", type=int, default=1)
    a.add_argument("--model", default="deepseek-v4.1-flash")
    a.add_argument("--en-cok-token", type=int, default=300)
    return a.parse_args()


def plan_yap(s):
    zar, an, plan = random.Random(s.tohum), 0.0, []
    for no in range(s.istek):
        an += zar.expovariate(s.hiz)
        oncelik = zar.choices(list(s.karisim), list(s.karisim.values()))[0]
        cumle = zar.choice(ISLER).format(birim=zar.choice(BIRIMLER), konu=zar.choice(KONULAR))
        metin = f"{s.tohum * 10000 + no} numaralı iş: {cumle}"
        plan.append({"no": no, "oncelik": oncelik, "an": an, "metin": metin})
    return plan


def govde_kur(s, istek):
    mesajlar = [{"role": "user", "content": istek["metin"]}]
    govde = {"model": s.model, "messages": mesajlar, "max_tokens": s.en_cok_token}
    akis = {"stream": True, "stream_options": {"include_usage": True}}
    return {**govde, "thinking": False, **(akis if istek["oncelik"] == "canli" else {})}


def cozumle(durum, ham):
    satirlar = [satir[6:] for satir in ham.split("\n") if satir.startswith("data: ")]
    parcalar = [json.loads(s) for s in satirlar or [ham] if s.startswith("{")]
    hata = next((p["error"].get("code") for p in parcalar if p.get("error")), None)
    if durum == 200 and not hata and (not parcalar or satirlar and satirlar[-1] != "[DONE]"):
        hata = "yarim_cevap"
    kullanim = next((p["usage"] for p in reversed(parcalar) if p.get("usage")), {})
    onbellek = (kullanim.get("prompt_tokens_details") or {}).get("cached_tokens")
    girdi, cikti = kullanim.get("prompt_tokens"), kullanim.get("completion_tokens")
    return hata, {"girdi": girdi, "onbellek": onbellek, "cikti": cikti}


async def gonder(istemci, s, anahtarlar, istek, bas):
    await asyncio.sleep(bas + istek["an"] * OLCEK - saat())
    kayit = {ad: istek[ad] for ad in ("no", "oncelik")} | {"gonderim": (saat() - bas) / OLCEK}
    secenek = {"json": govde_kur(s, istek)}
    secenek["headers"] = {"Authorization": f"Bearer {anahtarlar[istek['oncelik']]}"}
    for deneme in range(1, s.yineleme + 2):
        ham, ilk, durum, basliklar = b"", None, 0, {}
        try:
            async with istemci.stream("POST", "chat/completions", **secenek) as y:
                durum, basliklar = y.status_code, y.headers
                async for parca in y.aiter_bytes():
                    ilk, ham = ilk or saat(), ham + parca
            kod, token = cozumle(durum, ham.decode())
        except httpx.HTTPError as hata:
            kod, token = type(hata).__name__, {}
        if durum not in (429, 503) or deneme > s.yineleme:
            break
        await asyncio.sleep(float(basliklar.get("retry-after", OLCEK)))
    kayit |= {"ilk_bayt": ilk and (ilk - bas) / OLCEK, "bitis": (saat() - bas) / OLCEK}
    kayit |= {"durum": durum, "kod": kod, "deneme": deneme, **token}
    return kayit | {"model": basliklar.get("x-gecit-model", s.model)}


def yuzdelik(degerler, oran):
    sirali = sorted(degerler)
    return f"{sirali[min(len(sirali) - 1, int(oran * len(sirali)))]:.1f}" if sirali else "-"


def ozetle(kayitlar, oncelikler):
    basliklar = ("istek", "başarı", "p50", "p95", "ilk p50", "ilk p95")
    print(f"{'':8}" + "".join(f"{baslik:>9}" for baslik in basliklar) + "  hatalar")
    for ad in (*oncelikler, "toplam"):
        grup = [k for k in kayitlar if ad in (k["oncelik"], "toplam")]
        iyi = [k for k in grup if k["durum"] == 200 and not k["kod"]]
        hatalar = Counter(f"{k['durum']} {k['kod']}" for k in grup if k not in iyi)
        sutunlar = [str(len(grup)), f"%{100 * len(iyi) / max(1, len(grup)):.1f}"]
        for an in ("bitis", "ilk_bayt"):
            sureler = [k[an] - k["gonderim"] for k in iyi]
            sutunlar += [yuzdelik(sureler, 0.5), yuzdelik(sureler, 0.95)]
        dokum = ", ".join(f"{hata} x{n}" for hata, n in hatalar.most_common()) or "yok"
        print(f"{ad:8}" + "".join(f"{sutun:>9}" for sutun in sutunlar) + "  " + dokum)
    toplam = sum(k["deneme"] for k in kayitlar)
    print(f"toplam süre {max(k['bitis'] for k in kayitlar):.0f} sn, giden istek {toplam}")


async def ana():
    s = secenekler()
    adlar = {ad: "EVREN_LLM_KEY" if s.dogrudan else f"{ad.upper()}_ANAHTAR" for ad in s.karisim}
    if eksik := {ad for ad in adlar.values() if not os.environ.get(ad)}:
        sys.exit(f"Ortam değişkeni eksik: {', '.join(sorted(eksik))}")
    anahtarlar = {ad: os.environ[degisken].strip() for ad, degisken in adlar.items()}
    sinir, plan = httpx.Limits(max_connections=None), plan_yap(s)
    async with httpx.AsyncClient(base_url=s.adres, timeout=1200 * OLCEK, limits=sinir) as istemci:
        bas = saat() + 0.2
        isler = [gonder(istemci, s, anahtarlar, istek, bas) for istek in plan]
        kayitlar = await asyncio.gather(*isler)
    with open(s.cikti, "w", encoding="utf-8", newline="\n") as dosya:
        for kayit in kayitlar:
            yuvarlak = {k: round(v, 3) if isinstance(v, float) else v for k, v in kayit.items()}
            dosya.write(json.dumps(yuvarlak, ensure_ascii=False) + "\n")
    ozetle(kayitlar, s.karisim)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(ana())
