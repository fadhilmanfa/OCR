"""Pasang Example-Based Manga Colorization (cGAN) sekali: clone repo + unduh bobot.
Jalankan: python colorizer/setup_cgan.py
"""
import os
import subprocess
import sys
import urllib.request

VENDOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "Example_Based_Manga_Colorization")
GRAY_GENERATOR = "11RQGvBKySEtRcBdYD8O5ZLb54jB7SAgN"  # Color2Manga_gray
VGG_DRIVE = "1S7t3mD-tznEUrMmq5bRsLZk4fkN24QSV"
VGG_OFFICIAL = "https://download.pytorch.org/models/vgg19-dcbb9e9d.pth"  # file yang sama, cadangan

if not os.path.isdir(VENDOR):
    subprocess.check_call(["git", "clone", "https://github.com/linSensiGit/Example_Based_Manga_Colorization---cGAN.git", VENDOR])
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "gdown", "scikit-image", "opencv-python", "pillow", "torchvision"])
import gdown  # noqa: E402


def need(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return not (os.path.exists(path) and os.path.getsize(path) > 100_000)


gen = os.path.join(VENDOR, "experiments", "Color2Manga_gray", "074000_gray.pt")
if need(gen):
    gdown.download(id=GRAY_GENERATOR, output=gen, quiet=False)
assert os.path.getsize(gen) > 1_000_000, "unduhan generator gagal (kuota Google Drive?) — unduh manual dari README repo"

vgg = os.path.join(VENDOR, "experiments", "VGG19", "vgg19-dcbb9e9d.pth")
if need(vgg):
    try:
        gdown.download(id=VGG_DRIVE, output=vgg, quiet=False)
        assert os.path.getsize(vgg) > 1_000_000
    except Exception:
        urllib.request.urlretrieve(VGG_OFFICIAL, vgg)
print("cGAN siap.")
