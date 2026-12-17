"""
seed.py
Demo uchun bazani boshlang'ich ma'lumotlar bilan to'ldiradi.
Ishga tushirish: python seed.py

MUHIM: faqat DEMO ma'lumotni almashtiradi. Real qurilma va uning
o'lchovlariga (olchov jadvali) TEGMAYDI.
"""
import random
from datetime import date, timedelta
from database import get_connection, init_db, demo_tozala

# Har bir qurilma turi uchun taxminiy quvvat (Watt) - hisobot uchun asos
QURILMA_NAMUNALARI = [
    ("O'quv kompyuter #1", "Kompyuter", 150),
    ("O'quv kompyuter #2", "Kompyuter", 150),
    ("O'quv kompyuter #3", "Kompyuter", 150),
    ("Admin kompyuteri", "Kompyuter", 120),
    ("Asosiy server", "Server", 400),
    ("Zaxira server", "Server", 350),
    ("Bo'lim printeri", "Printer", 60),
    ("Konferens proyektor", "Proyektor", 250),
]

BOLIMLAR = ["Kompyuter sinfi", "Server xonasi", "Ma'muriyat"]


def seed():
    init_db()
    conn = get_connection()
    cur = conn.cursor()

    # Eski DEMO ma'lumotni tozalaymiz (real qurilma va o'lchovlar joyida qoladi)
    o_chirilgan = demo_tozala(conn)

    # Bo'limlarni qo'shish
    bolim_ids = []
    for nomi in BOLIMLAR:
        cur.execute("INSERT INTO bolim (nomi) VALUES (?)", (nomi,))
        bolim_ids.append(cur.lastrowid)
    conn.commit()

    # Demo qurilmalarni qo'shish (olchov_turi = 'demo')
    qurilma_ids = []
    for nomi, turi, quvvat in QURILMA_NAMUNALARI:
        bolim_id = random.choice(bolim_ids)
        cur.execute(
            "INSERT INTO qurilma (nomi, turi, quvvat_watt, bolim_id, holati, olchov_turi) "
            "VALUES (?, ?, ?, ?, ?, 'demo')",
            (nomi, turi, quvvat, bolim_id, "faol"),
        )
        qurilma_ids.append(cur.lastrowid)
    conn.commit()

    # Oxirgi 14 kun uchun energiya loglarini generatsiya qilish
    bugun = date.today()
    for kun_orqaga in range(14):
        sana = bugun - timedelta(days=kun_orqaga)
        for qid in qurilma_ids:
            # har bir qurilma uchun kunlik ish soati taxminiy 4-12 soat oralig'ida
            ish_soati = round(random.uniform(4, 12), 1)
            # qurilma quvvatini olish
            cur.execute("SELECT quvvat_watt FROM qurilma WHERE id = ?", (qid,))
            quvvat = cur.fetchone()["quvvat_watt"]
            energiya_kwh = round((quvvat * ish_soati) / 1000, 3)  # Watt -> kWh formula
            cur.execute(
                "INSERT INTO energiya_log (qurilma_id, sana, ish_soati, energiya_kwh) VALUES (?, ?, ?, ?)",
                (qid, sana.isoformat(), ish_soati, energiya_kwh),
            )
    conn.commit()
    conn.close()
    print(f"Eski demo qurilmalar o'chirildi: {o_chirilgan}. "
          f"Yangi baza: {len(qurilma_ids)} ta demo qurilma, 14 kunlik energiya loglari.")


if __name__ == "__main__":
    seed()