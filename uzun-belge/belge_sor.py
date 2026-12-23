import os
import sys
import time
from pathlib import Path

import requests

ADRES = "https://evren-llmapi.ssyz.org.tr/v1/chat/completions"
BASLIK = {"Authorization": "Bearer " + os.environ["EVREN_LLM_KEY"]}
KURAL = "Soruyu yalnız verilen metne dayanarak kısa cevapla. Cevap metinde yoksa yalnız 'Belgede yok' yaz."


def sor(metin, soru):
    for deneme in range(6):
        try:
            r = requests.post(ADRES, headers=BASLIK, timeout=600, json={
                "model": "deepseek-v4.1-flash", "temperature": 0, "max_tokens": 2000, "thinking": True,
                "messages": [{"role": "system", "content": KURAL},
                             {"role": "user", "content": metin + "\n\nSoru: " + soru}]})
            if r.status_code not in (429, 503):
                break
        except requests.RequestException as e:
            print(f"  bağlantı hatası: {type(e).__name__}")
        time.sleep(30)
    else:
        sys.exit("6 denemede cevap alınamadı")
    if not r.ok:
        sys.exit(f"{r.status_code} {r.text[:300]}")
    d = r.json()
    secim = d["choices"][0]
    cevap = (secim["message"]["content"] or "").strip() or f"(boş cevap, {secim['finish_reason']})"
    u = d["usage"]
    onbellek = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
    print(f"\n{soru}\n  {cevap}")
    print(f"  {u['prompt_tokens']} jeton, {onbellek} önbellekten, {u['evren']['credits_charged_cr']} CR")


if __name__ == "__main__":
    belge = Path(sys.argv[1]).read_text(encoding="utf-8")
    for soru in sys.argv[2:]:
        sor(belge, soru)
