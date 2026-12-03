"""Warnai satu halaman dengan manga-colorization-v2 (lokal, CPU/GPU).

python colorizer/v2_colorize.py --page in.png --out out.png [--hint hint.png] [--size 576]
hint = PNG RGBA seukuran halaman; piksel alpha>0 = coretan warna.
Butuh colorizer/setup_v2.py dijalankan sekali.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(HERE, "vendor", "manga-colorization-v2")

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from PIL import Image  # noqa: E402

sys.path.insert(0, HERE)
from panels import find_panels, finish  # noqa: E402
import device  # noqa: E402
from device import pick as device_pick  # noqa: E402


def model_size(w: int, h: int, size: int) -> int:
    # v2: potret -> lebar = size; lanskap -> tinggi = size*1.5. Jangan perbesar panel melebihi
    # resolusi aslinya (panel lanskap bisa jadi ±2500px: 6x lebih lambat, warna tidak lebih baik).
    native = w if h >= w else h / 1.5
    return max(256, min(size, int(native) // 32 * 32))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hint")
    ap.add_argument("--size", type=int, default=576)
    ap.add_argument("--sigma", type=int, default=25, help="kekuatan descreen (denoiser)")
    ap.add_argument("--saturation", type=float, default=1.3)
    a = ap.parse_args()
    page_path, out_path = os.path.abspath(a.page), os.path.abspath(a.out)
    hint_path = os.path.abspath(a.hint) if a.hint else None
    if not os.path.isdir(VENDOR):
        sys.exit("v2 belum dipasang: jalankan `python colorizer/setup_v2.py`")
    os.chdir(VENDOR)  # denoiser memuat bobot relatif terhadap folder ini
    sys.path.insert(0, VENDOR)
    from colorizator import MangaColorizator

    device = device_pick()
    col = MangaColorizator(device, "networks/generator.zip", "networks/extractor.pth")

    page = Image.open(page_path).convert("RGB")
    rgb = np.array(page)
    hint_rgba = np.array(Image.open(hint_path).convert("RGBA").resize(page.size)) if hint_path else None
    canvas = Image.new("RGB", page.size, "white")
    for x, y, w, h in find_panels(rgb):
        # Descreening: denoiser FFDNet bawaan v2 (apply_denoise=True).
        col.set_image(rgb[y : y + h, x : x + w].astype("float32") / 255, model_size(w, h, a.size), True, a.sigma)
        if hint_rgba is not None:
            hh, hw = col.current_image.shape[2:]
            ph, pw = col.current_pad
            ch, cw = hh - ph, hw - pw
            tile = hint_rgba[y : y + h, x : x + w]
            if tile[..., 3].any():
                rgb_h = cv2.resize(tile[..., :3], (cw, ch), interpolation=cv2.INTER_NEAREST)
                mask = cv2.resize((tile[..., 3] > 0).astype("float32"), (cw, ch), interpolation=cv2.INTER_NEAREST)
                hint = np.zeros((hh, hw, 3), "float32")
                m = np.zeros((hh, hw), "float32")
                hint[:ch, :cw] = rgb_h.astype("float32") / 255
                m[:ch, :cw] = mask
                col.update_hint(hint, m)
        result = (col.colorize() * 255).clip(0, 255).astype("uint8")
        canvas.paste(Image.fromarray(result).resize((w, h), Image.LANCZOS), (x, y))
    finish(canvas, page, a.saturation).save(out_path)


if __name__ == "__main__":
    device.run(main)
