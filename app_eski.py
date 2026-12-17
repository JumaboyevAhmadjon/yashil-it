"""
app.py
"Yashil IT" energiya monitoring tizimining asosiy Flask ilovasi.
"""
from flask import Flask, render_template, request, redirect, url_for, jsonify, session, send_file
from datetime import date, timedelta, datetime
import io
import pandas as pd
from database import get_connection, init_db, db_session, CO2_KOEFFITSIYENT
from monitor import taxminiy_quvvatni_hisobla

app = Flask(__name__)
app.secret_key = "yashil-it-secret-key-secure"

ELEKTR_TARIFI_SOM = 450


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
        login_val = request.form.get("login", "").strip()
        parol = request.form.get("parol", "").strip()

        with db_session() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM foydalanuvchi WHERE login = ? AND parol = ?", (login_val, parol))
            user = cur.fetchone()

        if user:
            session["user"] = user["login"]
            session["rol"] = user["rol"]
            return redirect(url_for("dashboard"))
        else:
            error = "Login yoki parol noto'g'ri!"

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------
# ASOSIY MARSHRUTLAR
# ---------------------------------------------------------

@app.route("/")
def dashboard():
    statistika = umumiy_statistika()
    tavsiyalar = tavsiyalarni_generatsiya_qil()
    return render_template("dashboard.html", stat=statistika, tavsiyalar=tavsiyalar, tarif=ELEKTR_TARIFI_SOM)


@app.route("/api/chart-data")
def api_chart_data():
    return jsonify(haftalik_grafik_malumotlari())


@app.route("/qurilmalar")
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
            "INSERT INTO qurilma (nomi, turi, quvvat_watt, bolim_id, holati, is_local) VALUES (?, ?, ?, ?, ?, ?)",
            (nomi, turi, quvvat, bolim_id, holati, is_local),
        )

    return redirect(url_for("qurilmalar_royxati"))


@app.route("/qurilmalar/tahrirlash/<int:id>", methods=["GET", "POST"])
def qurilmani_tahrirlash(id):
    with db_session() as conn:
        cur = conn.cursor()
        if request.method == "POST":
            nomi = request.form.get("nomi", "").strip()
            turi = request.form.get("turi", "").strip()
            quvvat = float(request.form.get("quvvat_watt", 0))
            bolim_id = request.form.get("bolim_id") or None
            holati = request.form.get("holati", "faol")
            is_local = 1 if request.form.get("is_local") == "on" else 0

            if is_local:
                cur.execute("UPDATE qurilma SET is_local = 0")

            cur.execute("""
                UPDATE qurilma SET nomi = ?, turi = ?, quvvat_watt = ?, bolim_id = ?, holati = ?, is_local = ?
                WHERE id = ?
            """, (nomi, turi, quvvat, bolim_id, holati, is_local, id))
            return redirect(url_for("qurilmalar_royxati"))

        cur.execute("SELECT * FROM qurilma WHERE id = ?", (id,))
        qurilma = cur.fetchone()
        cur.execute("SELECT * FROM bolim")
        bolimlar = cur.fetchall()

    return render_template("qurilmani_tahrirlash.html", qurilma=qurilma, bolimlar=bolimlar)


@app.route("/qurilmalar/ochirish/<int:id>")
def qurilmani_ochirish(id):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM qurilma WHERE id = ?", (id,))
    return redirect(url_for("qurilmalar_royxati"))


@app.route("/hisobotlar")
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
def excel_export():
    boshlanish = request.args.get("boshlanish", (date.today() - timedelta(days=7)).isoformat())
    tugash = request.args.get("tugash", date.today().isoformat())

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
def real_vaqt_sahifa():
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM qurilma ORDER BY nomi")
        qurilmalar = cur.fetchall()

    return render_template("real_vaqt.html", qurilmalar=qurilmalar)


@app.route("/api/real-vaqt/<int:qurilma_id>")
def api_real_vaqt(qurilma_id):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM qurilma WHERE id = ?", (qurilma_id,))
        qurilma = cur.fetchone()

        if qurilma is None:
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
def api_real_vaqt_tarix(qurilma_id):
    with db_session() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT vaqt, cpu_foiz, taxminiy_watt FROM real_vaqt_olchov
            WHERE qurilma_id = ? ORDER BY id DESC LIMIT 20
        """, (qurilma_id,))
        qatorlar = [dict(r) for r in cur.fetchall()]
    return jsonify(list(reversed(qatorlar)))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="127.0.0.1", port=5000)
