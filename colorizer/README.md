# Coloring (lokal)

Tab **Coloring** mewarnai halaman hitam putih. Pilihan **Lokal** jalan di PC ini (tanpa atau dengan referensi); **Colab** memakai MangaNinja di server GPU.
Alur per halaman: descreening (denoiser bawaan model) → potong panel (OpenCV,
`panels.py`) → warnai tiap panel → tempel garis tinta asli (garis
dan teks tetap tajam) → koreksi coretan bila perlu.

## Pilihan di tab Coloring

| Pilihan | Referensi | Engine | Catatan |
|---|---|---|---|
| **Lokal** | tanpa | manga-colorization-v2 | ±20 dtk/halaman di CPU |
| **Lokal** | dengan (opsional) | Example-Based cGAN | ±9 dtk/halaman; warna mengikuti **gaya/palet** referensi, bukan per karakter |
| **Colab** | wajib | MangaNinja | paling akurat per karakter; butuh GPU (notebook Colab) |

## Lokal tanpa referensi — manga-colorization-v2

Cepat (puluhan detik/halaman di CPU), tanpa referensi.

```bash
python colorizer/setup_v2.py     # sekali: clone repo + unduh bobot (~130 MB, via Google Drive)
```

Selesai — pilih **Lokal** di tab Coloring tanpa referensi. Uji manual:

```bash
python colorizer/v2_colorize.py --page halaman.png --out hasil.png
python colorizer/v2_colorize.py --page halaman.png --out hasil.png --hint coretan.png   # coretan RGBA
```

Setelah hasil muncul, tombol **Koreksi warna** pada halaman membuka editor
coretan: coret warna di area yang salah → **Warnai ulang** (v2 memakai coretan
sebagai petunjuk warna; ZIP/PDF ikut diperbarui).

Parameter (default sudah disetel pada halaman nyata): `--saturation 1.3`
(kekuatan warna), `--sigma 25` (descreen; naikkan untuk screentone kasar),
`--size 576` (resolusi maksimal per panel). Panel tidak pernah diperbesar melebihi
resolusi aslinya. Garis tinta asli ditempel ulang, tapi arsiran tipis tidak,
supaya warna tidak kusam.

Bila `python` bukan yang punya `torch`/`torchvision`/`opencv-python`, isi
`COLORIZE_PYTHON=` di `.env`. Bobot v2 ada di Google Drive: bila unduhan gagal
(kuota), unduh manual dari readme repo v2 ke `colorizer/vendor/manga-colorization-v2/`
(`networks/generator.zip`, `denoising/models/net_rgb.pth`).

## Lokal dengan referensi — Example-Based cGAN (Apache-2.0)

```bash
python colorizer/setup_cgan.py    # sekali: clone repo + unduh bobot (~1,6 GB, via Google Drive)
python colorizer/cgan_colorize.py --page halaman.png --reference ref.png --out hasil.png
```

Pilih **Lokal**, upload gambar referensi, lalu Warnai. Referensi diubah menjadi satu
vektor warna global; model memprediksi warna dari terang-gelap halaman, jadi garis dan
teks tetap persis seperti aslinya. Hasilnya mengikuti nuansa gambar referensi (mis.
langit biru → bayangan biru), tetapi tidak memetakan "rambut ↔ rambut". Untuk
pencocokan per karakter pakai **Colab**.

## Colab (opsional, sangat lambat di CPU lokal) — MangaNinja (opsional, sangat lambat di CPU)

Warna mengikuti 1 gambar berwarna. Butuh unduhan ~10 GB, dan di CPU (GTX 1650
4 GB tidak cukup) bisa menit per halaman. Lisensi model **CC BY-NC 4.0**
(non-komersial).

```bash
python colorizer/setup_ninja.py
cd colorizer/vendor/MangaNinjia
uvicorn server:app --host 127.0.0.1 --port 7860
```

Isi `.env`: `COLORIZE_URL=http://127.0.0.1:7860` lalu restart `npm run dev`
(`GET /api/health` → `colorize: "terpasang"`). `COLORIZE_TOKEN` tidak perlu
untuk server lokal.

### Alternatif: jalankan MangaNinja di Google Colab (GPU gratis, jauh lebih cepat)

1. Buka https://colab.research.google.com → **File → Upload notebook** → pilih
   `colorizer/MangaNinja_Colab.ipynb`.
2. **Runtime → Change runtime type → T4 GPU → Save**, lalu **Runtime → Run all**.
3. Tunggu ±10-15 menit (unduh model + muat ke GPU). Sel terakhir mencetak
   `COLORIZE_URL=...` dan `COLORIZE_TOKEN=...` → tempel ke `.env`, restart `npm run dev`.
4. Biarkan tab Colab terbuka. Bila terputus, **Run all** lagi dan perbarui `.env`
   (URL berubah tiap sesi).

Notebook sudah berisi salinan `server.py`, `panels.py`, `setup_ninja.py`. Setelah
mengubah file-file itu, buat ulang notebook: `python colorizer/make_colab.py`.
Tunnel cloudflare memutus permintaan >100 detik; halaman dengan sangat banyak panel
bisa gagal — warnai ulang atau pecah halamannya.

Catatan: koreksi coretan selalu memakai v2, jadi halaman hasil MangaNinja yang
dikoreksi berganti ke gaya v2.
