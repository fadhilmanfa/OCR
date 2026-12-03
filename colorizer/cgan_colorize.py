"""Warnai satu halaman dengan referensi warna: Example-Based Manga Colorization (cGAN), lokal.

python colorizer/cgan_colorize.py --page in.png --reference ref.png --out out.png [--size 256]
Referensi -> vektor warna global; model memprediksi kanal warna (ab) dari kanal terang (L) halaman.
Terang-gelap asli dipertahankan, jadi garis/teks tidak bergeser. Butuh colorizer/setup_cgan.py.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(HERE, "vendor", "Example_Based_Manga_Colorization")

import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402
from PIL import Image  # noqa: E402
from skimage import color  # noqa: E402

sys.path.insert(0, HERE)
from panels import find_panels, finish_chroma  # noqa: E402
import device  # noqa: E402
from device import pick as device_pick  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", type=int, default=256, help="resolusi model per panel (dilatih di 256)")
    ap.add_argument("--saturation", type=float, default=1.0)
    a = ap.parse_args()
    page_path, ref_path, out_path = (os.path.abspath(p) for p in (a.page, a.reference, a.out))
    if not os.path.isdir(VENDOR):
        sys.exit("cGAN belum dipasang: jalankan `python colorizer/setup_cgan.py`")
    os.chdir(VENDOR)  # models.py memuat VGG19 dari path relatif
    sys.path.insert(0, VENDOR)
    device = device_pick()
    # Bobot VGG disimpan dari GPU; tanpa map_location gagal di PC tanpa CUDA.
    _load = torch.load
    torch.load = lambda *args, **kw: _load(*args, **{"map_location": "cpu", **kw})
    from models import ColorEncoder, ColorUNet

    # Checkpoint menyimpan argparse.Namespace (args training); izinkan hanya itu, bukan pickle penuh.
    torch.serialization.add_safe_globals([argparse.Namespace])
    ckpt = torch.load("experiments/Color2Manga_gray/074000_gray.pt")
    encoder = ColorEncoder().to(device)
    encoder.load_state_dict(ckpt["colorEncoder"])
    unet = ColorUNet().to(device)
    unet.load_state_dict(ckpt["colorUNet"])
    del ckpt
    encoder.eval()
    unet.eval()

    page = Image.open(page_path).convert("RGB")
    rgb = np.array(page)
    ref = np.array(Image.open(ref_path).convert("RGB"), "float32") / 255
    canvas = Image.new("RGB", page.size, "white")
    with torch.no_grad():
        ref_t = torch.from_numpy(ref.transpose(2, 0, 1)).unsqueeze(0).to(device)
        ref_t = F.interpolate(ref_t, size=(a.size, a.size), mode="bilinear", align_corners=False)
        vector = encoder(ref_t)  # satu vektor warna untuk semua panel
        for x, y, w, h in find_panels(rgb):
            tile = rgb[y : y + h, x : x + w]
            lab = color.rgb2lab(tile).astype("float32")
            l_t = torch.from_numpy(lab[:, :, :1].transpose(2, 0, 1)).unsqueeze(0).to(device)
            l_small = F.interpolate(l_t / 50.0 - 1.0, size=(a.size, a.size), mode="bilinear", align_corners=False)
            ab = unet((l_small, vector))
            ab = F.interpolate(ab * 110, size=(h, w), mode="bilinear", align_corners=False)[0].cpu().numpy().transpose(1, 2, 0)
            out = np.concatenate([lab[:, :, :1], ab], axis=2).astype("float64")
            canvas.paste(Image.fromarray((np.clip(color.lab2rgb(out), 0, 1) * 255).astype("uint8")), (x, y))
    # L asli + warna model yang dihaluskan; garis tinta tidak bergeser.
    finish_chroma(canvas, page, a.saturation).save(out_path)


if __name__ == "__main__":
    device.run(main)
