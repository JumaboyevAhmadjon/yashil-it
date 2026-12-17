"""
taxmin.py
Brauzerdan kelgan batareya ma'lumotidan TAXMINIY quvvatni (Watt) hisoblaydi.

Brauzer Watt yoki CPU ni o'lchay olmaydi. U faqat batareya darajasini, zaryadlanayotganini
va (Chrome/Edge) "batareya tugashigacha qolgan vaqt" ni beradi. Shundan:

    Watt = sig'im(Wh) * daraja / qolgan_vaqt(soat)

Zaryadda yoki qolgan vaqt noma'lum bo'lsa, qurilma turi bo'yicha NAMUNAVIY qiymat olinadi
va u "tur" manbasi sifatida belgilanadi (haqiqiy o'lchov deb ko'rsatilmaydi).
"""
import math

# Qurilma turlari: (namunaviy bo'sh turish quvvati W, standart batareya sig'imi Wh)
TURLAR = {
    "Noutbuk": (15.0, 50.0),
    "Telefon": (3.0, 15.0),
    "Planshet": (6.0, 30.0),
    "Statsionar kompyuter": (80.0, 0.0),
    "Boshqa": (20.0, 40.0),
}

MIN_WATT = 0.5
MAX_WATT = 150.0
MIN_SIGIM = 3.0
MAX_SIGIM = 200.0


def namunaviy_watt(turi):
    return TURLAR.get(turi, TURLAR["Boshqa"])[0]


def standart_sigim(turi):
    return TURLAR.get(turi, TURLAR["Boshqa"])[1]


def sigimni_tozala(sigim_wh, turi):
    """Foydalanuvchi kiritgan sig'imni tekshiradi; yaroqsiz bo'lsa tur bo'yicha standartni beradi."""
    try:
        v = float(sigim_wh)
    except (TypeError, ValueError):
        return standart_sigim(turi)
    if not math.isfinite(v) or v < MIN_SIGIM or v > MAX_SIGIM:
        return standart_sigim(turi)
    return v


def batareyadan_watt(foiz, zaryadda, qolgan_s, sigim_wh):
    """
    Batareya ma'lumotidan Watt. Hisoblab bo'lmasa None.
    foiz: 0..100, qolgan_s: soniya (None/inf/<=0 = noma'lum), sigim_wh: Wh.
    """
    if zaryadda or foiz is None or qolgan_s is None or not sigim_wh:
        return None
    if not (math.isfinite(qolgan_s) and qolgan_s > 0):
        return None
    if not (0 < foiz <= 100):
        return None
    watt = sigim_wh * (foiz / 100.0) / (qolgan_s / 3600.0)
    return min(max(watt, MIN_WATT), MAX_WATT)


def hisobla(turi, sigim_wh, foiz, zaryadda, qolgan_s):
    """Qaytaradi: (watt, manba) — manba 'batareya' yoki 'tur'."""
    watt = batareyadan_watt(foiz, zaryadda, qolgan_s, sigim_wh)
    if watt is not None:
        return round(watt, 2), "batareya"
    return namunaviy_watt(turi), "tur"


def tekislash(watt_royxati):
    """Oxirgi o'qishlarning o'rtachasi (shovqinni kamaytirish). Bo'sh bo'lsa None."""
    if not watt_royxati:
        return None
    return round(sum(watt_royxati) / len(watt_royxati), 2)
