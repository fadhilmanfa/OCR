"""Deteksi panel komik (OpenCV): kembalikan list bbox (x, y, w, h)."""
import cv2
import numpy as np
from PIL import Image


def find_panels(rgb: np.ndarray, min_area: float = 0.02) -> list[tuple[int, int, int, int]]:
    """rgb uint8 HxWx3. Gutter putih memisahkan panel; <2 panel -> seluruh halaman."""
    h, w = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    ink = (gray < 235).astype(np.uint8) * 255
    k = max(3, min(h, w) // 100)
    ink = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    contours, _ = cv2.findContours(ink, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = [cv2.boundingRect(c) for c in contours]
    boxes = [b for b in boxes if b[2] * b[3] >= min_area * w * h]
    if len(boxes) < 2:
        return [(0, 0, w, h)]
    return sorted(boxes, key=lambda b: (b[1] // max(1, h // 8), b[0]))


def finish(colored: Image.Image, page: Image.Image, saturation: float = 1.3, ink: int = 110) -> Image.Image:
    """Warna model + garis tinta asli. Hanya piksel gelap (garis/teks) yang menggelapkan;
    arsiran/screentone tipis diabaikan supaya warna tidak kusam (beda dengan multiply penuh)."""
    lab = cv2.cvtColor(np.array(colored.convert("RGB")), cv2.COLOR_RGB2LAB).astype(np.float32)
    lab[..., 1:] = (lab[..., 1:] - 128) * saturation + 128
    rgb = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB).astype(np.float32)
    gray = np.array(page.convert("L")).astype(np.float32)
    line = np.clip((gray - 40) / (ink - 40), 0, 1)[..., None]  # 0 = tinta pekat, 1 = kertas
    return Image.fromarray((rgb * line).astype(np.uint8))


def finish_chroma(colored: Image.Image, page: Image.Image, saturation: float = 1.2, blur: float = 1.5) -> Image.Image:
    """Untuk MangaNinja: model menggambar ulang garis di 512px (sedikit bergeser dari aslinya),
    jadi menempel garis asli di atasnya menghasilkan teks/garis dobel. Di sini hanya WARNA (a,b)
    dari model yang dipakai; terang-gelap (garis, teks) murni dari halaman asli."""
    c = cv2.cvtColor(np.array(colored.convert("RGB").resize(page.size)), cv2.COLOR_RGB2LAB).astype(np.float32)
    p = cv2.cvtColor(np.array(page.convert("RGB")), cv2.COLOR_RGB2LAB).astype(np.float32)
    ab = (cv2.GaussianBlur(c[..., 1:], (0, 0), blur) - 128) * saturation + 128
    out = np.dstack([p[..., 0], ab])
    return Image.fromarray(cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB))


if __name__ == "__main__":
    page = np.full((400, 300, 3), 255, np.uint8)
    cv2.rectangle(page, (10, 10), (140, 190), (0, 0, 0), 3)
    cv2.rectangle(page, (160, 10), (290, 190), (0, 0, 0), 3)
    cv2.rectangle(page, (10, 210), (290, 390), (0, 0, 0), 3)
    assert len(find_panels(page)) == 3, find_panels(page)
    assert find_panels(np.full((100, 100, 3), 255, np.uint8)) == [(0, 0, 100, 100)]
    white = Image.new("RGB", (4, 1), "white")
    ink = Image.fromarray(np.array([[[0, 0, 0], [255, 255, 255], [128, 128, 128], [20, 20, 20]]], np.uint8))
    out = np.array(finish(Image.new("RGB", (4, 1), (200, 80, 60)), ink))
    assert out[0, 0].max() == 0 and out[0, 3].max() == 0, out  # garis tetap hitam
    assert tuple(out[0, 1]) == tuple(out[0, 2]) and out[0, 1, 0] > out[0, 1, 1], out  # kertas & arsiran = warna
    assert np.array(finish(white, white)).min() >= 254
    # finish_chroma: terang-gelap persis dari halaman asli, warna dari model (walau model menggeser garis)
    page = Image.fromarray(np.array([[[0, 0, 0], [255, 255, 255]] * 2] * 4, np.uint8))
    model = Image.fromarray(np.array([[[255, 255, 255], [200, 60, 60]] * 2] * 4, np.uint8))  # garis model terbalik
    res = np.array(finish_chroma(model, page, 1.0, 0.1))
    assert res[0, 0].max() <= 5, res[0, 0]  # tinta asli tetap hitam
    assert res[0, 1][0] > res[0, 1][1] + 20, res[0, 1]  # kertas berwarna kemerahan
    print("ok")
