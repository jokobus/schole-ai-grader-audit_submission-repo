"""Run an LLM grader (Gemini on Vertex) over a private sample.

Privacy: the API key is read in memory only and never printed.
Raw outputs (incl. reasons, which may quote students) go to the PRIVATE dir;
only item_id, verdict (and optional numeric score) are written to committed labels.
Run hyperparameters live in configs/<batch>/<run_name>.json (committed, no student data).
"""
import csv
import hashlib
import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from . import paths

URL = ("https://aiplatform.googleapis.com/v1/projects/schole-edtech/locations/global/"
       "publishers/google/models/{model}:generateContent")

TEMPLATE_KEYS = ("{question_text}", "{user_answer}", "{expected_answer}")
INDEPENDENT_SCORE_THRESHOLD = Decimal("0.30")


@dataclass
class ReviewStage:
    model: str
    prompt: str
    system_prompt: str
    thinking_level: str
    prompt_sha256: str | None = None
    system_prompt_sha256: str | None = None
    timeout: int | None = None
    retries: int = 3
    stream: bool = False


@dataclass
class RunConfig:
    batch: str = "batch1"
    model: str = "gemini-4-neon"
    prompt: str = "untuned_baseline"
    run: int = 1
    run_name: str | None = None
    temperature: float | None = 1.0
    thinking_level: str | None = "XHIGH"
    seed: int | None = None
    include_rationale: bool = True
    response_mime_type: str = "application/json"
    max_output_tokens: int | None = None
    workers: int = 10
    timeout: int = 120
    prompt_sha256: str | None = None
    executed_at: str | None = None
    n_items: int | None = None
    n_failed: int | None = None
    mean_latency_s: float | None = None
    p95_latency_s: float | None = None
    legacy_import: bool = False
    notes: str = ""
    system_prompt: str | None = None
    system_prompt_sha256: str | None = None
    review: ReviewStage | None = None
    adjudicator: ReviewStage | None = None
    independent: bool = False

    def resolved_name(self) -> str:
        return self.run_name or f"{self.model}__{self.prompt}__run{self.run}"


def load_key(row=1):
    env_key = os.environ.get("GEMINI_KEY", "").strip()
    if env_key:
        return env_key
    if paths.KEY_TXT.exists():
        return paths.KEY_TXT.read_text(encoding="utf-8").strip()
    alt_key = paths.KEY_TXT.parent / "key.text"
    if alt_key.exists():
        return alt_key.read_text(encoding="utf-8").strip()
    with open(paths.KEYS_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    return rows[row][2]  # name,uid,key (row 0 = header)


def _prompt_path(name):
    path = paths.PROMPTS / f"{name}.txt"
    namespace, separator, old_name = name.partition("/")
    if path.is_file() or not separator:
        return path
    if namespace in ("audit", "grading", "grader-experiments"):
        name = f"{paths.GRADER_EXPERIMENT_PROMPTS}/{old_name}"
    else:
        # Older configs used version numbers, with the first set sometimes unversioned.
        version, separator, prompt = old_name.partition("/")
        if not separator:
            version, prompt = "1", old_name
        directory = paths.AUDIT_PROMPT_DIRS.get(version)
        if directory is not None:
            migrated = paths.PROMPTS / paths.GRADER_EXPERIMENT_PROMPTS / directory / f"{prompt}.txt"
            if migrated.is_file():
                return migrated
    return paths.PROMPTS / f"{name}.txt"


def load_prompt(name):
    return _prompt_path(name).read_text(encoding="utf-8").strip()


def prompt_hash(name):
    text = _prompt_path(name).read_text(encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def load_config(path: str | Path) -> RunConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    valid = {k: v for k, v in data.items() if k in RunConfig.__dataclass_fields__}
    for stage in ("review", "adjudicator"):
        if valid.get(stage) is not None:
            valid[stage] = ReviewStage(**valid[stage])
    return RunConfig(**valid)


def save_config(cfg: RunConfig, path: str | Path | None = None) -> Path:
    out_path = Path(path) if path else (paths.CONFIGS / cfg.batch / f"{cfg.resolved_name()}.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload_dict = asdict(cfg)
    for stage in ("review", "adjudicator"):
        if payload_dict[stage] is None:
            del payload_dict[stage]
    payload_dict["run_name"] = cfg.resolved_name()
    out_path.write_text(json.dumps(payload_dict, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


def payload(item, include_rationale=False, *, include_support=True):
    parts = [
        f"SCENARIO: {item.get('scenario') or 'N/A'}",
        f"QUESTION: {item.get('question', '')}",
    ]
    if include_support:
        parts.extend([
            f"REFERENCE ANSWER: {item.get('reference_answer', '')}",
            f"EVALUATION CRITERIA: {json.dumps(item.get('evaluation_criteria', []), ensure_ascii=False)}",
        ])
        if include_rationale:
            parts.append(f"RATIONALE: {item.get('rationale', '')}")
    parts.append(f"LEARNER ANSWER: {item.get('learner_answer', '')}")
    return "\n".join(parts)


def render_prompt(
    template: str, item: dict, include_rationale: bool = True, *, include_support: bool = True, **context: str,
) -> str:
    if any(k in template for k in TEMPLATE_KEYS):
        scenario = (item.get("scenario") or "").strip()
        criteria = (item.get("evaluation_criteria") or []) if include_support else []
        if isinstance(criteria, str):
            criteria = [criteria]
        criteria_text = "\n".join(f"- {c}" for c in criteria) if criteria else "- (none provided)"
        rationale = (item.get("rationale") or "").strip() if include_support and include_rationale else "(omitted)"
        return template.format(
            scenario_line=f"Scenario: {scenario}\n" if scenario else "",
            question_text=item.get("question", ""),
            expected_answer=item.get("reference_answer", "") if include_support else "(omitted)",
            criteria_text=criteria_text,
            correct_answer_rationale=rationale or "(none provided)",
            user_answer=item.get("learner_answer", ""),
            **context,
        )
    return f"{template}\n\n{payload(item, include_rationale, include_support=include_support)}"


def build_generation_config(cfg: RunConfig) -> dict:
    gen_cfg = {}
    if cfg.response_mime_type:
        gen_cfg["responseMimeType"] = cfg.response_mime_type
    if cfg.temperature is not None:
        gen_cfg["temperature"] = cfg.temperature
    if cfg.seed is not None:
        gen_cfg["seed"] = cfg.seed
    if cfg.max_output_tokens is not None:
        gen_cfg["maxOutputTokens"] = cfg.max_output_tokens
    if cfg.thinking_level:
        gen_cfg["thinkingConfig"] = {"thinkingLevel": str(cfg.thinking_level).upper()}
    return gen_cfg


def _stream_events(response):
    lines = []
    for line in response:
        line = line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            lines.append(line[5:].lstrip(b" "))
        elif not line and lines:
            yield json.loads(b"\n".join(lines))
            lines.clear()
    if lines:
        yield json.loads(b"\n".join(lines))


def _stream_text(response):
    text_parts = []
    finish_reason = None
    for event in _stream_events(response):
        candidates = event.get("candidates") or []
        if not candidates:
            continue
        candidate = candidates[0]
        finish_reason = candidate.get("finishReason") or finish_reason
        for part in candidate.get("content", {}).get("parts", []):
            if not part.get("thought") and "text" in part:
                text_parts.append(part["text"])
    if finish_reason is None:
        raise ConnectionError("Vertex response stream ended without a finish reason.")
    if finish_reason != "STOP":
        return f"ERROR:StreamFinish:{finish_reason}"
    return "".join(text_parts)


def _call(model, key, text, gen_cfg, timeout=120, retries=4, *, system_instruction=None, stream=False):
    request = {
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": gen_cfg,
    }
    if system_instruction is not None:
        request["systemInstruction"] = {"parts": [{"text": system_instruction}]}
    body = json.dumps(request).encode("utf-8")
    url = URL.format(model=model)
    if stream:
        url = url.removesuffix(":generateContent") + ":streamGenerateContent?alt=sse"
    err = None
    retryable_codes = {408, 429, 500, 502, 503, 504}
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                url,
                body,
                {"Content-Type": "application/json", "x-goog-api-key": key},
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if stream:
                    return _stream_text(r)
                data = json.load(r)
            parts = data["candidates"][0]["content"]["parts"]
            text_parts = [p["text"] for p in parts if not p.get("thought") and "text" in p]
            return "".join(text_parts) if text_parts else parts[-1].get("text", "")
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode("utf-8", errors="ignore")
                detail = (detail.replace(key, "[redacted]") if key else detail)[:220]
            except Exception:
                detail = ""
            err = f"HTTPError:{e.code}:{detail}"
            if e.code not in retryable_codes or attempt == retries - 1:
                break
            time.sleep(min(8.0, 2 ** attempt) + random.uniform(0.0, 0.4))
        except Exception as e:
            err = type(e).__name__
            if attempt == retries - 1:
                break
            time.sleep(min(8.0, 2 ** attempt) + random.uniform(0.0, 0.4))
    return f"ERROR:{err}"


def _strip_fences(raw: str) -> str:
    s = (raw or "").strip()
    m = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```$", s, flags=re.IGNORECASE | re.DOTALL)
    return m.group(1).strip() if m else s


def parse(raw):
    cleaned = _strip_fences(raw)
    try:
        d = json.loads(cleaned)
        if not isinstance(d, dict):
            return {"verdict": "", "score": None, "criteria_met": None, "criteria_relevant": None, "reason": ""}
        v = str(d.get("verdict", "")).strip().lower()
        verdict = v if v in ("correct", "incorrect") else ""
        score = d.get("score")
        try:
            score = float(score) if score is not None else None
        except (TypeError, ValueError):
            score = None
        return {
            "verdict": verdict,
            "score": score,
            "criteria_met": d.get("criteria_met"),
            "criteria_relevant": d.get("criteria_relevant"),
            "reason": str(d.get("reason", "")),
        }
    except Exception:
        return {"verdict": "", "score": None, "criteria_met": None, "criteria_relevant": None, "reason": ""}


def _load_existing_valid(batch: str, name: str, labels_dir: Path) -> dict[str, dict]:
    """Load previously completed valid entries keyed by item_id for resume support.

    Requires the committed label CSV to exist so orphaned private/ai_raw files from a
    superseded batch definition can never silently poison a fresh run.
    """
    existing: dict[str, dict] = {}
    csv_file = labels_dir / f"{name}.csv"
    if not csv_file.exists():
        return existing
    raw_file = paths.AI_RAW / batch / f"{name}.json"
    if raw_file.exists():
        try:
            for entry in json.loads(raw_file.read_text(encoding="utf-8")):
                v = str(entry.get("verdict", "")).strip().lower()
                if v in ("correct", "incorrect"):
                    existing[entry["item_id"]] = entry
            return existing
        except Exception:
            existing.clear()
    with open(csv_file, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            v = str(r.get("verdict", "")).strip().lower()
            if v in ("correct", "incorrect"):
                sc_raw = r.get("score", "")
                try:
                    sc = float(sc_raw) if sc_raw != "" and sc_raw is not None else None
                except (TypeError, ValueError):
                    sc = None
                existing[r["item_id"]] = {
                    "item_id": r["item_id"],
                    "verdict": v,
                    "score": sc,
                    "criteria_met": None,
                    "criteria_relevant": None,
                    "reason": "",
                    "raw": json.dumps({"verdict": v, **({"score": sc} if sc is not None else {})}),
                }
    return existing


def review_approval(raw: str) -> bool | None:
    try:
        response = json.loads(_strip_fences(raw))
    except ValueError:
        return None
    approval = response.get("approved") if isinstance(response, dict) else None
    return approval if isinstance(approval, bool) else None


def _review_audit(item, audit, review, adjudicate):
    stages = {"audit": audit, "review": None, "adjudicator": None, "final_stage": None}
    if not parse(audit)["verdict"]:
        return audit, stages
    assessment = review(item, grader_output=audit)
    stages["review"] = assessment
    approval = review_approval(assessment)
    if approval is None:
        return "", stages
    if approval:
        stages["final_stage"] = "audit"
        return audit, stages
    final = adjudicate(item, grader_output=audit, reviewer_output=assessment)
    stages["adjudicator"] = final
    if parse(final)["verdict"]:
        stages["final_stage"] = "adjudicator"
    return final, stages


def _independent_grade(raw):
    try:
        response = json.loads(_strip_fences(raw), parse_float=Decimal)
    except ValueError:
        return None, False
    if not isinstance(response, dict):
        return None, False
    support = response.get("needs_supporting_materials")
    if support is None:
        support = response.get("needs_context")
    score = response.get("score")
    verdict = response.get("verdict")
    if (
        not isinstance(support, bool) or verdict not in ("correct", "incorrect")
        or type(score) not in (int, Decimal) or not Decimal(score).is_finite() or not 0 <= score <= 1
    ):
        return None, support is True
    return (verdict, Decimal(score)), support


def _independent_audit(item, audit, second, adjudicate):
    grade_a, support_a = _independent_grade(audit)
    grade_b, support_b = _independent_grade(second)
    needs_support = support_a or support_b
    reasons = []
    score_gap = None
    if grade_a is None or grade_b is None:
        reasons.append("invalid_grade")
    else:
        if grade_a[0] != grade_b[0]:
            reasons.append("verdict_disagreement")
        score_gap = abs(grade_a[1] - grade_b[1])
        if score_gap > INDEPENDENT_SCORE_THRESHOLD:
            reasons.append("score_gap")
    if needs_support:
        reasons.append("support_requested")

    stages = {
        "audit": audit, "review": second, "adjudicator": None, "final_stage": "audit",
        "mode": "independent", "score_gap": float(score_gap) if score_gap is not None else None,
        "score_threshold": float(INDEPENDENT_SCORE_THRESHOLD),
        "adjudication_reasons": reasons, "included_supporting_materials": needs_support,
    }
    if not reasons:
        return audit, stages
    final = adjudicate(
        item, include_support=needs_support,
        grader_output=audit if grade_a is not None else "No valid evaluation was returned.",
        reviewer_output=second if grade_b is not None else "No valid evaluation was returned.",
    )
    stages["adjudicator"] = final
    stages["final_stage"] = "adjudicator" if parse(final)["verdict"] else None
    return final, stages


def run_from_config(
    cfg: RunConfig,
    key_row: int = 1,
    save_resolved_config: bool = True,
    resume: bool = False,
    *,
    items: list[dict] | None = None,
    labels_dir: Path | None = None,
    progress_every: int | None = None,
):
    if progress_every is not None and progress_every < 1:
        raise ValueError("progress_every must be at least 1")
    if (cfg.review is None) != (cfg.adjudicator is None):
        raise ValueError("Configure both review and adjudicator stages for a review run.")
    if cfg.independent and cfg.review is None:
        raise ValueError("Independent grading needs a second grader and an adjudicator.")
    paths.assert_private_outside_repo()
    if items is None:
        sample = json.loads((paths.SAMPLES_PRIVATE / f"{cfg.batch}.json").read_text(encoding="utf-8"))
        items = sample["items"]
    name = cfg.resolved_name()
    labdir = labels_dir if labels_dir is not None else paths.AI_LABELS / cfg.batch
    existing = _load_existing_valid(cfg.batch, name, labdir) if resume else {}
    pending_indices = [idx for idx, item in enumerate(items) if item["item_id"] not in existing]
    if progress_every is None:
        progress_every = 50 if len(pending_indices) >= 250 else 10
    key = load_key(key_row) if pending_indices else None
    template = load_prompt(cfg.prompt)
    cfg.prompt_sha256 = prompt_hash(cfg.prompt)
    system_instruction = None
    if cfg.system_prompt:
        system_instruction = load_prompt(cfg.system_prompt)
        cfg.system_prompt_sha256 = prompt_hash(cfg.system_prompt)
    texts = {
        idx: render_prompt(template, items[idx], cfg.include_rationale, include_support=not cfg.independent)
        for idx in pending_indices
    }
    gen_cfg = build_generation_config(cfg)

    thk_up = (cfg.thinking_level or "").upper()
    effective_timeout = 90 if thk_up == "XHIGH" and cfg.timeout == 120 else cfg.timeout
    retries = 2 if thk_up == "XHIGH" else 4
    raws = [""] * len(items)
    traces = [None] * len(items)
    lats: list[float] = []

    def prepare_stage(stage):
        template = load_prompt(stage.prompt)
        system = load_prompt(stage.system_prompt)
        stage.prompt_sha256 = prompt_hash(stage.prompt)
        stage.system_prompt_sha256 = prompt_hash(stage.system_prompt)
        gen_config = build_generation_config(
            RunConfig(temperature=None, thinking_level=stage.thinking_level)
        )

        def call_stage(item, *, include_support=True, **context):
            text = render_prompt(template, item, cfg.include_rationale, include_support=include_support, **context)
            if stage.stream:
                if progress_every == 1:
                    print(f"    {item['item_id']} adjudicating with {stage.model}", flush=True)
                return _call(
                    stage.model, key, text, gen_config, stage.timeout or cfg.timeout, stage.retries,
                    system_instruction=system, stream=True,
                )
            return _call(
                stage.model, key, text, gen_config, stage.timeout or cfg.timeout, stage.retries,
                system_instruction=system,
            )

        return call_stage

    review = prepare_stage(cfg.review) if cfg.review else None
    adjudicate = prepare_stage(cfg.adjudicator) if cfg.adjudicator else None

    def call_audit(text):
        kwargs = {"system_instruction": system_instruction} if system_instruction is not None else {}
        return _call(cfg.model, key, text, gen_cfg, effective_timeout, retries, **kwargs)

    def _timed_call(item, text):
        t0 = time.perf_counter()
        stages = None
        if request_pool is not None:
            audit = request_pool.submit(call_audit, text)
            second = request_pool.submit(review, item, include_support=False)

            def call_adjudicator(item, **context):
                return request_pool.submit(adjudicate, item, **context).result()

            res, stages = _independent_audit(item, audit.result(), second.result(), call_adjudicator)
        else:
            res = call_audit(text)
            if review is not None and adjudicate is not None:
                res, stages = _review_audit(item, res, review, adjudicate)
        return res, stages, time.perf_counter() - t0

    request_context = ThreadPoolExecutor(cfg.workers) if cfg.independent else nullcontext()
    with request_context as request_pool, ThreadPoolExecutor(cfg.workers) as ex:
        fut_to_idx = {
            ex.submit(_timed_call, items[idx], text): idx for idx, text in texts.items()
        }
        done_cnt = 0
        err_cnt = 0
        for fut in as_completed(fut_to_idx):
            idx = fut_to_idx[fut]
            res, stages, dt = fut.result()
            raws[idx] = res
            traces[idx] = stages
            lats.append(dt)
            responses = stages.values() if stages is not None else (res,)
            if any(isinstance(response, str) and response.startswith("ERROR:") for response in responses):
                err_cnt += 1
            done_cnt += 1
            if done_cnt % progress_every == 0 or done_cnt == len(texts):
                print(
                    f"    [{cfg.batch}/{name}] {done_cnt}/{len(texts)} "
                    f"processed (latest {items[idx]['item_id']}, api_err={err_cnt})",
                    flush=True,
                )

    if resume and not pending_indices:
        print(f"    [{cfg.batch}/{name}] all {len(items)} items already cached (--resume)", flush=True)

    out, rows = [], []
    has_scores = False
    for idx, it in enumerate(items):
        iid = it["item_id"]
        if iid in existing:
            prev = existing[iid]
            if prev.get("score") is not None:
                has_scores = True
            out.append(prev)
            rows.append({
                "item_id": iid,
                "verdict": prev["verdict"],
                "score": "" if prev.get("score") is None else prev["score"],
            })
            continue
        raw = raws[idx]
        stages = traces[idx]
        parsed = parse(raw)
        if parsed["score"] is not None:
            has_scores = True
        out.append({
            "item_id": iid,
            "verdict": parsed["verdict"],
            "score": parsed["score"],
            "criteria_met": parsed["criteria_met"],
            "criteria_relevant": parsed["criteria_relevant"],
            "reason": parsed["reason"],
            "raw": raw,
        })
        if stages is not None:
            out[-1]["stages"] = stages
        rows.append({
            "item_id": iid,
            "verdict": parsed["verdict"],
            "score": "" if parsed["score"] is None else parsed["score"],
        })

    rawdir = paths.AI_RAW / cfg.batch
    rawdir.mkdir(parents=True, exist_ok=True)
    (rawdir / f"{name}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    labdir.mkdir(parents=True, exist_ok=True)
    fieldnames = ["item_id", "verdict", "score"] if has_scores else ["item_id", "verdict"]
    with open(labdir / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in fieldnames})

    n_failed = sum(1 for r in rows if not r["verdict"])
    cfg.n_items = len(items)
    cfg.n_failed = n_failed
    if lats:
        s_lats = sorted(lats)
        cfg.mean_latency_s = round(sum(s_lats) / len(s_lats), 2)
        cfg.p95_latency_s = round(s_lats[min(len(s_lats) - 1, int(0.95 * len(s_lats)))], 2)
    cfg.executed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if save_resolved_config:
        save_config(cfg)
    return name, n_failed


def run(batch, model, prompt, run_id=1, temperature=1.0, key_row=1, workers=6,
        thinking_level=None, seed=None, include_rationale=True):
    cfg = RunConfig(
        batch=batch,
        model=model,
        prompt=prompt,
        run=run_id,
        temperature=temperature,
        thinking_level=thinking_level,
        seed=seed,
        include_rationale=include_rationale,
        workers=workers,
    )
    return run_from_config(cfg, key_row=key_row)
