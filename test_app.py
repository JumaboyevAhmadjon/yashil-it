"""test_app.py — ilovaning integratsion testlari (Flask test klienti, vaqtinchalik baza)."""
import pytest

import app as ilova
import database


@pytest.fixture
def klient(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("ADMIN_PAROL", raising=False)
    monkeypatch.setattr(ilova, "_tayyor", False)
    monkeypatch.setattr(ilova, "OMMAVIY", False)
    ilova._login_urinish.clear()
    ilova.app.config["TESTING"] = True
    with ilova.app.test_client() as c:
        c.get("/")                                   # bazani tayyorlaydi
        with database.db_session() as conn:
            database.admin_ornat(conn, "admin", "sinov-parol-1")
        yield c


def kirish(c, parol="sinov-parol-1"):
    return c.post("/login", data={"login": "admin", "parol": parol})


def royxat(c, **kw):
    d = {"nomi": "Test noutbuk", "turi": "Noutbuk"}
    d.update(kw)
    return c.post("/api/ulash/royxat", json=d)


# ---------- ommaviy sahifalar ----------

def test_ommaviy_sahifalar_ochiq(klient):
    for yol in ("/", "/ulash"):
        assert klient.get(yol).status_code == 200


# ---------- himoya ----------

@pytest.mark.parametrize("yol", ["/panel", "/qurilmalar", "/hisobotlar", "/real-vaqt", "/ulangan",
                                 "/hisobotlar/excel", "/qurilmalar/tahrirlash/1"])
def test_himoyalangan_sahifa_loginga_yonaltiradi(klient, yol):
    r = klient.get(yol)
    assert r.status_code == 302 and "/login" in r.headers["Location"]


@pytest.mark.parametrize("yol", ["/api/chart-data", "/api/ulangan", "/api/real-vaqt/1",
                                 "/api/real-vaqt/1/tarix", "/api/ulangan/1/tarix"])
def test_himoyalangan_api_401(klient, yol):
    assert klient.get(yol).status_code == 401


def test_ochirish_get_taqiqlangan_va_postga_login_kerak(klient):
    assert klient.get("/qurilmalar/ochirish/1").status_code == 405
    r = klient.post("/qurilmalar/ochirish/1")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_login_togri_va_notogri(klient):
    assert kirish(klient, "xato").status_code == 200
    r = kirish(klient)
    assert r.status_code == 302
    assert klient.get("/panel").status_code == 200
    assert klient.get("/qurilmalar").status_code == 200
    assert klient.get("/ulangan").status_code == 200


def test_login_ochiq_yonaltirishdan_himoya(klient):
    r = klient.post("/login?next=//evil.example", data={"login": "admin", "parol": "sinov-parol-1"})
    assert r.headers["Location"].endswith("/panel")


def test_login_urinish_cheklovi(klient):
    for _ in range(8):
        kirish(klient, "xato")
    assert kirish(klient).status_code == 429


def test_parollar_xeshlanadi(klient):
    with database.db_session() as conn:
        conn.execute("INSERT INTO foydalanuvchi (login, parol, rol) VALUES ('eski', '1234', 'xodim')")
        assert database.parollarni_hashla(conn) == 1
        assert database.parol_tekshir(conn, "eski", "1234") is not None
        assert database.parol_tekshir(conn, "eski", "boshqa") is None
        saqlangan = conn.execute("SELECT parol FROM foydalanuvchi WHERE login='eski'").fetchone()[0]
        assert saqlangan != "1234"


def test_ommaviy_rejimda_admin_paroli_siz_kirish_yoq(klient, monkeypatch):
    monkeypatch.setattr(ilova, "OMMAVIY", True)
    r = kirish(klient)
    assert r.status_code == 200 and b"sozlanmagan" in r.data


# ---------- ro'yxatdan o'tish ----------

def test_royxat_muvaffaqiyatli(klient):
    r = royxat(klient)
    assert r.status_code == 200
    d = r.get_json()
    assert len(d["token"]) >= 16 and d["sigim_wh"] == 50.0


def test_royxat_xato_kirishlar(klient):
    assert royxat(klient, nomi="  ").status_code == 400
    assert royxat(klient, turi="Samolyot").status_code == 400
    assert klient.post("/api/ulash/royxat", data="bu json emas").status_code == 400
    assert royxat(klient, sigim_wh=-5).get_json()["sigim_wh"] == 50.0   # yaroqsiz -> standart
    assert royxat(klient, sigim_wh=80).get_json()["sigim_wh"] == 80.0


def test_royxat_nomi_qirqiladi_va_xss_matn_sifatida(klient):
    royxat(klient, nomi="<script>alert(1)</script>" + "x" * 100)
    kirish(klient)
    d = klient.get("/api/ulangan").get_json()
    assert len(d["qurilmalar"][0]["nomi"]) == 40
    assert b"<script>alert(1)" not in klient.get("/qurilmalar").data


def test_royxat_limiti(klient, monkeypatch):
    monkeypatch.setattr(ilova, "MAKS_TARMOQ_QURILMA", 2)
    assert royxat(klient).status_code == 200
    assert royxat(klient).status_code == 200
    assert royxat(klient).status_code == 429


# ---------- o'lchov ----------

def test_olchov_batareyadan(klient):
    token = royxat(klient, sigim_wh=50).get_json()["token"]
    r = klient.post(f"/api/ulash/{token}/olchov",
                    json={"foiz": 80, "zaryadda": False, "qolgan_s": 4 * 3600})
    d = r.get_json()
    assert r.status_code == 200
    assert d["manba"] == "batareya" and d["watt"] == pytest.approx(10.0)


def test_olchov_zaryadda_namunaviy(klient):
    token = royxat(klient).get_json()["token"]
    d = klient.post(f"/api/ulash/{token}/olchov",
                    json={"foiz": 100, "zaryadda": True, "qolgan_s": None}).get_json()
    assert d["manba"] == "tur" and d["watt"] == 15.0


def test_olchov_yaroqsiz_qiymatlar_xavfsiz(klient):
    token = royxat(klient).get_json()["token"]
    d = klient.post(f"/api/ulash/{token}/olchov",
                    json={"foiz": "salom", "zaryadda": "ha", "qolgan_s": -4}).get_json()
    assert d["manba"] == "tur"
    # umuman JSON yo'q
    assert klient.post(f"/api/ulash/{token}/olchov", data="x").status_code in (200, 429)


def test_olchov_notogri_token(klient):
    r = klient.post("/api/ulash/yoq-token/olchov", json={"foiz": 50})
    assert r.status_code == 404


def test_olchov_tez_tez_cheklanadi(klient):
    token = royxat(klient).get_json()["token"]
    assert klient.post(f"/api/ulash/{token}/olchov", json={"foiz": 50}).status_code == 200
    assert klient.post(f"/api/ulash/{token}/olchov", json={"foiz": 50}).status_code == 429


def test_tarix_va_ochirish(klient):
    token = royxat(klient).get_json()["token"]
    klient.post(f"/api/ulash/{token}/olchov", json={"foiz": 50})
    t = klient.get(f"/api/ulash/{token}/tarix").get_json()
    assert t["nomi"] == "Test noutbuk" and len(t["tarix"]) == 1
    assert klient.post(f"/api/ulash/{token}/ochirish").status_code == 200
    assert klient.get(f"/api/ulash/{token}/tarix").status_code == 404


# ---------- admin ko'rinishi ----------

def test_admin_ulangan_royxat(klient):
    t1 = royxat(klient, nomi="A").get_json()["token"]
    royxat(klient, nomi="B", turi="Telefon")
    klient.post(f"/api/ulash/{t1}/olchov", json={"foiz": 80, "zaryadda": False, "qolgan_s": 4 * 3600})
    kirish(klient)
    d = klient.get("/api/ulangan").get_json()
    assert len(d["qurilmalar"]) == 2 and d["onlayn_soni"] == 2
    a = [q for q in d["qurilmalar"] if q["nomi"] == "A"][0]
    assert a["watt"] == pytest.approx(10.0) and a["manba"] == "batareya" and a["foiz"] == 80
    assert klient.get(f"/api/ulangan/{a['id']}/tarix").status_code == 200
    assert klient.get("/api/ulangan/9999/tarix").status_code == 404


def test_real_vaqt_tarmoq_qurilmani_korsatmaydi(klient):
    royxat(klient, nomi="MaxfiyBrauzer")
    kirish(klient)
    assert b"MaxfiyBrauzer" not in klient.get("/real-vaqt").data
    qid = klient.get("/api/ulangan").get_json()["qurilmalar"][0]["id"]
    assert klient.get(f"/api/real-vaqt/{qid}").status_code == 404


# ---------- eski funksiyalar buzilmadi ----------

def test_eski_marshrutlar(klient):
    kirish(klient)
    assert klient.get("/api/chart-data").status_code == 200
    assert klient.get("/hisobotlar").status_code == 200
    r = klient.post("/qurilmalar/qoshish", data={"nomi": "PC", "turi": "Kompyuter", "quvvat_watt": "100"})
    assert r.status_code == 302
    assert klient.post("/qurilmalar/qoshish", data={"nomi": "PC", "turi": "Kompyuter", "quvvat_watt": "-1"}).status_code == 400
    assert klient.get("/qurilmalar/tahrirlash/9999").status_code == 404
    with database.db_session() as conn:
        qid = conn.execute("SELECT id FROM qurilma WHERE nomi='PC'").fetchone()[0]
    assert klient.get(f"/api/real-vaqt/{qid}").status_code == 200
    assert klient.get(f"/api/real-vaqt/{qid}/tarix").status_code == 200
    assert klient.get(f"/qurilmalar/tahrirlash/{qid}").status_code == 200
    assert klient.post(f"/qurilmalar/tahrirlash/{qid}", data={"nomi": "PC2", "turi": "Server", "quvvat_watt": "abc"}).status_code == 400
    assert klient.post(f"/qurilmalar/tahrirlash/{qid}", data={"nomi": "PC2", "turi": "Server", "quvvat_watt": "90"}).status_code == 302
    assert klient.post(f"/qurilmalar/ochirish/{qid}").status_code == 302


def test_lokal_qurilma_real_belgilanadi(klient):
    kirish(klient)
    klient.post("/qurilmalar/qoshish", data={"nomi": "Mening PC", "turi": "Kompyuter",
                                             "quvvat_watt": "65", "is_local": "on"})
    with database.db_session() as conn:
        assert conn.execute("SELECT olchov_turi FROM qurilma WHERE nomi='Mening PC'").fetchone()[0] == "real"
        assert database.demo_tozala(conn) == 0       # seed.py uni o'chirmaydi


def test_excel(klient):
    kirish(klient)
    pytest.importorskip("pandas")
    pytest.importorskip("openpyxl")
    assert klient.get("/hisobotlar/excel").status_code == 200


def test_xavfsizlik_sarlavhalari(klient):
    r = klient.get("/")
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
