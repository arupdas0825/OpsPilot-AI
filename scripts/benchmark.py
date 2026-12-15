"""Reproduce the seeded evaluation without touching the installed database or providers."""
import json
import os
from pathlib import Path
import sys
import tempfile


def run():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from main import init
    from models.database import db, asdict, engine
    from services.eval_lab import run_benchmark

    init()
    try:
        with db(True) as session:
            for mode in ("hybrid_rerank", "lexical"):
                result = run_benchmark(session, rag_mode=mode, model_profile=mode)
                print(json.dumps(asdict(result), ensure_ascii=False))
    finally:
        engine.dispose()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(STATE_DIR=tmp, AUDIT_ARCHIVE_DIR=tmp, DEMO="true",
                          DATABASE_URL="", LLM_API_KEY="", DELIVERY_URL="")
        run()
