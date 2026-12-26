"""all-MiniLM-L6-v2 through ONNX Runtime (same model as sentence-transformers, no PyTorch)."""
from pathlib import Path

import numpy as np
import onnxruntime
from tokenizers import Tokenizer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2 (ONNX, Xenova export @751bff3)"
DIMENSIONS = 384
MAX_TOKENS = 256


class Embedder:
    def __init__(self, model_dir: Path):
        model, tokenizer = model_dir / "model.onnx", model_dir / "tokenizer.json"
        if not model.exists() or not tokenizer.exists():
            raise FileNotFoundError(
                f"Embedding model missing in {model_dir}. Run: python -m scripts.download_model")
        self.tokenizer = Tokenizer.from_file(str(tokenizer))
        self.tokenizer.enable_truncation(max_length=MAX_TOKENS)
        self.tokenizer.enable_padding()
        options = onnxruntime.SessionOptions()
        options.enable_cpu_mem_arena = False          # keeps memory low on small servers
        self.session = onnxruntime.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
        self.input_names = {i.name for i in self.session.get_inputs()}

    def embed(self, texts: list[str], batch_size: int = 16) -> np.ndarray:
        if any(not t.strip() for t in texts):
            raise ValueError("Cannot embed empty text")
        vectors = []
        for start in range(0, len(texts), batch_size):
            encoded = self.tokenizer.encode_batch(texts[start:start + batch_size])
            ids = np.array([e.ids for e in encoded], dtype=np.int64)
            mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
            feeds = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
            output = self.session.run(None, {k: v for k, v in feeds.items() if k in self.input_names})[0]
            weights = mask[:, :, None].astype(np.float32)          # mean pooling over real tokens
            pooled = (output * weights).sum(axis=1) / weights.sum(axis=1)
            vectors.append(pooled / np.linalg.norm(pooled, axis=1, keepdims=True))
        return np.vstack(vectors) if vectors else np.empty((0, DIMENSIONS))
