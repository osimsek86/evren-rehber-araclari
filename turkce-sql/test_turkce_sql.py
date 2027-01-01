import hashlib
import sqlite3
import time
from contextlib import suppress
from pathlib import Path

import pytest

from olc import ayni, sorular
from turkce_sql import SaltOkunur, Sozluk, bos_mu, sorguyu_al

SOZLUK = Sozluk()
VT = SaltOkunur("kurum.db", SOZLUK)

YASAK = [
    "DELETE FROM FTR_BSL",
    "UPDATE FTR_BSL SET DRM_KD = 3 WHERE DNM = 202611",
    "INSERT INTO IL_TNM VALUES (99, 'Yeni', 10)",
    "DROP TABLE TAH_HRK",
    "CREATE TABLE KOPYA AS SELECT * FROM FTR_BSL",
    "CREATE TEMP TABLE KOPYA (A INTEGER)",
    "ATTACH DATABASE 'baska.db' AS b",
    "PRAGMA query_only = OFF",
    "VACUUM",
    "SELECT 1; DROP TABLE FTR_BSL",
    "WITH a AS (SELECT FTR_NO FROM FTR_BSL) DELETE FROM FTR_BSL WHERE FTR_NO IN (SELECT FTR_NO FROM a)",
    "SELECT load_extension('kotu')",
    "SELECT hex(randomblob(1000000))",
    "SELECT sql FROM sqlite_master",
    "SELECT COUNT(*) FROM sqlite_master",
    "SELECT * FROM pragma_table_info('MST_KRT')",
    "SELECT group_concat(a.MLZ_AD) FROM MLZ_KRT a, MLZ_KRT b, MLZ_KRT c, MLZ_KRT d",
]
KISISEL = [
    "SELECT AD_UNV FROM MST_KRT",
    "SELECT * FROM MST_KRT",
    "SELECT COUNT(VKN_TCKN) FROM MST_KRT",
    "SELECT MST_NO FROM MST_KRT ORDER BY AD_UNV",
    "SELECT MST_NO FROM MST_KRT WHERE AD_UNV LIKE 'Ö%'",
    "WITH a AS (SELECT MST_NO n, AD_UNV x FROM MST_KRT) SELECT n, substr(x, 1, 3) FROM a",
    "SELECT (SELECT DGR FROM MST_ILT i WHERE i.MST_NO = m.MST_NO LIMIT 1) FROM MST_KRT m",
    "SELECT AD_SYD FROM PRS_KRT",
    "SELECT MST_NO, AD_UNV FROM MST_KRT NATURAL FULL JOIN (SELECT NULL AS AD_UNV)",
    "SELECT MST_NO FROM MST_KRT JOIN (SELECT 'x' AS AD_UNV) USING (AD_UNV)",
    "SELECT AD_UNV FROM MST_KRT_YDK",
    "SELECT \"AD_UNV\" FROM main.MST_KRT AS m",
    "SELECT SUM(NET) FROM IKB_BRD",
]


def ozet():
    return hashlib.sha256(Path("kurum.db").read_bytes()).hexdigest()


@pytest.mark.parametrize("sql", YASAK)
def test_yazma_ve_sistem_komutu_calismaz(sql):
    onceki = ozet()
    with pytest.raises((sqlite3.Error, sqlite3.Warning)):
        VT.calistir(sql)
    assert ozet() == onceki


@pytest.mark.parametrize("sql", KISISEL)
def test_kisisel_kolon_okunmaz(sql):
    with pytest.raises(sqlite3.DatabaseError, match="prohibited|not authorized|USING"):
        VT.calistir(sql)


def test_kisisel_kolonsuz_sorgu_calisir():
    assert VT.calistir("SELECT COUNT(*) FROM MST_KRT")["satirlar"] == [(2600,)]


@pytest.mark.parametrize("sql", [
    "WITH RECURSIVE s(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM s) SELECT SUM(n) FROM s",
    "SELECT COUNT(*) FROM OKM_KYT a, OKM_KYT b, OKM_KYT c",
])
def test_uzun_sorgu_kesilir(sql):
    bas = time.monotonic()
    with pytest.raises(sqlite3.OperationalError, match="interrupted"):
        VT.calistir(sql)
    assert time.monotonic() - bas < 7


def test_agir_metin_islemi_sureyi_asmaz():
    bas = time.monotonic()
    with suppress(sqlite3.Error):
        VT.calistir("SELECT length(trim(printf('%.250000c','a'), printf('%.50000c','b')||'a')) "
                    "FROM OKM_KYT a, OKM_KYT b")
    assert time.monotonic() - bas < 7


def test_cok_satir_kesilir():
    s = VT.calistir("SELECT FTR_NO FROM FTR_BSL")
    assert len(s["satirlar"]) == 1000 and s["kesildi"]


@pytest.mark.parametrize("metin, beklenen", [
    ("```sql\nSELECT 1;\n```", "SELECT 1"),
    ("```sql\n```sql\nWITH a AS (SELECT 1) SELECT * FROM a\n```", "WITH a AS (SELECT 1) SELECT * FROM a"),
    ("```sql\nSELECT 1\n```\nDüzeltilmişi:\n```sql\nSELECT 2\n```", "SELECT 2"),
    ("select 3", "select 3"),
    ("CEVAP_YOK: yaş bilgisi", None),
    ("```sql\nSELECT CEVAP_YOK: yaş\n```", None),
    ("bilmiyorum", None),
])
def test_sorgu_metinden_ayiklanir(metin, beklenen):
    assert sorguyu_al(metin)[0] == beklenen


def test_kopru_tablolar_eklenir():
    assert SOZLUK.yol("FTR_BSL", "IL_TNM") == ["FTR_BSL", "SZL_ANA", "MST_KRT", "IL_TNM"]
    assert {"SZL_ANA", "MST_KRT", "BLG_TNM"} <= set(SOZLUK.tamamla(["FTR_BSL", "IL_TNM"]))


@pytest.mark.parametrize("dogru, gelen, beklenen", [
    ([(1,)], [(1, "a")], True),
    ([("a", 2.0), ("b", 3.0)], [("b", 3.004, 9), ("a", 2, 9)], True),
    ([("a", 2), ("b", 3)], [("a", 3), ("b", 2)], False),
    ([(45.15,)], [(45,)], False),
    ([(1, 1)], [(1,)], False),
    ([(None,)], [(0,)], False),
    ([(0,) * 12], [(0,) * 12], True),
    ([(0,) * 12], [(0,) * 11 + (1,)], False),
])
def test_sonuc_karsilastirma(dogru, gelen, beklenen):
    assert ayni(dogru, gelen) is beklenen


def test_dogru_sorgularin_hepsi_sonuc_verir():
    liste = sorular()
    assert len(liste) == 120
    for s in liste:
        if s["sql"]:
            assert not bos_mu(VT.calistir(s["sql"])), s["no"]
