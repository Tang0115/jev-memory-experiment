"""Paths, pinned models and constants. Keys come from the environment or .env, never from code."""
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = pathlib.Path(os.environ.get("JEVWALK_DATA", ROOT / "data"))
CACHE = DATA / "cache"
# Agent folders hold one small file per record. They stay outside this repo so that an agent
# never sits next to the saved answers in results/.
RUNS = pathlib.Path(os.environ.get("JEVWALK_RUNS", pathlib.Path.home() / "jevwalk-runs"))
RESULTS = ROOT / "results"

JEV_URL = "https://api.typesafe.ai/v1/systemone"
JEV_MODEL = "jev-1.16.0"
JEV_PRICE_PER_TOKEN = 0.042 / 1e6  # standard price; dollars are always reported at this rate
JEV_MAX_OPTIONS = 255

WRITER_MODEL = "claude-sonnet-5-6"
AGENT_MODEL = "claude-sonnet-5-6"
GRADER_MODEL = "claude-opus-5-6"
EMBED_MODEL = "nomic-embed-text"
OLLAMA_URL = "http://localhost:11434/api/embed"

SEED = 20261222


class StopRun(Exception):
    """Quota, login or budget error. The run must stop; never switch models."""


def load_env():
    """Read KEY=VALUE lines from .env into the environment. .env wins over the shell.
    Values are never printed."""
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ[k.strip()] = v.strip().strip('"').strip("'")
