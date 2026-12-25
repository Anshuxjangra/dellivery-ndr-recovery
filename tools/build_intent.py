"""Build the offline MiniLM graph from hash-checked, local upstream files."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import onnx
from onnx import numpy_helper
from tokenizers import Tokenizer

root = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1])
dest = root / "app/integrations/intent"


def checked(name: str, sha: str) -> str:
    path = source / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError(f"unexpected {name}")
    return str(path)


tok = Tokenizer.from_file(
    checked(
        "tokenizer.json",
        "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8",
    )
)
graph = onnx.load(
    checked(
        "full.onnx", "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f"
    )
)
examples = [
    line.split("\t") for line in (root / "tools/intents.tsv").read_text().splitlines()
]
words = sorted({word for _, _, phrase in examples for word in phrase.split()})
ids = {w: tok.encode(w, add_special_tokens=False).ids for w in words}
keep = sorted({0, 1, 2, 3}.union(*ids.values()))
mapping = {old: new for new, old in enumerate(keep)}
for _, _, phrase in examples:
    if tok.encode(phrase).ids != [0, *[i for w in phrase.split() for i in ids[w]], 2]:
        raise ValueError(phrase)
table = next(
    t
    for t in graph.graph.initializer
    if t.name == "embeddings.word_embeddings.weight_quantized"
)
table.CopyFrom(numpy_helper.from_array(numpy_helper.to_array(table)[keep], table.name))
onnx.checker.check_model(graph)
onnx.save(graph, dest / "minilm.onnx")
vocab = {w: [mapping[x] for x in tokens] for w, tokens in ids.items()}
config = {
    "vocab": vocab,
    "examples": examples,
    "sha256": hashlib.sha256((dest / "minilm.onnx").read_bytes()).hexdigest(),
}
(dest / "features.json").write_text(
    json.dumps(config, ensure_ascii=False, sort_keys=True) + "\n"
)
print(len(words), "words", len(keep), "token rows", len(examples), "examples")

sys.path.insert(0, str(root))
from app.integrations.intent.model import embed, session

runtime = session(dest / "minilm.onnx")
vectors = np.stack(
    [
        embed(runtime, [i for w in phrase.split() for i in vocab[w]])
        for _, _, phrase in examples
    ]
)
np.save(dest / "examples.npy", vectors, allow_pickle=False)
