"""
agregator.py
Bir oyna (60 soniya) davomida yig'ilgan o'qishlarni BITTA yozuvga jamlaydi
(HLD: K2 - Agregator).

Nega kerak? Batareya sensori qiymatni sekin yangilaydi (30-60 s), shuning uchun
alohida o'qishlar emas, oyna bo'yicha O'RTACHA ishonchliroq.

Talablar: FT-4 (60 s oyna), FT-8/FT-4 (uzilishni aniqlash)
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

OYNA_S = 60          # oyna uzunligi (soniya)
UZILISH_KOEFF = 2    # oyna OYNA_S * UZILISH_KOEFF dan uzun bo'lsa: kompyuter uxlagan


@dataclass
class Oyna:
    """Bitta oynaning jamlangan natijasi."""
    vaqt_boshi: datetime
    vaqt_oxiri: datetime
    cpu_ortacha: float
    watt_ortacha: Optional[float]   # zaryadkada o'lchov yo'q: None
    oqishlar_soni: int              # nechta Watt o'qishi o'rtachalangan

    @property
    def davomiylik_s(self):
        """Oynaning HAQIQIY davomiyligi (soniya)."""
        return (self.vaqt_oxiri - self.vaqt_boshi).total_seconds()


def oyna_hisobla(cpu_royxat, watt_royxat, vaqt_boshi, vaqt_oxiri):
    """
    CPU va Watt o'qishlari ro'yxatidan oyna yaratadi.
    CPU o'qishi bo'lmasa: None (oyna ma'nosiz).
    Watt o'qishi bo'lmasa: watt_ortacha = None (masalan, zaryadkada).
    """
    if not cpu_royxat:
        return None
    cpu_o = sum(cpu_royxat) / len(cpu_royxat)
    watt_o = sum(watt_royxat) / len(watt_royxat) if watt_royxat else None
    return Oyna(vaqt_boshi, vaqt_oxiri, cpu_o, watt_o, len(watt_royxat))


def oyna_uzilganmi(davomiylik_s, oyna_s=OYNA_S, koeff=UZILISH_KOEFF):
    """
    Oyna odatdagidan ancha uzun bo'lsa, o'rtasida kompyuter uxlagan (yoki
    jarayon to'xtagan): bunday oyna yozilmaydi, kWh ga qo'shilmaydi.
    Chegaraning o'zi (aynan 120 s) hali uzilish emas: qat'iy '>' .
    """
    return davomiylik_s > oyna_s * koeff