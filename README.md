# EVREN rehber araçları

EVREN forumundaki rehberlerimde geçen sayfalar ve betikler. Ne işe yaradıkları ve nasıl kullanıldıkları rehberlerde, dosyaların son hali burada.

## Tarayıcıda açılanlar

| Dosya | Ne yapıyor | Kullanmak için | Rehberi |
|---|---|---|---|
| `gizle.html` | Metindeki ad, TCKN, IBAN, telefon ve adresleri yer tutucuyla değiştiriyor, modelin cevabını yapıştırınca geri getiriyor | [Aç](https://osimsek86.github.io/evren-rehber-araclari/gizle.html) ya da [indir](https://github.com/osimsek86/evren-rehber-araclari/releases/latest/download/gizle.html) | [Oku](https://evren.ssyz.org.tr/forum/t/01a2a1a7-782c-7230-ba31-ee4067c19296), [izle](https://youtu.be/TDu4UgYrC_U) |

Sayfa açıldıktan sonra yapıştırdığınız metni hiçbir yere göndermiyor, indirip internet bağlantısı olmadan da kullanabilirsiniz. Hiçbir araç bütün bilgileri yakalamaz, göndermeden önce gizlenmiş metni okuyun.

## Betikler

| Dosya | Ne yapıyor | Rehberi |
|---|---|---|
| [`evren-denetle.ps1`](evren-denetle.ps1) | EVREN API bağlantısının nerede takıldığını dokuz adımda gösteriyor. Kodu kopyalayıp PowerShell penceresine yapıştırın | [Oku](https://evren.ssyz.org.tr/forum/t/01a2a1fe-6baf-7f62-a695-575bbec6df80) |
| [`ajan.py`](ajan.py) | Araç çağırıyor, model dolunca yedek modele geçiyor | [Oku](https://evren.ssyz.org.tr/forum/t/01a28d39-5bbc-7cc1-afdf-939074da06e1) |
| [`belge_json.py`](belge_json.py) | Belge görselinden JSON çıkarıyor, toplamları denetliyor | [Oku](https://evren.ssyz.org.tr/forum/t/01a28d39-770e-7e11-a8e1-b482f7f6862b) |
| [`egri.py`](egri.py) | Aynı setten farklı boyda sürümler hazırlıyor | [Oku](https://evren.ssyz.org.tr/forum/t/01a297aa-d4bd-7370-8b77-d0b63d17343c) |
| [`kiyas.py`](kiyas.py) | Kendi sorularınızla modelleri karşılaştırıyor | [Oku](https://evren.ssyz.org.tr/forum/t/01a29bc3-7da8-7421-a07d-af4bf5716a80) |
| [`say.py`](say.py) | Klasördeki fotoğraflarda nesne sayıyor, kutuları çiziyor | [Oku](https://evren.ssyz.org.tr/forum/t/01a29bc3-bdef-78f2-966d-a89ae44c27b8) |
| [`toplu.py`](toplu.py) | Excel'deki satırları LLM'den geçiriyor, kesilirse kaldığı yerden sürüyor | [Oku](https://evren.ssyz.org.tr/forum/t/01a297aa-9cee-76b1-aea0-9bbcf1fa72cb) |
| [`uzun-belge/`](uzun-belge) | Uzun belgeye soru soruyor, biri tamamını, öteki en yakın parçaları gönderiyor | [Oku](https://evren.ssyz.org.tr/forum/t/01a29bc3-9f73-71d0-9028-a400b4f63fef) |
| [`video_sor.py`](video_sor.py) | Videodan kare alıp soru soruyor, cevapları saatiyle listeliyor | [Oku](https://evren.ssyz.org.tr/forum/t/01a29b10-678e-7fd1-a15d-f3e2d427ab77) |
| [`web-sohbet/`](web-sohbet) | Anahtarı göstermeden LLM'i web sayfasına bağlıyor, üç dosya | [Oku](https://evren.ssyz.org.tr/forum/t/01a297aa-b909-7660-a9f3-d5c304fa0e4d) |
| [`yanlis_alarm.py`](yanlis_alarm.py) | Modelin boş fotoğraflarda kaç yanlış alarm verdiğini ölçüyor | [Oku](https://evren.ssyz.org.tr/forum/t/01a29a1b-2aeb-74e3-b370-f4224e0e44f6) |

API anahtarları ortam değişkeninden okunuyor, hangi değişken olduğu rehberde yazıyor. Anahtarınızı dosyanın içine yazmayın.

Kişisel çalışma, EVREN'in resmî deposu değil. Lisans MIT.
