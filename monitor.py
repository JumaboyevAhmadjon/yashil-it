"""
monitor.py
CPU yuklamasiga asoslangan real vaqt energiya monitoring moduli.
Agar qurilma lokal agent (shu kompyuter) bo'lmasa, CPU% o'rniga o'rtacha statik simulyatsiya qaytaradi.
"""
import psutil
import threading
import time
import random
from datetime import datetime

BOSH_TURISH_KOEFFITSIYENT = 0.30

_oxirgi_cpu = 0.0
_kesch_lock = threading.Lock()


def _fon_cpu_yangilovchi():
    global _oxirgi_cpu
    while True:
        val = psutil.cpu_percent(interval=1)
        with _kesch_lock:
            _oxirgi_cpu = val


_thread = threading.Thread(target=_fon_cpu_yangilovchi, daemon=True)
_thread.start()


def get_cached_cpu():
    with _kesch_lock:
        return _oxirgi_cpu


def bosh_turish_quvvatini_hisobla(nominal_watt):
    return round(nominal_watt * BOSH_TURISH_KOEFFITSIYENT, 1)


def taxminiy_quvvatni_hisobla(nominal_watt, is_local=True, cpu_foiz=None):
    """
    Agar is_local=True bo'lsa, haqiqiy kompyuter CPU% (psutil) ishlatiladi.
    Agar is_local=False bo'lsa (boshqa qurilma, masalan server yoki printer), 
    tizim resursini behuda band qilmasdan realistik tasodifiy yuklama generatsiya qilinadi.
    """
    if is_local:
        if cpu_foiz is None:
            cpu_foiz = get_cached_cpu()
    else:
        # Tizimga ulanmagan demo qurilmalar uchun kichik tasodifiy tebranish
        cpu_foiz = round(random.uniform(10, 45), 1)

    bosh_turish = bosh_turish_quvvatini_hisobla(nominal_watt)
    farq = nominal_watt - bosh_turish
    taxminiy_watt = bosh_turish + (cpu_foiz / 100) * farq

    return {
        "cpu_foiz": round(cpu_foiz, 1),
        "bosh_turish_watt": bosh_turish,
        "taxminiy_watt": round(taxminiy_watt, 2),
        "vaqt": datetime.now().strftime("%H:%M:%S"),
        "is_local": is_local
    }
