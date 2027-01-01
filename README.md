# EVREN rehberleri ve ücretsiz araçlar

[![Yapay zekâya yapıştırmadan önce kişisel bilgiyi gizleyin](gorsel/bilgi-gizleme.jpg)](https://osimsek86.github.io/evren-rehber-araclari/)

EVREN, Savunma Sanayii Başkanlığı bünyesinde geliştirilen yerli yapay zekâ platformu. Orada denediklerimizi burada topluyoruz. Her rehber için ne yaptığımız, ne işe yaradığı ve ne gördüğümüz [sitede](https://osimsek86.github.io/evren-rehber-araclari/) duruyor, dosyaların son hali bu depoda.

**Kurulum istemeyen sayfalar:** [word-yap.html](https://osimsek86.github.io/evren-rehber-araclari/word-yap.html) ve [excel-yap.html](https://osimsek86.github.io/evren-rehber-araclari/excel-yap.html) sohbetten kopyaladığınız cevabı Word ve Excel dosyasına çeviriyor, [videosu burada](https://youtu.be/Hb2pWWeDE9E), [Hugging Face'te](https://huggingface.co/spaces/adalberts/sohbetten-word-excel) de açık. [gizle.html](https://osimsek86.github.io/evren-rehber-araclari/gizle.html) metindeki ad, TCKN, IBAN, telefon ve adresi yer tutucuya çeviriyor, modelin cevabını yapıştırınca geri getiriyor. [İndirip](https://github.com/osimsek86/evren-rehber-araclari/releases/latest/download/gizle.html) internetsiz de kullanabilirsiniz, [videosu burada](https://youtu.be/oz935PYz7aU), [Hugging Face'te](https://huggingface.co/spaces/adalberts/gondermeden-once-gizle) de açık. Hiçbir araç bütün bilgileri yakalamaz, göndermeden önce gizlenmiş metni okuyun.

## Dil modelleri ve API

| Rehber | Ne işe yarıyor | Dosya | Video |
|---|---|---|---|
| [Yapay zekâya yapıştırmadan önce kişisel bilgiyi gizleyin](https://osimsek86.github.io/evren-rehber-araclari/rehber/bilgi-gizleme.html) | Model asıl bilgiyi görmüyor. Cevabını sayfaya yapıştırınca bilgiler yerine geliyor. | [`gizle.html`](gizle.html) | [izle](https://youtu.be/oz935PYz7aU) |
| [LLM API için ara katman](https://osimsek86.github.io/evren-rehber-araclari/rehber/ara-katman.html) | İstekleri sıraya alıyor, canlı kullanıcıyı öne geçiriyor, model dolunca ya da yavaşlayınca yedeğe geçiyor, kişisel numaraları maskeliyor. | [`ara-katman`](ara-katman) | [izle](https://youtu.be/TnQS9Z9Hrs0) |
| [Türkçeden SQL'e](https://osimsek86.github.io/evren-rehber-araclari/rehber/turkce-sql.html) | Türkçe soruyu sorguya çeviriyor, salt okunur kapıdan geçirip çalıştırıyor, sonucu ikinci bir modelle denetliyor. | [`turkce-sql`](turkce-sql) | [izle](https://youtu.be/wEs4DfgCyg8) |
| [100 CR neye yeter](https://osimsek86.github.io/evren-rehber-araclari/rehber/kredi-rehberi.html) | Hangi işin kaç kredi tuttuğunu tabloda gösteriyor, sayfası da kendi işinizi hesaplıyor. | [`kredi-hesap.html`](kredi-hesap.html) | [izle](https://youtu.be/VToDHsg3iPc) |
| [Kod yazmadan yapılacak 10 iş](https://osimsek86.github.io/evren-rehber-araclari/rehber/on-is.html) | Yapıştırıp kullanacağınız hazır cümleleri veriyor, hangi modeli seçeceğinizi söylüyor. | [`cumleler.html`](cumleler.html) | [izle](https://youtu.be/CK11sCmo-UI) |
| [Soru yazma: “yapma” deyince neden yapıyor](https://osimsek86.github.io/evren-rehber-araclari/rehber/soru-yazma.html) | Soru denetleyici sayfası iki anlama gelen yasakları, binlik noktasını ve eksik bilgiyi gösteriyor, sorunuzun düzeltilmiş halini veriyor. | [`istem_kiyas.py`](istem_kiyas.py) | [izle](https://youtu.be/7phI8DTNyA8) |
| [Uzayan sohbetin bedeli](https://osimsek86.github.io/evren-rehber-araclari/rehber/uzayan-sohbet.html) | Sayfa sohbeti yenisine taşıyacak iki mesajı hazırlıyor, sıradaki mesajın kaç token götüreceğini de gösteriyor. | [`hafiza_olc.py`](hafiza_olc.py) | [izle](https://youtu.be/TLvUFH-qE5g) |
| [Eğitmeden metin sınıflandırma](https://osimsek86.github.io/evren-rehber-araclari/rehber/egitmeden.html) | Yorumu, şikâyeti, talebi doğru sınıfa ayırıyor. Kod bilmeyenler için sayfası, bilenler için betiği var. | [`sinifla.py`](sinifla.py) | [izle](https://youtu.be/U59AMSzf-Ig) |
| [Cevap doğru mu, uydurma mı](https://osimsek86.github.io/evren-rehber-araclari/rehber/dogru-mu.html) | Yapay zekânın cevabına ne zaman güvenebileceğinizi ve hangi modeli seçeceğinizi gösteriyor. | [`dogru-mu-sorular.csv`](dogru-mu-sorular.csv) | [izle](https://youtu.be/dXetaM7Ef9g) |
| [Sohbetten Word ve Excel dosyası almak](https://osimsek86.github.io/evren-rehber-araclari/rehber/word-excel.html) | Cevabı yapıştırıp düğmeye basıyorsunuz, başlıklar, listeler ve tablolar yerine oturmuş dosya iniyor. Metniniz bilgisayarınızda kalıyor. | [`word-yap.html`](word-yap.html) | [izle](https://youtu.be/Hb2pWWeDE9E) |
| [EVREN API hataları ve çözümleri](https://osimsek86.github.io/evren-rehber-araclari/rehber/api-hatalari.html) | Yazıyı tabloda buluyorsunuz, çözümü karşısında. Küçük bir betik de bağlantının nerede takıldığını gösteriyor. | [`evren-denetle.ps1`](evren-denetle.ps1) |  |
| [Excel'deki yüzlerce satırı yapay zekâdan geçirmek](https://osimsek86.github.io/evren-rehber-araclari/rehber/excel.html) | Her satıra aynı soruyu soruyor, cevapları dosyaya yazıyor. Yarıda kesilirse kaldığı yerden sürüyor. | [`toplu.py`](toplu.py) | [izle](https://youtu.be/WnYVHDGtpfU) |
| [Fatura, fiş ve formdan veri çıkarmak](https://osimsek86.github.io/evren-rehber-araclari/rehber/belgeden-veri.html) | Belgedeki bilgiyi alan alan çıkarıyor, toplamlar tutmazsa elle bakılsın diye işaretliyor. | [`belge_json.py`](belge_json.py) |  |
| [Kendi işinizden 40 soruyla model seçmek](https://osimsek86.github.io/evren-rehber-araclari/rehber/model-secmek.html) | Genel sıralamalara bakmak yerine kendi işinize uyan modeli bir akşamda bulmanızı sağlıyor. | [`kiyas.py`](kiyas.py) |  |
| [Uzun belgeye soru sormak](https://osimsek86.github.io/evren-rehber-araclari/rehber/uzun-belge.html) | Sözleşme ya da kılavuz gibi uzun metinlerde hangi yolun daha doğru ve ucuz olacağını gösteriyor. | [`uzun-belge`](uzun-belge) |  |
| [Videoya soru sormak](https://osimsek86.github.io/evren-rehber-araclari/rehber/videoya-soru.html) | Kayıtta hangi ana bakacağınızı gösteriyor. Tutanak yerine geçmiyor. | [`video_sor.py`](video_sor.py) |  |
| [Yapay zekâyı web sayfanıza anahtarı göstermeden bağlamak](https://osimsek86.github.io/evren-rehber-araclari/rehber/web-sayfasi.html) | Sitenize soru kutusu koyuyorsunuz. API anahtarınız sunucuda kalıyor, ziyaretçi göremiyor. | [`web-sohbet`](web-sohbet) | [izle](https://youtu.be/LgYQX8Ne7c0) |
| [Model dolunca yedeğe geçen küçük bir ajan](https://osimsek86.github.io/evren-rehber-araclari/rehber/arac-cagiran-ajan.html) | Hesap yapan, veri setlerinizi sayan, model dolunca yedeğe geçen bir yardımcı için başlangıç kodu. | [`ajan.py`](ajan.py) |  |

## Görüntü modelleri

| Rehber | Ne işe yarıyor | Dosya | Video |
|---|---|---|---|
| [Sıfırdan ilk proje: fotoğraftan modele](https://osimsek86.github.io/evren-rehber-araclari/rehber/ilk-proje.html) | Kod bilmeden ilk modelini eğitmek isteyenlere adımları ekrandaki düğmeleriyle gösteriyor. |  | [izle](https://youtu.be/hz8LXqd6WnE) |
| [Görüntü Eğitimi'nde ilk model](https://osimsek86.github.io/evren-rehber-araclari/rehber/goruntu-egitimi.html) | Eğitim penceresindeki seçimlerin ne anlama geldiğini, bizim eğitimlerin sırada ne kadar beklediğini ve kaç kredi tuttuğunu anlatıyor. |  |  |
| [Model eğitmek için kaç fotoğraf yeter](https://osimsek86.github.io/evren-rehber-araclari/rehber/kac-gorsel.html) | Yeni fotoğraf toplamaya değip değmeyeceğini üç küçük eğitimle görmenizi sağlıyor. | [`egri.py`](egri.py) |  |
| [Veri artırma ayarları: hangisini seçmeli](https://osimsek86.github.io/evren-rehber-araclari/rehber/veri-artirma.html) | Eğitim penceresindeki Kapalı, Hafif, Orta ve Agresif düğmelerinden hangisini seçeceğinizi gösteriyor. |  |  |
| [Hangi YOLO, hangi boyut](https://osimsek86.github.io/evren-rehber-araclari/rehber/yolo-secimi.html) | İlk modelini eğitecek birine hangi YOLO ailesiyle ve hangi boyla başlayacağını söylüyor. |  |  |
| [Eğitim sonuçlarını okumak](https://osimsek86.github.io/evren-rehber-araclari/rehber/egitim-sonuclari.html) | Eğitim bitince ekrana gelen mAP50, kesinlik ve duyarlılık sayılarının ne söylediğini örneklerle anlatıyor. |  |  |
| [Beyaz duvarı duman sanan model](https://osimsek86.github.io/evren-rehber-araclari/rehber/yanlis-alarm.html) | Kendi modelinizi boş fotoğraflarla sınamanızı ve alarm eşiğini buna göre seçmenizi sağlıyor. | [`yanlis_alarm.py`](yanlis_alarm.py) | [izle](https://youtu.be/_5HDEBI0MNA) |
| [Eğittiğiniz modeli kullanmak](https://osimsek86.github.io/evren-rehber-araclari/rehber/modeli-kullanmak.html) | Eğitim bitince modeli bir fotoğrafta nasıl deneyeceğinizi ve kendi programınıza nasıl bağlayacağınızı gösteriyor. |  |  |
| [Drone fotoğrafında koyun saymak](https://osimsek86.github.io/evren-rehber-araclari/rehber/nesne-sayma.html) | Fotoğrafta bir şey saydırmak için model eğitmeye gerek olup olmadığını anlamanızı sağlıyor. | [`say.py`](say.py) | [izle](https://youtu.be/BqFPVmXjNZw) |
| [Tıbbi görüntüyle EVREN'de başlamak](https://osimsek86.github.io/evren-rehber-araclari/rehber/tibbi-goruntu.html) | Hastaneden veri almadan nasıl başlanacağını anlatıyor, DICOM dosyasında temizlenecek kimlik alanlarının bir kısmını gösteriyor. Hazır bir teşhis aracı değil. |  |  |

## Veri seti hazırlamak

| Rehber | Ne işe yarıyor | Dosya | Video |
|---|---|---|---|
| [Etiketli veri setini EVREN'e aktarmak](https://osimsek86.github.io/evren-rehber-araclari/rehber/etiketli-veri-aktarma.html) | YOLO, COCO ya da sınıf klasörlü setinizi hangi ZIP düzeniyle yükleyeceğinizi, 30 GB sınırına takılınca ne yapacağınızı anlatıyor. |  |  |
| [EVREN'de otomatik etiketleme](https://osimsek86.github.io/evren-rehber-araclari/rehber/otomatik-etiketleme.html) | Etiketlemeye hangi yardımcıyla başlayacağınızı ve hangisinin kredi düştüğünü gösteriyor. |  |  |
| [Açık veri setini taşırken lisans ve atıf](https://osimsek86.github.io/evren-rehber-araclari/rehber/lisans-ve-atif.html) | Hazır bir seti paylaşmadan önce neye izin olduğunu ve atfın nasıl yazılacağını gösteriyor. Hukuki görüş değil. |  |  |

Rehberlerin tamamı [EVREN forumunda](https://evren.ssyz.org.tr/forum), okumak için e-Devlet ile giriş yapmanız gerekiyor. API anahtarları ortam değişkeninden okunuyor, hangi değişken olduğu rehberde yazıyor. Anahtarınızı dosyanın içine yazmayın.

[YouTube](https://www.youtube.com/@oguzhansimsek1841) · [X](https://x.com/BogachanUrla) · [Hugging Face](https://huggingface.co/adalberts) · [LinkedIn](https://www.linkedin.com/in/oguzhan-simsek-dev/)

Kişisel çalışma, EVREN'in resmî deposu değil. Lisans MIT.
