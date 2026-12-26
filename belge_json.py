import base64
import json
import os
import sys

import requests

URL = "https://evren-llmapi.ssyz.org.tr/v1/chat/completions"
ALANLAR = ["satici_unvan", "belge_no", "tarih", "kalemler", "ara_toplam", "kdv_orani", "kdv_tutari", "genel_toplam"]
SAYI = {"anyOf": [{"type": "number"}, {"type": "null"}]}
KALEM = {"type": "object", "required": ["aciklama", "miktar", "birim_fiyat", "tutar"],
         "properties": {"aciklama": {"type": "string"}, "miktar": {"type": "number"}, "birim_fiyat": {"type": "number"}, "tutar": {"type": "number"}}}
SEMA = {"type": "object", "required": ALANLAR, "properties": {
    "satici_unvan": {"type": "string"}, "belge_no": {"type": "string"}, "tarih": {"type": "string"},
    "kalemler": {"type": "array", "items": KALEM}, "ara_toplam": SAYI, "kdv_orani": SAYI, "kdv_tutari": SAYI, "genel_toplam": {"type": "number"}}}
ISTEM = ("Görseldeki fatura ya da fişten alanları çıkar ve yalnız JSON döndür. tarih YYYY-AA-GG olsun. "
         "ara_toplam KDV hariç toplamdır. kdv_orani yüzde olarak sayıdır (%20 ise 20). "
         "Sayıları 1234.56 biçiminde yaz. Belgede yazmayan değeri hesaplama, null bırak.")


def sorunlar(j):
    eksik = [a for a in ALANLAR if a not in j]
    if eksik:
        return ["eksik alan: " + ", ".join(eksik)]
    hata = []
    satirlar = round(sum(k["tutar"] for k in j["kalemler"]), 2)
    hedef = j["genel_toplam"] if j["ara_toplam"] is None else j["ara_toplam"]
    if abs(satirlar - hedef) > 0.01:
        hata.append("satırların toplamı %.2f, belgedeki toplam %.2f" % (satirlar, hedef))
    if j["ara_toplam"] is not None and abs(j["ara_toplam"] + (j["kdv_tutari"] or 0) - j["genel_toplam"]) > 0.01:
        hata.append("ara toplam + KDV genel toplamı vermiyor")
    for k in j["kalemler"]:
        if abs(k["miktar"] * k["birim_fiyat"] - k["tutar"]) > 0.011:
            hata.append("%s satırında miktar x birim fiyat tutmuyor" % k["aciklama"])
    return hata


def oku(yol, model="gemma-4-26b-moe"):
    resim = "data:image/png;base64," + base64.b64encode(open(yol, "rb").read()).decode()
    mesajlar = [{"role": "user", "content": [{"type": "text", "text": ISTEM}, {"type": "image_url", "image_url": {"url": resim}}]}]
    for deneme in (1, 2):
        govde = {"model": model, "messages": mesajlar, "temperature": 0, "max_tokens": 3000, "thinking": False,
                 "response_format": {"type": "json_schema", "json_schema": {"name": "fatura", "schema": SEMA}}}
        r = requests.post(URL, json=govde, headers={"Authorization": "Bearer " + os.environ["EVREN_LLM_KEY"]}, timeout=180)
        r.raise_for_status()
        cevap = r.json()["choices"][0]["message"]["content"]
        try:
            j = json.loads(cevap)
            hata = sorunlar(j)
        except (ValueError, KeyError, TypeError) as e:
            j, hata = None, ["JSON okunamadı: %s" % e]
        print("deneme %d: %s" % (deneme, "; ".join(hata) or "kontroller geçti"))
        if not hata:
            return j
        mesajlar += [{"role": "assistant", "content": cevap},
                     {"role": "user", "content": "Kontrol tutmadı: " + "; ".join(hata) + ". Belgeye tekrar bak, düzeltilmiş JSON'u döndür."}]
    return {"elle_bakilacak": True, "son_cevap": j, "sorunlar": hata}


if __name__ == "__main__":
    print(json.dumps(oku(*sys.argv[1:3]), ensure_ascii=False, indent=1))
