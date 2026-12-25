"""Downloads the converted ONNX model (see export_model.py) from the repo's release."""

import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://github.com/albertomercurio/beatreel/releases/download/model-v1/beat_this.onnx"
SHA256 = "d0746bfc63b39e347a50b93271ec67c66170f0ddd30bca87129a67893af418b0"
OUT = Path(__file__).parents[1] / "engine/beatreel/assets/beat_this.onnx"

if OUT.exists() and hashlib.sha256(OUT.read_bytes()).hexdigest() == SHA256:
    sys.exit(0)
data = urllib.request.urlopen(URL, timeout=120).read()
if hashlib.sha256(data).hexdigest() != SHA256:
    sys.exit("The model file is corrupted")
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_bytes(data)
print("Model ready:", OUT)
