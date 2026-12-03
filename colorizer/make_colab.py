"""Buat colorizer/MangaNinja_Colab.ipynb dari file colorizer saat ini.

Jalankan ulang setiap kali server.py / panels.py / setup_ninja.py berubah:
    python colorizer/make_colab.py
Notebook berisi salinan ketiga file itu, jadi tidak perlu push ke GitHub.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip().splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text.strip().splitlines(True)}


def writefile(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return code(f"%%writefile /content/colorizer/{name}\n" + f.read())


START = r'''
import os, re, secrets, subprocess, time, urllib.request

os.chdir("/content/colorizer/vendor/MangaNinjia")
TOKEN = secrets.token_urlsafe(16)
srv = subprocess.Popen(
    ["uvicorn", "server:app", "--host", "127.0.0.1", "--port", "7860"],
    stdout=open("/content/server.log", "w"), stderr=subprocess.STDOUT,
    env=dict(os.environ, COLORIZE_TOKEN=TOKEN),
)
print("Memuat model ke GPU (±2-5 menit)...")
while True:
    if srv.poll() is not None:
        print(open("/content/server.log").read()[-3000:])
        if srv.returncode in (-9, 137):
            raise SystemExit("Server dibunuh sistem: RAM Colab habis saat memuat model.")
        raise SystemExit(f"Server gagal start (kode {srv.returncode}), lihat log di atas.")
    try:
        urllib.request.urlopen("http://127.0.0.1:7860/health", timeout=2)
        break
    except Exception:
        time.sleep(5)
print("Model siap. Membuka tunnel publik...")

if not os.path.exists("/content/cloudflared"):
    subprocess.run(["wget", "-q", "-O", "/content/cloudflared",
                    "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"], check=True)
    os.chmod("/content/cloudflared", 0o755)
subprocess.Popen(["/content/cloudflared", "tunnel", "--url", "http://127.0.0.1:7860"],
                 stdout=open("/content/cf.log", "w"), stderr=subprocess.STDOUT)
url = None
for _ in range(90):
    m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", open("/content/cf.log").read())
    if m:
        url = m.group(0)
        break
    time.sleep(1)
if not url:
    raise SystemExit("Tunnel gagal: " + open("/content/cf.log").read()[-2000:])

print("\nSalin 2 baris ini ke file .env di PC kamu, lalu restart `npm run dev`:\n")
print(f"COLORIZE_URL={url}")
print(f"COLORIZE_TOKEN={TOKEN}")
'''

cells = [
    md("""
# MangaNinja untuk ocr-next (mode **Pakai referensi**)

Cara pakai:
1. Menu **Runtime → Change runtime type → T4 GPU → Save**.
2. Menu **Runtime → Run all** (atau klik ▶ tiap sel dari atas ke bawah).
3. Tunggu sel terakhir mencetak `COLORIZE_URL=...` dan `COLORIZE_TOKEN=...`.
4. Tempel kedua baris itu ke `.env` di PC, restart `npm run dev`, lalu pakai tab Coloring → **Pakai referensi**.

Biarkan tab Colab ini tetap terbuka selama dipakai. Kalau Colab terputus, jalankan ulang
**Runtime → Run all**; URL-nya akan berubah, jadi perbarui `.env` lagi.
"""),
    md("## Langkah 1 — cek GPU"),
    code('''
import torch
assert torch.cuda.is_available(), "GPU belum aktif: Runtime → Change runtime type → T4 GPU, lalu Run all lagi."
print("GPU:", torch.cuda.get_device_name(0))
'''),
    md("## Langkah 2 — salin kode server (otomatis)"),
    code("import os\nos.makedirs('/content/colorizer', exist_ok=True)"),
    writefile("panels.py"),
    writefile("server.py"),
    writefile("setup_ninja.py"),
    md("## Langkah 3 — pasang MangaNinja + unduh model (~10 GB, ±5-10 menit)"),
    code("!python /content/colorizer/setup_ninja.py"),
    md("## Langkah 4 — jalankan server & tunnel, salin hasilnya ke `.env`"),
    code(START),
    md("## (Opsional) lihat log server bila ada error"),
    code("!tail -n 40 /content/server.log"),
]

nb = {
    "cells": cells,
    "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                 "kernelspec": {"display_name": "Python 3", "name": "python3"}},
    "nbformat": 4,
    "nbformat_minor": 0,
}
out = os.path.join(HERE, "MangaNinja_Colab.ipynb")
with open(out, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("Ditulis:", out)
