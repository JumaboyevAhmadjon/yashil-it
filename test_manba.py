"""
test_manba.py
manba.py uchun birlik testlari (UT-25 ... UT-30).
Qaror jadvalining har bir qatori alohida test bilan qoplangan.
"""
import json

import pytest

from manba import manba_tanla, koeffitsiyent_yukla

KOEF = (4.3, 0.19)   # a, b: CPU=30 da 4.3 + 0.19*30 = 10.0


def test_ut25_batareyada_sensor_bor():
    # eng yaxshi holat: haqiqiy o'lchov ishlatiladi
    assert manba_tanla(True, False, 8.1, KOEF, 30) == ("batareya", 8.1)


def test_ut26_zaryadkada_model():
    manba, watt = manba_tanla(True, True, None, KOEF, 30)
    assert manba == "model"
    assert watt == pytest.approx(10.0)


def test_ut26b_zaryadkada_sensor_qiymati_bolsa_ham_model():
    # zaryadkada sensor qiymati ishonchsiz: baribir model ishlatiladi
    manba, _ = manba_tanla(True, True, 8.1, KOEF, 30)
    assert manba == "model"


def test_ut27_zaryadkada_koeffitsiyent_yoq():
    assert manba_tanla(True, True, None, None, 30) == (None, None)


def test_ut28_batareya_yoq_koeffitsiyent_bor():
    # statsionar kompyuter: model
    manba, watt = manba_tanla(False, False, None, KOEF, 30)
    assert manba == "model"
    assert watt == pytest.approx(10.0)


def test_ut29_batareya_yoq_koeffitsiyent_yoq():
    assert manba_tanla(False, False, None, None, 30) == (None, None)


def test_ut30_sensor_xato_zaxira_model():
    # batareyada, lekin sensor None qaytardi: zaxira sifatida model
    manba, watt = manba_tanla(True, False, None, KOEF, 30)
    assert manba == "model"
    assert watt == pytest.approx(10.0)


def test_ut30b_cpu_yoq():
    # model uchun CPU kerak: bo'lmasa yozilmaydi
    assert manba_tanla(True, True, None, KOEF, None) == (None, None)


# ---------- koeffitsiyent_yukla ----------

def test_ut30c_yuklash_togri(tmp_path):
    fayl = tmp_path / "model.json"
    fayl.write_text(json.dumps({"a": 4.5, "b": 0.17, "r2": 0.6}), encoding="utf-8")
    assert koeffitsiyent_yukla(str(fayl)) == (4.5, 0.17)


def test_ut30d_fayl_yoq(tmp_path):
    assert koeffitsiyent_yukla(str(tmp_path / "yoq.json")) is None


def test_ut30e_buzilgan_fayl(tmp_path):
    fayl = tmp_path / "buzuq.json"
    fayl.write_text("bu json emas", encoding="utf-8")
    assert koeffitsiyent_yukla(str(fayl)) is None


def test_ut30f_kalit_yoq(tmp_path):
    fayl = tmp_path / "kam.json"
    fayl.write_text(json.dumps({"a": 4.5}), encoding="utf-8")
    assert koeffitsiyent_yukla(str(fayl)) is None