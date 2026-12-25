"""Converte beat-this (PyTorch) in ONNX, così il programma non deve includere PyTorch.

uv run --group model python packaging/export_model.py
Pesi e codice originali: https://github.com/CPJKU/beat_this (licenza MIT).
"""

import hashlib
from pathlib import Path

import torch
from beat_this.inference import load_model

OUT = Path(__file__).parents[1] / "engine/beatreel/assets/beat_this.onnx"
CHUNK = 1500


class Frames(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, spect):
        out = self.model(spect)
        return out["beat"], out["downbeat"]


if __name__ == "__main__":
    net = Frames(load_model("final0", "cpu")).eval().requires_grad_(False)
    torch.onnx.export(
        net, (torch.rand(1, CHUNK, 128),), str(OUT), input_names=["spect"], output_names=["beat", "downbeat"],
        opset_version=17, dynamo=False,
    )
    print(OUT, OUT.stat().st_size, hashlib.sha256(OUT.read_bytes()).hexdigest())
