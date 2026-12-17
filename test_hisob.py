"""
test_hisob.py
hisob.py uchun birlik testlari (UT-01 ... UT-09).
Kutilgan natijalar kod yozilishidan oldin qo'lda hisoblangan.
"""
import pytest
from hisob import energiya_kwh, jami_kwh, co2_kg, daraxt_ekvivalenti, pul_som


def test_ut01_bir_soat():
    # 80 Vt x 3600 s / 3 600 000 = 0.08 kWh
    assert energiya_kwh(80, 3600) == pytest.approx(0.08)


def test_ut02_bir_daqiqa():
    # 10 Vt x 60 s / 3 600 000 = 0.0001667 kWh
    assert energiya_kwh(10, 60) == pytest.approx(0.0001667, rel=1e-3)


def test_ut03_nol_quvvat():
    # quvvat 0 bo'lsa, energiya ham 0
    assert energiya_kwh(0, 3600) == 0.0


def test_ut04_manfiy_quvvat():
    # manfiy quvvat xato berishi kerak
    with pytest.raises(ValueError):
        energiya_kwh(-5, 60)


def test_ut05_uch_oyna():
    # (8 + 10 + 12) x 60 / 3 600 000 = 0.0005 kWh
    assert jami_kwh([(8, 60), (10, 60), (12, 60)]) == pytest.approx(0.0005)


def test_ut06_co2():
    # 0.08 kWh x 0.5 = 0.04 kg
    assert co2_kg(0.08, 0.5) == pytest.approx(0.04)


def test_ut07_manfiy_kwh_co2():
    with pytest.raises(ValueError):
        co2_kg(-1, 0.5)


def test_ut08_daraxt():
    # 42 kg / 21 = 2 daraxt
    assert daraxt_ekvivalenti(42, 21) == pytest.approx(2.0)


def test_ut09_pul():
    # 0.08 kWh x 1000 so'm = 80 so'm
    assert pul_som(0.08, 1000) == pytest.approx(80)