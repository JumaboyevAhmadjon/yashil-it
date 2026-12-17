"""test_taxmin.py — taxmin.py uchun birlik testlari."""
import math
import pytest
from taxmin import (batareyadan_watt, hisobla, tekislash, sigimni_tozala,
                    namunaviy_watt, MIN_WATT, MAX_WATT)


def test_batareya_oddiy():
    # 50 Wh * 80% = 40 Wh, 4 soat qoldi -> 10 W
    assert batareyadan_watt(80, False, 4 * 3600, 50) == pytest.approx(10.0)


def test_zaryadda_none():
    assert batareyadan_watt(80, True, 4 * 3600, 50) is None


@pytest.mark.parametrize("qolgan", [None, math.inf, 0, -5, float("nan")])
def test_qolgan_vaqt_nomalum(qolgan):
    assert batareyadan_watt(80, False, qolgan, 50) is None


@pytest.mark.parametrize("foiz", [None, 0, -1, 101])
def test_foiz_yaroqsiz(foiz):
    assert batareyadan_watt(foiz, False, 3600, 50) is None


def test_sigim_nol():
    assert batareyadan_watt(50, False, 3600, 0) is None


def test_chegaralar():
    assert batareyadan_watt(100, False, 1, 50) == MAX_WATT      # juda katta -> kesiladi
    assert batareyadan_watt(1, False, 10**7, 50) == MIN_WATT    # juda kichik -> kesiladi


def test_hisobla_manba():
    assert hisobla("Noutbuk", 50, 80, False, 4 * 3600) == (10.0, "batareya")
    assert hisobla("Noutbuk", 50, 80, True, 0) == (namunaviy_watt("Noutbuk"), "tur")
    assert hisobla("Telefon", 15, None, False, None) == (3.0, "tur")


def test_nomalum_tur_boshqa():
    assert namunaviy_watt("Noma'lum") == namunaviy_watt("Boshqa")


def test_sigim_tozala():
    assert sigimni_tozala("60", "Noutbuk") == 60.0
    assert sigimni_tozala("abc", "Noutbuk") == 50.0
    assert sigimni_tozala(10**6, "Telefon") == 15.0
    assert sigimni_tozala(float("nan"), "Telefon") == 15.0
    assert sigimni_tozala(None, "Planshet") == 30.0


def test_tekislash():
    assert tekislash([]) is None
    assert tekislash([10, 20]) == 15.0
