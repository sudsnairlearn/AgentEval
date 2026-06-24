"""Upload the golden dataset to LangSmith as a versioned Dataset.

  python evals/upload_dataset.py

Creates (or reuses) a dataset named 'competitor-eval-v1' and adds one Example per row
from golden_dataset/golden_dataset.jsonl. Tag/version it in the LangSmith UI before
your baseline run so baseline and post-improvement evals compare against the same data.
"""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))  # make 'evals' importable when run as a script

import json
import os

from evals.config import CFG

DATASET_NAME = os.environ.get("LANGSMITH_DATASET", "competitor-eval-v1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSONL = os.path.join(ROOT, "golden_dataset", "golden_dataset.jsonl")


def main():
    if not CFG.use_langsmith:
        raise SystemExit("LANGSMITH_API_KEY is empty in eval.config.env — set it to use hosted datasets.")
    from langsmith import Client
    client = Client(api_key=CFG.langsmith_api_key)

    examples = [json.loads(l) for l in open(JSONL, encoding="utf-8") if l.strip()]

    if client.has_dataset(dataset_name=DATASET_NAME):
        ds = client.read_dataset(dataset_name=DATASET_NAME)
        print(f"Dataset '{DATASET_NAME}' already exists ({ds.id}); not duplicating examples.")
    else:
        ds = client.create_dataset(dataset_name=DATASET_NAME,
                                   description="Week 4 golden dataset for the competitor-analysis agent (40 cases).")
        client.create_examples(
            dataset_id=ds.id,
            inputs=[e["inputs"] for e in examples],
            outputs=[e["outputs"] for e in examples],
            metadata=[e["metadata"] for e in examples],
        )
        print(f"Created dataset '{DATASET_NAME}' ({ds.id}) with {len(examples)} examples.")
    print("Open it in the LangSmith UI to review/version before running evals.")


if __name__ == "__main__":
    main()
