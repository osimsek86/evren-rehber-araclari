import os
import random
import sys
import requests

adres = "https://api.ssyz.org.tr/api/v1/datasets/" + sys.argv[1]
baslik = {"X-API-Key": os.environ["EVREN_API_KEY"]}
ogeler, imlec = [], None
while True:
    y = requests.get(adres + "/items", headers=baslik, params={"limit": 100, "cursor": imlec}, timeout=60)
    if not y.ok:
        sys.exit(f"{y.status_code} {y.text[:200]}")
    d = y.json()
    d = d.get("data", d)
    ogeler += [o for o in d["items"] if o["annotation_count"] or o["is_null"]]
    imlec = d.get("next_cursor")
    if not imlec:
        break


def bolme(ad):
    return sorted(o["id"] for o in ogeler if o["split"] == ad)


egitim, dogrulama, test = bolme("train"), bolme("validation"), bolme("test")
random.Random(1).shuffle(egitim)
for bolen in (4, 2, 1):
    secim = egitim[:len(egitim) // bolen]
    print(f"egri-{len(secim)}: eğitim {len(secim)}, doğrulama {len(dogrulama)}, test {len(test)}")
    if "olustur" in sys.argv:
        surum = {"version_tag": f"egri-{len(secim)}", "description": f"{len(secim)} eğitim görseli",
                 "redistribute": False, "item_ids": secim + dogrulama + test}
        r = requests.post(adres + "/versions", headers=baslik, json=surum, timeout=300)
        print(r.status_code, "" if r.ok else r.text[:200])
