"""Pilih device torch (cuda > mps > cpu) dan ulang di CPU bila MPS gagal."""
import os
import sys

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")  # op MPS yang belum ada jatuh ke CPU
import torch

_CWD = os.getcwd()  # skrip pindah folder (chdir); argumen relatif harus tetap valid saat exec ulang


def pick() -> str:
    if os.environ.get("COLORIZE_CPU"):
        return "cpu"
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def run(main) -> None:
    try:
        main()
    except Exception as e:
        if pick() != "mps":
            raise
        print(f"MPS gagal ({e}); ulang di CPU", file=sys.stderr)
        os.environ["COLORIZE_CPU"] = "1"
        os.chdir(_CWD)
        os.execv(sys.executable, [sys.executable, *sys.argv])
