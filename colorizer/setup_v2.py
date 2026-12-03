"""Pasang manga-colorization-v2 sekali: clone repo + unduh bobot. Jalankan: python colorizer/setup_v2.py"""
import os
import subprocess
import sys

VENDOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "manga-colorization-v2")
GENERATOR = "1qmxUEKADkEM4iYLp1fpPLLKnfZ6tcF-t"
DENOISER = "161oyQcYpdkVdw8gKz_MA8RD-Wtg9XDp3"

if not os.path.isdir(VENDOR):
    subprocess.check_call(["git", "clone", "https://github.com/qweasdd/manga-colorization-v2.git", VENDOR])
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "gdown", "opencv-python", "pillow", "torchvision"])
import gdown  # noqa: E402

for fid, dest in [(GENERATOR, "networks/generator.zip"), (DENOISER, "denoising/models/net_rgb.pth")]:
    path = os.path.join(VENDOR, dest)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        gdown.download(id=fid, output=path, quiet=False)
    assert os.path.getsize(path) > 100_000, f"unduhan {dest} gagal (kuota Google Drive?) — unduh manual dari readme repo v2"
print("v2 siap.")
