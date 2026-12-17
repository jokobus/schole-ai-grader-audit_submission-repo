"""Central place for all paths. Student data lives ONLY under the private dir."""
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _load_dotenv():
    env = REPO / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()

PRIVATE = (REPO / os.environ.get("GRADER_AUDIT_PRIVATE_DIR", "../private")).resolve()
KEYS_CSV = (REPO / os.environ.get("GRADER_AUDIT_KEYS_CSV", "../keys.csv")).resolve()
KEY_TXT = (REPO / os.environ.get("GRADER_AUDIT_KEY_TXT", "../key.txt")).resolve()

# committed (labels only)
HUMAN_LABELS = REPO / "data" / "labels" / "human"
AI_LABELS = REPO / "data" / "labels" / "ai"
TRIAGE_LABELS = REPO / "data" / "labels" / "triage"
SAMPLES_PUBLIC = REPO / "data" / "samples"
RESULTS = REPO / "results"
FIGURES = RESULTS / "figures"
TABLES = RESULTS / "tables"
PROMPTS = REPO / "prompts"
GRADER_EXPERIMENT_PROMPTS = "rewrites"
AUDIT_PROMPT_DIRS = {
    "1": "reviewed",
    "2": "reviewed-revised",
    "3": "independent-optional-reference",
    "4": "independent-no-reference",
}
CONFIGS = REPO / "configs"

# private (student data, never committed)
SAMPLES_PRIVATE = PRIVATE / "samples"
RATINGS_PRIVATE = PRIVATE / "ratings"
AI_RAW = PRIVATE / "ai_raw"
RAW_DATASET = PRIVATE / "raw"
VARIANTS_PRIVATE = PRIVATE / "variants"
ERROR_REVIEWS_PRIVATE = PRIVATE / "error_reviews"


def human_rating_files(rater):
    files = sorted(HUMAN_LABELS.glob(f"*/{rater}.csv"))
    if files:
        return files
    consolidated = HUMAN_LABELS / f"labels_{rater}.csv"
    return [consolidated] if consolidated.is_file() else []


def assert_private_outside_repo():
    if REPO in PRIVATE.parents or PRIVATE == REPO:
        raise RuntimeError(f"Private dir {PRIVATE} is inside the repo; refusing to continue.")
