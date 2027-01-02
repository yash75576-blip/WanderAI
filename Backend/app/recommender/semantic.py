"""Meaning-based search with multilingual-e5-small, run on the CPU through ONNX.

    python -m app.recommender.semantic    # downloads the model (125 MB) and embeds the catalogue

Item vectors are saved in data/embeddings.npz, so only the request is embedded at run time.
"""
import hashlib
import sys
import urllib.request
from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np
import onnxruntime
import sentencepiece

from app.recommender.catalog import Catalog, Item, get_catalog

BACKEND = Path(__file__).resolve().parents[2]
MODEL_DIR = BACKEND / "models" / "multilingual-e5-small"
VECTORS = BACKEND / "data" / "embeddings.npz"
SOURCE = "https://huggingface.co/intfloat/multilingual-e5-small/resolve/614241f622f53c4eeff9890bdc4f31cfecc418b3/onnx/"
FILES = {
    "model_qint8_avx512_vnni.onnx": "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88",
    "sentencepiece.bpe.model": "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
}


def download_model() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        target = MODEL_DIR / name
        if target.is_file():
            continue
        print(f"Downloading {name}")
        partial, digest = target.with_suffix(".part"), hashlib.sha256()
        with urllib.request.urlopen(SOURCE + name, timeout=60) as response, partial.open("wb") as out:
            while chunk := response.read(1 << 20):
                digest.update(chunk)
                out.write(chunk)
        if digest.hexdigest() != expected:
            partial.unlink()
            raise RuntimeError(f"{name} does not match its expected checksum")
        partial.replace(target)


class Encoder:
    def __init__(self) -> None:
        # SentencePiece needs about 300 MB less memory than the equivalent tokenizer.json.
        self.pieces = sentencepiece.SentencePieceProcessor(model_file=str(MODEL_DIR / "sentencepiece.bpe.model"))
        options = onnxruntime.SessionOptions()
        options.enable_cpu_mem_arena = False
        # Extra threads keep spinning after a search and use up a small server's processor time.
        options.intra_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            str(MODEL_DIR / "model_qint8_avx512_vnni.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self.inputs = {i.name for i in self.session.get_inputs()}

    def tokens(self, text: str) -> list[int]:
        """XLM-R ids: <s>=0, <pad>=1, </s>=2, <unk>=3, and every other piece shifted up by one."""
        ids = [i + 1 if i else 3 for i in self.pieces.encode(" ".join(text.split()))]
        return [0, *ids[:254], 2]

    def encode(self, texts: list[str]) -> np.ndarray:
        batch = [self.tokens(text) for text in texts]
        ids = np.ones((len(batch), max(map(len, batch))), dtype=np.int64)
        for row, tokens in zip(ids, batch):
            row[: len(tokens)] = tokens
        mask = (ids != 1).astype(np.int64)
        feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        hidden = self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
        pooled = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
        return pooled / np.linalg.norm(pooled, axis=1, keepdims=True)


def describe(item: Item) -> str:
    kinds = ", ".join(sorted(k.replace("_", " ") for k in item.kinds))
    return f"passage: {item.name} in {item.city.name}, {item.city.region}. {kinds}. {item.description}"


def fingerprint(catalog: Catalog) -> str:
    text = "\n".join(f"{i} {describe(item)}" for i, item in catalog.items.items())
    return hashlib.sha256(text.encode()).hexdigest()


class SemanticIndex:
    def __init__(self, catalog: Catalog) -> None:
        with np.load(VECTORS) as saved:
            if str(saved["fingerprint"]) != fingerprint(catalog):
                raise RuntimeError("embeddings.npz is out of date: run python -m app.recommender.semantic")
            self.vectors = saved["vectors"].astype(np.float32)
        self.ids = list(catalog.items)
        self.encoder = Encoder()

    @lru_cache(maxsize=512)
    def similarity(self, text: str) -> dict[str, float]:
        """Cosine similarity of every catalogue item to the request."""
        scores = self.vectors @ self.encoder.encode([f"query: {text}"])[0]
        return dict(zip(self.ids, scores.tolist()))


loading = Lock()  # two copies at once would not fit in a small server


def get_index(catalog: Catalog) -> SemanticIndex | None:
    """None when the model has not been downloaded, so the engine still works without it."""
    with loading:
        return load_index(catalog)


@lru_cache(maxsize=2)
def load_index(catalog: Catalog) -> SemanticIndex | None:
    if not VECTORS.is_file() or not all((MODEL_DIR / name).is_file() for name in FILES):
        return None
    return SemanticIndex(catalog)


def main() -> None:
    download_model()
    catalog, encoder = get_catalog(), Encoder()
    texts = [describe(i) for i in catalog.items.values()]
    vectors = np.vstack([encoder.encode(texts[n : n + 32]) for n in range(0, len(texts), 32)])
    np.savez_compressed(VECTORS, vectors=vectors.astype(np.float16), fingerprint=fingerprint(catalog))
    print(f"Saved {len(texts)} item vectors to {VECTORS}", file=sys.stderr)


if __name__ == "__main__":
    main()
