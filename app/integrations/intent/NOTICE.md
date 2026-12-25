# Model provenance

This directory contains a modified version of [sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/e8f8c211226b894fcb81acc59f3b34ba3efd5f42), distributed under the [Apache License 2.0](LICENSE.txt).

The upstream quantized ONNX encoder was modified for this application. Only the input embedding rows needed for approved words and special tokens were retained and reindexed. Transformer layers are unchanged. The original tokenizer and full model are not needed at runtime. The reference phrases, their vectors and the mapping from reviewed words to token IDs are specific to this application. This graph is not interchangeable with the upstream tokenizer.

## Rebuild

Use a separate Python 3.12 environment at repository root with numpy 2.5.5, onnx 1.24.0, onnxruntime 1.24.4 and tokenizers 0.22.2. The checked-in artifacts work without these build tools. Inference uses the versions in uv.lock. Conversion rejects upstream files with different hashes.

```sh
src=$(mktemp -d)
url=https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/e8f8c211226b894fcb81acc59f3b34ba3efd5f42
curl -fsSL --max-time 180 "$url/onnx/model_quint8_avx2.onnx" -o "$src/full.onnx"
curl -fsSL --max-time 90 "$url/tokenizer.json" -o "$src/tokenizer.json"
python tools/build_intent.py "$src"
```

Rebuild all artifacts together after editing the phrase inventory. Rerun the evaluation on the target CPU because quantized predictions near a threshold can vary across platforms.
