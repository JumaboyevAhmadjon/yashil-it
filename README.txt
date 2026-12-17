"YASHIL IT" ENERGIYA MONITORING TIZIMI — ISHGA TUSHIRISH YO'RIQNOMASI
========================================================================

1) Python o'rnatilganini tekshiring (3.9+):
   python3 --version

2) Loyiha papkasiga kiring:
   cd yashil-it

3) Virtual muhit yarating va faollashtiring:
   python3 -m venv venv
   source venv/bin/activate      (Windows: venv\Scripts\activate)

4) Kerakli kutubxonalarni o'rnating:
   pip install -r requirements.txt

5) Demo ma'lumotlar bilan bazani to'ldiring:
   python3 seed.py

6) Serverni ishga tushiring:
   python3 app.py

7) Brauzerda oching:
   http://127.0.0.1:5000

FAYLLAR TUZILISHI
-----------------
app.py            - asosiy Flask ilovasi (marshrutlar, biznes-mantiq)
database.py       - SQLite bazasi bilan ishlash, jadval sxemalari
seed.py           - demo ma'lumotlar generatori
templates/        - HTML sahifalar (Jinja2)
static/style.css  - dizayn

QO'SHIMCHA RIVOJLANTIRISH G'OYALARI (agar vaqtingiz bo'lsa)
-------------------------------------------------------------
- Login/autentifikatsiya tizimi qo'shish (admin/menejer/xodim rollari)
- PDF/Excel eksport funksiyasi (hisobotlar sahifasida)
- Real IoT sensor integratsiyasi (masalan, smart rozetka orqali)
- E-mail orqali avtomatik ogohlantirish yuborish
