"""
database.py
Ma'lumotlar bazasi bilan ishlash uchun yordamchi modul.
SQLite ishlatamiz - alohida server kerak emas, fayl ko'rinishida saqlanadi.
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "yashil_it.db")


def get_connection():
    """Bazaga ulanish yaratadi va qatorlarni lug'at (dict) ko'rinishida qaytaradi."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # natijalarni name orqali olish uchun (row['nomi'])
    conn.execute("PRAGMA foreign_keys = ON")  # bog'liqlikni tekshirishni yoqish
    return conn


def init_db():
    """Jadvallarni yaratadi (agar mavjud bo'lmasa)."""
    conn = get_connection()
    cur = conn.cursor()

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
            FOREIGN KEY (bolim_id) REFERENCES bolim(id)
        )
    """)

    # Energiya sarfi loglari (har bir qurilma uchun kunlik yozuv)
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

    conn.commit()
    conn.close()


# CO2 emissiya koeffitsiyenti: 1 kWh energiya ishlab chiqarishda o'rtacha chiqadigan CO2 (kg)
# Bu qiymat mamlakat energiya manbasiga qarab farq qiladi (O'zbekiston uchun taxminiy o'rtacha)
CO2_KOEFFITSIYENT = 0.5  # kg CO2 / kWh
