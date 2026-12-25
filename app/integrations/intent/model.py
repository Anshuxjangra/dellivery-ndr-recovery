"""Cosine retrieval over independently written examples with a frozen MiniLM encoder."""

import hashlib
import json
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
import onnxruntime as ort  # type: ignore[import-untyped]

ort.disable_telemetry_events()
ROOT = Path(__file__).parent


class Prediction(NamedTuple):
    kind: str
    language: str
    similarity: float
    margin: float


def session(path: Path) -> ort.InferenceSession:
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.log_severity_level = 3
    return ort.InferenceSession(
        str(path), sess_options=options, providers=["CPUExecutionProvider"]
    )


def embed(runtime: ort.InferenceSession, ids: list[int]) -> np.ndarray[Any, Any]:
    tokens = np.asarray([[0, *ids, 2]], dtype=np.int64)
    hidden = runtime.run(
        ["last_hidden_state"],
        {
            "input_ids": tokens,
            "attention_mask": np.ones_like(tokens),
            "token_type_ids": np.zeros_like(tokens),
        },
    )[0]
    pooled = np.asarray(hidden, dtype=np.float32)[0].mean(axis=0)
    return np.asarray(
        pooled / max(float(np.linalg.norm(pooled)), 1e-9), dtype=np.float32
    )


class Encoder:
    def __init__(self, root: Path = ROOT):
        cfg = json.loads((root / "features.json").read_text())
        graph = root / "minilm.onnx"
        with graph.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != cfg["sha256"]:
                raise ValueError("Model integrity check failed")
        self.vocab: dict[str, list[int]] = cfg["vocab"]
        self.labels: list[list[str]] = cfg["examples"]
        self.runtime = session(graph)
        self.vectors = np.load(root / "examples.npy", allow_pickle=False)
        if self.vectors.shape != (len(self.labels), 384):
            raise ValueError("Invalid intent matrix")

    def predict(self, ids: list[int]) -> Prediction:
        scores = self.vectors @ embed(self.runtime, ids)
        index = int(np.argmax(scores))
        kind, language, _ = self.labels[index]
        runner = max(
            float(score)
            for score, row in zip(scores, self.labels, strict=True)
            if row[0] != kind
        )
        return Prediction(
            kind, language, float(scores[index]), float(scores[index]) - runner
        )
