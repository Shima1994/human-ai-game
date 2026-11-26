"""Sentence embeddings with all-MiniLM-L6-v2 (fastembed).
Run in a separate process, because onnxruntime crashes next to scikit-learn on some machines."""
import json
import sys

import numpy as np
from fastembed import TextEmbedding

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

if __name__ == "__main__":
    texts = json.load(open(sys.argv[1], encoding="utf-8"))
    e = np.array(list(TextEmbedding(MODEL_NAME).embed(texts)))
    np.save(sys.argv[2], e / np.linalg.norm(e, axis=1, keepdims=True))
