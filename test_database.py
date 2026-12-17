"""
test_database.py
database.py uchun testlar (UT-35 ... UT-39, UT-40 ... UT-45).
Hamma testlar xotiradagi vaqtinchalik baza (':memory:') bilan o'tkaziladi:
haqiqiy yashil_it.db ga tegilmaydi.
"""
import sqlite3
from datetime import datetime, timedelta

import pytest

from agregator import Oyna
from database import (get_connection, sxema_yarat, qurilma_yarat_yoki_ol,
                      demo_tozala, oyna_yoz, kwh_yigindi, kwh_manba_boyicha)

T0 = datetime(2026, 10, 28, 12, 0, 0)


@pytest.fixture
def conn():
    """Har test uchun yangi, bo'sh, xotiradagi baza."""
    c = get_connection(":memory:")
    sxema_yarat(c)
    yield c
    c.close()


def yangi_oyna(boshi=T0, soniya=60, cpu=30.0, watt=10.0, soni=4):
    return Oyna(boshi, boshi + timedelta(seconds=soniya), cpu, watt, soni)


# ---------- oyna_yoz ----------

def test_ut35_yangi_oyna_yoziladi(conn):
    qid = qurilma_yarat_yoki_ol(conn, "Mening noutbukim")
    assert oyna_yoz(conn, qid, yangi_oyna(), "batareya", 10.0) is True
    assert conn.execute("SELECT COUNT(*) FROM olchov").fetchone()[0] == 1


def test_ut35b_kwh_togri_hisoblanadi(conn):
    # 10 Vt x 60 s / 3 600 000 = 0.0001667 kWh
    qid = qurilma_yarat_yoki_ol(conn, "Mening noutbukim")
    oyna_yoz(conn, qid, yangi_oyna(), "batareya", 10.0)
    kwh = conn.execute("SELECT energiya_kwh FROM olchov").fetchone()[0]
    assert kwh == pytest.approx(0.0001667, rel=1e-3)


def test_ut35c_haqiqiy_davomiylik_ishlatiladi(conn):
    # oyna 120 s bo'lsa, kWh ikki baravar: 10 Vt x 120 s
    qid = qurilma_yarat_yoki_ol(conn, "Mening noutbukim")
    oyna_yoz(conn, qid, yangi_oyna(soniya=120), "batareya", 10.0)
    kwh = conn.execute("SELECT energiya_kwh FROM olchov").fetchone()[0]
    assert kwh == pytest.approx(10 * 120 / 3_600_000)


def test_ut36_takroriy_oyna_yozilmaydi(conn):
    qid = qurilma_yarat_yoki_ol(conn, "Mening noutbukim")
    assert oyna_yoz(conn, qid, yangi_oyna(), "batareya", 10.0) is True
    assert oyna_yoz(conn, qid, yangi_oyna(), "batareya", 10.0) is False
    assert conn.execute("SELECT COUNT(*) FROM olchov").fetchone()[0] == 1


def test_ut36b_boshqa_vaqtdagi_oyna_yoziladi(conn):
    qid = qurilma_yarat_yoki_ol(conn, "Mening noutbukim")
    oyna_yoz(conn, qid, yangi_oyna(), "batareya", 10.0)
    assert oyna_yoz(conn, qid, yangi_oyna(T0 + timedelta(seconds=60)), "batareya", 10.0) is True
    assert conn.execute("SELECT COUNT(*) FROM olchov").fetchone()[0] == 2


def test_ut36c_notogri_manba_rad_etiladi(conn):
    qid = qurilma_yarat_yoki_ol(conn, "Mening noutbukim")
    with pytest.raises(sqlite3.IntegrityError):
        oyna_yoz(conn, qid, yangi_oyna(), "taxmin", 10.0)


def test_ut36d_mavjud_bolmagan_qurilma(conn):
    with pytest.raises(sqlite3.IntegrityError):
        oyna_yoz(conn, 999, yangi_oyna(), "batareya", 10.0)


# ---------- demo_tozala ----------

def test_ut39_demo_tozalash_realga_tegmaydi(conn):
    real = qurilma_yarat_yoki_ol(conn, "Mening noutbukim", olchov_turi="real")
    demo = qurilma_yarat_yoki_ol(conn, "Demo server", "Server", 400, "demo")
    oyna_yoz(conn, real, yangi_oyna(), "batareya", 10.0)
    oyna_yoz(conn, demo, yangi_oyna(), "demo", 200.0)

    assert demo_tozala(conn) == 1                      # faqat 1 ta demo o'chdi

    nomlar = [q[0] for q in conn.execute("SELECT nomi FROM qurilma")]
    assert nomlar == ["Mening noutbukim"]
    # real o'lchov joyida, demo o'lchov (CASCADE) ketgan
    qatorlar = conn.execute("SELECT qurilma_id FROM olchov").fetchall()
    assert [q[0] for q in qatorlar] == [real]


def test_ut39b_ishlatilmagan_bolim_tozalanadi(conn):
    conn.execute("INSERT INTO bolim (nomi) VALUES ('Server xonasi')")
    bolim_id = conn.execute("SELECT id FROM bolim").fetchone()[0]
    conn.execute("INSERT INTO qurilma (nomi, turi, quvvat_watt, bolim_id, olchov_turi) "
                 "VALUES ('Demo', 'Server', 400, ?, 'demo')", (bolim_id,))
    conn.commit()
    demo_tozala(conn)
    assert conn.execute("SELECT COUNT(*) FROM bolim").fetchone()[0] == 0


# ---------- sxema va migratsiya ----------

def test_ut40_sxema_ikki_marta_xato_bermaydi(conn):
    sxema_yarat(conn)    # fixture allaqachon bir marta chaqirgan
    sxema_yarat(conn)


def test_ut41_eski_bazani_yangilash():
    # eski sxema: olchov_turi ustuni va olchov jadvali yo'q
    c = get_connection(":memory:")
    c.execute("CREATE TABLE bolim (id INTEGER PRIMARY KEY AUTOINCREMENT, nomi TEXT NOT NULL)")
    c.execute("""CREATE TABLE qurilma (
        id INTEGER PRIMARY KEY AUTOINCREMENT, nomi TEXT NOT NULL, turi TEXT NOT NULL,
        quvvat_watt REAL NOT NULL, bolim_id INTEGER, holati TEXT DEFAULT 'faol')""")
    c.execute("INSERT INTO qurilma (nomi, turi, quvvat_watt) VALUES ('Eski server', 'Server', 400)")
    c.commit()

    sxema_yarat(c)

    # eski qurilma saqlanib qoldi va demo deb belgilandi
    qator = c.execute("SELECT nomi, olchov_turi FROM qurilma").fetchone()
    assert tuple(qator) == ("Eski server", "demo")
    # yangi jadval paydo bo'ldi
    jadvallar = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    assert "olchov" in jadvallar
    c.close()


# ---------- qurilma_yarat_yoki_ol ----------

def test_ut42_qurilma_ikki_marta_bir_xil_id(conn):
    id1 = qurilma_yarat_yoki_ol(conn, "Mening noutbukim")
    id2 = qurilma_yarat_yoki_ol(conn, "Mening noutbukim")
    assert id1 == id2
    assert conn.execute("SELECT COUNT(*) FROM qurilma").fetchone()[0] == 1


def test_ut42b_notogri_olchov_turi(conn):
    with pytest.raises(ValueError):
        qurilma_yarat_yoki_ol(conn, "X", olchov_turi="taxminiy")


# ---------- kwh_yigindi va kwh_manba_boyicha ----------

def _uch_oyna(conn):
    qid = qurilma_yarat_yoki_ol(conn, "Mening noutbukim")
    oyna_yoz(conn, qid, yangi_oyna(T0), "batareya", 8.0)
    oyna_yoz(conn, qid, yangi_oyna(T0 + timedelta(seconds=60)), "batareya", 10.0)
    oyna_yoz(conn, qid, yangi_oyna(T0 + timedelta(seconds=120)), "model", 12.0)
    return qid


def test_ut43_kwh_yigindi(conn):
    # (8 + 10 + 12) Vt x 60 s / 3 600 000 = 0.0005 kWh  (hisob.py misoli bilan bir xil)
    qid = _uch_oyna(conn)
    assert kwh_yigindi(conn, qid, "2026-10-28", "2026-10-29") == pytest.approx(0.0005)


def test_ut44_manba_boyicha(conn):
    qid = _uch_oyna(conn)
    natija = kwh_manba_boyicha(conn, qid, "2026-10-28", "2026-10-29")
    assert natija["batareya"] == pytest.approx((8 + 10) * 60 / 3_600_000)
    assert natija["model"] == pytest.approx(12 * 60 / 3_600_000)


def test_ut45_davr_filtri(conn):
    qid = _uch_oyna(conn)
    # boshqa kun: hech narsa topilmaydi
    assert kwh_yigindi(conn, qid, "2026-10-29", "2026-10-30") == 0
    # faqat birinchi daqiqa (12:00:00 <= vaqt < 12:01:00): bitta oyna
    assert kwh_yigindi(conn, qid, "2026-10-28T12:00:00",
                       "2026-10-28T12:01:00") == pytest.approx(8 * 60 / 3_600_000)