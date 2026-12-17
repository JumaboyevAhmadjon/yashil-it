"""
kalibrlash_model.py
Kalibrlash ma'lumotidan (kalibrlash.csv) quvvat modelini topadi:

        Watt = a + b * CPU%

a  - kompyuter "bo'sh" turgandagi quvvat (CPU = 0 da)
b  - CPU yuklamasi har 1% oshganda qo'shiladigan Watt

Talablar: FT-5 (model), NT-1 (aniqlik).  Dizayn: LLD 4.4 - 4.6.
Ishga tushirish:  python kalibrlash_model.py
"""
import csv
import json
import math

CSV_FAYL = "kalibrlash.csv"
JSON_FAYL = "model_koeffitsiyent.json"   # vaqtincha; keyin bazaga ko'chiriladi


def chiziqli_regressiya(x, y):
    """
    Eng kichik kvadratlar usuli bilan y = a + b*x chizig'ini topadi.
    Qaytaradi: (a, b, r2, rmse)
    """
    n = len(x)
    if n != len(y):
        raise ValueError("x va y uzunliklari teng bo'lishi kerak")
    if n < 2:
        raise ValueError("Kamida 2 ta nuqta kerak")

    x_ort = sum(x) / n
    y_ort = sum(y) / n

    sxx = sum((xi - x_ort) ** 2 for xi in x)
    if sxx == 0:
        raise ValueError("Hamma x bir xil: chiziqni aniqlab bo'lmaydi")
    sxy = sum((xi - x_ort) * (yi - y_ort) for xi, yi in zip(x, y))

    b = sxy / sxx             # qiyalik
    a = y_ort - b * x_ort     # chiziq y o'qini kesgan joy

    # Sifat ko'rsatkichlari
    ss_qoldiq = sum((yi - (a + b * xi)) ** 2 for xi, yi in zip(x, y))
    ss_umumiy = sum((yi - y_ort) ** 2 for yi in y)
    r2 = 1.0 if ss_umumiy == 0 else 1 - ss_qoldiq / ss_umumiy
    rmse = math.sqrt(ss_qoldiq / n)
    return a, b, r2, rmse


def nuqtalar_yetarlimi(cpu_royxat, min_nuqta=20, min_oraliq=30):
    """
    Kalibrlash ma'lumoti ishonchli model uchun yetarlimi?
    Ikki shart: nuqtalar soni va CPU qamrovi (eng katta - eng kichik).
    Qaytaradi: (True/False, sabab matni)
    """
    if len(cpu_royxat) < min_nuqta:
        return False, f"nuqta kam: {len(cpu_royxat)} ta, kamida {min_nuqta} kerak"
    oraliq = max(cpu_royxat) - min(cpu_royxat)
    if oraliq < min_oraliq:
        return False, f"CPU oralig'i tor: {oraliq:.0f}%, kamida {min_oraliq}% kerak"
    return True, "yetarli"


def model_watt(a, b, cpu):
    """Model bo'yicha quvvat (Vt). CPU 0-100% oralig'iga qirqiladi."""
    cpu = min(max(cpu, 0), 100)
    return a + b * cpu


def mape(model_royxat, haqiqiy_royxat):
    """
    O'rtacha nisbiy xato (%):  100/n * SUM( |model - haqiqiy| / haqiqiy )
    """
    n = len(haqiqiy_royxat)
    if n == 0 or n != len(model_royxat):
        raise ValueError("Ro'yxatlar bo'sh emas va teng uzunlikda bo'lishi kerak")
    if any(h <= 0 for h in haqiqiy_royxat):
        raise ValueError("Haqiqiy qiymatlar musbat bo'lishi kerak")
    jami = sum(abs(m - h) / h for m, h in zip(model_royxat, haqiqiy_royxat))
    return 100 * jami / n


def loocv_mape(x, y):
    """
    "Bittasini chiqarib tashlash" (leave-one-out) usuli bilan HALOL xato bahosi.
    Har bir nuqta uchun: shu nuqtasiz modelni topamiz va shu nuqtani bashorat qilamiz.
    Model o'zi ko'rgan ma'lumotda emas, KO'RMAGAN nuqtada sinaladi.
    """
    n = len(x)
    if n < 3:
        raise ValueError("Kamida 3 ta nuqta kerak")
    xatolar = []
    for i in range(n):
        x_qolgan = x[:i] + x[i + 1:]
        y_qolgan = y[:i] + y[i + 1:]
        a, b, _, _ = chiziqli_regressiya(x_qolgan, y_qolgan)
        bashorat = model_watt(a, b, x[i])
        xatolar.append(abs(bashorat - y[i]) / y[i])
    return 100 * sum(xatolar) / n


def csv_oqi(fayl=CSV_FAYL):
    """kalibrlash.csv dan (cpu_royxat, watt_royxat) ni o'qiydi."""
    cpu, watt = [], []
    with open(fayl, newline="", encoding="utf-8") as f:
        for qator in csv.DictReader(f):
            cpu.append(float(qator["cpu_ortacha"]))
            watt.append(float(qator["watt_ortacha"]))
    return cpu, watt


def asosiy():
    cpu, watt = csv_oqi()
    print(f"Nuqtalar: {len(cpu)} ta")
    print(f"CPU oralig'i : {min(cpu):.1f} - {max(cpu):.1f} %")
    print(f"Watt oralig'i: {min(watt):.2f} - {max(watt):.2f} Vt")

    yetarli, sabab = nuqtalar_yetarlimi(cpu)
    print(f"Ma'lumot yetarlimi: {sabab}\n")

    a, b, r2, rmse = chiziqli_regressiya(cpu, watt)
    model = [model_watt(a, b, c) for c in cpu]
    xato = mape(model, watt)
    halol_xato = loocv_mape(cpu, watt)

    print("MODEL:  Watt = a + b x CPU")
    print(f"  a (bo'sh turish quvvati) = {a:.3f} Vt")
    print(f"  b (har 1% CPU uchun)     = {b:.4f} Vt")
    print(f"  R2                       = {r2:.4f}")
    print(f"  RMSE                     = {rmse:.3f} Vt")
    print(f"  MAPE (o'z ma'lumotida)   = {xato:.2f} %")
    print(f"  MAPE (leave-one-out)     = {halol_xato:.2f} %   <- halol baho")

    if yetarli:
        natija = {"a": a, "b": b, "r2": r2, "rmse": rmse,
                  "mape": xato, "loocv_mape": halol_xato, "nuqtalar": len(cpu)}
        with open(JSON_FAYL, "w", encoding="utf-8") as f:
            json.dump(natija, f, indent=2)
        print(f"\nKoeffitsiyentlar {JSON_FAYL} fayliga saqlandi.")
    else:
        print("\nMa'lumot yetarli emas: koeffitsiyentlar SAQLANMADI.")


if __name__ == "__main__":
    asosiy()