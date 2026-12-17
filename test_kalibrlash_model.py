"""
test_kalibrlash_model.py
kalibrlash_model.py uchun birlik testlari (UT-10 ... UT-19, UT-58).
Kutilgan natijalar kod yozilishidan oldin qo'lda hisoblangan (LLD 4.4).
"""
import pytest
from kalibrlash_model import (chiziqli_regressiya, nuqtalar_yetarlimi,
                              model_watt, mape, loocv_mape)


def test_ut10_qolda_hisoblangan_misol():
    # x = CPU %, y = Watt; qo'lda: b = 190/1000, a = 10 - 0.19*30
    a, b, r2, rmse = chiziqli_regressiya([10, 20, 30, 40, 50],
                                         [6, 8.5, 9.5, 12.5, 13.5])
    assert a == pytest.approx(4.3)
    assert b == pytest.approx(0.19)
    assert r2 == pytest.approx(0.9757, abs=1e-4)
    assert rmse == pytest.approx(0.4243, abs=1e-4)


def test_ut11_mukammal_chiziq():
    # nuqtalar aynan y = 4 + 0.2x chizig'ida: R2 = 1, xato = 0
    a, b, r2, rmse = chiziqli_regressiya([10, 20, 30, 40], [6, 8, 10, 12])
    assert a == pytest.approx(4.0)
    assert b == pytest.approx(0.2)
    assert r2 == pytest.approx(1.0)
    assert rmse == pytest.approx(0.0, abs=1e-9)


def test_ut12_hamma_x_bir_xil():
    with pytest.raises(ValueError):
        chiziqli_regressiya([30, 30, 30], [8, 9, 10])


def test_ut13_bitta_nuqta():
    with pytest.raises(ValueError):
        chiziqli_regressiya([30], [8])


def test_ut14_nuqta_kam():
    ok, sabab = nuqtalar_yetarlimi([float(i) for i in range(10, 60, 5)])  # 10 ta
    assert ok is False
    assert "nuqta kam" in sabab


def test_ut15_cpu_oraligi_tor():
    cpu = [10 + (i % 16) for i in range(30)]   # 30 ta nuqta, CPU 10..25
    ok, sabab = nuqtalar_yetarlimi(cpu)
    assert ok is False
    assert "oralig'i tor" in sabab


def test_ut15b_yetarli():
    cpu = [10 + 2 * i for i in range(25)]      # 25 ta nuqta, CPU 10..58
    ok, _ = nuqtalar_yetarlimi(cpu)
    assert ok is True


def test_ut16_model_watt():
    # 4.3 + 0.19 * 30 = 10.0
    assert model_watt(4.3, 0.19, 30) == pytest.approx(10.0)


def test_ut17_cpu_100_dan_oshsa_qirqiladi():
    # 120% -> 100% ga qirqiladi: 4.3 + 0.19 * 100 = 23.3
    assert model_watt(4.3, 0.19, 120) == pytest.approx(23.3)


def test_ut18_cpu_manfiy_bolsa_qirqiladi():
    # -5% -> 0% ga qirqiladi: natija a ga teng
    assert model_watt(4.3, 0.19, -5) == pytest.approx(4.3)


def test_ut19_mape():
    # (|9-10|/10 + |11-10|/10 + 0) / 3 * 100 = 6.67 %
    assert mape([9, 11, 10], [10, 10, 10]) == pytest.approx(6.667, abs=1e-3)


def test_ut19b_mape_nol_haqiqiy():
    with pytest.raises(ValueError):
        mape([1, 2], [0, 5])


def test_ut58_loocv_mukammal_chiziqda_nol():
    # nuqtalar aynan chiziqda bo'lsa, bashorat ham aniq: xato 0
    assert loocv_mape([10, 20, 30, 40, 50], [6, 8, 10, 12, 14]) == pytest.approx(0.0, abs=1e-9)