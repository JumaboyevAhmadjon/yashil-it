"""
database.py
Ma'lumotlar bazasi bilan ishlash uchun modul (HLD: K4 - Saqlovchi).
SQLite ishlatamiz - alohida server kerak emas, fayl ko'rinishida saqlanadi.

Yangiliklar (V-model, B3 bosqichi):
  - olchov jadvali: 60 soniyalik oynalar (haqiqiy o'lchov natijalari)
  - qurilma.olchov_turi: 'real' (o'lchanadigan) yoki 'demo' (soxta)
  - oyna_yoz(): bir xil oynani ikki marta yozishdan himoya
  - demo_tozala(): faqat demo ma'lumotni o'chiradi, real o'lchovga tegmaydi
Moslik (app.py bilan): db_session(), qurilma.is_local, foydalanuvchi jadvali saqlangan.
Talablar: FT-3, FT-6, FT-7, FT-24, NT-5, NT-7
"""
import os
import sqlite3
from contextlib import contextmanager

from hisob import energiya_kwh

# Hosting (masalan PythonAnywhere) da bazani doimiy papkaga qo'yish uchun YASHIL_DB muhit o'zgaruvchisi
DB_PATH = os.environ.get("YASHIL_DB") or os.path.join(os.path.dirname(__file__), "yashil_it.db")

OLCHOV_TURLARI = ("real", "demo")
MANBALAR = ("batareya", "model", "demo")


def get_connection(yol=None):
    """Bazaga ulanish yaratadi va qatorlarni lug'at (dict) ko'rinishida qaytaradi."""
    # DB_PATH ni har chaqiriqda o'qiymiz (testlarda vaqtinchalik bazaga almashtirish mumkin bo'lsin)
    conn = sqlite3.connect(yol or DB_PATH, timeout=10)  # band bo'lsa 10 soniyagacha kutadi
    conn.row_factory = sqlite3.Row  # natijalarni name orqali olish uchun (row['nomi'])
    conn.execute("PRAGMA foreign_keys = ON")  # bog'liqlikni tekshirishni yoqish
    return conn


@contextmanager
def db_session():
    """
    app.py ishlatadigan xavfsiz ulanish:

        with db_session() as conn:
            ...

    Blok xatosiz tugasa o'zgarishlar saqlanadi (commit), xato bo'lsa bekor
    qilinadi (rollback), ulanish har doim yopiladi.
    """
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ustun_bormi(cur, jadval, ustun):
    """Jadvalda shu nomli ustun bormi? (migratsiya uchun)"""
    cur.execute(f"PRAGMA table_info({jadval})")
    return any(qator[1] == ustun for qator in cur.fetchall())


def sxema_yarat(conn):
    """
    Jadvallarni yaratadi (agar mavjud bo'lmasa) va eski bazani yangilaydi.
    Necha marta chaqirilsa ham xavfsiz (idempotent).
    """
    cur = conn.cursor()

    # WAL rejimi: veb-ilova o'qiyotganda o'lchagich yoza oladi (bir-birini bloklamaydi)
    cur.execute("PRAGMA journal_mode = WAL")

    # Bo'limlar jadvali (masalan: "1-o'quv bino", "Server xonasi")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bolim (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomi TEXT NOT NULL
        )
    """)

    # Qurilmalar jadvali
    cur.execute("""
        CREATE TABLE IF NOT EXISTS qurilma (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomi TEXT NOT NULL,
            turi TEXT NOT NULL,              -- masalan: Kompyuter, Server, Printer
            quvvat_watt REAL NOT NULL,        -- nominal quvvati (Watt)
            bolim_id INTEGER,
            holati TEXT DEFAULT 'faol',       -- faol / o'chirilgan / ta'mirda
            olchov_turi TEXT NOT NULL DEFAULT 'demo',   -- real / demo
            is_local INTEGER NOT NULL DEFAULT 0,         -- 1 = shu kompyuterning o'zi (lokal agent)
            FOREIGN KEY (bolim_id) REFERENCES bolim(id)
        )
    """)

    # Migratsiya: eski bazada olchov_turi ustuni yo'q bo'lsa, qo'shamiz.
    # Mavjud qurilmalar demo hisoblanadi.
    if not _ustun_bormi(cur, "qurilma", "olchov_turi"):
        cur.execute("ALTER TABLE qurilma ADD COLUMN olchov_turi TEXT NOT NULL DEFAULT 'demo'")
    if not _ustun_bormi(cur, "qurilma", "is_local"):
        cur.execute("ALTER TABLE qurilma ADD COLUMN is_local INTEGER NOT NULL DEFAULT 0")

    # Ommaviy havola orqali ulangan qurilmalar uchun ustunlar (olchov_turi = 'tarmoq')
    for ustun, tur in (("token", "TEXT"), ("sigim_wh", "REAL"),
                       ("oxirgi_aloqa", "TEXT"), ("brauzer", "TEXT"),
                       ("jami_kwh", "REAL NOT NULL DEFAULT 0")):
        if not _ustun_bormi(cur, "qurilma", ustun):
            cur.execute(f"ALTER TABLE qurilma ADD COLUMN {ustun} {tur}")
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_qurilma_token "
                "ON qurilma(token) WHERE token IS NOT NULL")

    # Lokal qurilma (shu kompyuterning o'zi) ta'rifi bo'yicha REAL: demo tozalashdan himoyalanadi.
    cur.execute("UPDATE qurilma SET olchov_turi = 'real' "
                "WHERE is_local = 1 AND olchov_turi != 'real'")

    # Foydalanuvchilar jadvali (login). Mavjud bo'lsa, tegilmaydi.
    cur.execute("""
        CREATE TABLE IF NOT EXISTS foydalanuvchi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            login TEXT NOT NULL UNIQUE,
            parol TEXT NOT NULL,
            rol TEXT NOT NULL DEFAULT 'xodim'
        )
    """)

    # Energiya sarfi loglari (demo ma'lumot, kunlik yozuv) - hozircha dashboard shuni o'qiydi
    cur.execute("""
        CREATE TABLE IF NOT EXISTS energiya_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            qurilma_id INTEGER NOT NULL,
            sana TEXT NOT NULL,               -- YYYY-MM-DD
            ish_soati REAL NOT NULL,          -- necha soat ishlagani
            energiya_kwh REAL NOT NULL,       -- hisoblangan sarf (kWh)
            FOREIGN KEY (qurilma_id) REFERENCES qurilma(id) ON DELETE CASCADE
        )
    """)

    # Real vaqt o'lchovlari jadvali (eski: sahifa ochiq turganda yoziladi)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS real_vaqt_olchov (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            qurilma_id INTEGER NOT NULL,
            vaqt TEXT NOT NULL,                -- ISO format: YYYY-MM-DDTHH:MM:SS
            cpu_foiz REAL NOT NULL,            -- protsessor yuklamasi (%)
            taxminiy_watt REAL NOT NULL,       -- shu lahzadagi taxminiy quvvat
            FOREIGN KEY (qurilma_id) REFERENCES qurilma(id) ON DELETE CASCADE
        )
    """)

    # YANGI: asosiy o'lchov jadvali (har qator = bitta 60 soniyalik oyna)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS olchov (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            qurilma_id INTEGER NOT NULL,
            vaqt_boshi TEXT NOT NULL,          -- ISO: YYYY-MM-DDTHH:MM:SS
            vaqt_oxiri TEXT NOT NULL,
            cpu_ortacha REAL NOT NULL,         -- oynadagi o'rtacha CPU (%)
            watt_ortacha REAL NOT NULL,        -- oynadagi quvvat (Vt): o'lchov yoki model
            manba TEXT NOT NULL
                CHECK (manba IN ('batareya', 'model', 'demo')),
            oqishlar_soni INTEGER NOT NULL DEFAULT 0,   -- nechta Watt o'qishi o'rtachalangan
            energiya_kwh REAL NOT NULL,        -- watt * davomiylik / 3 600 000
            UNIQUE (qurilma_id, vaqt_boshi),   -- bir oyna ikki marta yozilmasin
            FOREIGN KEY (qurilma_id) REFERENCES qurilma(id) ON DELETE CASCADE
        )
    """)
    # Eslatma: UNIQUE (qurilma_id, vaqt_boshi) o'zi indeks ham yaratadi,
    # shuning uchun davr bo'yicha so'rovlar tez ishlaydi.

    # Tarmoq (brauzer) orqali kelgan o'qishlar: har qator = bitta o'qish
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tarmoq_olchov (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            qurilma_id INTEGER NOT NULL,
            vaqt TEXT NOT NULL,                -- ISO: YYYY-MM-DDTHH:MM:SS
            foiz REAL,                         -- batareya darajasi (%), bo'lmasa NULL
            zaryadda INTEGER NOT NULL DEFAULT 0,
            qolgan_s REAL,                     -- brauzer bergan qolgan vaqt (s), bo'lmasa NULL
            watt REAL NOT NULL,
            manba TEXT NOT NULL CHECK (manba IN ('batareya', 'tur')),
            kwh REAL NOT NULL DEFAULT 0,       -- shu o'qish davriga to'g'ri kelgan energiya
            FOREIGN KEY (qurilma_id) REFERENCES qurilma(id) ON DELETE CASCADE
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS ix_tarmoq_qurilma "
                "ON tarmoq_olchov(qurilma_id, id)")

    conn.commit()


def init_db():
    """Jadvallarni yaratadi (agar mavjud bo'lmasa). Oldingi nom saqlandi."""
    conn = get_connection()
    sxema_yarat(conn)
    conn.close()


# ---------------------------------------------------------
# QURILMALAR
# ---------------------------------------------------------

def qurilma_yarat_yoki_ol(conn, nomi, turi="Kompyuter", nominal_watt=65.0,
                          olchov_turi="real"):
    """
    Shu nomli va turdagi qurilma bor bo'lsa, uning id sini qaytaradi,
    yo'q bo'lsa yaratadi. Shunda o'lchagich har ishga tushganda qayta yaratmaydi.

    nominal_watt: taxminiy adapter quvvati; hisoblashda ISHLATILMAYDI
    (energiya haqiqiy o'lchovdan chiqadi).
    """
    if olchov_turi not in OLCHOV_TURLARI:
        raise ValueError(f"olchov_turi {OLCHOV_TURLARI} dan biri bo'lishi kerak")
    cur = conn.cursor()
    cur.execute("SELECT id FROM qurilma WHERE nomi = ? AND olchov_turi = ?",
                (nomi, olchov_turi))
    qator = cur.fetchone()
    if qator is not None:
        return qator[0]
    cur.execute(
        "INSERT INTO qurilma (nomi, turi, quvvat_watt, olchov_turi) VALUES (?, ?, ?, ?)",
        (nomi, turi, nominal_watt, olchov_turi),
    )
    conn.commit()
    return cur.lastrowid


def demo_tozala(conn):
    """
    Faqat DEMO qurilmalarni (va ularga bog'liq yozuvlarni) o'chiradi.
    Real qurilma va uning o'lchovlariga tegmaydi (NT-7).
    Qaytaradi: o'chirilgan demo qurilmalar soni.
    """
    cur = conn.cursor()
    cur.execute("DELETE FROM qurilma WHERE olchov_turi = 'demo'")  # CASCADE: loglar ham
    soni = cur.rowcount
    # Hech bir qurilma ishlatmayotgan bo'limlarni ham tozalaymiz
    cur.execute("""
        DELETE FROM bolim
        WHERE id NOT IN (SELECT bolim_id FROM qurilma WHERE bolim_id IS NOT NULL)
    """)
    conn.commit()
    return soni


# ---------------------------------------------------------
# O'LCHOVLAR
# ---------------------------------------------------------

def oyna_yoz(conn, qurilma_id, oyna, manba, watt):
    """
    Bitta oynani olchov jadvaliga yozadi.
    kWh bu yerda hisoblanadi: watt * HAQIQIY davomiylik / 3 600 000.

    Qaytaradi: True (yozildi) yoki False (bu oyna allaqachon yozilgan).
    Noto'g'ri manba yoki mavjud bo'lmagan qurilma esa xato (IntegrityError) beradi.
    """
    kwh = energiya_kwh(watt, oyna.davomiylik_s)
    cur = conn.cursor()
    # ON CONFLICT ... DO NOTHING faqat TAKRORIY oynani (UNIQUE) jimgina o'tkazib yuboradi.
    # Boshqa xatolar (noto'g'ri manba, mavjud bo'lmagan qurilma) esa ko'rinib turadi.
    # DIQQAT: "INSERT OR IGNORE" bunday xatolarni ham YUTIB YUBORARDI.
    cur.execute(
        """
        INSERT INTO olchov
            (qurilma_id, vaqt_boshi, vaqt_oxiri, cpu_ortacha, watt_ortacha,
             manba, oqishlar_soni, energiya_kwh)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (qurilma_id, vaqt_boshi) DO NOTHING
        """,
        (qurilma_id,
         oyna.vaqt_boshi.isoformat(timespec="seconds"),
         oyna.vaqt_oxiri.isoformat(timespec="seconds"),
         oyna.cpu_ortacha, watt, manba, oyna.oqishlar_soni, kwh),
    )
    conn.commit()
    return cur.rowcount == 1


def kwh_yigindi(conn, qurilma_id, boshlanish, tugash):
    """
    [boshlanish, tugash) davr uchun jami energiya (kWh).
    Sanalar ISO matn: '2026-10-28' yoki '2026-10-28T09:00:00'
    (ISO matnlar tartib bo'yicha to'g'ri solishtiriladi).
    """
    cur = conn.cursor()
    cur.execute(
        """
        SELECT COALESCE(SUM(energiya_kwh), 0) FROM olchov
        WHERE qurilma_id = ? AND vaqt_boshi >= ? AND vaqt_boshi < ?
        """,
        (qurilma_id, boshlanish, tugash),
    )
    return cur.fetchone()[0]


def kwh_manba_boyicha(conn, qurilma_id, boshlanish, tugash):
    """
    Davr energiyasi manba bo'yicha: {'batareya': ..., 'model': ...}.
    Hisobotda "qancha qismi haqiqiy o'lchov, qancha qismi model" ni ko'rsatish uchun.
    """
    cur = conn.cursor()
    cur.execute(
        """
        SELECT manba, SUM(energiya_kwh) FROM olchov
        WHERE qurilma_id = ? AND vaqt_boshi >= ? AND vaqt_boshi < ?
        GROUP BY manba
        """,
        (qurilma_id, boshlanish, tugash),
    )
    return {manba: kwh for manba, kwh in cur.fetchall()}


# CO2 emissiya koeffitsiyenti: 1 kWh energiya ishlab chiqarishda o'rtacha chiqadigan CO2 (kg)
# Bu qiymat mamlakat energiya manbasiga qarab farq qiladi (O'zbekiston uchun taxminiy o'rtacha)
CO2_KOEFFITSIYENT = 0.5  # kg CO2 / kWh


# ---------------------------------------------------------
# PAROLLAR
# ---------------------------------------------------------

def _hash_bormi(parol):
    return parol.startswith(("scrypt:", "pbkdf2:"))


def parollarni_hashla(conn):
    """Ochiq matn ko'rinishidagi eski parollarni xeshlaydi. Qaytaradi: o'zgartirilganlar soni."""
    from werkzeug.security import generate_password_hash
    cur = conn.cursor()
    cur.execute("SELECT id, parol FROM foydalanuvchi")
    soni = 0
    for qator in cur.fetchall():
        if not _hash_bormi(qator["parol"]):
            cur.execute("UPDATE foydalanuvchi SET parol = ? WHERE id = ?",
                        (generate_password_hash(qator["parol"]), qator["id"]))
            soni += 1
    conn.commit()
    return soni


def admin_ornat(conn, login, parol):
    """Admin foydalanuvchini yaratadi yoki parolini yangilaydi (xeshlangan holda)."""
    from werkzeug.security import generate_password_hash
    xesh = generate_password_hash(parol)
    cur = conn.cursor()
    cur.execute("SELECT id FROM foydalanuvchi WHERE login = ?", (login,))
    if cur.fetchone():
        cur.execute("UPDATE foydalanuvchi SET parol = ?, rol = 'admin' WHERE login = ?",
                    (xesh, login))
    else:
        cur.execute("INSERT INTO foydalanuvchi (login, parol, rol) VALUES (?, ?, 'admin')",
                    (login, xesh))
    conn.commit()


def parol_tekshir(conn, login, parol):
    """Login/parol to'g'rimi? To'g'ri bo'lsa foydalanuvchi qatorini, aks holda None."""
    from werkzeug.security import check_password_hash
    cur = conn.cursor()
    cur.execute("SELECT * FROM foydalanuvchi WHERE login = ?", (login,))
    u = cur.fetchone()
    if u is None or not _hash_bormi(u["parol"]):
        return None
    return u if check_password_hash(u["parol"], parol) else None


# ---------------------------------------------------------
# TARMOQ (BRAUZER) QURILMALARI
# ---------------------------------------------------------

def tarmoq_qurilma_yarat(conn, nomi, turi, quvvat_watt, sigim_wh, brauzer="", vaqt=None):
    """Havola orqali ro'yxatdan o'tgan qurilmani yaratadi. Qaytaradi: (id, token)."""
    import secrets
    from datetime import datetime
    token = secrets.token_urlsafe(16)
    vaqt = vaqt or datetime.now().isoformat(timespec="seconds")
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO qurilma (nomi, turi, quvvat_watt, olchov_turi, token,
                                sigim_wh, oxirgi_aloqa, brauzer)
           VALUES (?, ?, ?, 'tarmoq', ?, ?, ?, ?)""",
        (nomi, turi, quvvat_watt, token, sigim_wh, vaqt, brauzer[:120]),
    )
    conn.commit()
    return cur.lastrowid, token


def tarmoq_qurilma_ol(conn, token):
    """Token bo'yicha tarmoq qurilmasi (yoki None)."""
    if not token:
        return None
    cur = conn.cursor()
    cur.execute("SELECT * FROM qurilma WHERE token = ? AND olchov_turi = 'tarmoq'", (token,))
    return cur.fetchone()


def tarmoq_qurilmalar_soni(conn):
    return conn.execute("SELECT COUNT(*) FROM qurilma WHERE olchov_turi = 'tarmoq'").fetchone()[0]


def tarmoq_olchov_yoz(conn, qurilma_id, vaqt, foiz, zaryadda, qolgan_s, watt, manba,
                      sakla=500, maks_oraliq_s=60):
    """
    Bitta o'qishni yozadi. kWh oldingi o'qish bilan oraliqdan hisoblanadi
    (oraliq maks_oraliq_s bilan cheklanadi: uzilishda "uyqu vaqti" sanalmaydi).
    Har qurilma uchun oxirgi `sakla` ta o'qish saqlanadi; jami kWh esa qurilma.jami_kwh da to'planadi.
    """
    from datetime import datetime
    from hisob import energiya_kwh as _kwh
    cur = conn.cursor()
    cur.execute("SELECT vaqt FROM tarmoq_olchov WHERE qurilma_id = ? ORDER BY id DESC LIMIT 1",
                (qurilma_id,))
    oxirgi = cur.fetchone()
    kwh = 0.0
    if oxirgi:
        dt = (datetime.fromisoformat(vaqt) - datetime.fromisoformat(oxirgi["vaqt"])).total_seconds()
        kwh = _kwh(watt, max(0.0, min(dt, maks_oraliq_s)))
    cur.execute(
        """INSERT INTO tarmoq_olchov (qurilma_id, vaqt, foiz, zaryadda, qolgan_s, watt, manba, kwh)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (qurilma_id, vaqt, foiz, 1 if zaryadda else 0, qolgan_s, watt, manba, kwh),
    )
    cur.execute("UPDATE qurilma SET oxirgi_aloqa = ?, jami_kwh = jami_kwh + ? WHERE id = ?",
                (vaqt, kwh, qurilma_id))
    cur.execute(
        """DELETE FROM tarmoq_olchov WHERE qurilma_id = ? AND id NOT IN
           (SELECT id FROM tarmoq_olchov WHERE qurilma_id = ? ORDER BY id DESC LIMIT ?)""",
        (qurilma_id, qurilma_id, sakla),
    )
    conn.commit()
    return kwh


def tarmoq_oxirgilar(conn, qurilma_id, n=5):
    """Oxirgi n ta o'qish (eskidan yangiga)."""
    cur = conn.cursor()
    cur.execute("SELECT * FROM tarmoq_olchov WHERE qurilma_id = ? ORDER BY id DESC LIMIT ?",
                (qurilma_id, n))
    return list(reversed(cur.fetchall()))


def tarmoq_jami_kwh(conn, qurilma_id):
    """Qurilmaning ulangandan beri jami energiyasi (kWh). Eski o'qishlar o'chirilsa ham saqlanadi."""
    return conn.execute("SELECT jami_kwh FROM qurilma WHERE id = ?", (qurilma_id,)).fetchone()[0]
