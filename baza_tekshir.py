"""
baza_tekshir.py
Haqiqiy bazani yangi sxemaga o'tkazadi (migratsiya) va natijani ko'rsatadi.
"""
import database

conn = database.get_connection()
database.sxema_yarat(conn)

jadvallar = [r[0] for r in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print("Jadvallar:", jadvallar)

qurilmalar = conn.execute("SELECT id, nomi, olchov_turi FROM qurilma").fetchall()
print(f"Qurilmalar (jami {len(qurilmalar)}):")
for q in qurilmalar:
    print("  ", tuple(q))
conn.close()