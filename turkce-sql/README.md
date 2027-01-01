# Türkçeden SQL'e

Türkçe soruyu EVREN'deki dil modeline SQL sorgusu olarak yazdırıyor, sorguyu salt okunur bir kapıdan geçirip çalıştırıyor, sonucu ikinci bir modelle karşılaştırıyor. Yanında 99 tabloluk örnek bir şirket veritabanı ve cevabı belli 120 soru var.

## Çalıştırmak

Python 3.11 ya da üstü yeterli. Anahtarı EVREN'de "API Anahtarları" sayfasından, "LLM Çıkarım" sınıfıyla alın.

```powershell
pip install requests
$env:EVREN_LLM_KEY = "anahtarınız"
python veri_uret.py
python turkce_sql.py "Kasım 2026 döneminin tahsilat oranı yüzde kaç?"
```

Sonuna `--dusun` eklerseniz ikinci model düşünerek cevaplıyor, `--tek` yalnız bir modele soruyor, `--tablo-sec` şemanın tamamı yerine seçilmiş tabloları gönderiyor.

`veri_uret.py` her çalıştırmada aynı veritabanını üretiyor (`kurum.db`, 21 MB). Kayıtların hepsi üretilmiş, gerçek bir kurumla ilgisi yok.

## Dosyalar

| Dosya | Ne işe yarıyor |
|---|---|
| `turkce_sql.py` | Aracın kendisi: istem, kapı, onarma, iki modelle denetim |
| `sozluk.json` | Veri sözlüğü: tabloların, kolonların açıklaması, ilişkiler, kişisel kolonlar |
| `kurallar.txt` | Kurumun iş kuralları, her satırda bir kural |
| `ornekler.txt` | Onaylı soru ve sorgu çiftleri, soruya en yakın üçü modele gösteriliyor |
| `sorular.txt` | 120 soru ve doğru sorguları |
| `yeni-sorular.txt` | 40 soru daha, kurallar ve örnekler bunlara bakılmadan yazıldı |
| `olc.py` | Modelleri bu sorularla ölçüyor, yarıda kalırsa kaldığı yerden sürüyor |
| `secim_olc.py` | Büyük şemada tablo seçimini ölçüyor |
| `test_turkce_sql.py` | Kapının ve karşılaştırmanın testleri (`pip install pytest`) |
| `sozluk_uret.py`, `veri_uret.py` | Örnek sözlüğü ve veritabanını üretiyor |

## Ölçmek

```powershell
python olc.py --ayar ornek --model deepseek-v4.1-flash
python olc.py --ayar onarma --model deepseek-v4.1-flash
python olc.py --ayar ornek --model deepseek-v4.1-flash --sorular yeni-sorular.txt --cikti yeni.jsonl
```

`--ayar` modele ne verildiğini seçiyor: `adlar`, `sozluk`, `kural`, `deger`, `ornek`. `onarma` bir önceki adımın hatalı ve boş çıkan sorgularını düzelttiriyor.

## Kendi veritabanınız

1. `sozluk.json` dosyasını kendi tablolarınızla doldurun. Açıklamalar Oracle'da `ALL_TAB_COMMENTS` ve `ALL_COL_COMMENTS`, PostgreSQL'de `col_description` ile okunuyor. Kişisel kolonlara `"kisisel": true` yazın.
2. `kurallar.txt` ve `ornekler.txt` dosyalarını kurumunuza göre yazın.
3. Örnek veri 31 Aralık 2026'da bitiyor, `turkce_sql.py` içindeki `BUGUN` o yüzden sabit. Kendi verinizde oraya `date.today().isoformat()` yazın, `YONERGE` metnindeki SQLite sözünü de veritabanınızla değiştirin.
4. `SaltOkunur` sınıfı SQLite için. SQLite `NATURAL` ve `USING` ile eşlenen kolonu yetki denetimine sormuyor, o yüzden bu iki sözcük geçen sorgu çalıştırılmıyor. Başka veritabanında aynı işi yalnız okuma yetkili ayrı bir kullanıcı, kolon yetkileri ve sorgu süresi sınırı yapmalı.
5. `sorular.txt` içine kendi işinizden 30-40 soru ve doğru sorgusunu yazıp `python olc.py --ayar ornek` ile ölçün.

Ölçümün sonuçları [karşılaştırma sayfasında](https://osimsek86.github.io/evren-rehber-araclari/sql-karsilastirma.html), anlatımı [rehberde](https://osimsek86.github.io/evren-rehber-araclari/rehber/turkce-sql.html).
