"""
app.py
"Yashil IT" energiya monitoring tizimining asosiy Flask ilovasi.

Ikki qism bor:
  1) OMMAVIY: bosh sahifa (/) va qurilmani ulash (/ulash) — havolani olgan har kim kiradi,
     qurilmasini ro'yxatdan o'tkazadi va o'z quvvat sarfini ko'radi.
  2) ADMIN (login kerak): panel, qurilmalar, ulangan qurilmalar, real vaqt, hisobotlar.

Sozlamalar muhit o'zgaruvchilari orqali (kodga parol yozilmaydi):
  SECRET_KEY, ADMIN_LOGIN (standart: admin), ADMIN_PAROL, YASHIL_PUBLIC=1, YASHIL_DB, FLASK_DEBUG
"""
import io
import json
import os
import secrets
import time
from datetime import date, timedelta, datetime
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for, jsonify,
                   session, send_file, abort)

import database
from database import get_connection, init_db, db_session, CO2_KOEFFITSIYENT
from monitor import taxminiy_quvvatni_hisobla
import taxmin
from hisob import co2_kg

BU_YERDA = os.path.dirname(os.path.abspath(__file__))
OMMAVIY = os.environ.get("YASHIL_PUBLIC") == "1"          # internetga ochiq rejim
ELEKTR_TARIFI_SOM = 450

app = Flask(__name__)
# Maxfiy kalit muhitdan olinadi; bo'lmasa har ishga tushishda tasodifiy (sessiyalar qayta ishga tushganda tugaydi)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",          # boshqa saytdan yuborilgan POST larga qarshi
    SESSION_COOKIE_SECURE=OMMAVIY,          # HTTPS da ishlaydigan rejimda faqat HTTPS orqali
    MAX_CONTENT_LENGTH=64 * 1024,           # katta so'rovlarni rad etish
)

# Ommaviy ro'yxatdan o'tishga cheklovlar (bazani to'ldirib yuborishdan himoya)
MAKS_TARMOQ_QURILMA = 300
RUXSAT_TURLAR = tuple(taxmin.TURLAR.keys())
ONLAYN_CHEGARA_S = 30

_login_urinish = {}   # ip -> [vaqtlar]  (oddiy xotiradagi cheklov)


def _ip():
    return request.headers.get("X-Forwarded-For", request.remote_addr or "?").split(",")[0].strip()


def _urinish_ruxsatmi(ip):
    hozir = time.time()
    royxat = [t for t in _login_urinish.get(ip, []) if hozir - t < 600]
    _login_urinish[ip] = royxat
    return len(royxat) < 8


def _xato_urinish(ip):
    _login_urinish.setdefault(ip, []).append(time.time())


def login_talab(f):
    """Faqat kirgan (admin) foydalanuvchi uchun marshrut."""
    @wraps(f)
    def ichki(*a, **kw):
        if not session.get("user"):
            if request.path.startswith("/api/"):
                return jsonify({"xato": "Kirish talab qilinadi"}), 401
            return redirect(url_for("login", next=request.path))
        return f(*a, **kw)
    return ichki


def baza_tayyorla():
    """Jadvallarni yaratadi, parollarni xeshlaydi, muhitdagi admin parolini o'rnatadi."""
    init_db()
    with db_session() as conn:
        database.parollarni_hashla(conn)
        parol = os.environ.get("ADMIN_PAROL")
        if parol:
            database.admin_ornat(conn, os.environ.get("ADMIN_LOGIN", "admin"), parol)


def model_malumoti():
    """Real o'lchovdan olingan kalibrlash natijasi (landing sahifada ko'rsatiladi)."""
    try:
        with open(os.path.join(BU_YERDA, "model_koeffitsiyent.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def umumiy_statistika():
    """Dashboard uchun umumiy ko'rsatkichlarni hisoblaydi."""
    with db_session() as conn:
        cur = conn.cursor()

        cur.execute("SELECT COALESCE(SUM(energiya_kwh), 0) AS jami FROM energiya_log")
        jami_energiya = cur.fetchone()["jami"]

        cur.execute("SELECT COUNT(*) AS soni FROM qurilma")
        qurilmalar_soni = cur.fetchone()["soni"]

    jami_co2 = round(jami_energiya * CO2_KOEFFITSIYENT, 2)
    jami_pul = round(jami_energiya * ELEKTR_TARIFI_SOM, 0)

    return {
        "jami_energiya": round(jami_energiya, 2),
        "jami_co2": jami_co2,
        "jami_pul": int(jami_pul),
        "qurilmalar_soni": qurilmalar_soni,
        "daraxt_ekvivalenti": round(jami_co2 / 21, 1),
    }


def haftalik_grafik_malumotlari():
    """Oxirgi 7 kunlik energiya sarfini kun bo'yicha yig'adi (Chart.js uchun)."""
    with db_session() as conn:
        cur = conn.cursor()

        natija = []
        for kun_orqaga in range(6, -1, -1):
            sana = (date.today() - timedelta(days=kun_orqaga)).isoformat()
            cur.execute(
                "SELECT COALESCE(SUM(energiya_kwh), 0) AS kunlik FROM energiya_log WHERE sana = ?",
                (sana,),
            )
            kunlik = cur.fetchone()["kunlik"]
            natija.append({"sana": sana, "energiya": round(kunlik, 2)})

    return natija


def tavsiyalarni_generatsiya_qil():
    """Oddiy qoidaga asoslangan tavsiya tizimi."""
    with db_session() as conn:
        cur = conn.cursor()

        cur.execute("""
            SELECT q.id, q.nomi, q.turi, AVG(e.ish_soati) AS ortacha_soat
            FROM qurilma q
            JOIN energiya_log e ON e.qurilma_id = q.id
            GROUP BY q.id
        """)
        qatorlar = cur.fetchall()

    tavsiyalar = []
    for r in qatorlar:
        ortacha = r["ortacha_soat"] or 0
        if ortacha > 10:
            tavsiyalar.append({
                "qurilma": r["nomi"],
                "daraja": "yuqori",
                "matn": f"\"{r['nomi']}\" kuniga o'rtacha {ortacha:.1f} soat ishlaydi. "
                        f"Uyqu rejimi (sleep mode) yoqilganini tekshiring."
            })
        elif r["turi"] == "Server" and ortacha < 6:
            tavsiyalar.append({
                "qurilma": r["nomi"],
                "daraja": "orta",
                "matn": f"\"{r['nomi']}\" kam yuklangan ko'rinadi. Virtualizatsiya orqali "
                        f"boshqa xizmatlar bilan birlashtirishni ko'rib chiqing."
            })

    if not tavsiyalar:
        tavsiyalar.append({
            "qurilma": "-", "daraja": "past",
            "matn": "Hozircha barcha qurilmalar me'yorida ishlamoqda. Yaxshi natija!"
        })
    return tavsiyalar


# ---------------------------------------------------------
# AUTENTIFIKATSIYA MARSHRUTLARI
# ---------------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        ip = _ip()
        if not _urinish_ruxsatmi(ip):
            return render_template("login.html", error="Juda ko'p urinish. 10 daqiqadan keyin qayta urining."), 429
        login_val = request.form.get("login", "").strip()
        parol = request.form.get("parol", "")

        if OMMAVIY and not os.environ.get("ADMIN_PAROL"):
            error = "Admin paroli sozlanmagan (ADMIN_PAROL)."
        else:
            with db_session() as conn:
                user = database.parol_tekshir(conn, login_val, parol)
            if user:
                session.clear()
                session["user"] = user["login"]
                session["rol"] = user["rol"]
                nxt = request.args.get("next", "")
                if not nxt.startswith("/") or nxt.startswith("//"):
                    nxt = url_for("dashboard")
                return redirect(nxt)
            _xato_urinish(ip)
            error = "Login yoki parol noto'g'ri!"

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("bosh"))


# ---------------------------------------------------------
# OMMAVIY MARSHRUTLAR
# ---------------------------------------------------------

@app.route("/")
def bosh():
    return render_template("bosh.html", model=model_malumoti())


@app.route("/ulash")
def ulash():
    return render_template("ulash.html", turlar=taxmin.TURLAR)


def _json_tana():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


def _son(v, kichik, katta):
    """Raqamni tekshiradi: yaroqli bo'lsa float, aks holda None."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    v = float(v)
    return v if kichik <= v <= katta else None


@app.route("/api/ulash/royxat", methods=["POST"])
def api_ulash_royxat():
    d = _json_tana()
    nomi = str(d.get("nomi", "")).strip()[:40]
    turi = d.get("turi")
    if not nomi:
        return jsonify({"xato": "Qurilma nomini kiriting"}), 400
    if turi not in RUXSAT_TURLAR:
        return jsonify({"xato": "Qurilma turi noto'g'ri"}), 400
    sigim = taxmin.sigimni_tozala(d.get("sigim_wh"), turi)
    with db_session() as conn:
        if database.tarmoq_qurilmalar_soni(conn) >= MAKS_TARMOQ_QURILMA:
            return jsonify({"xato": "Qurilmalar limiti to'ldi. Administratorga murojaat qiling."}), 429
        qid, token = database.tarmoq_qurilma_yarat(
            conn, nomi, turi, taxmin.namunaviy_watt(turi), sigim,
            brauzer=request.headers.get("User-Agent", ""))
    return jsonify({"token": token, "id": qid, "sigim_wh": sigim})


@app.route("/api/ulash/<token>/olchov", methods=["POST"])
def api_ulash_olchov(token):
    d = _json_tana()
    foiz = _son(d.get("foiz"), 0, 100)                 # batareya darajasi (%), None = noma'lum
    qolgan = d.get("qolgan_s")
    qolgan = _son(qolgan, 1, 10**7)                    # Infinity JSON da null bo'lib keladi
    zaryadda = bool(d.get("zaryadda"))
    with db_session() as conn:
        q = database.tarmoq_qurilma_ol(conn, token)
        if q is None:
            return jsonify({"xato": "Qurilma topilmadi"}), 404
        hozir = datetime.now()
        oxirgi = database.tarmoq_oxirgilar(conn, q["id"], 1)
        if oxirgi and (hozir - datetime.fromisoformat(oxirgi[0]["vaqt"])).total_seconds() < 2:
            return jsonify({"xato": "Juda tez-tez yuborilmoqda"}), 429
        watt, manba = taxmin.hisobla(q["turi"], q["sigim_wh"], foiz, zaryadda, qolgan)
        database.tarmoq_olchov_yoz(conn, q["id"], hozir.isoformat(timespec="seconds"),
                                   foiz, zaryadda, qolgan, watt, manba)
        oxirgilar = database.tarmoq_oxirgilar(conn, q["id"], 5)
        tekis = taxmin.tekislash([r["watt"] for r in oxirgilar if r["manba"] == manba])
        jami = database.tarmoq_jami_kwh(conn, q["id"])
    return jsonify({"watt": watt, "tekis_watt": tekis, "manba": manba,
                    "jami_kwh": round(jami, 6), "co2_kg": round(co2_kg(jami, CO2_KOEFFITSIYENT), 6)})


@app.route("/api/ulash/<token>/tarix")
def api_ulash_tarix(token):
    with db_session() as conn:
        q = database.tarmoq_qurilma_ol(conn, token)
        if q is None:
            return jsonify({"xato": "Qurilma topilmadi"}), 404
        qatorlar = database.tarmoq_oxirgilar(conn, q["id"], 60)
        jami = database.tarmoq_jami_kwh(conn, q["id"])
        natija = {"nomi": q["nomi"], "turi": q["turi"], "sigim_wh": q["sigim_wh"],
                  "jami_kwh": round(jami, 6),
                  "tarix": [{"vaqt": r["vaqt"], "watt": r["watt"], "foiz": r["foiz"],
                             "manba": r["manba"]} for r in qatorlar]}
    return jsonify(natija)


@app.route("/api/ulash/<token>/ochirish", methods=["POST"])
def api_ulash_ochirish(token):
    """Foydalanuvchi o'z qurilmasini (tokeni orqali) o'chirib tashlashi mumkin."""
    with db_session() as conn:
        q = database.tarmoq_qurilma_ol(conn, token)
        if q is None:
            return jsonify({"xato": "Qurilma topilmadi"}), 404
        conn.execute("DELETE FROM qurilma WHERE id = ?", (q["id"],))
    return jsonify({"ok": True})


# ---------------------------------------------------------
# ADMIN: ULANGAN (TARMOQ) QURILMALAR
# ---------------------------------------------------------

def _ulangan_royxat(conn):
    hozir = datetime.now()
    cur = conn.cursor()
    cur.execute("SELECT * FROM qurilma WHERE olchov_turi = 'tarmoq' ORDER BY oxirgi_aloqa DESC")
    natija = []
    for q in cur.fetchall():
        oxirgilar = database.tarmoq_oxirgilar(conn, q["id"], 5)
        oxirgi = oxirgilar[-1] if oxirgilar else None
        try:
            yosh = (hozir - datetime.fromisoformat(q["oxirgi_aloqa"])).total_seconds()
        except (TypeError, ValueError):
            yosh = None
        manba = oxirgi["manba"] if oxirgi else None
        tekis = taxmin.tekislash([r["watt"] for r in oxirgilar if r["manba"] == manba])
        natija.append({
            "id": q["id"], "nomi": q["nomi"], "turi": q["turi"],
            "onlayn": yosh is not None and yosh <= ONLAYN_CHEGARA_S,
            "yosh_s": None if yosh is None else int(yosh),
            "foiz": oxirgi["foiz"] if oxirgi else None,
            "zaryadda": bool(oxirgi["zaryadda"]) if oxirgi else None,
            "watt": tekis, "manba": manba,
            "jami_kwh": round(q["jami_kwh"], 6),
        })
    return natija


@app.route("/ulangan")
@login_talab
def ulangan_sahifa():
    return render_template("ulangan.html")


@app.route("/api/ulangan")
@login_talab
def api_ulangan():
    with db_session() as conn:
        royxat = _ulangan_royxat(conn)
    onlayn = [r for r in royxat if r["onlayn"]]
    jami_kwh = sum(r["jami_kwh"] for r in royxat)
    return jsonify({
        "qurilmalar": royxat,
        "onlayn_soni": len(onlayn),
        "jami_watt": round(sum(r["watt"] or 0 for r in onlayn), 2),
        "jami_kwh": round(jami_kwh, 6),
        "jami_co2": round(co2_kg(jami_kwh, CO2_KOEFFITSIYENT), 6),
    })


@app.route("/api/ulangan/<int:qurilma_id>/tarix")
@login_talab
def api_ulangan_tarix(qurilma_id):
    with db_session() as conn:
        q = conn.execute("SELECT id FROM qurilma WHERE id = ? AND olchov_turi = 'tarmoq'",
                         (qurilma_id,)).fetchone()
        if q is None:
            return jsonify({"xato": "Qurilma topilmadi"}), 404
        qatorlar = database.tarmoq_oxirgilar(conn, qurilma_id, 60)
    return jsonify([{"vaqt": r["vaqt"], "watt": r["watt"], "manba": r["manba"]} for r in qatorlar])


# ---------------------------------------------------------
# ADMIN PANEL (oldingi marshrutlar, endi himoyalangan)
# ---------------------------------------------------------

@app.route("/panel")
@login_talab
def dashboard():
    statistika = umumiy_statistika()
    tavsiyalar = tavsiyalarni_generatsiya_qil()
    return render_template("dashboard.html", stat=statistika, tavsiyalar=tavsiyalar, tarif=ELEKTR_TARIFI_SOM)


@app.route("/api/chart-data")
@login_talab
def api_chart_data():
    return jsonify(haftalik_grafik_malumotlari())


@app.route("/qurilmalar")
@login_talab
def qurilmalar_royxati():
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT q.*, b.nomi AS bolim_nomi,
                   COALESCE(SUM(e.energiya_kwh), 0) AS jami_energiya
            FROM qurilma q
            LEFT JOIN bolim b ON b.id = q.bolim_id
            LEFT JOIN energiya_log e ON e.qurilma_id = q.id
            GROUP BY q.id
            ORDER BY jami_energiya DESC
        """)
        qurilmalar = cur.fetchall()

        cur.execute("SELECT * FROM bolim")
        bolimlar = cur.fetchall()

    return render_template("qurilmalar.html", qurilmalar=qurilmalar, bolimlar=bolimlar)


@app.route("/qurilmalar/qoshish", methods=["POST"])
@login_talab
def qurilma_qoshish():
    nomi = request.form.get("nomi", "").strip()
    turi = request.form.get("turi", "").strip()
    quvvat_str = request.form.get("quvvat_watt", "0")
    bolim_id = request.form.get("bolim_id") or None
    holati = request.form.get("holati", "faol")
    is_local = 1 if request.form.get("is_local") == "on" else 0

    if not nomi or not turi:
        return "Xato: Qurilma nomi va turi kiritilishi shart!", 400

    try:
        quvvat = float(quvvat_str)
        if quvvat <= 0:
            raise ValueError()
    except ValueError:
        return "Xato: Quvvat musbat raqam bo'lishi kerak!", 400

    with db_session() as conn:
        cur = conn.cursor()
        if is_local:
            cur.execute("UPDATE qurilma SET is_local = 0")

        cur.execute(
            "INSERT INTO qurilma (nomi, turi, quvvat_watt, bolim_id, holati, is_local, olchov_turi) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (nomi, turi, quvvat, bolim_id, holati, is_local, "real" if is_local else "demo"),
        )

    return redirect(url_for("qurilmalar_royxati"))


@app.route("/qurilmalar/tahrirlash/<int:id>", methods=["GET", "POST"])
@login_talab
def qurilmani_tahrirlash(id):
    with db_session() as conn:
        cur = conn.cursor()
        if request.method == "POST":
            nomi = request.form.get("nomi", "").strip()
            turi = request.form.get("turi", "").strip()
            try:
                quvvat = float(request.form.get("quvvat_watt", 0))
                if quvvat <= 0 or not nomi or not turi:
                    raise ValueError()
            except ValueError:
                return "Xato: nomi, turi va musbat quvvat kiritilishi shart!", 400
            bolim_id = request.form.get("bolim_id") or None
            holati = request.form.get("holati", "faol")
            is_local = 1 if request.form.get("is_local") == "on" else 0

            if is_local:
                cur.execute("UPDATE qurilma SET is_local = 0")

            cur.execute("""
                UPDATE qurilma SET nomi = ?, turi = ?, quvvat_watt = ?, bolim_id = ?, holati = ?, is_local = ?,
                       olchov_turi = CASE WHEN ? = 1 THEN 'real' ELSE olchov_turi END
                WHERE id = ?
            """, (nomi, turi, quvvat, bolim_id, holati, is_local, is_local, id))
            return redirect(url_for("qurilmalar_royxati"))

        cur.execute("SELECT * FROM qurilma WHERE id = ?", (id,))
        qurilma = cur.fetchone()
        if qurilma is None:
            abort(404)
        cur.execute("SELECT * FROM bolim")
        bolimlar = cur.fetchall()

    return render_template("qurilmani_tahrirlash.html", qurilma=qurilma, bolimlar=bolimlar)


@app.route("/qurilmalar/ochirish/<int:id>", methods=["POST"])
@login_talab
def qurilmani_ochirish(id):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM qurilma WHERE id = ?", (id,))
    return redirect(url_for("qurilmalar_royxati"))


@app.route("/hisobotlar")
@login_talab
def hisobotlar():
    boshlanish = request.args.get("boshlanish", (date.today() - timedelta(days=7)).isoformat())
    tugash = request.args.get("tugash", date.today().isoformat())

    if boshlanish > tugash:
        boshlanish, tugash = tugash, boshlanish

    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT q.nomi AS qurilma_nomi, e.sana, e.ish_soati, e.energiya_kwh
            FROM energiya_log e
            JOIN qurilma q ON q.id = e.qurilma_id
            WHERE e.sana BETWEEN ? AND ?
            ORDER BY e.sana DESC
        """, (boshlanish, tugash))
        loglar = cur.fetchall()

        cur.execute("""
            SELECT COALESCE(SUM(energiya_kwh),0) AS jami FROM energiya_log
            WHERE sana BETWEEN ? AND ?
        """, (boshlanish, tugash))
        jami = cur.fetchone()["jami"]

    jami_kwh = round(jami, 2)
    jami_som = int(jami_kwh * ELEKTR_TARIFI_SOM)

    return render_template(
        "hisobotlar.html", loglar=loglar, boshlanish=boshlanish, tugash=tugash,
        jami=jami_kwh, jami_co2=round(jami_kwh * CO2_KOEFFITSIYENT, 2), jami_som=jami_som
    )


@app.route("/hisobotlar/excel")
@login_talab
def excel_export():
    boshlanish = request.args.get("boshlanish", (date.today() - timedelta(days=7)).isoformat())
    tugash = request.args.get("tugash", date.today().isoformat())

    import pandas as pd   # faqat shu yerda kerak: pandas yo'q bo'lsa ham ilova ishga tushadi
    with db_session() as conn:
        query = """
            SELECT q.nomi AS "Qurilma", e.sana AS "Sana", e.ish_soati AS "Ish soati", e.energiya_kwh AS "Energiya (kWh)"
            FROM energiya_log e
            JOIN qurilma q ON q.id = e.qurilma_id
            WHERE e.sana BETWEEN ? AND ?
            ORDER BY e.sana DESC
        """
        df = pd.read_sql_query(query, conn, params=(boshlanish, tugash))

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Hisobot")
    output.seek(0)

    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"yashil_it_hisobot_{boshlanish}_to_{tugash}.xlsx"
    )


@app.route("/real-vaqt")
@login_talab
def real_vaqt_sahifa():
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM qurilma WHERE olchov_turi != 'tarmoq' ORDER BY nomi")
        qurilmalar = cur.fetchall()

    return render_template("real_vaqt.html", qurilmalar=qurilmalar)


@app.route("/api/real-vaqt/<int:qurilma_id>")
@login_talab
def api_real_vaqt(qurilma_id):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM qurilma WHERE id = ?", (qurilma_id,))
        qurilma = cur.fetchone()

        if qurilma is None or qurilma["olchov_turi"] == "tarmoq":
            return jsonify({"xato": "Qurilma topilmadi"}), 404

        is_local = bool(qurilma["is_local"] if "is_local" in qurilma.keys() else False)
        natija = taxminiy_quvvatni_hisobla(qurilma["quvvat_watt"], is_local=is_local)
        hozir_iso = datetime.now().isoformat(timespec="seconds")

        cur.execute(
            "INSERT INTO real_vaqt_olchov (qurilma_id, vaqt, cpu_foiz, taxminiy_watt) VALUES (?, ?, ?, ?)",
            (qurilma_id, hozir_iso, natija["cpu_foiz"], natija["taxminiy_watt"]),
        )

        qoshimcha_kwh = (natija["taxminiy_watt"] * 3) / 3600000
        bugungi_sana = date.today().isoformat()

        cur.execute(
            "SELECT id, ish_soati, energiya_kwh FROM energiya_log WHERE qurilma_id = ? AND sana = ?",
            (qurilma_id, bugungi_sana)
        )
        log = cur.fetchone()

        if log:
            yangilangan_kwh = log["energiya_kwh"] + qoshimcha_kwh
            yangilangan_soat = log["ish_soati"] + (3 / 3600)
            cur.execute(
                "UPDATE energiya_log SET ish_soati = ?, energiya_kwh = ? WHERE id = ?",
                (round(yangilangan_soat, 4), round(yangilangan_kwh, 5), log["id"])
            )
        else:
            cur.execute(
                "INSERT INTO energiya_log (qurilma_id, sana, ish_soati, energiya_kwh) VALUES (?, ?, ?, ?)",
                (qurilma_id, bugungi_sana, round(3 / 3600, 4), round(qoshimcha_kwh, 5))
            )

    natija["qurilma_nomi"] = qurilma["nomi"]
    return jsonify(natija)


@app.route("/api/real-vaqt/<int:qurilma_id>/tarix")
@login_talab
def api_real_vaqt_tarix(qurilma_id):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT vaqt, cpu_foiz, taxminiy_watt FROM real_vaqt_olchov
            WHERE qurilma_id = ? ORDER BY id DESC LIMIT 20
        """, (qurilma_id,))
        qatorlar = [dict(r) for r in cur.fetchall()]
    return jsonify(list(reversed(qatorlar)))


_tayyor = False


@app.before_request
def _birinchi_so_rovda_baza():
    """WSGI hosting (gunicorn/PythonAnywhere) da ham baza birinchi so'rovda tayyorlanadi."""
    global _tayyor
    if not _tayyor:
        baza_tayyorla()
        _tayyor = True


@app.after_request
def _xavfsizlik_sarlavhalari(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    return resp


if __name__ == "__main__":
    # Mahalliy ishga tushirish. debug faqat FLASK_DEBUG=1 bo'lsa yoqiladi (ommaviy rejimda hech qachon).
    debug = os.environ.get("FLASK_DEBUG") == "1" and not OMMAVIY
    app.run(debug=debug, host=os.environ.get("HOST", "127.0.0.1"),
            port=int(os.environ.get("PORT", "5000")))
