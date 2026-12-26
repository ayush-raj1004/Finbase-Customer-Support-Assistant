"""Download the embedding model (about 91 MB) once, and verify it byte for byte.

Run from the backend folder:  python -m scripts.download_model
"""
import hashlib
import sys
import urllib.request

from app.config import get_settings

REVISION = "751bff37182d3f1213fa05d7196b954e230abad9"
BASE = f"https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/{REVISION}"
FILES = {
    "model.onnx": ("onnx/model.onnx", "759c3cd2b7fe7e93933ad23c4c9181b7396442a2ed746ec7c1d46192c469c46e"),
    "tokenizer.json": ("tokenizer.json", "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0"),
}


def sha256(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    folder = get_settings().model_dir
    folder.mkdir(parents=True, exist_ok=True)
    for name, (remote, expected) in FILES.items():
        target = folder / name
        if target.exists() and sha256(target) == expected:
            print(f"{name}: already downloaded")
            continue
        print(f"{name}: downloading...")
        urllib.request.urlretrieve(f"{BASE}/{remote}", target)
        if sha256(target) != expected:
            target.unlink()
            sys.exit(f"{name}: checksum mismatch, file removed. Please retry.")
    print(f"Model ready in {folder}")


if __name__ == "__main__":
    main()
