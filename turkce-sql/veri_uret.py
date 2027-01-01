import json
import random
import sqlite3
import sys
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path

R = random.Random(20261231)
BUGUN = date(2026, 12, 31)
DONEMLER = [y * 100 + a for y in (2025, 2026) for a in range(1, 13)]
BOLGELER = {10: "Marmara", 20: "Ege", 30: "İç Anadolu", 40: "Akdeniz", 50: "Karadeniz",
            60: "Doğu Anadolu", 70: "Güneydoğu Anadolu"}
ILLER = [(34, "İstanbul", 10, 22), (16, "Bursa", 10, 6), (41, "Kocaeli", 10, 4),
         (10, "Balıkesir", 10, 3), (35, "İzmir", 20, 9), (45, "Manisa", 20, 3),
         (9, "Aydın", 20, 3), (20, "Denizli", 20, 2), (6, "Ankara", 30, 10),
         (42, "Konya", 30, 4), (38, "Kayseri", 30, 3), (26, "Eskişehir", 30, 3),
         (7, "Antalya", 40, 6), (1, "Adana", 40, 4), (33, "Mersin", 40, 3),
         (55, "Samsun", 50, 3), (61, "Trabzon", 50, 2), (25, "Erzurum", 60, 2),
         (65, "Van", 60, 1), (27, "Gaziantep", 70, 4), (21, "Diyarbakır", 70, 2),
         (63, "Şanlıurfa", 70, 2)]
BOLGESI = {i: b for i, _, b, _ in ILLER}
TARIFELER = [("M1", "Mesken Tek Zamanlı", "M", 2.07), ("M2", "Mesken Üç Zamanlı", "M", 2.31),
             ("M3", "Mesken Yeşil", "M", 2.64), ("T1", "Ticarethane Tek Zamanlı", "T", 3.42),
             ("T2", "Ticarethane Üç Zamanlı", "T", 3.65), ("T3", "Ticarethane Yeşil", "T", 3.98),
             ("S1", "Sanayi Orta Gerilim", "S", 2.88), ("S2", "Sanayi Alçak Gerilim", "S", 3.11)]
FIYAT = {k: f for k, _, _, f in TARIFELER}
GRUP = {k: g for k, _, g, _ in TARIFELER}
KATEGORILER = [(1, "Arıza", None), (2, "Fatura", None), (3, "Sayaç", None),
               (4, "Abonelik", None), (5, "Bilgi", None), (11, "Elektrik kesintisi", 1),
               (12, "Voltaj dalgalanması", 1), (13, "Hat kopması", 1), (14, "Pano arızası", 1),
               (21, "Yüksek fatura itirazı", 2), (22, "Faturaya ulaşamama", 2),
               (23, "Ödeme yansımadı", 2), (24, "İade talebi", 2), (31, "Sayaç arızası", 3),
               (32, "Sayaç değişimi", 3), (33, "Hatalı okuma", 3), (41, "Yeni abonelik", 4),
               (42, "Abonelik iptali", 4), (43, "Tarife değişikliği", 4),
               (44, "Ad değişikliği", 4), (51, "Kesinti bilgisi", 5), (52, "Başvuru durumu", 5)]
KATEGORI_AGIRLIK = {11: 20, 12: 8, 13: 3, 14: 5, 21: 14, 22: 5, 23: 6, 24: 3, 31: 7, 32: 5,
                    33: 5, 41: 6, 42: 3, 43: 4, 44: 1, 51: 7, 52: 4}
KALEMLER = [("ENJ", "Enerji bedeli"), ("DGT", "Dağıtım bedeli"), ("TKV", "Tüketim vergisi"),
            ("SBT", "Sabit hizmet bedeli"), ("GCK", "Gecikme zammı"),
            ("KMP", "Kampanya indirimi")]
MALZEMELER = [("Sigorta 25 A", "adet", 48), ("Sigorta 40 A", "adet", 62),
              ("Kompakt şalter", "adet", 940), ("Kaçak akım rölesi", "adet", 610),
              ("NYY kablo 4x16", "metre", 185), ("NYY kablo 4x10", "metre", 128),
              ("Kablo pabucu", "adet", 14), ("Klemens", "adet", 9), ("Pano kilidi", "adet", 75),
              ("Tek fazlı sayaç", "adet", 720), ("Üç fazlı sayaç", "adet", 1480),
              ("Akım trafosu", "adet", 1950), ("Mühür teli", "metre", 3), ("İzole bant", "adet", 22),
              ("Direk kelepçesi", "adet", 96), ("Havai hat iletkeni", "metre", 54),
              ("İzolatör", "adet", 138), ("Topraklama çubuğu", "adet", 265),
              ("Haberleşme modülü", "adet", 830), ("Pano gövdesi", "adet", 2350)]
KAMPANYALAR = [("Yeşil Enerji Geçişi", "2025-03-01", "2025-06-30", 8),
               ("Otomatik Ödeme İndirimi", "2025-09-01", "2026-02-28", 3),
               ("Esnaf Destek", "2025-11-01", "2026-04-30", 10),
               ("Yaz Tarifesi", "2026-06-01", "2026-08-31", 5),
               ("Sadık Abone", "2026-09-01", "2027-02-28", 6),
               ("Kış Hazırlığı", "2026-11-01", "2027-01-31", 7)]
CANLI_TIP = {"INTEGER": "INTEGER", "REAL": "REAL", "TEXT": "TEXT"}


def sec(agirlik):
    return R.choices(list(agirlik), list(agirlik.values()))[0]


def arada(a, b):
    return a + timedelta(days=R.randint(0, max(0, (b - a).days)))


def iso(t):
    return t.isoformat() if t else None


def ay_basi(d):
    return date(d // 100, d % 100, 1)


def ay_sonu(d):
    return date(d // 100, d % 100, monthrange(d // 100, d % 100)[1])


class Kayit(dict):
    def ekle(self, tablo, *satir):
        self.setdefault(tablo, []).append(satir)


def tanimlar(k):
    for kod, ad in BOLGELER.items():
        k.ekle("BLG_TNM", kod, ad)
    for kod, ad, bolge, _ in ILLER:
        k.ekle("IL_TNM", kod, ad, bolge)
    for t in TARIFELER:
        k.ekle("TRF_TNM", *t)
    for kod, ad, ust in KATEGORILER:
        k.ekle("KTG_TNM", kod, ad, ust)
    for kl in KALEMLER:
        k.ekle("KLM_TNM", *kl)
    for i, (ad, birim, fiyat) in enumerate(MALZEMELER, 1):
        k.ekle("MLZ_KRT", i, ad, birim, float(fiyat))
    for i, (ad, b, s, o) in enumerate(KAMPANYALAR, 1):
        k.ekle("KMP_TNM", i, ad, b, s, float(o))
    ekipler, no = {}, 100
    for b, ad in BOLGELER.items():
        for tur in ("Saha 1", "Saha 2", "Arıza", "Destek"):
            no += 1
            k.ekle("EKP_TNM", no, ad + " " + tur, b)
            ekipler.setdefault(b, []).append(no)
    temsilciler = []
    for i in range(1, 181):
        unvan = sec({"Saha Teknisyeni": 50, "Çağrı Uzmanı": 22, "Müşteri Temsilcisi": 20,
                     "Ekip Lideri": 8})
        giris = arada(date(2014, 1, 1), date(2026, 9, 30))
        ayrilis = arada(giris + timedelta(days=90), BUGUN) if R.random() < 0.12 and \
            giris < date(2026, 6, 1) else None
        ekip = R.choice(ekipler[sec({b: 1 for b in BOLGELER})])
        k.ekle("PRS_KRT", 5000 + i, "Örnek Personel %03d" % i, ekip, unvan, iso(giris), iso(ayrilis))
        if unvan == "Müşteri Temsilcisi" and not ayrilis:
            temsilciler.append(5000 + i)
    return ekipler, temsilciler


def musteriler(k, temsilciler, adet=2600):
    cikti, adres = [], 0
    il_agirlik = {i: a for i, _, _, a in ILLER}
    for i in range(1, adet + 1):
        no, tip = 20000 + i, "K" if R.random() < 0.19 else "B"
        il = sec(il_agirlik)
        segment = sec({1: 40, 2: 35, 3: 25} if tip == "K" else {1: 70, 2: 22, 3: 8})
        kayit = arada(date(2019, 1, 1), date(2026, 11, 30))
        durum = sec({"A": 90, "P": 8, "K": 2})
        ad = ("Örnek Kurum %04d A.Ş." if tip == "K" else "Örnek Kişi %04d") % i
        tms = R.choice(temsilciler) if tip == "K" else None
        k.ekle("MST_KRT", no, tip, ad, "%011d" % i if tip == "B" else "%010d" % i, il, segment,
               iso(kayit), durum, tms)
        for s in range(sec({1: 45, 2: 40, 3: 15})):
            t = "T" if s != 1 else "E"
            k.ekle("MST_ILT", len(k.get("MST_ILT", [])) + 1, no, t,
                   "ornek%04d@example.com" % i if t == "E" else "0000 %03d %02d %02d" % (i % 1000, s, i % 97),
                   int(s == 0))
        adres += 1
        k.ekle("MST_ADR", adres, no, il, "Merkez", "F")
        cikti.append({"no": no, "tip": tip, "il": il, "sgm": segment, "kayit": kayit})
    return cikti


def sozlesmeler(k, mst):
    cikti, sayac, tesisat, adres = [], 0, 0, len(k["MST_ADR"])
    il_agirlik = {i: a for i, _, _, a in ILLER}
    for m in mst:
        for _ in range(sec({0: 7, 1: 70, 2: 17, 3: 6})):
            no = 300000 + len(cikti) + 1
            if m["tip"] == "B":
                trf = sec({"M1": 62, "M2": 21, "M3": 12, "T1": 5})
            else:
                trf = sec({"T1": 38, "T2": 20, "T3": 9, "S1": 18, "S2": 15})
            bas = arada(m["kayit"], date(2026, 12, 15))
            drm = sec({10: 3, 20: 80, 30: 4, 40: 13})
            if drm == 10:
                bas = arada(date(2026, 11, 15), date(2027, 1, 31))
            if drm == 40 and bas > date(2026, 9, 30):
                drm = 20
            bit = None
            if drm == 40:
                bit = arada(max(bas + timedelta(days=60), date(2025, 2, 1)), date(2026, 12, 20))
            elif drm != 10 and R.random() < 0.55:
                bit = arada(date(2027, 1, 2), date(2028, 12, 31))
            guv = round(R.uniform(250, 900) * {"M": 1, "T": 4, "S": 15}[GRUP[trf]], 2)
            k.ekle("SZL_ANA", no, m["no"], trf, iso(bas), iso(bit), drm, guv)
            s = {"no": no, "mst": m, "trf": trf, "bas": bas, "bit": bit, "drm": drm, "tst": []}
            for _ in range(0 if drm == 10 else sec({1: 95, 2: 5})):
                sayac += 1
                tesisat += 1
                adres += 1
                il = m["il"] if R.random() < 0.93 else sec(il_agirlik)
                k.ekle("MST_ADR", adres, m["no"], il, "Merkez", "T")
                k.ekle("SYC_KRT", 700000 + sayac, sec({"Marka A": 45, "Marka B": 35, "Marka C": 20}),
                       iso(max(bas, arada(date(2016, 1, 1), date(2026, 6, 30)))),
                       sec({"C": 95, "A": 3, "S": 2}))
                guc = round({"M": R.uniform(4, 12), "T": R.uniform(9, 60),
                             "S": R.uniform(80, 900)}[GRUP[trf]], 1)
                k.ekle("TST_KRT", 400000 + tesisat, no, adres, 700000 + sayac, guc)
                s["tst"].append((400000 + tesisat, guc))
            cikti.append(s)
    hareket = 0
    for s in cikti:
        olay = []
        if s["drm"] == 40:
            olay.append(("F", s["bit"], "Fesih"))
        if s["drm"] == 30:
            olay.append(("A", arada(max(s["bas"], date(2026, 3, 1)), BUGUN), "Askıya alma"))
        if s["drm"] in (20, 30) and s["bas"] < date(2026, 6, 1):
            if R.random() < 0.10:
                olay.append(("D", arada(max(s["bas"], date(2025, 1, 1)), BUGUN), "Tarife değişikliği"))
            if s["bit"] and R.random() < 0.35:
                olay.append(("Y", arada(max(s["bas"], date(2025, 1, 1)), BUGUN), "Yenileme"))
        for tip, tarih, ack in olay:
            hareket += 1
            k.ekle("SZL_HRK", hareket, s["no"], tip, iso(tarih), ack)
    return cikti


def kampanyalar(k, szl):
    katilan = {}
    for i, (_, b, s, oran) in enumerate(KAMPANYALAR, 1):
        bas, bit = date.fromisoformat(b), min(date.fromisoformat(s), BUGUN)
        uygun = [x for x in szl if x["drm"] in (20, 30) and x["bas"] < bit]
        if i == 3:
            uygun = [x for x in uygun if GRUP[x["trf"]] == "T"]
        for x in R.sample(uygun, [140, 210, 90, 120, 160, 75][i - 1]):
            tarih = arada(max(bas, x["bas"]), bit)
            k.ekle("KMP_KTL", i, x["no"], iso(tarih))
            katilan.setdefault(x["no"], []).append((tarih, date.fromisoformat(s), oran))
    return katilan


def faturalar(k, szl, katilan):
    mevsim = {1: 1.25, 2: 1.18, 3: 1.05, 4: .92, 5: .88, 6: 1.02, 7: 1.24, 8: 1.27, 9: 1.03, 10: .93,
              11: 1.04, 12: 1.2}
    okuma, fatura, tahsil = 0, 1000000, 0
    for s in szl:
        if s["drm"] == 10:
            continue
        taban = {"M": 21, "T": 46, "S": 118}[GRUP[s["trf"]]] * R.lognormvariate(0, .35)
        for d in DONEMLER:
            if ay_sonu(d) < s["bas"] or (s["drm"] == 40 and ay_basi(d) > s["bit"]):
                continue
            toplam = 0
            for tst, guc in s["tst"]:
                okuma += 1
                kwh = round(taban * guc * mevsim[d % 100] * (1.04 if d > 202600 else 1)
                            * R.lognormvariate(0, .16), 1)
                toplam += kwh
                k.ekle("OKM_KYT", okuma, tst, d, kwh, iso(ay_basi(d) + timedelta(days=R.randint(14, 18))))
            kesim = ay_basi(d) + timedelta(days=R.randint(19, 27))
            iptal = R.random() < .016
            for deneme in range(2 if iptal and R.random() < .6 else 1):
                fatura += 1
                enerji = round(toplam * FIYAT[s["trf"]] * (1.12 if iptal and not deneme else 1), 2)
                kalem = [("ENJ", enerji), ("DGT", round(enerji * .34, 2)), ("TKV", round(enerji * .05, 2)),
                         ("SBT", 18.5 if GRUP[s["trf"]] == "M" else 64.0)]
                if R.random() < .06:
                    kalem.append(("GCK", round(enerji * R.uniform(.01, .05), 2)))
                for bas, bit, oran in katilan.get(s["no"], []):
                    if bas <= kesim <= bit:
                        kalem.append(("KMP", -round(enerji * oran / 100, 2)))
                        break
                net = round(sum(t for _, t in kalem), 2)
                kdv = round(net * (.10 if GRUP[s["trf"]] == "M" else .20), 2)
                tarih = kesim + timedelta(days=3 * deneme)
                durum, tahsil = odeme(k, fatura, round(net + kdv, 2), tarih, d,
                                      iptal and not deneme, tahsil)
                k.ekle("FTR_BSL", fatura, s["no"], d, iso(tarih), iso(tarih + timedelta(days=15)),
                       net, kdv, durum)
                for sira, (kod, t) in enumerate(kalem, 1):
                    k.ekle("FTR_DTY", fatura, sira, kod, t)


def odeme(k, fatura, tutar, kesim, donem, iptal, no):
    kanal = {"O": 35, "B": 30, "K": 25, "V": 10}
    if iptal:
        if R.random() < .3:
            no += 1
            k.ekle("TAH_HRK", no, fatura, iso(min(BUGUN, kesim + timedelta(days=2))), tutar, sec(kanal), 1)
        return 3, no
    parca = sec({1: 90, 2: 7, 3: 3})
    oran = {202612: .55, 202611: .88, 202610: .94}.get(donem, .985)
    odenecek = parca if R.random() < oran else R.randint(0, parca - 1)
    kalan, tarih = tutar, kesim
    for i in range(1, parca + 1):
        if i > odenecek:
            break
        t = round(kalan, 2) if i == parca else round(tutar / parca, 2)
        tarih = tarih + timedelta(days=min(int(R.expovariate(1 / 9)) + 1, 45))
        if tarih > BUGUN:
            break
        if R.random() < .02:
            no += 1
            k.ekle("TAH_HRK", no, fatura, iso(tarih), t, sec(kanal), 1)
            if R.random() < .2:
                break
            tarih = min(BUGUN, tarih + timedelta(days=R.randint(1, 6)))
        no += 1
        k.ekle("TAH_HRK", no, fatura, iso(tarih), t, sec(kanal), 0)
        kalan = round(kalan - t, 2)
    if kalan <= 0:
        return 2, no
    return (4 if R.random() < .09 else 1), no


def servis(k, mst, ekipler, adet=7200):
    ise, anket = 0, 0
    for i in range(1, adet + 1):
        m = R.choice(mst)
        ktg = sec(KATEGORI_AGIRLIK)
        ust = ktg // 10
        onc = sec({1: {1: 28, 2: 38, 3: 30, 4: 4}, 3: {1: 4, 2: 26, 3: 55, 4: 15}}.get(
            ust, {1: 1, 2: 12, 3: 57, 4: 30}))
        ac = arada(max(date(2025, 1, 1), min(m["kayit"], date(2026, 12, 1))), BUGUN)
        sure = int(R.expovariate(1 / {1: 1.4, 2: 3.2, 3: 6.5, 4: 11}[onc]) * (1.5 if ust == 2 else 1))
        kp = ac + timedelta(days=sure)
        acik = kp > BUGUN or R.random() < .018
        drm = sec({10: 25, 20: 50, 30: 25}) if acik else sec({40: 30, 50: 70})
        ekip = None if drm == 10 else R.choice(ekipler[BOLGESI[m["il"]]])
        no = 800000 + i
        k.ekle("SRV_TLP", no, m["no"], ktg, onc, iso(ac), None if acik else iso(kp), drm, ekip,
               sec({"C": 50, "W": 20, "M": 30}))
        if ust in (1, 3) and ekip:
            for _ in range(sec({0: 5, 1: 85, 2: 10})):
                ise += 1
                plan = ac + timedelta(days=R.randint(0, max(0, min(sure, 5))))
                durum = "P" if acik and R.random() < .8 else sec({"T": 96, "I": 4})
                bitti = min(BUGUN, plan + timedelta(days=R.choice((0, 0, 0, 1, 2)))) if durum == "T" else None
                kim = ekip if R.random() < .92 else R.choice(ekipler[BOLGESI[m["il"]]])
                dk = R.randint(20, 240) if durum == "T" else None
                k.ekle("ISE_KRT", 900000 + ise, no, kim, iso(plan), iso(bitti), durum, dk)
                if durum == "T":
                    for mlz in R.sample(range(1, len(MALZEMELER) + 1), sec({0: 15, 1: 40, 2: 30, 3: 15})):
                        metre = MALZEMELER[mlz - 1][1] == "metre"
                        k.ekle("ISE_MLZ", 900000 + ise, mlz, float(R.randint(3, 40) if metre else R.randint(1, 4)))
        if not acik and R.random() < .45:
            anket += 1
            orta = 4.5 if sure <= 2 else 3.7 if sure <= 7 else 2.7
            k.ekle("MMN_ANK", anket, no, max(1, min(5, round(R.gauss(orta, 1)))),
                   iso(min(BUGUN, kp + timedelta(days=R.randint(1, 6)))))


def satis(k, mst, temsilciler, adet=760):
    kurum = [m for m in mst if m["tip"] == "K"]
    teklif = 0
    for i in range(1, adet + 1):
        m = R.choice(kurum) if R.random() < .86 else R.choice(mst)
        ac = arada(max(date(2025, 1, 1), min(m["kayit"], date(2026, 11, 1))), date(2026, 12, 28))
        asama = sec({40: 30, 90: 32, 30: 15, 20: 13, 10: 10} if ac < date(2026, 9, 1) else
                    {40: 10, 90: 10, 30: 30, 20: 28, 10: 22})
        kapan = min(BUGUN, ac + timedelta(days=R.randint(8, 110))) if asama in (40, 90) else None
        tutar = round(R.lognormvariate(11.6, .8), 2)
        k.ekle("FRS_KRT", 60000 + i, m["no"], asama, tutar, iso(ac), iso(kapan), R.choice(temsilciler))
        adet_tkl = 0 if asama in (10, 20) else sec({1: 60, 2: 30, 3: 10}) if asama != 90 else \
            sec({0: 25, 1: 50, 2: 25})
        for s in range(adet_tkl):
            teklif += 1
            t = min(kapan or BUGUN, ac + timedelta(days=5 + 9 * s + R.randint(0, 6)))
            son = s == adet_tkl - 1
            drm = "R" if not son or asama == 90 else "O" if asama == 40 else "B"
            k.ekle("TKL_BSL", 70000 + teklif, 60000 + i, iso(t), iso(t + timedelta(days=30)),
                   round(tutar * R.uniform(.92, 1.18), 2), float(R.choice((0, 0, 5, 7.5, 10, 12, 15, 20))), drm)


def dolgu(tablo, adet):
    eski = tablo["ad"].endswith("_ARS")
    for i in range(1, adet + 1):
        satir = []
        for kl in tablo["kolonlar"]:
            ad = kl["ad"]
            if kl["pk"] and kl["tip"] == "INTEGER":
                satir.append(i)
            elif kl["tarih"]:
                satir.append(iso(arada(date(2023, 1, 1), date(2024, 12, 31)) if eski else
                                 arada(date(2025, 1, 1), BUGUN)))
            elif ad == "DNM":
                satir.append(R.choice([d - 200 if eski else d for d in DONEMLER[:12]]) if eski else
                             R.choice(DONEMLER))
            elif ad == "YIL":
                satir.append(R.choice((2024, 2025, 2026)))
            elif ad == "MST_NO":
                satir.append(20000 + R.randint(1, 2600))
            elif ad == "SZL_NO":
                satir.append(300000 + R.randint(1, 3000))
            elif ad == "TLP_NO":
                satir.append(800000 + R.randint(1, 7200))
            elif ad == "BLG_KD" and kl["tip"] == "INTEGER":
                satir.append(R.choice(list(BOLGELER)))
            elif ad == "IL_KD":
                satir.append(R.choice(ILLER)[0])
            elif ad == "TRF_KD":
                satir.append(R.choice(TARIFELER)[0])
            elif ad.endswith("_MI") or ad.endswith("_VR"):
                satir.append(R.randint(0, 1))
            elif kl["tip"] == "INTEGER":
                satir.append(R.randint(1, 400))
            elif kl["tip"] == "REAL":
                satir.append(round(R.lognormvariate(6.5, 1), 2))
            elif ad == "AD_SYD" or ad == "AD_UNV":
                satir.append("Örnek Kayıt %03d" % i)
            else:
                satir.append("%s-%02d" % (ad[:3], i if kl["pk"] else R.randint(1, 12)))
        yield tuple(satir)


def tahsilat_raporu(k):
    sozlesme = {s[0]: s[1] for s in k["SZL_ANA"]}
    il = {m[0]: m[4] for m in k["MST_KRT"]}
    fatura = {f[0]: f[1] for f in k["FTR_BSL"]}
    toplam = {}
    for _, f, tarih, t, _, iptal in k["TAH_HRK"]:
        anahtar = (int(tarih[:4] + tarih[5:7]), BOLGESI[il[sozlesme[fatura[f]]]])
        toplam[anahtar] = toplam.get(anahtar, 0) + t
    for (d, b), t in sorted(toplam.items()):
        gercek = round(t * R.uniform(.93, 1.01), 2)
        yield d, b, round(gercek * R.uniform(.95, 1.1), 2), gercek, iso(ay_basi(d) + timedelta(days=26))


def kur(hedef="kurum.db"):
    sozluk = json.loads(Path("sozluk.json").read_text(encoding="utf-8"))
    k = Kayit()
    ekipler, temsilciler = tanimlar(k)
    mst = musteriler(k, temsilciler)
    szl = sozlesmeler(k, mst)
    faturalar(k, szl, kampanyalar(k, szl))
    servis(k, mst, ekipler)
    satis(k, mst, temsilciler)
    k["RPR_AYL_TAH"] = list(tahsilat_raporu(k))
    for t in sozluk:
        if t["ad"] not in k:
            k[t["ad"]] = list(dolgu(t, R.randint(80, 400)))
    Path(hedef).unlink(missing_ok=True)
    vt = sqlite3.connect(hedef)
    for t in sozluk:
        kolon = ", ".join("%s %s" % (c["ad"], CANLI_TIP[c["tip"]]) +
                          (" PRIMARY KEY" if c["pk"] else "") for c in t["kolonlar"])
        vt.execute("CREATE TABLE %s (%s)" % (t["ad"], kolon))
        vt.executemany("INSERT INTO %s VALUES (%s)" % (t["ad"], ",".join("?" * len(t["kolonlar"]))),
                       k[t["ad"]])
        for c in t["kolonlar"]:
            if t["cekirdek"] and c["bag"]:
                vt.execute("CREATE INDEX IX_%s_%s ON %s (%s)" % (t["ad"], c["ad"], t["ad"], c["ad"]))
    vt.commit()
    vt.execute("VACUUM")
    vt.close()
    return {t["ad"]: len(k[t["ad"]]) for t in sozluk}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sayi = kur(*sys.argv[1:2])
    print(len(sayi), "tablo", sum(sayi.values()), "satır",
          round(Path(sys.argv[1] if sys.argv[1:] else "kurum.db").stat().st_size / 1e6, 1), "MB")
