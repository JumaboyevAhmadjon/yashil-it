"""
hisob.py
Energiya (kWh), CO2, daraxt ekvivalenti va pul qiymatini hisoblash funksiyalari.
Bu modul "sof" funksiyalardan iborat: bazaga va Flask'ka bog'liq emas.
"""

# 1 kWh = 1000 Vt x 3600 s = 3 600 000 Vt*soniya
VT_SONIYA_BIR_KWH_DA = 3_600_000


def energiya_kwh(watt, soniya):
    """Quvvat (Vt) va vaqt (s) dan energiyani kWh da hisoblaydi."""
    if watt < 0 or soniya < 0:
        raise ValueError("Quvvat va vaqt manfiy bo'lishi mumkin emas")
    return watt * soniya / VT_SONIYA_BIR_KWH_DA


def jami_kwh(oynalar):
    """oynalar: [(watt, soniya), ...] ro'yxatining jami energiyasi (kWh)."""
    return sum(energiya_kwh(watt, soniya) for watt, soniya in oynalar)


def co2_kg(kwh, koeffitsiyent):
    """CO2 emissiyasi (kg) = kWh * koeffitsiyent (kg CO2 / kWh)."""
    if kwh < 0 or koeffitsiyent < 0:
        raise ValueError("kWh va koeffitsiyent manfiy bo'lishi mumkin emas")
    return kwh * koeffitsiyent


def daraxt_ekvivalenti(co2, yutish_kg_yil=21):
    """Shuncha CO2 ni yutish uchun nechta daraxt BIR YIL ishlashi kerak."""
    if co2 < 0:
        raise ValueError("CO2 manfiy bo'lishi mumkin emas")
    if yutish_kg_yil <= 0:
        raise ValueError("Daraxtning yillik yutishi musbat bo'lishi kerak")
    return co2 / yutish_kg_yil


def pul_som(kwh, tarif_som_kwh):
    """Energiya narxi (so'm) = kWh * tarif (so'm/kWh)."""
    if kwh < 0 or tarif_som_kwh < 0:
        raise ValueError("kWh va tarif manfiy bo'lishi mumkin emas")
    return kwh * tarif_som_kwh