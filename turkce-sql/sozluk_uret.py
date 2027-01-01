import json
import sys
from pathlib import Path

CEKIRDEK = """
MST_KRT|Müşteri kartı. Her müşteriye bir satır.|MST_NO I PK müşteri numarası;MST_TIP T müşteri tipi: B bireysel, K kurumsal;AD_UNV T ad soyad ya da şirket unvanı [kişisel];VKN_TCKN T vergi ya da kimlik numarası [kişisel];IL_KD I -> IL_TNM.IL_KD müşterinin ili;SGM_KD I segment: 1 standart, 2 gümüş, 3 altın;KYT_TRH D kayıt tarihi;DRM_KD T durum: A aktif, P pasif, K kara listede;TMS_NO I -> PRS_KRT.PRS_NO müşteri temsilcisi, bireyselde boş
MST_ILT|Müşterinin telefon ve e-posta kayıtları.|ILT_NO I PK;MST_NO I -> MST_KRT.MST_NO;TIP_KD T tip: T telefon, E e-posta;DGR T numara ya da adres [kişisel];ANA_MI I ana iletişim kaydı mı: 1 evet, 0 hayır
MST_ADR|Müşteri adresleri.|ADR_NO I PK;MST_NO I -> MST_KRT.MST_NO;IL_KD I -> IL_TNM.IL_KD adresin ili;ILC_AD T ilçe adı;TIP_KD T tip: F fatura adresi, T tesisat adresi
IL_TNM|İl tanımları.|IL_KD I PK il kodu;IL_AD T il adı;BLG_KD I -> BLG_TNM.BLG_KD bağlı olduğu bölge
BLG_TNM|Bölge müdürlüğü tanımları.|BLG_KD I PK bölge kodu;BLG_AD T bölge adı
FRS_KRT|Satış fırsatları.|FRS_NO I PK;MST_NO I -> MST_KRT.MST_NO;ASM_KD I aşama: 10 yeni, 20 görüşme, 30 teklif verildi, 40 kazanıldı, 90 kaybedildi;TTR N beklenen tutar, TL;ACL_TRH D açılış tarihi;KPN_TRH D kapanış tarihi, açıksa boş;TMS_NO I -> PRS_KRT.PRS_NO satış temsilcisi
TKL_BSL|Teklif başlıkları. Bir fırsata birden çok teklif verilebilir.|TKL_NO I PK;FRS_NO I -> FRS_KRT.FRS_NO;TKL_TRH D teklif tarihi;GCR_TRH D geçerlilik sonu;TPL_TTR N iskonto öncesi toplam tutar, TL;ISK_ORN N iskonto oranı, yüzde;DRM_KD T durum: B bekliyor, O onaylandı, R reddedildi
SZL_ANA|Abonelik sözleşmeleri.|SZL_NO I PK sözleşme numarası;MST_NO I -> MST_KRT.MST_NO;TRF_KD T -> TRF_TNM.TRF_KD;BSL_TRH D başlangıç tarihi;BTS_TRH D bitiş tarihi, süresizse boş;DRM_KD I durum: 10 taslak, 20 yürürlükte, 30 askıda, 40 feshedildi;TMN_TTR N alınan güvence bedeli, TL
SZL_HRK|Sözleşme üzerinde yapılan işlemler.|HRK_NO I PK;SZL_NO I -> SZL_ANA.SZL_NO;HRK_TIP T işlem: Y yenileme, F fesih, D tarife değişikliği, A askıya alma;HRK_TRH D işlem tarihi;ACK T açıklama
TRF_TNM|Tarife tanımları.|TRF_KD T PK tarife kodu;TRF_AD T tarife adı;GRP_KD T abone grubu: M mesken, T ticarethane, S sanayi;BRM_FYT N birim fiyat, TL/kWh
TST_KRT|Tesisatlar. Sözleşmenin kullanım noktası.|TST_NO I PK tesisat numarası;SZL_NO I -> SZL_ANA.SZL_NO;ADR_NO I -> MST_ADR.ADR_NO;SYC_NO I -> SYC_KRT.SYC_NO;KRL_GUC N kurulu güç, kW
SYC_KRT|Sayaçlar.|SYC_NO I PK sayaç numarası;MRK_AD T marka;TKL_TRH D takılma tarihi;DRM_KD T durum: C çalışıyor, A arızalı, S söküldü
OKM_KYT|Aylık sayaç okumaları.|OKM_NO I PK;TST_NO I -> TST_KRT.TST_NO;DNM I dönem, YYYYAA;TKT N tüketim, kWh;OKM_TRH D okuma tarihi
FTR_BSL|Fatura başlıkları. Sözleşmeye her dönem bir fatura kesilir, iptal edilen fatura aynı dönem için yeniden kesilebilir.|FTR_NO I PK fatura numarası;SZL_NO I -> SZL_ANA.SZL_NO;DNM I dönem, YYYYAA;KSM_TRH D kesim tarihi;VAD_TRH D son ödeme tarihi;TTR_NET N KDV hariç tutar, TL;TTR_KDV N KDV tutarı, TL;DRM_KD I durum: 1 açık, 2 kapandı, 3 iptal edildi, 4 itirazlı
FTR_DTY|Fatura kalemleri.|FTR_NO I -> FTR_BSL.FTR_NO;SR_NO I satır sırası;KLM_KD T -> KLM_TNM.KLM_KD;TTR N kalem tutarı, KDV hariç, TL
KLM_TNM|Fatura kalemi tanımları.|KLM_KD T PK kalem kodu;KLM_AD T kalem adı
TAH_HRK|Tahsilatlar. Bir fatura birden çok parçada ödenebilir.|TAH_NO I PK;FTR_NO I -> FTR_BSL.FTR_NO;TAH_TRH D ödeme tarihi;TTR N ödenen tutar, TL;KNL_KD T ödeme kanalı: B banka, K kredi kartı, V vezne, O otomatik ödeme;IPT_MI I iptal edildi mi: 1 evet, 0 hayır
SRV_TLP|Servis talepleri, arıza ve şikâyet kayıtları.|TLP_NO I PK talep numarası;MST_NO I -> MST_KRT.MST_NO;KTG_KD I -> KTG_TNM.KTG_KD;ONC_KD I öncelik: 1 acil, 2 yüksek, 3 normal, 4 düşük;ACL_TRH D açılış tarihi;KPN_TRH D kapanış tarihi, açıksa boş;DRM_KD I durum: 10 açık, 20 atandı, 30 beklemede, 40 çözüldü, 50 kapatıldı;EKP_NO I -> EKP_TNM.EKP_NO atanan ekip, atanmadıysa boş;KNL_KD T geliş kanalı: C çağrı merkezi, W web, M mobil uygulama
KTG_TNM|Servis talebi kategorileri, iki kademeli.|KTG_KD I PK;KTG_AD T kategori adı;UST_KD I -> KTG_TNM.KTG_KD üst kategori, en üstteyse boş
EKP_TNM|Saha ve destek ekipleri.|EKP_NO I PK;EKP_AD T ekip adı;BLG_KD I -> BLG_TNM.BLG_KD
ISE_KRT|Servis talebi için açılan iş emirleri.|ISE_NO I PK iş emri numarası;TLP_NO I -> SRV_TLP.TLP_NO;EKP_NO I -> EKP_TNM.EKP_NO işi yapan ekip;PLN_TRH D planlanan tarih;BTS_TRH D tamamlanma tarihi, bitmediyse boş;DRM_KD T durum: P planlandı, T tamamlandı, I iptal;SRE_DK I sahada geçen süre, dakika
PRS_KRT|Personel kartı.|PRS_NO I PK;AD_SYD T ad soyad [kişisel];EKP_NO I -> EKP_TNM.EKP_NO;UNV_AD T unvan;GRS_TRH D işe giriş;AYR_TRH D işten ayrılış, çalışıyorsa boş
MLZ_KRT|Malzeme kartı.|MLZ_NO I PK;MLZ_AD T malzeme adı;BRM_AD T ölçü birimi;BRM_MLY N birim maliyet, TL
ISE_MLZ|İş emrinde kullanılan malzemeler.|ISE_NO I -> ISE_KRT.ISE_NO;MLZ_NO I -> MLZ_KRT.MLZ_NO;MKT N miktar
MMN_ANK|Kapanan servis talebinden sonra yapılan memnuniyet anketi.|ANK_NO I PK;TLP_NO I -> SRV_TLP.TLP_NO;PUAN I puan, 1 en kötü 5 en iyi;ANK_TRH D anket tarihi
KMP_TNM|Kampanyalar.|KMP_NO I PK;KMP_AD T kampanya adı;BSL_TRH D başlangıç;BTS_TRH D bitiş;ISK_ORN N indirim oranı, yüzde
KMP_KTL|Kampanyaya katılan sözleşmeler.|KMP_NO I -> KMP_TNM.KMP_NO;SZL_NO I -> SZL_ANA.SZL_NO;KTL_TRH D katılım tarihi
"""

BENZER = """
FTR_BSL_ARS|Arşiv fatura başlıkları, 2024 ve öncesi.|FTR_NO I PK;SZL_NO I;DNM I dönem;TTR_NET N tutar;ARS_TRH D arşive alınma tarihi
TAH_HRK_ARS|Arşiv tahsilatlar, 2024 ve öncesi.|TAH_NO I PK;FTR_NO I;TAH_TRH D ödeme tarihi;TTR N tutar
TMP_FTR_AKT|Fatura aktarımında kullanılan geçici tablo.|STR_NO I PK;FTR_NO I;TTR N tutar;HTA_ACK T hata açıklaması;AKT_TRH D aktarım tarihi
RPR_AYL_TAH|Gece üretilen aylık tahsilat raporu, yönetim özeti.|DNM I dönem;BLG_KD I bölge;HDF_TTR N hedef;GRC_TTR N gerçekleşen;URT_TRH D üretim tarihi
RPR_MST_OZT|Müşteri başına haftalık özet, rapor için.|MST_NO I;BORC N borç özeti;ALC N alacak özeti;OZT_TRH D özet tarihi
MST_KRT_YDK|Müşteri kartı yedeği, göç öncesi.|MST_NO I PK;AD_UNV T ad ya da unvan [kişisel];IL_AD T il;YDK_TRH D yedek tarihi
MST_RSK|Müşteri risk puanları, dış kaynaktan.|MST_NO I;RSK_PN I risk puanı;KYN_AD T kaynak;GNC_TRH D güncelleme tarihi
MST_IZN|Müşterinin ileti izinleri.|IZN_NO I PK;MST_NO I;KNL_KD T kanal;IZN_VR I izin var mı;IZN_TRH D izin tarihi
MST_BLD|Müşteriye giden bildirimler.|BLD_NO I PK;MST_NO I;BLD_TIP T bildirim türü;GND_TRH D gönderim tarihi;OKN_TRH D okunma tarihi
SZL_EKI|Sözleşme ek belgeleri.|EK_NO I PK;SZL_NO I;BLG_AD T belge adı;YKL_TRH D yükleme tarihi
SZL_TSL|Sözleşme taslak sürümleri.|TSL_NO I PK;SZL_NO I;SRM_NO I sürüm;DGS_TRH D değişiklik tarihi
TKL_STR|Teklif satırları.|TKL_NO I;SR_NO I sıra;HZM_AD T hizmet adı;MKT N miktar;BRM_FYT N birim fiyat
FRS_RKP|Fırsattaki rakip firmalar.|FRS_NO I;RKP_AD T rakip adı;RKP_FYT N tahmini fiyat
SRV_NOT|Servis talebine yazılan notlar.|NOT_NO I PK;TLP_NO I;NOT_MTN T not metni;YZN_NO I yazan personel;NOT_TRH D tarih
SRV_SLA|Öncelik ve kategoriye göre hedef çözüm süreleri.|KTG_KD I kategori;ONC_KD I öncelik;HDF_ST I hedef saat
SRV_TLP_ARS|Arşiv servis talepleri, 2024 ve öncesi.|TLP_NO I PK;MST_NO I;ACL_TRH D açılış;KPN_TRH D kapanış
CGR_KYT|Çağrı merkezi arama kayıtları.|CGR_NO I PK;MST_NO I;CGR_TRH D arama tarihi;SRE_SN I süre, saniye;TMS_NO I temsilci;SNC_KD T sonuç
CGR_KYR|Çağrı kuyruk istatistikleri.|KYR_AD T kuyruk;SAAT D saat dilimi;BKL_SN N ortalama bekleme;KCN_AD I kaçan arama
CGR_SSK|Çağrı ses kaydı dosyaları.|CGR_NO I;DSY_YL T dosya yolu;BYT I boyut
EKP_VRD|Ekip vardiya planı.|VRD_NO I PK;EKP_NO I;VRD_TRH D tarih;BSL_ST T başlangıç saati;BTS_ST T bitiş saati
EKP_ARC|Ekibe zimmetli araçlar.|ARC_NO I PK;EKP_NO I;PLK T plaka;ZMT_TRH D zimmet tarihi
SYC_KLB|Sayaç kalibrasyon kayıtları.|KLB_NO I PK;SYC_NO I;KLB_TRH D tarih;SPM_ORN N sapma oranı
SYC_DPO|Depodaki sayaçlar.|SYC_NO I;DPO_NO I depo;GRS_TRH D giriş tarihi
OKM_HTA|Hatalı okuma kayıtları.|HTA_NO I PK;TST_NO I;DNM I dönem;HTA_KD T hata kodu
OKM_TMN|Okunamayan sayaçlar için tahmini tüketim.|TST_NO I;DNM I dönem;TMN_TKT N tahmini tüketim
MLZ_STK|Depo stok durumu.|MLZ_NO I;DPO_NO I;MKT N miktar;SYM_TRH D sayım tarihi
MLZ_HRK|Stok hareketleri.|HRK_NO I PK;MLZ_NO I;DPO_NO I;HRK_TIP T giriş ya da çıkış;MKT N miktar;HRK_TRH D tarih
DPO_TNM|Depo tanımları.|DPO_NO I PK;DPO_AD T depo adı;IL_KD I il
SAT_SPR|Satın alma siparişleri.|SPR_NO I PK;TDR_NO I tedarikçi;SPR_TRH D tarih;TPL_TTR N toplam;DRM_KD T durum
SAT_SPR_STR|Satın alma sipariş satırları.|SPR_NO I;SR_NO I;MLZ_NO I;MKT N miktar;BRM_FYT N birim fiyat
SAT_IRS|Tedarikçi irsaliyeleri.|IRS_NO I PK;SPR_NO I;IRS_TRH D tarih
SAT_FTR|Tedarikçiden gelen faturalar.|FTR_NO I PK;TDR_NO I;FTR_TRH D tarih;TTR N tutar;ODM_TRH D ödeme tarihi
TDR_KRT|Tedarikçi kartı.|TDR_NO I PK;TDR_AD T tedarikçi adı;IL_KD I il;VKN T vergi no [kişisel]
TDR_SZL|Tedarikçi sözleşmeleri.|SZL_NO I PK;TDR_NO I;BSL_TRH D başlangıç;BTS_TRH D bitiş;TTR N tutar
IKB_IZN|Personel izinleri.|IZN_NO I PK;PRS_NO I;BSL_TRH D başlangıç;BTS_TRH D bitiş;IZN_TIP T izin türü
IKB_BRD|Bordro özetleri.|PRS_NO I;DNM I dönem;BRT N brüt [kişisel];NET N net [kişisel]
IKB_EGT|Personel eğitimleri.|EGT_NO I PK;PRS_NO I;EGT_AD T eğitim adı;EGT_TRH D tarih;PUAN I puan
IKB_PRF|Yıllık performans notları.|PRS_NO I;YIL I;PUAN N puan
IKB_BSV|İş başvuruları.|BSV_NO I PK;AD_SYD T ad soyad [kişisel];BSV_TRH D tarih;DRM_KD T durum
MUH_HSP|Hesap planı.|HSP_KD T PK;HSP_AD T hesap adı;HSP_TIP T tip
MUH_YVM|Yevmiye fişleri.|FIS_NO I PK;FIS_TRH D tarih;ACK T açıklama
MUH_YVM_STR|Yevmiye fiş satırları.|FIS_NO I;SR_NO I;HSP_KD T hesap;BRC N borç;ALC N alacak
MUH_BTC|Yıllık bütçe kalemleri.|YIL I;HSP_KD T hesap;BTC_TTR N bütçe
MUH_KSA|Kasa hareketleri.|HRK_NO I PK;HRK_TRH D tarih;TTR N tutar;ACK T açıklama
BNK_HSP|Şirketin banka hesapları.|HSP_NO I PK;BNK_AD T banka;IBAN T hesap numarası [kişisel];BKY N bakiye
BNK_HRK|Banka hesap hareketleri.|HRK_NO I PK;HSP_NO I;HRK_TRH D tarih;TTR N tutar
BNK_MTB|Banka tahsilat mutabakatı.|MTB_NO I PK;BNK_AD T banka;MTB_TRH D tarih;BNK_TTR N banka tutarı;SST_TTR N sistem tutarı
FLO_ARC|Filo araçları.|ARC_NO I PK;PLK T plaka;MRK_AD T marka;MDL_YIL I model yılı
FLO_YKT|Araç yakıt alımları.|YKT_NO I PK;ARC_NO I;ALM_TRH D tarih;LTR N litre;TTR N tutar
FLO_BKM|Araç bakımları.|BKM_NO I PK;ARC_NO I;BKM_TRH D tarih;TTR N tutar
TRF_GCM|Tarife fiyat geçmişi.|TRF_KD T;GCR_TRH D geçerlilik başlangıcı;BRM_FYT N fiyat
TRF_BLG|Tarifenin geçerli olduğu bölgeler.|TRF_KD T;BLG_KD I bölge
HKK_DVA|Davalar ve icra dosyaları.|DVA_NO I PK;MST_NO I;ACL_TRH D açılış;TTR N tutar;DRM_KD T durum
HKK_AVK|Anlaşmalı avukatlar.|AVK_NO I PK;AD_SYD T ad soyad [kişisel];IL_KD I il
ODM_PLN|Borç yapılandırma ödeme planları.|PLN_NO I PK;MST_NO I;TKS_SY I taksit sayısı;TPL_TTR N toplam;ONY_TRH D onay tarihi
ODM_TKS|Yapılandırma taksitleri.|PLN_NO I;TKS_NO I;VAD_TRH D vade;TTR N tutar;ODN_MI I ödendi mi
ODM_TLM|Otomatik ödeme talimatları.|TLM_NO I PK;MST_NO I;BNK_AD T banka;BSL_TRH D başlangıç;IPT_TRH D iptal tarihi
KSN_KYT|Borçtan kesme ve açma işlemleri.|KSN_NO I PK;TST_NO I;KSM_TRH D kesme tarihi;ACM_TRH D açma tarihi
SBK_ARZ|Şebeke arızaları, planlı ve plansız kesintiler.|ARZ_NO I PK;BLG_KD I bölge;BSL_TRH D başlangıç;BTS_TRH D bitiş;ETK_ABN I etkilenen abone
SBK_TRF|Trafo merkezleri.|TRF_NO I PK;TRF_AD T ad;IL_KD I il;GUC N güç
SBK_HAT|Dağıtım hatları.|HAT_NO I PK;TRF_NO I trafo;UZN_KM N uzunluk
WEB_KLN|Web sitesi kullanıcıları.|KLN_NO I PK;MST_NO I;SON_GRS D son giriş
WEB_LOG|Web sitesi sayfa görüntülemeleri.|LOG_NO I PK;KLN_NO I;SYF T sayfa;ZMN D zaman
MBL_CHZ|Mobil uygulama cihazları.|CHZ_NO I PK;MST_NO I;PLT T platform;KYT_TRH D kayıt
SST_KLN|Sistem kullanıcıları.|KLN_AD T PK;PRS_NO I;ROL_KD T rol
SST_YTK|Rol yetkileri.|ROL_KD T;EKR_AD T ekran;YTK T yetki
SST_PRM|Sistem parametreleri.|PRM_AD T PK;DGR T değer
SST_LOG|Uygulama hata kayıtları.|LOG_NO I PK;ZMN D zaman;MSJ T mesaj
ONY_AKS|Onay akışı adımları.|AKS_NO I PK;BLG_TIP T belge türü;BLG_NO I belge no;ONY_NO I onaylayan;ONY_TRH D tarih
DOK_ARS|Taranmış evrak arşivi.|DOK_NO I PK;MST_NO I;DOK_TIP T tür;TRM_TRH D tarama tarihi
IST_BLG|İstatistik kurumuna giden bölge verileri.|YIL I;BLG_KD I bölge;ABN_SY I abone sayısı;TKT N tüketim
KMP_HDF|Kampanya hedef kitle listeleri.|KMP_NO I;MST_NO I;GND_TRH D gönderim tarihi
"""

TIP = {"I": "INTEGER", "N": "REAL", "T": "TEXT", "D": "TEXT"}


def coz(metin, cekirdek):
    cikti = []
    for satir in metin.strip().splitlines():
        ad, tanim, kolonlar = satir.split("|")
        k = []
        for parca in kolonlar.split(";"):
            s = parca.split(" ")
            isim, tip, kalan = s[0], s[1], s[2:]
            pk = bool(kalan) and kalan[0] == "PK"
            kalan = kalan[1:] if pk else kalan
            bag = None
            if kalan and kalan[0] == "->":
                bag, kalan = kalan[1], kalan[2:]
            aciklama = " ".join(kalan)
            kisisel = "[kişisel]" in aciklama
            k.append({"ad": isim, "tip": TIP[tip], "tarih": tip == "D", "pk": pk, "bag": bag,
                      "aciklama": aciklama.replace("[kişisel]", "").strip(), "kisisel": kisisel})
        cikti.append({"ad": ad, "aciklama": tanim, "cekirdek": cekirdek, "kolonlar": k})
    return cikti


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    s = coz(CEKIRDEK, True) + coz(BENZER, False)
    adlar = {t["ad"] for t in s}
    for t in s:
        for k in t["kolonlar"]:
            assert not k["bag"] or k["bag"].split(".")[0] in adlar, (t["ad"], k["ad"])
    assert len(adlar) == len(s)
    Path("sozluk.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8",
                                   newline="\n")
    print(len(s), "tablo", sum(len(t["kolonlar"]) for t in s), "kolon,",
          sum(t["cekirdek"] for t in s), "çekirdek")
