"""
kalibrlash.py (3-versiya)
Batareyada ishlaganda CPU% va haqiqiy Watt'ni 60 soniyalik oynalar bo'yicha
O'RTACHALAB, kalibrlash.csv fayliga yozadi.
To'xtatish: Ctrl+C
"""
import csv
import os
import subprocess
import time
from datetime import datetime

import psutil

FAYL = "kalibrlash.csv"
CPU_ORALIGI = 3       # soniya: CPU ni qancha vaqtda bir o'qish (arzon amal)
WATT_ORALIGI = 15     # soniya: batareya Watt'ini qancha vaqtda bir so'rash (PowerShell og'ir)
OYNA_SONIYA = 60      # soniya: bitta CSV qatori uchun oyna uzunligi
MIN_BATAREYA = 25     # batareya shundan pastga tushsa yig'ish to'xtaydi (tejash rejimi xalaqit beradi)


def batareya_watt_ol():
    """Batareya zaryadsizlanish quvvatini Watt'da qaytaradi (o'qib bo'lmasa None)."""
    buyruq = ("Get-CimInstance -Namespace root/WMI -ClassName BatteryStatus "
              "| Select-Object -First 1 -ExpandProperty DischargeRate")
    try:
        natija = subprocess.run(["powershell", "-Command", buyruq],
                                capture_output=True, text=True, timeout=10)
        mvt = int(natija.stdout.strip())
    except Exception:
        return None
    if mvt <= 0:
        return None
    return mvt / 1000  # milliwatt -> watt


def ortacha(royxat):
    """Sonlar ro'yxatining o'rtacha arifmetigi."""
    return sum(royxat) / len(royxat)


def main():
    yangi_fayl = not os.path.exists(FAYL)
    with open(FAYL, "a", newline="", encoding="utf-8") as f:
        yozuvchi = csv.writer(f)
        if yangi_fayl:
            yozuvchi.writerow(["vaqt", "cpu_ortacha", "watt_ortacha", "oqishlar_soni"])

        print(f"Yig'ish boshlandi (oyna: {OYNA_SONIYA} s). To'xtatish: Ctrl+C")
        print("Birinchi oyna 'isitish' uchun tashlab yuboriladi.\n")

        cpu_r, watt_r = [], []
        oyna_soni = 0
        cpu_min, cpu_max = 100.0, 0.0
        watt_min, watt_max = 1000.0, 0.0
        ulangan_xabari = False
        tashlash = True                    # birinchi (isitish) oynani tashlash
        psutil.cpu_percent(interval=None)  # hisoblagichni "nolga tushirish"
        oyna_boshi = time.time()
        oxirgi_watt = 0

        while True:
            time.sleep(CPU_ORALIGI)
            bat = psutil.sensors_battery()
            if bat is None:
                print("Batareya topilmadi: bu skript faqat noutbuk uchun.")
                return

            # Zaryadkada haqiqiy Watt o'qib bo'lmaydi: oyna bekor qilinadi
            if bat.power_plugged:
                if not ulangan_xabari:
                    print("Zaryadka ulangan: yig'ish to'xtadi. Uzsangiz, davom etadi.")
                    ulangan_xabari = True
                cpu_r.clear()
                watt_r.clear()
                psutil.cpu_percent(interval=None)
                oyna_boshi = time.time()
                tashlash = True            # uzilgandan keyingi birinchi oyna ham tashlanadi
                continue
            ulangan_xabari = False

            if bat.percent < MIN_BATAREYA:
                print(f"Batareya {bat.percent}% ga tushdi: yig'ish to'xtatildi.")
                break

            # Arzon o'qish: oldingi chaqiruvdan beri O'RTACHA CPU (bloklamaydi)
            cpu_r.append(psutil.cpu_percent(interval=None))

            # Og'ir o'qish (PowerShell): faqat har WATT_ORALIGI soniyada
            if time.time() - oxirgi_watt >= WATT_ORALIGI:
                w = batareya_watt_ol()
                oxirgi_watt = time.time()
                if w is not None:
                    watt_r.append(w)

            # Oyna to'ldimi?
            if time.time() - oyna_boshi >= OYNA_SONIYA:
                if tashlash:
                    print("(isitish oynasi tashlandi)")
                    tashlash = False
                elif cpu_r and watt_r:
                    vaqt = datetime.now().isoformat(timespec="seconds")
                    cpu_o = round(ortacha(cpu_r), 1)
                    watt_o = round(ortacha(watt_r), 2)
                    yozuvchi.writerow([vaqt, cpu_o, watt_o, len(watt_r)])
                    f.flush()  # har safar darhol faylga yozish
                    oyna_soni += 1
                    cpu_min, cpu_max = min(cpu_min, cpu_o), max(cpu_max, cpu_o)
                    watt_min, watt_max = min(watt_min, watt_o), max(watt_max, watt_o)
                    print(f"#{oyna_soni:02d} {vaqt}  CPU: {cpu_o:5.1f} %  "
                          f"Watt: {watt_o:5.2f}  (batareya {bat.percent}%)  "
                          f"CPU oralig'i: {cpu_min:.0f}-{cpu_max:.0f}%")
                cpu_r.clear()
                watt_r.clear()
                oyna_boshi = time.time()

    print(f"\nTugadi. Yozilgan oynalar: {oyna_soni}. "
          f"CPU {cpu_min:.0f}-{cpu_max:.0f}%, Watt {watt_min:.1f}-{watt_max:.1f}.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nTo'xtatildi. Ma'lumotlar kalibrlash.csv da.")