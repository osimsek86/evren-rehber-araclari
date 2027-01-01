import asyncio
import functools
import hashlib
import json
import random
import sys
import time
from contextlib import asynccontextmanager, suppress
from itertools import count
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import uvicorn

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

import gecit as g
from deneme_sunucusu import DEEPSEEK, GEMMA, QWEN, DenemeSunucusu, saat

httpx.AsyncClient = functools.partial(httpx.AsyncClient, verify=False)
OLCEK, SIRA = 0.02, count(1)
TCKN, IBAN, KART = "10000000146", "TR33 0006 1005 1978 6457 8413 26", "4111 1111 1111 1111"
UYGULAMALAR = [
    {"ad": "web", "oncelik": "canli", "gunluk_token": 10**9, "maske": False},
    {"ad": "gece", "oncelik": "toplu", "gunluk_token": 10**9, "maske": False},
    {"ad": "gizli", "oncelik": "canli", "gunluk_token": 10**9, "maske": True},
    {"ad": "kisitli", "oncelik": "canli", "gunluk_token": 3000, "maske": False},
]


def eszamansiz(islev):
    @functools.wraps(islev)
    def sarili(*konumlu, **adli):
        return asyncio.run(asyncio.wait_for(islev(*konumlu, **adli), 30))

    return sarili


def ayar_kur(olcek=1, sureler=None, **ek):
    ayar = json.loads((KOK / "ayar.json").read_text("utf-8"))
    sureler = {**ayar["sureler"], **(sureler or {})}
    ozetli = [{**u, "ozet": hashlib.sha256(u["ad"].encode()).hexdigest()} for u in UYGULAMALAR]
    return {
        **ayar,
        "uygulamalar": ozetli,
        "sureler": {ad: sure * olcek for ad, sure in sureler.items()},
        **ek,
    }


async def yayinla(uygulama, sunucular):
    secenek = {"port": 0, "log_level": "critical", "timeout_graceful_shutdown": 1}
    sunucu = uvicorn.Server(uvicorn.Config(uygulama, **secenek))
    sunucular[sunucu] = asyncio.create_task(sunucu.serve())
    while not sunucu.started:
        await asyncio.sleep(0.002)
    return f"http://127.0.0.1:{sunucu.servers[0].sockets[0].getsockname()[1]}"


@asynccontextmanager
async def ortam(klasor, **ek):
    evren, sunucular = DenemeSunucusu(OLCEK), {}
    ek["sureler"] = {"bekleme_canli": 300, **ek.get("sureler", {})}
    try:
        evren_adresi = await yayinla(evren.uygulama(), sunucular)
        gecit = g.Gecit(
            ayar_kur(OLCEK, kayit=klasor, evren=f"{evren_adresi}/v1", **ek), "evren_llm_deneme"
        )
        adres = await yayinla(gecit.uygulama(), sunucular)
        async with httpx.AsyncClient(base_url=adres, timeout=30) as istemci:
            yield SimpleNamespace(evren=evren, gecit=gecit, d=gecit.denetim, istemci=istemci)
    finally:
        for sunucu in sunucular:
            sunucu.should_exit = True
        await asyncio.gather(*sunucular.values())


def istek_govdesi(metin, **ek):
    mesajlar = [{"role": "user", "content": metin}]
    return {"model": DEEPSEEK, "max_tokens": 40, "messages": mesajlar, **ek}


def sor(o, metin="merhaba", uygulama="web", basliklar=None, **ek):
    return o.istemci.post(
        "/v1/chat/completions",
        json=istek_govdesi(metin, **ek),
        headers={"Authorization": f"Bearer {uygulama}", **(basliklar or {})},
    )


def akis_ac(o, metin="merhaba", uygulama="web", **ek):
    return o.istemci.stream(
        "POST",
        "/v1/chat/completions",
        json=istek_govdesi(metin, stream=True, **ek),
        headers={"Authorization": f"Bearer {uygulama}"},
    )


async def akis_oku(o, *konumlu, **adli):
    async with akis_ac(o, *konumlu, **adli) as y:
        ham = (await y.aread()).decode()
    olaylar = [satir[6:] for satir in ham.split("\n") if satir.startswith("data: ")]
    parcalar = [json.loads(olay) for olay in olaylar if olay != "[DONE]"]
    return y, parcalar, olaylar[-1] == "[DONE]"


def yazi(parcalar):
    secimler = [secim for parca in parcalar for secim in parca.get("choices", [])]
    return "".join(secim["delta"].get("content") or "" for secim in secimler)


async def bekle(kosul, sure=8):
    son = time.monotonic() + sure
    while not kosul():
        assert time.monotonic() < son, "koşul süresinde gerçekleşmedi"
        await asyncio.sleep(0.003)


def kayitlar(klasor):
    satirlar = [s for d in klasor.glob("*.jsonl") for s in d.read_text("utf-8").splitlines()]
    return [json.loads(satir) for satir in satirlar]


@pytest.fixture
def zaman(monkeypatch):
    an = SimpleNamespace(simdi=1000.0)
    monkeypatch.setattr(g, "saat", lambda: an.simdi)
    return an


def istek(d, oncelik="canli", token=1000, model=DEEPSEEK, **basliklar):
    uygulama = {"ad": oncelik, "oncelik": oncelik, "gunluk_token": 10**9, "maske": False}
    i = g.Istek(uygulama, {"model": model, "messages": []}, basliklar, d.ayar)
    i.tahmin, i.varis = token, i.varis + next(SIRA) * 1e-6
    return i


async def sirala(d, *istekler):
    gorevler = [asyncio.create_task(d.yer_al(i)) for i in istekler]
    await asyncio.sleep(0)
    return gorevler


@eszamansiz
async def test_kirk_es_zamanli_istekte_429_sizmaz(tmp_path):
    async with ortam(tmp_path) as o:
        istekler = (sor(o, f"soru {n}", "gece" if n % 2 else "web") for n in range(40))
        yanitlar = await asyncio.gather(*istekler)
        assert {y.status_code for y in yanitlar} == {200}
        assert not o.evren.hatalar
        assert 5 < o.evren.en_cok_acik <= 8


@eszamansiz
async def test_toplu_isler_en_cok_bes_yer_tutar(tmp_path):
    async with ortam(tmp_path) as o:
        yanitlar = await asyncio.gather(*(sor(o, f"is {n}", "gece") for n in range(20)))
        assert {y.status_code for y in yanitlar} == {200}
        assert o.evren.en_cok_acik == 5


@eszamansiz
async def test_canli_istek_toplunun_onune_gecer(zaman):
    d = g.Denetim(ayar_kur())
    dolular = [istek(d) for _ in range(8)]
    await sirala(d, *dolular)
    once_gelen, sonra_gelen = istek(d, "toplu"), istek(d)
    await sirala(d, once_gelen, sonra_gelen)
    d.dagit(dolular[0])
    assert sonra_gelen in d.acik and once_gelen in d.kuyruk


@eszamansiz
async def test_ayni_oncelikte_sira_korunur(zaman):
    d = g.Denetim(ayar_kur())
    dolular = [istek(d) for _ in range(8)]
    await sirala(d, *dolular)
    bekleyenler = [istek(d) for _ in range(4)]
    await sirala(d, *reversed(bekleyenler))
    for n in range(4):
        d.dagit(dolular[n])
        assert [i in d.acik for i in bekleyenler] == [m <= n for m in range(4)]


@eszamansiz
async def test_toplu_ac_kalmaz_ama_canliyi_da_bogmaz(zaman):
    d = g.Denetim(ayar_kur())
    await sirala(d, *(istek(d) for _ in range(8)))
    toplular = [istek(d, "toplu") for _ in range(3)]
    await sirala(d, *toplular)
    girisler = {}
    for _ in range(40):
        zaman.simdi += 5
        await sirala(d, istek(d))
        d.dagit(min(d.acik, key=lambda i: i.varis))
        for n, i in enumerate(toplular):
            if i in d.acik:
                girisler.setdefault(n, zaman.simdi - 1000)
    assert list(girisler) == [0, 1, 2]
    assert 60 < girisler[0] <= 70
    assert girisler[1] - girisler[0] > 60 and girisler[2] - girisler[1] > 60


@eszamansiz
async def test_pencerede_toplu_yuzde_70_canli_yuzde_95(zaman):
    d = g.Denetim(ayar_kur(pencere_token=1000))
    d.yazilan.append((zaman.simdi, 650))
    toplu, buyuk, kucuk = istek(d, "toplu", 60), istek(d, token=310), istek(d, token=290)
    await sirala(d, toplu)
    assert toplu in d.kuyruk
    await sirala(d, kucuk)
    assert kucuk in d.acik
    await sirala(d, buyuk)
    assert buyuk in d.kuyruk
    zaman.simdi += 300
    d.dagit(kucuk)
    assert buyuk in d.acik and toplu in d.acik


@eszamansiz
async def test_pencereye_sigmayan_canlinin_onune_gecilmez(zaman):
    d = g.Denetim(ayar_kur(pencere_token=1000))
    d.yazilan.append((zaman.simdi, 500))
    once, sonra = istek(d, token=600), istek(d, token=10)
    await sirala(d, once, sonra)
    assert d.kuyruk == {once, sonra}


@eszamansiz
async def test_tahmin_gercek_kullanimla_duzeltilir(tmp_path):
    async with ortam(tmp_path, sureler={"kota_okuma": 9999}) as o:
        gorev = asyncio.create_task(sor(o, max_tokens=3000))
        await bekle(lambda: o.d.acik)
        ayrilan = sum(i.tahmin for i in o.d.acik)
        kullanim = (await gorev).json()["usage"]
        await bekle(lambda: not o.d.acik)
        assert 3000 < ayrilan < 3050
        assert o.d.pencere()["yazilan"] == kullanim["prompt_tokens"] + kullanim["completion_tokens"]


@eszamansiz
async def test_onbellekten_okunan_girdi_yuzde_uc_sayilir(tmp_path):
    async with ortam(tmp_path, sureler={"kota_okuma": 9999}) as o:
        await sor(o, "uzun belge " * 600)
        ilk = o.d.pencere()["yazilan"]
        kullanim = (await sor(o, "uzun belge " * 600)).json()["usage"]
        onbellek = kullanim["prompt_tokens_details"]["cached_tokens"]
        beklenen = kullanim["prompt_tokens"] - 0.97 * onbellek + kullanim["completion_tokens"]
        assert onbellek > 1500
        assert o.d.pencere()["yazilan"] - ilk == round(beklenen)
        assert kayitlar(tmp_path)[1]["onbellek"] == onbellek


@eszamansiz
async def test_disaridaki_kullanim_kotadan_okunur(tmp_path):
    async with ortam(tmp_path) as o:
        o.evren.yazilan.append((saat(), 1_900_000))
        await bekle(lambda: o.d.disarida == 1_900_000)
        toplu = asyncio.create_task(sor(o, "toplu", "gece"))
        assert (await sor(o, "canlı")).status_code == 200
        assert not toplu.done() and {i.oncelik for i in o.d.kuyruk} == {"toplu"}
        o.evren.yazilan.clear()
        assert (await toplu).status_code == 200


@eszamansiz
async def test_hesap_siniri_kotadan_izlenir(tmp_path):
    async with ortam(tmp_path) as o:
        o.evren.sinir = 3
        await bekle(lambda: o.d.sinir() == 3)
        o.evren.en_cok_acik = 0
        yanitlar = await asyncio.gather(*(sor(o, f"soru {n}") for n in range(9)))
        assert {y.status_code for y in yanitlar} == {200}
        assert o.evren.en_cok_acik == 3 and not o.evren.hatalar


@eszamansiz
async def test_pay_dusunce_model_siniri_iner(tmp_path):
    async with ortam(tmp_path, sureler={"pay": 9999}) as o:
        o.evren.ariza_ver(DEEPSEEK, pay=2)
        kapali = {"X-Yedek": "kapali"}
        uzun = {"basliklar": kapali, "max_tokens": 900}
        ilk = await asyncio.gather(*(sor(o, f"a{n}", **uzun) for n in range(6)))
        assert o.evren.hatalar["fair_share_limit_exceeded"] > 0
        assert o.d.sinir(DEEPSEEK) == 2 and o.d.sinir() == 8
        o.evren.hatalar.clear()
        sonra = await asyncio.gather(*(sor(o, f"b{n}", **uzun) for n in range(6)))
        assert {y.status_code for y in (*ilk, *sonra)} == {200}
        assert not o.evren.hatalar


@eszamansiz
async def test_pay_dolunca_bos_yedege_gecilir(tmp_path):
    async with ortam(tmp_path, sureler={"pay": 9999}) as o:
        o.evren.ariza_ver(DEEPSEEK, pay=1)
        o.d.paylar[DEEPSEEK] = 1, g.saat()
        yanitlar = await asyncio.gather(*(sor(o, f"soru {n}") for n in range(4)))
        modeller = [y.headers["x-gecit-model"] for y in yanitlar]
        assert sorted(modeller) == [DEEPSEEK, QWEN, QWEN, QWEN]
        assert not o.evren.hatalar


def test_pay_60_saniye_sonra_kademeli_acilir(zaman):
    d = g.Denetim(ayar_kur())
    d.paylar[DEEPSEEK] = 2, zaman.simdi
    olculen = {}
    for gecen in (0, 59, 61, 71, 81, 111, 999):
        zaman.simdi = 1000 + gecen
        olculen[gecen] = d.sinir(DEEPSEEK)
    assert olculen == {0: 2, 59: 2, 61: 3, 71: 4, 81: 5, 111: 8, 999: 8}


@eszamansiz
async def test_toplam_pay_hesap_sinirini_indirir(tmp_path):
    async with ortam(tmp_path, sureler={"pay": 9999}) as o:
        o.evren.ariza_ver("*", toplam_pay=4)
        yanitlar = await asyncio.gather(*(sor(o, f"s{n}", max_tokens=900) for n in range(12)))
        assert {y.status_code for y in yanitlar} == {200}
        assert {y.headers["x-gecit-model"] for y in yanitlar} == {DEEPSEEK}
        assert o.d.sinir() == 4


@eszamansiz
async def test_ayni_hesabi_baskasi_kullanirken_sinir_iner(tmp_path):
    async with ortam(tmp_path, sureler={"pay": 9999}) as o:
        o.evren.acik["baska program"] = 3
        yanitlar = await asyncio.gather(*(sor(o, f"s{n}", max_tokens=900) for n in range(12)))
        assert {y.status_code for y in yanitlar} == {200}
        assert o.evren.hatalar["concurrency_limit_exceeded"] == 3
        assert o.d.sinir() == 5


@eszamansiz
async def test_sinir_dusunce_canliya_ayrilan_yer_korunur(zaman):
    d = g.Denetim(ayar_kur())
    d.paylar[g.HESAP] = 4, zaman.simdi
    await sirala(d, *(istek(d, "toplu") for _ in range(6)))
    assert len(d.acik) == 1
    await sirala(d, *(istek(d) for _ in range(6)))
    assert len(d.acik) == 4


@eszamansiz
async def test_503te_yedege_gecilir(tmp_path):
    async with ortam(tmp_path) as o:
        o.evren.ariza_ver(DEEPSEEK, oran=1)
        y = await sor(o)
        assert y.status_code == 200
        assert y.headers["x-gecit-model"] == QWEN and y.headers["x-gecit-deneme"] == "2"
        await bekle(lambda: kayitlar(tmp_path))
        kayit = kayitlar(tmp_path)[0]
        assert (kayit["istenen"], kayit["cevaplayan"]) == (DEEPSEEK, QWEN)
        assert "gecit_yedek_toplam 1" in (await o.istemci.get("/metrics")).text


@eszamansiz
async def test_yedek_kapaliyken_baska_modele_gidilmez(tmp_path):
    async with ortam(tmp_path, sureler={"bekleme_canli": 20}) as o:
        o.evren.ariza_ver(DEEPSEEK, oran=1)
        y = await sor(o, basliklar={"X-Yedek": "kapali"})
        assert y.status_code == 503 and int(y.headers["retry-after"]) >= 1
        assert {k["govde"]["model"] for k in o.evren.istekler} == {DEEPSEEK}


@eszamansiz
async def test_yedegin_404u_istemciye_yansimaz(tmp_path):
    async with ortam(tmp_path, yedek=[DEEPSEEK, "emekli-model", GEMMA]) as o:
        o.evren.ariza_ver(DEEPSEEK, oran=1)
        y = await sor(o)
        assert y.status_code == 200 and y.headers["x-gecit-model"] == GEMMA
        assert o.evren.hatalar["model_not_found"] == 1


@eszamansiz
async def test_devre_acilir_ve_sonda_ile_kapanir(tmp_path):
    async with ortam(tmp_path) as o:
        o.evren.ariza_ver(DEEPSEEK, oran=1)
        for n in range(3):
            assert (await sor(o, f"soru {n}")).headers["x-gecit-deneme"] == "2"
        y = await sor(o, "devre açık")
        assert (y.headers["x-gecit-model"], y.headers["x-gecit-deneme"]) == (QWEN, "1")
        o.evren.arizalar.clear()
        await bekle(lambda: g.saat() >= o.d.acik_kadar[DEEPSEEK])
        assert (await sor(o, "sonda")).headers["x-gecit-model"] == DEEPSEEK
        assert o.d.acik_kadar[DEEPSEEK] == 0


@eszamansiz
async def test_yari_acik_devreden_tek_sonda_gecer(zaman):
    d = g.Denetim(ayar_kur())
    bozuk = istek(d, **{"x-yedek": "kapali"})
    bozuk.model = DEEPSEEK
    for _ in range(3):
        d.sonuc(bozuk, False)
    sonda, oteki = (istek(d, **{"x-yedek": "kapali"}) for _ in range(2))
    await sirala(d, sonda, oteki)
    assert not d.acik
    zaman.simdi += 20
    d.dagit()
    assert len(d.acik) == 1
    sonda = next(iter(d.acik))
    d.sonuc(sonda, False)
    d.dagit(sonda)
    assert not d.acik and d.acik_kadar[DEEPSEEK] == zaman.simdi + 20


@eszamansiz
async def test_iptal_edilen_sonda_devreyi_kilitlemez(zaman):
    d = g.Denetim(ayar_kur())
    d.acik_kadar[DEEPSEEK] = zaman.simdi - 1
    ilk, ikinci = (istek(d, **{"x-yedek": "kapali"}) for _ in range(2))
    await sirala(d, ilk, ikinci)
    assert d.acik == {ilk} and ilk.sonda
    d.dagit(ilk)
    assert d.acik == {ikinci} and ikinci.sonda
    d.sonuc(ikinci, True)
    assert d.acik_kadar[DEEPSEEK] == 0


@eszamansiz
async def test_acik_devrede_hic_bekletmeden_donulur(zaman):
    d = g.Denetim(ayar_kur())
    d.acik_kadar[DEEPSEEK] = zaman.simdi + 30
    with pytest.raises(g.Cevap) as hata:
        await d.yer_al(istek(d, **{"x-yedek": "kapali"}))
    assert hata.value.durum == 503 and hata.value.basliklar["retry-after"] in ("30", "31")


def yavas_denetim(zaman):
    d = g.Denetim(ayar_kur())
    d.hizlar[DEEPSEEK], d.gidisler[DEEPSEEK] = 0.3, zaman.simdi
    return d


@eszamansiz
async def test_yavaslayan_modelde_canli_yedege_kayar(zaman):
    d = yavas_denetim(zaman)
    canli, toplu = istek(d), istek(d, "toplu")
    await sirala(d, canli, toplu)
    assert (canli.model, toplu.model) == (QWEN, DEEPSEEK)
    d = g.Denetim(ayar_kur())
    await sirala(d, *(istek(d) for _ in range(4)))
    assert {i.model for i in d.acik} == {DEEPSEEK}
    zaman.simdi += 30
    sonra = istek(d)
    await sirala(d, sonra)
    assert sonra.model == QWEN


@eszamansiz
async def test_yedek_kapaliyken_yavas_modelde_kalinir(zaman):
    d = yavas_denetim(zaman)
    i = istek(d, **{"x-yedek": "kapali"})
    await sirala(d, i)
    assert i.model == DEEPSEEK


@eszamansiz
async def test_yavas_model_yoklanir_duzelince_donulur(zaman):
    d = yavas_denetim(zaman)
    yoklama = 0
    while yoklama < 10:
        zaman.simdi += 16
        ikili = istek(d), istek(d)
        await sirala(d, *ikili)
        modeller = [i.model for i in ikili]
        for i in ikili:
            i.bitti, i.cikti = True, 150
            zaman.simdi += 1.5
            d.hizi_olc(i)
            d.dagit(birakan=i)
        if modeller == [DEEPSEEK, DEEPSEEK]:
            break
        assert modeller == [DEEPSEEK, QWEN]
        yoklama += 1
    assert 1 <= yoklama <= 4


@eszamansiz
async def test_409da_ayni_anahtarla_beklenir_cift_ucret_odenmez(tmp_path):
    async with ortam(tmp_path, sureler={"cevap": 4}) as o:
        o.evren.ariza_ver(DEEPSEEK, gecikme=12)
        y = await sor(o, "uzun süren soru")
        assert y.status_code == 200 and y.headers["x-gecit-model"] == DEEPSEEK
        assert o.evren.hatalar["idempotency_conflict"] >= 1
        assert o.evren.uretimler["uzun süren soru"] == 1
        assert len({k["anahtar"] for k in o.evren.istekler}) == 1


@eszamansiz
async def test_model_degisince_istek_anahtari_da_degisir(tmp_path):
    async with ortam(tmp_path) as o:
        o.evren.ariza_ver(DEEPSEEK, oran=1)
        o.evren.ariza_ver(QWEN, oran=1, sure=8)
        assert (await sor(o)).status_code == 200
        anahtarlar = {(k["govde"]["model"], k["anahtar"]) for k in o.evren.istekler}
        assert len(anahtarlar) == len({model for model, _ in anahtarlar}) >= 2
        assert not o.evren.hatalar["conflict"]


@eszamansiz
async def test_istemcinin_istek_anahtari_evrene_tasinir(tmp_path):
    async with ortam(tmp_path) as o:
        basliklar = {"Idempotency-Key": "fatura-17"}
        ilk = await sor(o, "tek sefer", "web", basliklar)
        ikinci = await sor(o, "tek sefer", "web", basliklar)
        assert ilk.json() == ikinci.json()
        assert o.evren.uretimler["tek sefer"] == 1


@eszamansiz
async def test_gunluk_sinirda_yinelenmez(tmp_path):
    async with ortam(tmp_path) as o:
        o.evren.gunluk_kalan = 0
        y = await sor(o)
        assert y.status_code == 429
        assert y.json()["error"]["code"] == "daily_token_limit_exceeded"
        assert len(o.evren.istekler) == 1 and not o.d.acik


@pytest.mark.parametrize("durum", [400, 401, 402, 403, 404, 422])
@eszamansiz
async def test_kalici_hata_oldugu_gibi_doner(tmp_path, durum):
    async with ortam(tmp_path) as o:
        o.evren.ariza_ver(DEEPSEEK, durum=durum)
        y = await sor(o)
        assert y.status_code == durum and y.json()["error"]["code"] == "deneme_arizasi"
        assert len(o.evren.istekler) == 1


@eszamansiz
async def test_beklenmeyen_500_uc_denemede_birakilir(tmp_path):
    async with ortam(tmp_path) as o:
        o.evren.ariza_ver(DEEPSEEK, durum=500)
        y = await sor(o, basliklar={"X-Yedek": "kapali"})
        assert y.status_code == 500 and len(o.evren.istekler) == 3
        assert o.d.acik_kadar[DEEPSEEK] == 0


@eszamansiz
async def test_dolu_pencerede_resets_at_kadar_beklenir(tmp_path):
    async with ortam(tmp_path, sureler={"kota_okuma": 9999}) as o:
        await sor(o, "kota bir kez okunsun")
        o.evren.yazilan.appendleft((saat() - 285 * OLCEK, 3_000_000))
        y = await sor(o, "pencere dolu")
        assert y.status_code == 200
        assert o.evren.hatalar == {"token_rate_limit_exceeded": 1}
        assert int(y.headers["x-gecit-bekleme-ms"]) >= 10 * OLCEK * 1000


@eszamansiz
async def test_akista_kopan_istemcinin_yeri_geri_doner(tmp_path):
    async with ortam(tmp_path) as o:
        async with akis_ac(o, max_tokens=50000) as y:
            async for _ in y.aiter_bytes():
                break
            assert len(o.d.acik) == 1
        await bekle(lambda: not o.d.acik and not o.evren.acik.total())
        await bekle(lambda: kayitlar(tmp_path))
        assert kayitlar(tmp_path)[0]["durum"] == 499
        assert 0 < o.d.pencere()["yazilan"] < 2000


@eszamansiz
async def test_akissiz_kopan_istemcinin_yeri_geri_doner(tmp_path):
    async with ortam(tmp_path) as o:
        gorev = asyncio.create_task(sor(o, max_tokens=9000))
        await bekle(lambda: o.evren.acik.total() == 1)
        gorev.cancel()
        await bekle(lambda: not o.d.acik)
        assert o.d.pencere()["yazilan"] == 0 and o.evren.acik.total() == 1


@eszamansiz
async def test_sirada_kopan_istemci_siradan_cikar(tmp_path):
    async with ortam(tmp_path) as o:
        uzunlar = [asyncio.create_task(sor(o, f"uzun {n}", max_tokens=9000)) for n in range(8)]
        await bekle(lambda: len(o.d.acik) == 8)
        bekleyen = asyncio.create_task(sor(o, "sırada"))
        await bekle(lambda: len(o.d.kuyruk) == 1)
        bekleyen.cancel()
        await bekle(lambda: not o.d.kuyruk)
        assert len(o.d.acik) == 8 and len(o.evren.istekler) == 8
        for uzun in uzunlar:
            uzun.cancel()
        await bekle(lambda: not o.d.acik)


@eszamansiz
async def test_yer_verilirken_gelen_iptal_yeri_sizdirmaz(zaman):
    d = g.Denetim(ayar_kur())
    dolular = [istek(d) for _ in range(8)]
    await sirala(d, *dolular)
    i = istek(d)

    async def calisan():
        try:
            await d.yer_al(i)
        finally:
            d.dagit(i)

    gorev = asyncio.create_task(calisan())
    await asyncio.sleep(0)
    d.dagit(dolular[0])
    assert i in d.acik
    gorev.cancel()
    with suppress(asyncio.CancelledError):
        await gorev
    assert d.acik == set(dolular[1:]) and not d.kuyruk


@eszamansiz
async def test_iptal_edilen_bekleyen_dagitimi_bozmaz(zaman):
    d = g.Denetim(ayar_kur())
    dolular = [istek(d) for _ in range(8)]
    await sirala(d, *dolular)
    ilk, ikinci = istek(d), istek(d)
    gorev, _ = await sirala(d, ilk, ikinci)
    gorev.cancel()
    d.dagit(dolular[0])
    assert ikinci in d.acik and ilk not in d.acik


@eszamansiz
async def test_bekleme_suresi_asilinca_503_ve_retry_after(tmp_path):
    async with ortam(tmp_path, sureler={"bekleme_canli": 5}) as o:
        uzunlar = [asyncio.create_task(sor(o, f"uzun {n}", max_tokens=9000)) for n in range(8)]
        await bekle(lambda: len(o.d.acik) == 8)
        y = await sor(o, "sıra gelmez")
        assert y.status_code == 503 and y.json()["error"]["code"] == "kuyruk_suresi"
        assert int(y.headers["retry-after"]) >= 1
        assert int(y.headers["x-gecit-bekleme-ms"]) >= 3 * OLCEK * 1000
        assert not o.d.kuyruk and len(o.evren.istekler) == 8
        for uzun in uzunlar:
            uzun.cancel()


@eszamansiz
async def test_ilk_bayttan_once_kopan_akis_yeniden_denenir(tmp_path):
    async with ortam(tmp_path) as o:
        o.evren.ariza_ver(DEEPSEEK, kes=0)
        y, parcalar, tamam = await akis_oku(o)
        assert y.status_code == 200 and tamam and y.headers["x-gecit-deneme"] == "2"
        assert yazi(parcalar).startswith("merhaba")


@eszamansiz
async def test_yarida_kopan_akis_yinelenmez_hata_olayi_gonderir(tmp_path):
    async with ortam(tmp_path) as o:
        o.evren.ariza_ver(DEEPSEEK, kes=3)
        y, parcalar, tamam = await akis_oku(o)
        assert y.status_code == 200 and not tamam
        assert 0 < len(yazi(parcalar[:-1])) <= 12
        assert parcalar[-1]["error"]["code"] == "cevap_alinamadi"
        await bekle(lambda: kayitlar(tmp_path))
        assert kayitlar(tmp_path)[0]["durum"] == 502
        assert len(o.evren.istekler) == 1 and not o.d.acik


@eszamansiz
async def test_bittikten_sonra_acik_kalan_baglanti_yeri_tutmaz(tmp_path):
    async def inatci(kapsam, al, gonder):
        govde = b'data: {"choices": [{"delta": {"content": "tamam"}}]}\n\ndata: [DONE]\n\n'
        if kapsam["type"] == "http" and kapsam["method"] == "POST":
            await gonder({"type": "http.response.start", "status": 200, "headers": []})
            await gonder({"type": "http.response.body", "body": govde, "more_body": True})
            await asyncio.sleep(20)

    async with ortam(tmp_path) as o:
        sunucular = {}
        o.gecit.evren.base_url = await yayinla(inatci, sunucular) + "/v1/"
        bas = time.monotonic()
        _, parcalar, tamam = await akis_oku(o)
        assert tamam and yazi(parcalar) == "tamam"
        await bekle(lambda: not o.d.acik)
        assert time.monotonic() - bas < 3
        for sunucu, gorev in sunucular.items():
            sunucu.should_exit = True
            await gorev


@eszamansiz
async def test_kullanim_bicimi_bozuksa_yer_yine_birakilir(tmp_path):
    async with ortam(tmp_path) as o:
        i = istek(o.d)
        i.cevaplayan, i.kullanim = DEEPSEEK, {"evren": {"credits_charged_cr": "bozuk"}}
        await sirala(o.d, i)
        assert i in o.d.acik
        with pytest.raises(ValueError):
            o.gecit.kapat(i)
        assert not o.d.acik


@pytest.mark.parametrize("en_cok, tahmin", [(10**9, 625_000), (-5, 3), (1000, 1003)])
def test_tahmin_pencerenin_dortte_birini_asmaz(en_cok, tahmin):
    govde = {"model": DEEPSEEK, "messages": [], "max_tokens": en_cok}
    assert g.Istek(UYGULAMALAR[0], govde, {}, ayar_kur()).tahmin == tahmin


@eszamansiz
async def test_kullanim_parcasi_istenmediyse_suzulur(tmp_path):
    async with ortam(tmp_path) as o:
        _, istenmedi, _ = await akis_oku(o)
        _, istendi, _ = await akis_oku(o, stream_options={"include_usage": True})
        assert all(parca["choices"] for parca in istenmedi)
        assert istendi[-1]["usage"]["completion_tokens"] > 0
        assert all(k["govde"]["stream_options"]["include_usage"] for k in o.evren.istekler)
        await bekle(lambda: len(kayitlar(tmp_path)) == 2)
        assert all(kayit["cikti"] > 0 for kayit in kayitlar(tmp_path))


@eszamansiz
async def test_akista_ozel_satir_ayraclari_bozulmaz(tmp_path):
    async with ortam(tmp_path) as o:
        metin = "ilk\u2028ikinci\x85üçüncü\u2029son"
        for uygulama in ("web", "gizli"):
            _, parcalar, tamam = await akis_oku(o, metin, uygulama)
            assert tamam and yazi(parcalar).startswith(metin)


@eszamansiz
async def test_maske_gidiste_konur_akista_geri_acilir(tmp_path):
    metin = f"TC {TCKN}, hesap {IBAN}, kart {KART}, ali.veli@ornek.com, 0532 123 45 67 bilgileri"
    async with ortam(tmp_path) as o:
        for deneme in range(3):
            _, parcalar, tamam = await akis_oku(o, "." * deneme + metin, "gizli", max_tokens=400)
            assert tamam and yazi(parcalar).startswith("." * deneme + metin)
            giden = o.evren.istekler[-1]["govde"]["messages"][0]["content"]
            kalan = "TC [TCKN-1], hesap [IBAN-1], kart [KART-1], [EPOSTA-1], [TELEFON-1] bilgileri"
            assert giden == "." * deneme + kalan
        akissiz = (await sor(o, metin, "gizli", max_tokens=400)).json()
        assert akissiz["choices"][0]["message"]["content"].startswith(metin)


def test_yer_tutucu_her_noktadan_bolunebilir():
    metin = "Sayın [TCKN-1], [x] ve [EPOSTA-12] için a[0] = [TCKN-1]"
    acik = "Sayın 10000000146, [x] ve a@b.com için a[0] = 10000000146"
    for bir in range(len(metin) + 1):
        for iki in range(bir, len(metin) + 1):
            maske = g.Maske("")
            maske.asillar = {"[TCKN-1]": TCKN, "[EPOSTA-12]": "a@b.com"}
            parcalar = metin[:bir], metin[bir:iki], metin[iki:]
            assert "".join(maske.ac(p, "content", False) for p in parcalar) == acik


@pytest.mark.parametrize(
    "metin, beklenen",
    [
        (f"no {TCKN}.", "no [TCKN-1]."),
        (f"{IBAN} ve TR330006100519786457841326", "[IBAN-1] ve [IBAN-1]"),
        ("2027 4111 1111 1111 1111 12/29", "2027 [KART-1] 12/29"),
        ("kart 5555-5555-5555-4444, 378282246310005", "kart [KART-1], [KART-2]"),
        ("+90 532 123 45 67 ya da 05321234567", "[TELEFON-1] ya da [TELEFON-1]"),
        ("(0212) 345 67 89", "[TELEFON-1]"),
        ("Ali@Ornek.com.tr'ye, ali@ornek.com.tr", "[EPOSTA-1]'ye, [EPOSTA-1]"),
    ],
)
def test_kisisel_veri_maskelenir(metin, beklenen):
    metin = metin.replace("(0212)", "0212")
    assert g.Maske(metin).ort(metin) == beklenen


@pytest.mark.parametrize(
    "metin",
    [
        "10000000147",
        "TR34 0006 1005 1978 6457 8413 26",
        "4111 1111 1111 1112",
        "sipariş 2125551234, tutar 1.250.000,50",
        "a@b ve @ali",
        "100000001461",
    ],
)
def test_saglamasi_tutmayan_maskelenmez(metin):
    assert g.Maske(metin).ort(metin) == metin


def test_metinde_hazir_duran_yer_tutucu_karismaz():
    metin = f"[TCKN-1] başkası, {TCKN} bu kişi"
    maske = g.Maske(metin)
    assert maske.ort(metin) == "[TCKN-1] başkası, [TCKN-2] bu kişi"
    assert maske.ac("[TCKN-1] ile [TCKN-2]", "content", True) == f"[TCKN-1] ile {TCKN}"


def test_arac_cagrisindaki_deger_de_acilir():
    maske = g.Maske("")
    maske.ort(f"TC {TCKN}")
    cagri = {"index": 0, "function": {"name": "sorgula", "arguments": '{"tc": "[TCKN-1]"}'}}
    parca = {"choices": [{"delta": {"tool_calls": [cagri]}}]}
    acik = g.gez(parca, lambda metin, alan: maske.ac(metin, alan, False))
    arguman = acik["choices"][0]["delta"]["tool_calls"][0]["function"]["arguments"]
    assert json.loads(arguman) == {"tc": TCKN}


@eszamansiz
async def test_kayitta_icerik_ve_anahtar_yok(tmp_path):
    async with ortam(tmp_path) as o:
        await sor(o, "çok özel bir cümle", "gizli")
        await akis_oku(o, "bir başka özel cümle")
        await bekle(lambda: len(kayitlar(tmp_path)) == 2)
        ham = "".join(d.read_text("utf-8") for d in tmp_path.glob("*.jsonl"))
        assert "özel" not in ham and "Deneme" not in ham and "evren_llm_" not in ham
        alanlar = "zaman uygulama istenen cevaplayan girdi onbellek cikti kredi kuyruk_ms sure_ms"
        assert set(kayitlar(tmp_path)[0]) == {*alanlar.split(), "deneme", "durum"}


@eszamansiz
async def test_anahtarlar_birbirine_karismaz(tmp_path):
    async with ortam(tmp_path) as o:
        y = await sor(o)
        assert {k["kimlik"] for k in o.evren.istekler} == {"Bearer evren_llm_deneme"}
        assert "evren_llm_" not in y.text + str(y.headers)
        for anahtar in ("yok", "evren_llm_deneme"):
            assert (await sor(o, uygulama=anahtar)).status_code == 401
        assert (await o.istemci.get("/v1/models")).status_code == 401
        assert len(o.evren.istekler) == 1


@eszamansiz
async def test_uygulamanin_gunluk_tavani(tmp_path):
    async with ortam(tmp_path) as o:
        assert (await sor(o, "sığar", "kisitli", max_tokens=2500)).status_code == 200
        y = await sor(o, "sığmaz", "kisitli", max_tokens=2500)
        assert y.status_code == 429 and y.json()["error"]["code"] == "gunluk_tavan"
        assert 1 <= int(y.headers["retry-after"]) <= 86400
        assert len(o.evren.istekler) == 1


@pytest.mark.parametrize(
    "govde", [b"{", b"[]", b'{"model": 5, "messages": []}', b'{"model": "a\\nb", "messages": []}']
)
@eszamansiz
async def test_bozuk_govde_400(tmp_path, govde):
    async with ortam(tmp_path) as o:
        basliklar = {"Authorization": "Bearer web"}
        y = await o.istemci.post("/v1/chat/completions", content=govde, headers=basliklar)
        assert y.status_code == 400 and not o.evren.istekler


@eszamansiz
async def test_modeller_ve_saglik(tmp_path):
    async with ortam(tmp_path) as o:
        y = await o.istemci.get("/v1/models", headers={"Authorization": "Bearer web"})
        assert DEEPSEEK in {model["id"] for model in y.json()["data"]}
        assert (await o.istemci.get("/saglik")).json() == {"durum": "iyi"}


@eszamansiz
async def test_metrikler_ve_durum(tmp_path):
    async with ortam(tmp_path) as o:
        await asyncio.gather(*(sor(o, f"soru {n}", "gece") for n in range(6)))
        await bekle(lambda: len(kayitlar(tmp_path)) == 6)
        satirlar = (await o.istemci.get("/metrics")).text.splitlines()
        seriler = dict(satir.rsplit(" ", 1) for satir in satirlar if not satir.startswith("#"))
        etiket = f'uygulama="gece",model="{DEEPSEEK}",durum="200"'
        assert seriler[f"gecit_istek_toplam{{{etiket}}}"] == "6"
        kovalar = [f'gecit_sure_saniye_bucket{{oncelik="toplu",le="{k}"}}' for k in g.KOVALAR]
        degerler = [int(seriler[kova]) for kova in kovalar]
        assert degerler == sorted(degerler) and degerler[-1] == 6
        durum = (await o.istemci.get("/durum")).json()
        assert durum["kuyruk"] == {"canli": 0, "toplu": 0}
        assert durum["sinir"][g.HESAP] == 8 and durum["pencere_doluluk"]["yazilan"] > 0


@eszamansiz
async def test_karisik_arizada_yer_sizmaz(tmp_path):
    zar = random.Random(7)
    async with ortam(tmp_path, sureler={"bekleme_canli": 40}) as o:
        o.evren.ariza_ver(DEEPSEEK, oran=0.3, sure=60)
        o.evren.ariza_ver(QWEN, pay=1, bas=5, sure=40)
        o.evren.ariza_ver("*", toplam_pay=4, bas=20, sure=20)
        o.evren.ariza_ver(GEMMA, kes=5, sure=60)

        async def musteri(n):
            await asyncio.sleep(zar.uniform(0, 60) * OLCEK)
            uygulama = zar.choice(["web", "gece", "gizli"])
            ek = {"uygulama": uygulama, "max_tokens": zar.randint(5, 900)}
            islev = akis_oku if zar.random() < 0.5 else sor
            sabir = zar.choice([0.02, 0.2, 20])
            with suppress(TimeoutError, httpx.RemoteProtocolError):
                y = await asyncio.wait_for(islev(o, f"müşteri {n} {TCKN}", **ek), sabir)
                return (y[0] if isinstance(y, tuple) else y).status_code

        durumlar = await asyncio.gather(*(musteri(n) for n in range(150)))
        assert set(durumlar) <= {200, 503, None}
        await bekle(lambda: not o.d.acik and not o.d.kuyruk and not o.evren.acik.total())
        assert o.evren.en_cok_acik <= 8
        assert {k["durum"] for k in kayitlar(tmp_path)} <= {200, 499, 502, 503}
