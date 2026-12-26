import base64, os, sys, tempfile, time, cv2, requests

URL = "https://evren-llmapi.ssyz.org.tr/v1/chat/completions"
ANAHTAR = {"Authorization": "Bearer " + os.environ["EVREN_LLM_KEY"]}
VIDEO, ARALIK, SORU = sys.argv[1], float(sys.argv[2]), sys.argv[3]
BAS, SON = [float(a) for a in sys.argv[4:6]] or (0, float("inf"))
KARE, KENAR = 16, 640
ISTEM = "Sol üst köşede kaydın saati yazıyor. {}"
BIRLESTIR = ("Bir kaydın art arda gelen parçalarına ayrı ayrı şu soru soruldu: {}\nParçaların cevapları aşağıda. Hepsini saat "
             "sırasıyla tek cevapta topla. Aynı olayı bir kez yaz, başka olayı atlama, cevaplarda olmayanı ekleme. "
             "Soruda satır sınırı varsa her parça için ayrıydı, burada sınır yok.\n\n{}")

def sor(model, icerik, **ek):
    govde = {"model": model, "temperature": 0, "messages": [{"role": "user", "content": icerik}], **ek}
    for bekle in (5, 15, 30, 60, 0):
        r = requests.post(URL, json=govde, headers=ANAHTAR, timeout=180)
        if r.status_code not in (429, 503) or not bekle:
            break
        time.sleep(bekle)
    r.raise_for_status()
    yanit = r.json()
    return yanit["choices"][0]["message"]["content"].strip(), float(yanit["usage"]["evren"]["credits_charged_cr"])

def kareler():
    kayit, sonraki = cv2.VideoCapture(VIDEO), BAS
    assert kayit.isOpened(), VIDEO + " açılamadı"
    while kayit.grab() and (an := kayit.get(cv2.CAP_PROP_POS_MSEC) / 1000) <= SON:
        if an >= sonraki:
            sonraki += ARALIK
            kare = kayit.retrieve()[1]
            oran = min(1, KENAR / max(kare.shape[:2]))
            kare = cv2.resize(kare, None, fx=oran, fy=oran, interpolation=cv2.INTER_AREA)
            saat = f"{int(an) // 60:02d}:{an % 60:04.1f}"
            cv2.rectangle(kare, (0, 0), (112, 26), (0, 0, 0), -1)
            cv2.putText(kare, saat, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
            yield saat, kare

def parcayi_sor(grup):
    with tempfile.TemporaryDirectory() as klasor:
        yol = os.path.join(klasor, "parca.mp4")
        yazici = cv2.VideoWriter(yol, cv2.VideoWriter_fourcc(*"mp4v"), 2, grup[0][1].shape[1::-1])
        for i in range(2 * len(grup)):
            yazici.write(grup[i // 2][1])
        yazici.release()
        veri = "data:video/mp4;base64," + base64.b64encode(open(yol, "rb").read()).decode()
    cevap, kredi = sor("qwen3-vl-30b", [{"type": "video_url", "video_url": {"url": veri}},
                                        {"type": "text", "text": ISTEM.format(SORU)}], max_tokens=600)
    print(f"--- {grup[0][0]} - {grup[-1][0]}\n{cevap}", flush=True)
    return cevap, kredi

sonuc, grup = [], []
for kare in kareler():
    grup.append(kare)
    if len(grup) == KARE:
        sonuc.append(parcayi_sor(grup))
        grup = grup[-1:]
if len(grup) > 1 or not sonuc:
    sonuc.append(parcayi_sor(grup))
ozet, kredi = sor("gemma-4-26b-moe", BIRLESTIR.format(SORU, "\n".join(c for c, _ in sonuc)), max_tokens=16000, thinking=False)
print(f"\n=== Özet\n{ozet}\n\n{len(sonuc)} parça, {kredi + sum(k for _, k in sonuc):.4f} CR")
