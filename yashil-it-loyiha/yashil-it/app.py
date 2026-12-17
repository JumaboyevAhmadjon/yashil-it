"""
app.py
"Yashil IT" energiya monitoring tizimining asosiy Flask ilovasi.

Ishga tushirish:
    1) python3 seed.py      -> demo ma'lumotlar bilan bazani to'ldirish
    2) python3 app.py       -> serverni ishga tushirish
    3) brauzerda: http://127.0.0.1:5000
"""
from flask import Flask, render_template, request, redirect, url_for, jsonify
from datetime import date, timedelta
from database import get_connection, init_db, CO2_KOEFFITSIYENT

app = Flask(__name__)


# ---------------------------------------------------------
# YORDAMCHI FUNKSIYALAR (Biznes-mantiq qatlami)
# ---------------------------------------------------------

def umumiy_statistika():
    """Dashboard uchun umumiy ko'rsatkichlarni hisoblaydi."""
    conn = get_connection()
    cur = conn.cursor()

    # Jami energiya sarfi (barcha vaqt)
    cur.execute("SELECT COALESCE(SUM(energiya_kwh), 0) AS jami FROM energiya_log")
    jami_energiya = cur.fetchone()["jami"]

    # Qurilmalar soni
    cur.execute("SELECT COUNT(*) AS soni FROM qurilma")
    qurilmalar_soni = cur.fetchone()["soni"]

    conn.close()

    jami_co2 = round(jami_energiya * CO2_KOEFFITSIYENT, 2)

    return {
        "jami_energiya": round(jami_energiya, 2),
        "jami_co2": jami_co2,
        "qurilmalar_soni": qurilmalar_soni,
        # CO2ni "inson tiliga" tarjima qilish (loyiha konsepsiyasidagi asosiy g'oya)
        "daraxt_ekvivalenti": round(jami_co2 / 21, 1),  # 1 daraxt yiliga ~21 kg CO2 yutadi
    }


def haftalik_grafik_malumotlari():
    """Oxirgi 7 kunlik energiya sarfini kun bo'yicha yig'adi (Chart.js uchun)."""
    conn = get_connection()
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

    conn.close()
    return natija


def tavsiyalarni_generatsiya_qil():
    """
    Oddiy qoidaga asoslangan (rule-based) tavsiya tizimi.
    Har bir qurilmaning o'rtacha kunlik ish soatiga qarab maslahat beradi.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT q.id, q.nomi, q.turi, AVG(e.ish_soati) AS ortacha_soat
        FROM qurilma q
        JOIN energiya_log e ON e.qurilma_id = q.id
        GROUP BY q.id
    """)
    qatorlar = cur.fetchall()
    conn.close()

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
                "daraja": "o'rta",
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
# MARSHRUTLAR (Routes) - Taqdimot qatlami bilan bog'lanish
# ---------------------------------------------------------

@app.route("/")
def dashboard():
    """Bosh sahifa - umumiy statistika, grafik va tavsiyalar."""
    statistika = umumiy_statistika()
    tavsiyalar = tavsiyalarni_generatsiya_qil()
    return render_template("dashboard.html", stat=statistika, tavsiyalar=tavsiyalar)


@app.route("/api/chart-data")
def api_chart_data():
    """Dashboard grafigi uchun JSON ma'lumot (Chart.js AJAX orqali chaqiradi)."""
    return jsonify(haftalik_grafik_malumotlari())


@app.route("/qurilmalar")
def qurilmalar_royxati():
    """Barcha qurilmalar ro'yxati sahifasi."""
    conn = get_connection()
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
    conn.close()
    return render_template("qurilmalar.html", qurilmalar=qurilmalar, bolimlar=bolimlar)


@app.route("/qurilmalar/qoshish", methods=["POST"])
def qurilma_qoshish():
    """Yangi qurilmani bazaga qo'shadi (formadan kelgan POST so'rovi)."""
    nomi = request.form["nomi"]
    turi = request.form["turi"]
    quvvat = float(request.form["quvvat_watt"])
    bolim_id = request.form.get("bolim_id") or None

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO qurilma (nomi, turi, quvvat_watt, bolim_id) VALUES (?, ?, ?, ?)",
        (nomi, turi, quvvat, bolim_id),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("qurilmalar_royxati"))


@app.route("/hisobotlar")
def hisobotlar():
    """Sana oralig'i bo'yicha filtrlash imkoniyatli hisobot sahifasi."""
    boshlanish = request.args.get("boshlanish", (date.today() - timedelta(days=7)).isoformat())
    tugash = request.args.get("tugash", date.today().isoformat())

    conn = get_connection()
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
    conn.close()

    return render_template(
        "hisobotlar.html", loglar=loglar, boshlanish=boshlanish, tugash=tugash,
        jami=round(jami, 2), jami_co2=round(jami * CO2_KOEFFITSIYENT, 2)
    )


if __name__ == "__main__":
    init_db()  # ilova ishga tushganda jadvallar mavjudligini ta'minlaydi
    app.run(debug=True, host="127.0.0.1", port=5000)
