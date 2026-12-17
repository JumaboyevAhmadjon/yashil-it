"""
sensorlar.py
Kompyuterdan o'lchov o'qiydigan funksiyalar (HLD: K1 - Sensorlar).

Bu modul faqat O'QIYDI: hisoblash va bazaga yozish boshqa modullarda.
Shunda sensor kodi sodda qoladi va uni testlash oson.

Talablar: FT-1 (batareya quvvati), FT-2 (CPU), NT-6 (xatoda to'xtamaslik)
"""
import subprocess

import psutil

# PowerShell buyrug'i: batareyaning zaryadsizlanish quvvati (milliwatt)
POWERSHELL_BUYRUQ = ("Get-CimInstance -Namespace root/WMI -ClassName BatteryStatus "
                     "| Select-Object -First 1 -ExpandProperty DischargeRate")
POWERSHELL_TIMEOUT_S = 10

# Noutbuk quvvati bundan katta bo'lishi mumkin emas (500 Vt = 500 000 mVt).
# Sensor "noma'lum" qiymat sifatida juda katta son qaytarsa, uni rad etamiz.
MAKS_MVT = 500_000


def mvt_dan_watt(matn):
    """
    PowerShell chiqargan matnni (milliwatt) Watt'ga aylantiradi.
    Noto'g'ri, bo'sh, nol/manfiy yoki ishonib bo'lmaydigan qiymatda None qaytaradi.
    Misol: "8119" -> 8.119
    """
    try:
        mvt = int(matn.strip())
    except (ValueError, AttributeError):
        return None
    if mvt <= 0 or mvt > MAKS_MVT:
        return None
    return mvt / 1000


def watt_ol():
    """
    Batareyaning haqiqiy zaryadsizlanish quvvatini Watt'da qaytaradi.
    O'qib bo'lmasa (zaryadkada, xatoda) None qaytaradi, istisno tashqariga chiqmaydi.
    """
    try:
        natija = subprocess.run(
            ["powershell", "-NoProfile", "-Command", POWERSHELL_BUYRUQ],
            capture_output=True, text=True, timeout=POWERSHELL_TIMEOUT_S)
    except Exception:
        return None
    return mvt_dan_watt(natija.stdout)


def cpu_ol():
    """
    CPU yuklamasi (%): OLDINGI chaqiruvdan beri o'tgan davr bo'yicha o'rtacha.
    Eslatma: eng birinchi chaqiruv ma'nosiz 0.0 beradi, shuning uchun
    sikl boshlanishidan oldin bir marta "bo'sh" chaqirib qo'yish kerak.
    """
    return psutil.cpu_percent(interval=None)


def batareya_holati():
    """
    Qaytaradi: (batareya_bor, zaryadka_ulangan, foiz)
    Batareya yo'q (statsionar kompyuter) bo'lsa: (False, False, None)
    """
    bat = psutil.sensors_battery()
    if bat is None:
        return False, False, None
    return True, bool(bat.power_plugged), bat.percent