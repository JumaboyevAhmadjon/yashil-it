"""
test_agregator.py
agregator.py uchun birlik testlari (UT-20 ... UT-24).
"""
from datetime import datetime, timedelta

import pytest

from agregator import oyna_hisobla, oyna_uzilganmi

T0 = datetime(2026, 10, 28, 12, 0, 0)


def test_ut20_oddiy_oyna():
    # CPU o'rtachasi (10+20+30)/3 = 20, Watt o'rtachasi (8+10+12)/3 = 10
    oyna = oyna_hisobla([10, 20, 30], [8, 10, 12], T0, T0 + timedelta(seconds=60))
    assert oyna.cpu_ortacha == pytest.approx(20.0)
    assert oyna.watt_ortacha == pytest.approx(10.0)
    assert oyna.oqishlar_soni == 3
    assert oyna.davomiylik_s == 60


def test_ut21_cpu_yoq():
    # CPU o'qishi bo'lmasa oyna ma'nosiz: None
    assert oyna_hisobla([], [8], T0, T0 + timedelta(seconds=60)) is None


def test_ut21b_watt_yoq_zaryadkada():
    # Watt o'qishi yo'q (zaryadka): CPU bor, watt_ortacha = None, o'qishlar = 0
    oyna = oyna_hisobla([10, 20], [], T0, T0 + timedelta(seconds=60))
    assert oyna.cpu_ortacha == pytest.approx(15.0)
    assert oyna.watt_ortacha is None
    assert oyna.oqishlar_soni == 0


def test_ut21c_haqiqiy_davomiylik():
    # oyna 75 soniya davom etgan bo'lsa, 60 emas, 75 hisoblanadi
    oyna = oyna_hisobla([10], [8], T0, T0 + timedelta(seconds=75))
    assert oyna.davomiylik_s == 75


def test_ut22_oddiy_davomiylik():
    assert oyna_uzilganmi(60) is False


def test_ut23_chegara_uzilish_emas():
    # aynan 120 s: qat'iy '>' bo'lgani uchun hali uzilish emas
    assert oyna_uzilganmi(120) is False


def test_ut24_besh_daqiqa_uzilish():
    assert oyna_uzilganmi(300) is True