"""Builds embedding cache files with the same model weights as Ollama's nomic-embed-text (v1.5) in a
separate runtime, so index building does not block the query embeddings of other jobs.
Checked 2026-12-22 on 96 records: cosine to Ollama's vectors at least 0.9996.
Optional. Needs torch and sentence-transformers:
python3 -m jevwalk.embed_fast lme M agent"""
import hashlib
import os
import sys
import time

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from . import config, data, search


def main(bench, size, split):
    m = SentenceTransformer("nomic-ai/nomic-embed-text-v1.5", device="mps", model_kwargs={"dtype": torch.float16})
    m.max_seq_length = 2048
    d = config.CACHE / f"emb-{config.EMBED_MODEL}"
    qs, t0, n = data.split(bench, split), time.time(), 0
    for i, q in enumerate(qs):
        c, _ = data.load_corpus(q, size)
        path = d / f"{hashlib.sha1((c.name + str(len(c.records))).encode()).hexdigest()[:16]}.npy"
        if path.exists():
            continue
        v = m.encode(["search_document: " + search.record_text(r) for r in c.records], batch_size=16,
                     normalize_embeddings=True, show_progress_bar=False).astype(np.float32)
        assert np.isfinite(v).all() and v.shape == (len(c.records), 768)
        tmp = path.with_name(f"tmp-{os.getpid()}-{path.name}")
        np.save(tmp, v)
        os.replace(tmp, path)
        n += len(v)
        print(f"{i + 1}/{len(qs)} {n / (time.time() - t0):.0f} records/s", flush=True)
    print("EMBED_ENDED", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
