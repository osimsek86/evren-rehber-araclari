# EVREN için kotayı bilen ara katman

Uygulamalarınız EVREN'e doğrudan değil, bu programa bağlanır. O da istekleri sıraya koyar, 8 eşzamanlı istek ve 5 dakikalık token sınırını aşmadan gönderir, model dolunca yedeğe geçer. EVREN anahtarı yalnız burada durur.

## Kurulum

Python 3.12 ile denendi: `pip install httpx starlette uvicorn`

## Önce kendi bilgisayarınızda deneyin

EVREN'e istek gitmez, kredi harcanmaz. Üç ayrı PowerShell penceresi açın:

```powershell
python deneme_sunucusu.py
```

```powershell
$env:EVREN_ADRES = "http://127.0.0.1:8100/v1"; $env:EVREN_LLM_KEY = "evren_llm_deneme"
python gecit.py
```

```powershell
$env:CANLI_ANAHTAR = "deneme-canli"; $env:TOPLU_ANAHTAR = "deneme-toplu"
python yuk.py --adres http://127.0.0.1:8080/v1 --istek 60 --hiz 2
```

Modelin yarı yarıya dolu olduğu bir anı denemek için dördüncü bir pencerede:

```powershell
Invoke-RestMethod http://127.0.0.1:8100/yonet -Method Post -Body '{"model": "deepseek-v4.1-flash", "oran": 0.5}'
```

## EVREN'e bağlamak

1. Her uygulama için bir anahtar üretin. İlk değeri uygulamaya verin, ikincisini `ayar.json` içindeki `ozet` alanına yazın. Dosyadaki iki örnek anahtarı herkes biliyor, mutlaka değiştirin.
   `python -c "import hashlib, secrets; a = secrets.token_urlsafe(32); print(a, hashlib.sha256(a.encode()).hexdigest())"`
2. `EVREN_LLM_KEY` ortam değişkenine EVREN anahtarınızı koyun, `EVREN_ADRES` tanımlı olmasın, `python gecit.py` ile başlatın.
3. Uygulamanızda adresi `http://127.0.0.1:8080/v1`, anahtarı kendi ürettiğiniz anahtar yapın. Gerisi OpenAI kitaplığıyla aynı.

## Ayarlar (`ayar.json`)

- `oncelik`: `canli` önce geçer ve en çok 20 sn bekler. `toplu` en çok 5 yer tutar, 10 dakika bekler.
- `gunluk_token`: uygulamanın günlük tavanı, 03.00'te sıfırlanır. `maske`: TCKN, IBAN, kart, telefon ve e-postayı gitmeden gizler, cevapta geri koyar.
- `yedek`: model dolunca ya da canlı istek için fazla yavaşlayınca denenecek sıra. İstekte `X-Yedek: kapali` başlığı varsa geçilmez.
- `sureler`: saniye olarak bütün süreler. Canlı isteğin tahmini süresi `yavas_canli` değerini (15 sn) aşarsa istek hızlı yedeğe gider, uzun cevap yazdırıyorsanız yükseltin.

Cevaptaki `X-Gecit-Model`, `X-Gecit-Bekleme-Ms` ve `X-Gecit-Deneme` başlıkları hangi modelin cevapladığını, sırada ne kadar beklendiğini ve kaç kez denendiğini söyler.

## İzleme

`/saglik`, `/durum` (JSON), `/metrics` (Prometheus). Devre değeri 0 kapalı, 1 yarı açık, 2 açık. Kayıtlar programı başlattığınız klasörde `kayit/` altına yazılır, soru ve cevap metni kaydedilmez.

## Bilmeniz gerekenler

- Tek süreç çalıştırın, sıra ve sayaçlar bellekte durur. Kapanınca uygulamaların günlük sayacı sıfırlanır.
- `/durum` ve `/metrics` anahtar istemez, dışarı açmayın.
- Uygulamanızın zaman aşımı, sırada bekleme süresinden uzun olsun (toplu işlerde en az 15 dakika).
- Testler: `pip install pytest`, sonra `python -m pytest testler`. Yarım dakika sürer.
