"""Server pewarnaan MangaNinja untuk ocr-next (tab Coloring).

Dipasang otomatis oleh setup_ninja.py ke colorizer/vendor/MangaNinjia. Jalankan dari folder itu:
    uvicorn server:app --host 127.0.0.1 --port 7860

POST /colorize  multipart: page (halaman komik), reference (gambar berwarna)
                opsional: steps (default 25), guidance_ref (default 9)
                header X-Token = COLORIZE_TOKEN (kalau diisi)
                -> image/png berukuran sama dengan halaman asli.
"""
import gc
import io
import os
import threading

import numpy as np
import torch
from diffusers import AutoencoderKL, ControlNetModel, DDIMScheduler
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image
from transformers import CLIPTextModel, CLIPTokenizer, CLIPVisionModelWithProjection

from panels import find_panels, finish_chroma
from inference.manganinjia_pipeline import MangaNinjiaPipeline
from src.annotator.lineart import BatchLineartDetector
from src.models.refunet_2d_condition import RefUNet2DConditionModel
from src.models.unet_2d_condition import UNet2DConditionModel
from src.point_network import PointNet

CK = os.environ.get("CHECKPOINTS", "./checkpoints")
TOKEN = os.environ.get("COLORIZE_TOKEN", "")
SIZE = 512
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def load_pipe():
    # Bobot sama dengan infer.py MangaNinjia (fp32). Hemat RAM untuk Colab gratis (±12 GB):
    # tiap model langsung ke GPU setelah dimuat, CLIP dimuat sekali & dipakai bersama
    # (infer.py memuat folder yang sama 2x), state dict dibaca mmap tanpa salinan penuh.
    sd = f"{CK}/StableDiffusion"
    clip = f"{CK}/models/clip-vit-large-patch14"
    mn = f"{CK}/MangaNinjia"
    unet_kw = dict(in_channels=4, low_cpu_mem_usage=False, ignore_mismatched_sizes=True)

    def ready(model, name=None):
        if name:
            path = f"{mn}/{name}.pth"
            try:
                state = torch.load(path, map_location="cpu", mmap=True)
            except RuntimeError:  # file format lama (bukan zip) tidak bisa di-mmap
                state = torch.load(path, map_location="cpu")
            model.load_state_dict(state, strict=False)
            del state
        model = model.to(DEVICE)
        gc.collect()
        return model

    denoising_unet = ready(UNet2DConditionModel.from_pretrained(sd, subfolder="unet", **unet_kw), "denoising_unet")
    reference_unet = ready(RefUNet2DConditionModel.from_pretrained(sd, subfolder="unet", **unet_kw), "reference_unet")
    controlnet = ready(ControlNetModel.from_pretrained(f"{CK}/models/control_v11p_sd15_lineart", **unet_kw), "controlnet")
    point_net = ready(PointNet(), "point_net")
    tokenizer = CLIPTokenizer.from_pretrained(clip)
    text_encoder = ready(CLIPTextModel.from_pretrained(clip))
    image_encoder = ready(CLIPVisionModelWithProjection.from_pretrained(clip))
    pipe = MangaNinjiaPipeline(
        reference_unet=reference_unet,
        controlnet=controlnet,
        denoising_unet=denoising_unet,
        vae=ready(AutoencoderKL.from_pretrained(sd, subfolder="vae")),
        refnet_tokenizer=tokenizer,
        refnet_text_encoder=text_encoder,
        refnet_image_encoder=image_encoder,
        controlnet_tokenizer=tokenizer,
        controlnet_text_encoder=text_encoder,
        controlnet_image_encoder=image_encoder,
        scheduler=DDIMScheduler.from_pretrained(sd, subfolder="scheduler"),
        point_net=point_net,
    )
    preprocessor = BatchLineartDetector(f"{CK}/models/Annotators")
    preprocessor.to(DEVICE, dtype=torch.float32)
    return pipe.to(DEVICE), preprocessor


PIPE, PRE = load_pipe()
LOCK = threading.Lock()  # satu GPU: proses satu per satu
NO_POINTS = torch.zeros((1, 1, SIZE, SIZE), dtype=torch.uint8)
app = FastAPI()


def pad_square(img: Image.Image) -> tuple[Image.Image, tuple[int, int, int, int]]:
    w, h = img.size
    side = max(w, h)
    canvas = Image.new("RGB", (side, side), "white")
    box = ((side - w) // 2, (side - h) // 2)
    canvas.paste(img, box)
    return canvas, (box[0], box[1], box[0] + w, box[1] + h)


def colorize_tile(tile: Image.Image, ref: Image.Image, steps: int, guidance_ref: float) -> Image.Image:
    square, crop = pad_square(tile)
    small = square.resize((SIZE, SIZE), Image.LANCZOS)
    with LOCK, torch.no_grad():
        torch.manual_seed(0)  # infer.py juga praktis memakai generator=None + seed global
        out = PIPE(
            False,  # halaman manga (ada screentone), biar annotator yang ekstrak lineart
            ref,
            small,
            small,
            denosing_steps=steps,
            processing_res=SIZE,
            match_input_res=True,
            batch_size=1,
            show_progress_bar=False,
            guidance_scale_ref=guidance_ref,
            guidance_scale_point=15,
            preprocessor=PRE,
            generator=None,
            point_ref=NO_POINTS,
            point_main=NO_POINTS,
        ).img_pil
    return out.convert("RGB").resize(square.size, Image.LANCZOS).crop(crop)


def colorize_page(page: Image.Image, ref: Image.Image, steps: int, guidance_ref: float) -> Image.Image:
    # Per panel (model hanya 512px): tiap panel diwarnai terpisah, ditempel ke kanvas putih.
    canvas = Image.new("RGB", page.size, "white")
    for x, y, w, h in find_panels(np.array(page)):
        canvas.paste(colorize_tile(page.crop((x, y, x + w, y + h)), ref, steps, guidance_ref), (x, y))
    return finish_chroma(canvas, page)


def read_image(data: bytes) -> Image.Image:
    try:
        return Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as exc:
        raise HTTPException(400, "Gambar tidak valid") from exc


@app.get("/health")
def health():
    return {"ok": True, "device": str(DEVICE)}


@app.post("/colorize")
def colorize(
    page: UploadFile = File(...),
    reference: UploadFile = File(...),
    steps: int = Form(25),
    guidance_ref: float = Form(9.0),
    x_token: str = Header(""),
):
    if TOKEN and x_token != TOKEN:
        raise HTTPException(401, "Token salah")
    if not 1 <= steps <= 50:
        raise HTTPException(400, "steps harus 1-50")
    ref = read_image(reference.file.read()).resize((SIZE, SIZE), Image.LANCZOS)
    result = colorize_page(read_image(page.file.read()), ref, steps, guidance_ref)
    buf = io.BytesIO()
    result.save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png")
