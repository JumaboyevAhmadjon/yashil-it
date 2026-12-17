"""
tekshiruv.py
Kompyuteringizda qaysi energiya sensorlari mavjudligini tekshiradi.
Faqat bir marta ishga tushiriladi, loyihaga ta'sir qilmaydi.
"""
import psutil
import subprocess
import platform

print("=" * 50)
print("KOMPYUTER MA'LUMOTLARI")
print("=" * 50)

# 1) Umumiy ma'lumot
print("Tizim:", platform.system(), platform.release())
print("Protsessor:", platform.processor())
print("Yadrolar (jismoniy/mantiqiy):",
      psutil.cpu_count(logical=False), "/", psutil.cpu_count(logical=True))
print("RAM (GB):", round(psutil.virtual_memory().total / 1024**3, 1))

# 2) Batareya bormi? (bor bo'lsa - noutbuk)
batareya = psutil.sensors_battery()
if batareya is None:
    print("\nBatareya: YO'Q (ehtimol statsionar kompyuter)")
else:
    print(f"\nBatareya: {batareya.percent}%, zaryadlanmoqda: {batareya.power_plugged}")

# 3) Batareya zaryadsizlanish quvvati (mVt) - WMI orqali (faqat noutbuk)
try:
    buyruq = ("Get-CimInstance -Namespace root/WMI -ClassName BatteryStatus "
              "| Select-Object -ExpandProperty DischargeRate")
    natija = subprocess.run(["powershell", "-Command", buyruq],
                            capture_output=True, text=True, timeout=10)
    print("Batareya DischargeRate (mVt):", natija.stdout.strip() or "ma'lumot yo'q")
except Exception as xato:
    print("WMI xatosi:", xato)

# 4) NVIDIA videokarta quvvati
try:
    natija = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,power.draw", "--format=csv,noheader"],
        capture_output=True, text=True, timeout=10)
    print("\nNVIDIA GPU:", natija.stdout.strip() or "topilmadi")
except FileNotFoundError:
    print("\nNVIDIA GPU: nvidia-smi topilmadi (NVIDIA kartasi yo'q yoki drayver yo'q)")