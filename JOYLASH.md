# Yashil IT — ommaviy havolaga chiqarish

## 0. Bir marta: kutubxonalar
```
cd D:\yashil-it
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest          # hammasi o'tishi kerak
```

## 1. Tezkor yo'l: o'z kompyuteringizdan HTTPS havola (ustozga ko'rsatish uchun)
Kompyuter yoqiq va dastur ishlab turgan vaqtda havola ishlaydi.

Terminal 1 (ilova):
```
$env:ADMIN_PAROL = "o'zingiz o'ylab topgan KUCHLI parol"
$env:YASHIL_PUBLIC = "1"
$env:SECRET_KEY = "uzun tasodifiy matn"
python app.py
```
Terminal 2 (havola):
```
winget install Cloudflare.cloudflared      # bir marta
cloudflared tunnel --url http://127.0.0.1:5000
```
U `https://....trycloudflare.com` ko'rinishidagi havola beradi.
- Ustozga: `https://....trycloudflare.com/ulash`
- Siz admin sifatida: `https://....trycloudflare.com/login` (login: `admin`, parol: yuqoridagi)

> Eslatma: `YASHIL_PUBLIC=1` da admin cookie faqat HTTPS orqali ishlaydi, shuning uchun admin
> kirishni `http://127.0.0.1:5000` emas, aynan `https://` havola orqali qiling.

## 2. Doimiy yo'l: PythonAnywhere (kompyuter o'chiq bo'lsa ham ishlaydi)
1. pythonanywhere.com da bepul hisob oching, "Files" bo'limiga loyiha fayllarini yuklang (`venv`, `*.db`, `__pycache__` siz).
2. "Web" → "Add a new web app" → Flask → Python 3.13 (yoki mavjud eng yangisi).
3. WSGI faylida: `from app import app as application` (loyiha papkasini `sys.path` ga qo'shing).
4. "Web" → "Environment variables": `ADMIN_PAROL`, `SECRET_KEY`, `YASHIL_PUBLIC=1`.
5. Bash konsolida: `pip install --user flask pandas openpyxl psutil`, so'ng "Reload".
Havola: `https://<login>.pythonanywhere.com/ulash`.
(Bepul rejada baza yangi bo'ladi — demo ma'lumot kerak bo'lsa `python seed.py` ni ishga tushiring.)

## Xavfsizlik ro'yxati
- [x] Admin sahifalar login bilan yopilgan; parollar xeshlangan
- [x] O'chirish faqat POST + login
- [x] Maxfiy kalit va admin paroli kodda emas, muhit o'zgaruvchisida
- [x] `debug` faqat `FLASK_DEBUG=1` va ommaviy rejimda hech qachon
- [x] Ro'yxatdan o'tish cheklangan (300 qurilma, kirishlar tekshiriladi)
