import ast, datetime, functools, json, operator, os, random, sys, time

import requests

LLM = "https://evren-llmapi.ssyz.org.tr/v1/chat/completions"
PLATFORM = "https://api.ssyz.org.tr/api/v1"
YEDEKLER = ["deepseek-v4.1-flash", "qwen3.8-flash-next", "gemma-4-26b-moe"]
DENEME, EN_COK_TUR = 3, 5
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
ISLEM = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
         ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg}
SISTEM = ("Kısa ve Türkçe cevap ver. Hesap, bugünün tarihi ve kullanıcının EVREN veri setleri için araç kullan. "
          "Araç gerekmiyorsa doğrudan cevap ver.")

def platform(yol, **parametre):
    r = requests.get(PLATFORM + yol, params=parametre, headers={"X-API-Key": os.environ["EVREN_API_KEY"]}, timeout=30)
    r.raise_for_status()
    time.sleep(0.3)
    return r.json()

@functools.lru_cache(maxsize=1)
def veri_setlerim():
    kimlik = platform("/auth/me")["data"]["id"]
    liste, sayfa = [], 1
    while True:
        parca = platform("/datasets", owner=kimlik, limit=20, page=sayfa)
        liste += parca
        if len(parca) < 20:
            break
        sayfa += 1
    acik = sum(1 for v in liste if v["visibility"] == "public")
    return {"toplam": len(liste), "herkese_acik": acik, "gizli": len(liste) - acik,
            "toplam_oge": sum(v["item_count"] or 0 for v in liste)}

def hesapla(ifade):
    def coz(d):
        if isinstance(d, ast.Constant) and isinstance(d.value, (int, float)):
            return d.value
        if isinstance(d, (ast.BinOp, ast.UnaryOp)) and type(d.op) in ISLEM:
            ic = [coz(d.left), coz(d.right)] if isinstance(d, ast.BinOp) else [coz(d.operand)]
            return ISLEM[type(d.op)](*ic)
        raise ValueError("yalnız sayı ve + - * / ** % kullanılabilir")
    return {"sonuc": round(coz(ast.parse(ifade, mode="eval").body), 6)}

def tarih_saat():
    simdi = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3)))
    return {"tarih": simdi.strftime("%d.%m.%Y"), "saat": simdi.strftime("%H:%M"), "gun": GUNLER[simdi.weekday()]}

ARACLAR = {"veri_setlerim": veri_setlerim, "hesapla": hesapla, "tarih_saat": tarih_saat}
BOS = {"type": "object", "properties": {}}
TANIMLAR = [
    {"type": "function", "function": {"name": "veri_setlerim", "parameters": BOS,
     "description": "Kullanıcının EVREN'deki veri seti sayısını, kaçının herkese açık olduğunu ve toplam öğe sayısını verir."}},
    {"type": "function", "function": {"name": "hesapla", "description": "Aritmetik ifade hesaplar, ör. (17340 * 0.18) + 2415",
     "parameters": {"type": "object", "properties": {"ifade": {"type": "string"}}, "required": ["ifade"]}}},
    {"type": "function", "function": {"name": "tarih_saat", "parameters": BOS,
     "description": "Türkiye saatiyle bugünün tarihini, saatini ve gününü verir."}},
]

class YedegeGec(Exception):
    pass

def istek(model, mesajlar):
    govde = {"model": model, "messages": mesajlar, "tools": TANIMLAR, "temperature": 0, "max_tokens": 1500, "thinking": False}
    for deneme in range(DENEME):
        bekle = 2 ** deneme + random.random()
        try:
            r = requests.post(LLM, json=govde, headers={"Authorization": "Bearer " + os.environ["EVREN_LLM_KEY"]}, timeout=90)
        except requests.exceptions.RequestException as e:
            print(f"  {model}: {type(e).__name__}")
        else:
            if r.status_code == 200:
                return r.json()
            if r.status_code not in (429, 502, 503, 504):
                raise YedegeGec(f"{model} HTTP {r.status_code}")
            sunucu = r.headers.get("Retry-After", "")
            bekle = max(bekle, float(sunucu)) if sunucu.isdigit() else bekle
            print(f"  {model}: HTTP {r.status_code}")
        if deneme < DENEME - 1:
            print(f"  {bekle:.1f} sn bekleyip tekrar deniyorum")
            time.sleep(bekle)
    raise YedegeGec(f"{model} {DENEME} denemede cevap vermedi")

def sor(soru, modeller=YEDEKLER):
    mesajlar = [{"role": "system", "content": SISTEM}, {"role": "user", "content": soru}]
    sira = list(modeller)
    for tur in range(1, EN_COK_TUR + 1):
        while True:
            if not sira:
                return "Hiçbir model cevap vermedi."
            try:
                cevap = istek(sira[0], mesajlar)
                break
            except YedegeGec as e:
                print(f"  yedeğe geçiyorum: {e}")
                sira.pop(0)
        mesaj, u = cevap["choices"][0]["message"], cevap.get("usage") or {}
        print(f"[tur {tur}] {sira[0]} | istem {u.get('prompt_tokens')} + çıktı {u.get('completion_tokens')} jeton")
        cagrilar = mesaj.get("tool_calls") or []
        if not cagrilar:
            return mesaj.get("content")
        mesajlar.append({"role": "assistant", "content": mesaj.get("content") or "", "tool_calls": cagrilar})
        for c in cagrilar:
            ad, arg = c["function"]["name"], {}
            try:
                arg = json.loads(c["function"].get("arguments") or "{}")
                sonuc = ARACLAR[ad](**arg)
            except Exception as e:
                sonuc = {"hata": f"{type(e).__name__}: {e}"}
            print(f"  araç {ad}({arg}) -> {sonuc}")
            mesajlar.append({"role": "tool", "tool_call_id": c["id"], "content": json.dumps(sonuc, ensure_ascii=False)})
    return "Tur sınırına ulaştım, cevap yok."

if __name__ == "__main__":
    print("Cevap:", sor(" ".join(sys.argv[1:])))
