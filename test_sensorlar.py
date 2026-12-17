"""
test_sensorlar.py
sensorlar.py uchun birlik testlari (UT-31 ... UT-34).
Haqiqiy PowerShell va psutil o'rniga "soxta" (mock) qiymatlar ishlatiladi,
shuning uchun testlar batareya va zaryadka holatiga bog'liq emas.
"""
import sensorlar
from sensorlar import mvt_dan_watt, watt_ol, cpu_ol, batareya_holati


class SoxtaNatija:
    """subprocess.run natijasini taqlid qiladi."""
    def __init__(self, stdout):
        self.stdout = stdout


# ---------- mvt_dan_watt ----------

def test_ut31_oddiy_qiymat():
    # 8119 mVt = 8.119 Vt
    assert mvt_dan_watt("8119") == 8.119


def test_ut31b_bosh_joy_va_qator_oxiri():
    # PowerShell odatda qator oxiri belgisi bilan qaytaradi
    assert mvt_dan_watt("8119\r\n") == 8.119


def test_ut32_nol():
    # zaryadkada DischargeRate = 0: o'lchov yo'q
    assert mvt_dan_watt("0") is None


def test_ut32b_manfiy():
    assert mvt_dan_watt("-500") is None


def test_ut33_bosh_matn():
    assert mvt_dan_watt("") is None


def test_ut33b_matn_son_emas():
    assert mvt_dan_watt("abc") is None


def test_ut33c_juda_katta_son():
    # ishonib bo'lmaydigan ("noma'lum") qiymat rad etiladi
    assert mvt_dan_watt("2147483648") is None


# ---------- watt_ol ----------

def test_ut34_powershell_xato_bersa(monkeypatch):
    # PowerShell topilmadi / vaqt tugadi: istisno tashqariga chiqmasligi kerak
    def xato(*args, **kwargs):
        raise OSError("powershell topilmadi")
    monkeypatch.setattr(sensorlar.subprocess, "run", xato)
    assert watt_ol() is None


def test_ut34b_normal_javob(monkeypatch):
    monkeypatch.setattr(sensorlar.subprocess, "run",
                        lambda *a, **k: SoxtaNatija("8001\r\n"))
    assert watt_ol() == 8.001


def test_ut34c_zaryadkada_nol(monkeypatch):
    monkeypatch.setattr(sensorlar.subprocess, "run",
                        lambda *a, **k: SoxtaNatija("0\r\n"))
    assert watt_ol() is None


# ---------- cpu_ol ----------

def test_ut34d_cpu(monkeypatch):
    monkeypatch.setattr(sensorlar.psutil, "cpu_percent",
                        lambda interval=None: 42.0)
    assert cpu_ol() == 42.0


# ---------- batareya_holati ----------

class SoxtaBatareya:
    def __init__(self, zaryadka, foiz):
        self.power_plugged = zaryadka
        self.percent = foiz


def test_ut34e_batareya_yoq(monkeypatch):
    # statsionar kompyuter: psutil None qaytaradi
    monkeypatch.setattr(sensorlar.psutil, "sensors_battery", lambda: None)
    assert batareya_holati() == (False, False, None)


def test_ut34f_zaryadkada(monkeypatch):
    monkeypatch.setattr(sensorlar.psutil, "sensors_battery",
                        lambda: SoxtaBatareya(True, 80))
    assert batareya_holati() == (True, True, 80)


def test_ut34g_batareyada(monkeypatch):
    monkeypatch.setattr(sensorlar.psutil, "sensors_battery",
                        lambda: SoxtaBatareya(False, 55))
    assert batareya_holati() == (True, False, 55)