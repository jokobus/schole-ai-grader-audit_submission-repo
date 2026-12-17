"""Clean dataset, match production verdicts for batch1/batch2, and safely import batch1 external audit labels.

  uv run python scripts/clean_dataset.py

Privacy:
  - Reads levelB_2026-10-15.zip.part-* (restricted NDA data) and private/samples/{batch1,batch2}.json.
  - Writes full text-bearing batch_all.json ONLY to ../private/samples/.
  - Writes ONLY item_id, structural metadata, and labels (ZERO student text) to data/samples/ & data/labels/.
  - Imports ../labels_combined.csv ONLY for batch1 (H001..H050), because batch2 (H051..H300)
    in labels_combined.csv does NOT align with private/samples/batch2.json (verified mismatch).
"""
import csv
import glob
import io
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from common import save_table  # noqa: E402
from grader_audit import llm, paths  # noqa: E402

_IDK_RE = re.compile(
    r"^(idk|i\s*don'?t\s*know|dont\s*know|do\s*not\s*know|no\s*idea|not\s*sure|"
    r"n/?a|na|none|nothing|skip|pass|test|testing|idk\.?|"
    r"keine\s*ahnung|wei[sß]\s*nicht|k\.?\s*a\.?|"
    r"no\s*s[eé]|ni\s*idea|je\s*ne\s*sais\s*pas|aucune\s*id[eé]e)$",
    re.IGNORECASE,
)
_MASH_RE = re.compile(r"^(?:asdfg.*|qwert.*|zxcvb.*|jkl+;|(.)\1{3,})$", re.IGNORECASE)


def classify_non_attempt(answer: str) -> tuple[bool, str]:
    """Conservative deterministic detector for trivial non-attempts."""
    s = (answer or "").strip()
    if not s:
        return True, "empty"
    stripped = re.sub(r"^[\W_]+|[\W_]+$", "", s)
    if not stripped:
        return True, "punct_only"
    if not re.search(r"[a-zA-Z0-9\u00C0-\u024F]", s):
        return True, "punct_only"
    if _IDK_RE.match(stripped):
        return True, "explicit_idk"
    if _MASH_RE.match(stripped):
        return True, "keyboard_mash"
    if len(stripped) <= 2 and not stripped.isdigit() and stripped.lower() not in {"no", "ok", "si", "sí", "ja", "ai", "ml"}:
        return True, "too_short"
    return False, ""


def classify_question_type(question: str) -> str:
    """Group question command verbs into explain / identify / produce / other."""
    q = (question or "").lower()
    if re.search(r"\b(explain|why|how|justify|describe|compare|contrast|interpret|discuss|erkl[äa]r|warum|wie|explica|por\s*qu[eé])\b", q):
        return "explain"
    if re.search(r"\b(write|create|design|draft|rewrite|compose|build|formulate|give\s+an\s+example|schreib|entwirf|escribe|dise[ñn]a)\b", q):
        return "produce"
    if re.search(r"\b(identify|list|name|what|which|define|state|mention|give|nenn|was|welche|identifica|lista|qu[eé])\b", q):
        return "identify"
    return "other"


def detect_language(question: str) -> str:
    q = f" {(question or '').lower()} "
    if any(w in q for w in (" erklärt", " erkläre", " warum ", " welche ", " wie ", " sie ", " ist ", " und ", " oder ", " ein ")):
        return "de"
    if any(w in q for w in (" qué ", " cómo ", " por qué ", " cuál ", " explica ", " para ", " los ", " las ", " una ")):
        return "es"
    if any(w in q for w in (" qu'est", " pourquoi ", " comment ", " expliquez ", " dans ", " pour ", " les ")):
        return "fr"
    return "en"


def _open_levelb_zip() -> zipfile.ZipFile:
    parts = sorted(glob.glob(str(paths.REPO.parent / "ml4science" / "Data (restricted, NDA only)" / "levelB_2026-10-15.zip.part-*")))
    if not parts:
        raise FileNotFoundError("Could not find levelB_2026-10-15.zip.part-*")
    buf = io.BytesIO()
    for p in parts:
        buf.write(Path(p).read_bytes())
    buf.seek(0)
    return zipfile.ZipFile(buf)


def _norm(s: str) -> str:
    return " ".join((s or "").split()).lower()


def main():
    paths.assert_private_outside_repo()
    zf = _open_levelb_zip()

    gen_path = [n for n in zf.namelist() if n.endswith("prod/generations.csv")][0]
    rnd_path = [n for n in zf.namelist() if n.endswith("prod/rounds.csv")][0]
    act_path = [n for n in zf.namelist() if n.endswith("prod/activities.jsonl")][0]

    gen_df = pd.read_csv(zf.open(gen_path)).set_index("generation")
    rnd_df = pd.read_csv(zf.open(rnd_path)).set_index("round")

    # Build lookup from normalized (question, answer) -> metadata & prod verdict
    qa_index = {}
    all_items = []
    seen_qa = set()
    n_open_rows = 0
    n_first_graded = 0
    n_non_research = 0

    with zf.open(act_path) as f:
        for line in f:
            r = json.loads(line)
            if not (r.get("modality") or "").startswith("open-answer"):
                continue
            n_open_rows += 1
            gen_id = r.get("generation")
            g_row = gen_df.loc[gen_id] if gen_id in gen_df.index else None
            acct_cls = str(g_row["account_class"]) if g_row is not None else "unknown"
            lesson_cls = str(g_row["lesson_class"]) if g_row is not None else "unknown"
            ch = r.get("chunk") or {}
            q_text = ch.get("question_text", "")

            for e in r.get("engagement") or []:
                me = e.get("modality_engagement") or {}
                if "answer" not in me:
                    continue
                lf = me.get("llm_feedback")
                if not isinstance(lf, dict) or "is_correct" not in lf:
                    continue
                a_text = me.get("answer", "")
                key = (_norm(q_text), _norm(a_text))
                prod_verdict = "correct" if bool(lf["is_correct"]) else "incorrect"

                if key not in qa_index:
                    qa_index[key] = {
                        "prod_verdict": prod_verdict,
                        "lesson_class": lesson_cls,
                        "account_class": acct_cls,
                        "play_number": e.get("play_number"),
                    }

                if e.get("play_number") == 1:
                    n_first_graded += 1
                    if acct_cls == "research_participant":
                        continue
                    if key in seen_qa:
                        continue
                    seen_qa.add(key)
                    n_non_research += 1
                    all_items.append({
                        "item_id": f"A{n_non_research:04d}",
                        "language": detect_language(q_text),
                        "scenario": ch.get("scenario", ""),
                        "question": q_text,
                        "reference_answer": ch.get("expected_answer", ""),
                        "evaluation_criteria": ch.get("evaluation_criteria", []),
                        "rationale": ch.get("correct_answer_rationale", ""),
                        "learner_answer": a_text,
                        "lesson_class": lesson_cls,
                        "prod_verdict": prod_verdict,
                    })

    # Write batch_all to private/samples/ (with text) and safe metadata + prod labels to repo
    paths.SAMPLES_PRIVATE.mkdir(parents=True, exist_ok=True)
    batch_all_priv = {
        "instructions": "Unique first-play non-research open-answer items from levelB_2026-10-15.",
        "n": len(all_items),
        "items": [{k: v for k, v in it.items() if k not in ("lesson_class", "prod_verdict")} for it in all_items],
    }
    (paths.SAMPLES_PRIVATE / "batch_all.json").write_text(
        json.dumps(batch_all_priv, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    def _write_batch_meta_and_prod(batch_name: str, items_list: list[dict], match_from_index: bool):
        meta_rows = []
        prod_rows = []
        misses = 0
        for it in items_list:
            q_text = it.get("question", "")
            a_text = it.get("learner_answer", "")
            if match_from_index:
                hit = qa_index.get((_norm(q_text), _norm(a_text)))
                if not hit:
                    misses += 1
                    prod_v = ""
                    l_cls = "unknown"
                else:
                    prod_v = hit["prod_verdict"]
                    l_cls = hit["lesson_class"]
            else:
                prod_v = it["prod_verdict"]
                l_cls = it["lesson_class"]

            is_na, na_reason = classify_non_attempt(a_text)
            meta_rows.append({
                "item_id": it["item_id"],
                "language": it.get("language", "en"),
                "word_count": len(a_text.split()),
                "char_count": len(a_text.strip()),
                "question_type": classify_question_type(q_text),
                "lesson_class": l_cls,
                "is_non_attempt": is_na,
                "non_attempt_reason": na_reason,
                "prod_verdict": prod_v,
            })
            prod_rows.append({"item_id": it["item_id"], "verdict": prod_v})

        assert misses == 0, f"{batch_name}: {misses} items failed to match levelB_2026-10-15!"

        paths.SAMPLES_PUBLIC.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(meta_rows).to_csv(paths.SAMPLES_PUBLIC / f"{batch_name}_items.csv", index=False)

        ai_dir = paths.AI_LABELS / batch_name
        ai_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(prod_rows).to_csv(ai_dir / "production__prod__run1.csv", index=False)

        cfg = llm.RunConfig(
            batch=batch_name,
            model="production",
            prompt="prod",
            run=1,
            temperature=None,
            thinking_level=None,
            include_rationale=True,
            legacy_import=True,
            n_items=len(items_list),
            n_failed=0,
            notes="Stored production grader verdicts extracted from levelB_2026-10-15/prod/activities.jsonl.",
        )
        llm.save_config(cfg)
        return pd.DataFrame(meta_rows)

    meta_all = _write_batch_meta_and_prod("batch_all", all_items, match_from_index=False)
    b1_items = json.loads((paths.SAMPLES_PRIVATE / "batch1.json").read_text(encoding="utf-8"))["items"]
    meta_b1 = _write_batch_meta_and_prod("batch1", b1_items, match_from_index=True)
    b2_items = json.loads((paths.SAMPLES_PRIVATE / "batch2.json").read_text(encoding="utf-8"))["items"]
    meta_b2 = _write_batch_meta_and_prod("batch2", b2_items, match_from_index=True)

    # Safely import ../labels_combined.csv ONLY for batch1 (H001..H050)
    comb_path = paths.REPO.parent / "labels_combined.csv"
    if comb_path.exists():
        comb = pd.read_csv(comb_path).set_index("item_id")
        b1_ids = [it["item_id"] for it in b1_items]
        sub = comb.loc[b1_ids]
        ext_map = {
            "ext-haiku-4.5__n2_audit__run1": ("audit_haiku_verdict", "audit_haiku_score", "claude-haiku-4-5"),
            "ext-gpt-5-nano__n2_audit__run1": ("audit_nano_verdict", "audit_nano_score", "gpt-5-nano"),
            "ext-gemini-2.5__n2_audit__run1": ("audit_gemini_25_verdict", "audit_gemini_25_score", "gemini-2.5-flash"),
            "ext-consensus__n2_audit__run1": ("consensus", None, "n2_consensus"),
        }
        for run_name, (vcol, scol, mdl) in ext_map.items():
            verdicts = sub[vcol].astype(str).str.lower().map({"true": "correct", "false": "incorrect"})
            df_out = pd.DataFrame({"item_id": sub.index, "verdict": verdicts.values})
            if scol:
                df_out["score"] = pd.to_numeric(sub[scol], errors="coerce").values
            df_out.to_csv(paths.AI_LABELS / "batch1" / f"{run_name}.csv", index=False)
            cfg = llm.RunConfig(
                batch="batch1",
                model=mdl,
                prompt="n2_audit",
                run=1,
                run_name=run_name,
                temperature=0.0,
                thinking_level=None,
                include_rationale=True,
                legacy_import=True,
                n_items=len(df_out),
                n_failed=int(df_out["verdict"].isna().sum()),
                notes="Imported from ../labels_combined.csv for batch1 ONLY (batch2 rows skipped due to verified ID mismatch).",
            )
            llm.save_config(cfg)
        print("WARNING: ../labels_combined.csv imported for batch1 (H001..H050) ONLY.")
        print("  Skipped H051..H300 because batch2 in labels_combined.csv comes from a different")
        print("  sampling seed/order than private/samples/batch2.json (kappa=-0.07 with prod).")

    # Summary table (Raw vs Cleaned)
    summary_rows = []
    for bname, df in [("batch1", meta_b1), ("batch2", meta_b2), ("batch_all", meta_all)]:
        raw_n = len(df)
        clean_df = df[~df["is_non_attempt"]]
        clean_n = len(clean_df)
        raw_pass = (df["prod_verdict"] == "correct").mean()
        clean_pass = (clean_df["prod_verdict"] == "correct").mean()
        na_counts = Counter(df.loc[df["is_non_attempt"], "non_attempt_reason"])
        summary_rows.append({
            "batch": bname,
            "raw_n": raw_n,
            "non_attempts": raw_n - clean_n,
            "clean_n": clean_n,
            "prod_pass_raw": f"{raw_pass:.1%}",
            "prod_pass_clean": f"{clean_pass:.1%}",
            "reasons": "; ".join(f"{k}:{v}" for k, v in sorted(na_counts.items())) or "none",
        })
    sum_df = pd.DataFrame(summary_rows)
    print("\n=== Dataset Cleaning & Production Matching Summary ===")
    print(f"levelB_2026-10-15 open-answer rows: {n_open_rows} | graded first plays: {n_first_graded} | unique non-research: {n_non_research}")
    print(sum_df.to_string(index=False))
    save_table(
        sum_df,
        "data_cleaning_summary",
        "Dataset Cleaning and Production Match Summary",
        "Source: levelB_2026-10-15 (non-research unique first plays). Matched 50/50 batch1 and 250/250 batch2.",
        label="tab:cleaning",
    )


if __name__ == "__main__":
    main()
