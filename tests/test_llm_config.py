"""Unit tests for LLM config, prompt rendering, and JSON response parsing."""
from pathlib import Path

from grader_audit import llm


def test_config_roundtrip(tmp_path):
    cfg = llm.RunConfig(
        batch="batch1",
        model="gemini-4-neon",
        prompt="untuned_baseline",
        run=1,
        temperature=1.0,
        thinking_level="XHIGH",
        seed=42,
        include_rationale=True,
    )
    out = llm.save_config(cfg, tmp_path / "run.json")
    loaded = llm.load_config(out)
    assert loaded.resolved_name() == "gemini-4-neon__untuned_baseline__run1"
    assert loaded.temperature == 1.0
    assert loaded.thinking_level == "XHIGH"
    assert loaded.seed == 42
    assert loaded.include_rationale is True


def test_build_generation_config():
    cfg = llm.RunConfig(temperature=1.0, thinking_level="xhigh", seed=7)
    gen = llm.build_generation_config(cfg)
    assert gen == {
        "responseMimeType": "application/json",
        "temperature": 1.0,
        "seed": 7,
        "thinkingConfig": {"thinkingLevel": "XHIGH"},
    }


def test_render_prompt_template_and_legacy():
    item = {
        "scenario": "S",
        "question": "Q",
        "reference_answer": "R",
        "evaluation_criteria": ["C1", "C2"],
        "rationale": "Rat",
        "learner_answer": "A",
    }
    rendered_tpl = llm.render_prompt(llm.load_prompt("untuned_baseline"), item, include_rationale=True)
    assert "Scenario: S" in rendered_tpl
    assert "Rationale: Rat" in rendered_tpl
    assert "- C1\n- C2" in rendered_tpl
    assert '{"criteria_met":' in rendered_tpl

    rendered_leg = llm.render_prompt(llm.load_prompt("standard"), item, include_rationale=False)
    assert "QUESTION: Q" in rendered_leg
    assert "RATIONALE:" not in rendered_leg


def test_parse_strips_markdown_fences():
    raw = '```json\n{"criteria_met": 2, "criteria_relevant": 2, "score": 0.95, "verdict": "correct", "reason": "Nailed it."}\n```'
    parsed = llm.parse(raw)
    assert parsed["verdict"] == "correct"
    assert parsed["score"] == 0.95
    assert parsed["criteria_met"] == 2
    assert parsed["reason"] == "Nailed it."


def test_load_key_from_env_and_file(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_KEY", "dummy-env-key")
    assert llm.load_key() == "dummy-env-key"
    monkeypatch.delenv("GEMINI_KEY", raising=False)
    kf = tmp_path / "key.txt"
    kf.write_text("dummy-file-key\n", encoding="utf-8")
    monkeypatch.setattr(llm.paths, "KEY_TXT", kf)
    assert llm.load_key() == "dummy-file-key"


def test_run_from_config_resume_only_calls_missing(tmp_path, monkeypatch):
    import csv, json
    priv = tmp_path / "private"
    (priv / "samples").mkdir(parents=True)
    sample = {
        "items": [
            {"item_id": "X001", "question": "Q1", "reference_answer": "R1", "learner_answer": "A1"},
            {"item_id": "X002", "question": "Q2", "reference_answer": "R2", "learner_answer": "A2"},
        ]
    }
    (priv / "samples" / "btest.json").write_text(json.dumps(sample), encoding="utf-8")
    ai_dir = tmp_path / "data" / "labels" / "ai" / "btest"
    raw_dir = priv / "ai_raw" / "btest"
    cfg_dir = tmp_path / "configs"
    ai_dir.mkdir(parents=True)
    raw_dir.mkdir(parents=True)

    run_name = "gemini-4-neon__untuned_baseline__run1"
    with open(ai_dir / f"{run_name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["item_id", "verdict", "score"])
        w.writeheader()
        w.writerow({"item_id": "X001", "verdict": "correct", "score": 1.0})
        w.writerow({"item_id": "X002", "verdict": "", "score": ""})

    monkeypatch.setattr(llm.paths, "SAMPLES_PRIVATE", priv / "samples")
    monkeypatch.setattr(llm.paths, "AI_RAW", priv / "ai_raw")
    monkeypatch.setattr(llm.paths, "AI_LABELS", tmp_path / "data" / "labels" / "ai")
    monkeypatch.setattr(llm.paths, "CONFIGS", cfg_dir)
    monkeypatch.setattr(llm.paths, "assert_private_outside_repo", lambda: None)
    monkeypatch.setenv("GEMINI_KEY", "dummy")

    calls = []

    def fake_call(model, key, text, gen_cfg, timeout=120, retries=4):
        calls.append(text)
        return json.dumps({"criteria_met": 1, "criteria_relevant": 1, "score": 0.2, "verdict": "incorrect", "reason": "wrong"})

    monkeypatch.setattr(llm, "_call", fake_call)
    cfg = llm.RunConfig(batch="btest", model="gemini-4-neon", prompt="untuned_baseline", run=1, workers=1)
    _, n_failed = llm.run_from_config(cfg, resume=True)
    assert len(calls) == 1
    assert "Q2" in calls[0]
    assert n_failed == 0
    rows = list(csv.DictReader(open(ai_dir / f"{run_name}.csv", encoding="utf-8")))
    assert [(r["item_id"], r["verdict"]) for r in rows] == [("X001", "correct"), ("X002", "incorrect")]
