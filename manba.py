"""
manba.py
Quvvat manbasini tanlash (qaror jadvali, LLD).

  batareyada + sensor qiymati bor  -> "batareya" (haqiqiy o'lchov)
  zaryadkada / sensor yo'q         -> "model" (Watt = a + b * CPU%)
  hech biri bo'lmasa               -> (None, None): oyna yozilmaydi
"""
import json
import os

from kalibrlash_model import model_watt

KOEF_FAYL = os.path.join(os.path.dirname(__file__), "model_koeffitsiyent.json")


def koeffitsiyent_yukla(fayl=KOEF_FAYL):
    """JSON dan (a, b) ni o'qiydi. Fayl yo'q yoki buzuq bo'lsa None qaytaradi."""
    try:
        with open(fayl, encoding="utf-8") as f:
            d = json.load(f)
        return float(d["a"]), float(d["b"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def manba_tanla(batareya_bor, zaryadka, sensor_watt, koef, cpu):
    """Qaytaradi: ("batareya"|"model"|None, watt|None)."""
    if batareya_bor and not zaryadka and sensor_watt is not None:
        return "batareya", sensor_watt
    if koef is not None and cpu is not None:
        a, b = koef
        return "model", model_watt(a, b, cpu)
    return None, None
