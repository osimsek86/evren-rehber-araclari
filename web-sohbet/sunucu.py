import json, os, pathlib, time, httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse

KLASOR = pathlib.Path(__file__).parent
ADRES = "https://evren-llmapi.ssyz.org.tr/v1/chat/completions"
BASLIK = {"Authorization": "Bearer " + os.environ["EVREN_LLM_KEY"]}
MODELLER = ["gemma-4-26b-moe", "deepseek-v4.1-flash"]
GUNLER = "pazartesi salı çarşamba perşembe cuma cumartesi pazar".split()
DAKIKADA, EN_UZUN_SORU, EN_COK_JETON = 6, 300, 300
DOLU = "Şu anda cevap veremiyorum, birkaç dakika sonra tekrar dener misiniz?"
YARIM = " (Cevap yarıda kesildi, soruyu tekrar gönderir misiniz?)"

app = FastAPI(openapi_url=None)
istemci = httpx.AsyncClient(timeout=httpx.Timeout(15, connect=5))
sayac = {}

def sinir_asildi(ip):
    dakika = int(time.time() // 60)
    if sayac.get("dakika") != dakika:
        sayac.clear()
        sayac["dakika"] = dakika
    sayac[ip] = sayac.get(ip, 0) + 1
    return sayac[ip] > DAKIKADA

def kaydet(**alan):
    with open(KLASOR / "kullanim.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"zaman": time.strftime("%d.%m.%Y %H:%M:%S"), **alan}, ensure_ascii=False) + "\n")

async def cevapla(soru):
    an = time.gmtime(time.time() + 3 * 3600)
    simdi = f"\nŞu an {GUNLER[an.tm_wday]}, saat {time.strftime('%H.%M', an)}."
    bilgi = (KLASOR / "bilgi.txt").read_text(encoding="utf-8") + simdi
    mesajlar = [{"role": "system", "content": bilgi}, {"role": "user", "content": soru}]
    for model in MODELLER:
        bas, ilk, kullanim, durum = time.time(), None, {}, "ziyaretçi ayrıldı"
        govde = {"model": model, "messages": mesajlar, "stream": True, "stream_options": {"include_usage": True},
                 "thinking": False, "temperature": 0, "max_tokens": EN_COK_JETON}
        try:
            async with istemci.stream("POST", ADRES, json=govde, headers=BASLIK) as r:
                async for satir in r.aiter_lines():
                    if r.status_code != 200 or not satir.startswith("data:") or satir.endswith("[DONE]"):
                        continue
                    parca = json.loads(satir[5:])
                    secim = (parca.get("choices") or [{}])[0]
                    if "error" in parca or secim.get("finish_reason") == "error":
                        raise httpx.RemoteProtocolError("akış hatası")
                    kullanim = parca.get("usage") or kullanim
                    if metin := (secim.get("delta") or {}).get("content"):
                        ilk = ilk or round(time.time() - bas, 2)
                        yield metin
                durum = r.status_code
        except (httpx.HTTPError, ValueError) as e:
            durum = type(e).__name__
        finally:
            kaydet(model=model, durum=durum, ilk=ilk, sure=round(time.time() - bas, 2), jeton=kullanim.get("total_tokens"),
                   kredi=(kullanim.get("evren") or {}).get("credits_charged_cr"))
        if ilk is not None:
            if durum != 200:
                yield YARIM
            return
    yield DOLU

@app.get("/")
def sayfa():
    return FileResponse(KLASOR / "sayfa.html")

@app.post("/sor")
async def sor(istek: Request, govde: dict):
    soru = str(govde.get("soru", "")).strip()
    if sinir_asildi(istek.client.host):
        return PlainTextResponse(f"Dakikada en çok {DAKIKADA} soru alıyorum, bir dakika sonra tekrar deneyin.", 429)
    if not 0 < len(soru) <= EN_UZUN_SORU:
        return PlainTextResponse(f"Sorunuz 1 ile {EN_UZUN_SORU} karakter arasında olmalı.", 400)
    return StreamingResponse(cevapla(soru), media_type="text/plain", headers={"X-Accel-Buffering": "no"})
