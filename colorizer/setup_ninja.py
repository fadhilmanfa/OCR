"""Pasang MangaNinja lokal (mode referensi): clone + unduh checkpoint (~10 GB) + salin server.
Jalankan sekali: python colorizer/setup_ninja.py
Lalu: cd colorizer/vendor/MangaNinjia && uvicorn server:app --host 127.0.0.1 --port 7860
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V = os.path.join(HERE, "vendor", "MangaNinjia")
CK = os.path.join(V, "checkpoints")

if not os.path.isdir(V):
    subprocess.check_call(["git", "clone", "https://github.com/ali-vilab/MangaNinjia.git", V])
# Versi dipin sesuai requirements MangaNinjia (kode UNet kustomnya butuh diffusers 0.27,
# yang butuh huggingface-hub<0.26). transformers 4.46.3 + tokenizers 0.20.3 dipilih karena
# punya wheel untuk Python 3.13 (Colab); 4.44.1 asli mereka gagal di-build di 3.13.
# Sengaja tidak memasang requirements.txt mereka utuh: itu menurunkan torch/ipython.
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q",
                       "diffusers==0.27.2", "transformers==4.46.3", "tokenizers==0.20.3", "accelerate==0.31.0",
                       "huggingface-hub==0.24.6", "einops", "omegaconf", "opencv-python",
                       "fastapi", "uvicorn", "python-multipart"])
# peft bawaan Colab terlalu baru untuk accelerate 0.31; diffusers mengimpornya otomatis bila ada,
# lalu crash (clear_device_cache). MangaNinja tidak memakainya.
subprocess.call([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "peft"])
from huggingface_hub import hf_hub_download, snapshot_download  # noqa: E402

snapshot_download("stable-diffusion-v1-5/stable-diffusion-v1-5", local_dir=f"{CK}/StableDiffusion",
                  allow_patterns=["scheduler/*", "unet/config.json", "unet/diffusion_pytorch_model.safetensors", "vae/*"])
snapshot_download("openai/clip-vit-large-patch14", local_dir=f"{CK}/models/clip-vit-large-patch14",
                  allow_patterns=["*.json", "*.txt", "model.safetensors"])
snapshot_download("lllyasviel/control_v11p_sd15_lineart", local_dir=f"{CK}/models/control_v11p_sd15_lineart",
                  allow_patterns=["*.json", "*.safetensors"])
hf_hub_download("lllyasviel/Annotators", "sk_model.pth", local_dir=f"{CK}/models/Annotators")
snapshot_download("Johanan0528/MangaNinjia", local_dir=f"{CK}/MangaNinjia")
for f in ("server.py", "panels.py"):
    shutil.copy(os.path.join(HERE, f), V)
print("MangaNinja siap. Jalankan: cd colorizer/vendor/MangaNinjia && uvicorn server:app --port 7860")
