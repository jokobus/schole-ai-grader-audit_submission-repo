# Who Grades the Grader? Auditing Meaning Alignment, Style Robustness, and Cost-Aware Routing in an Educational LLM Grader

**EPFL CS-433 Machine Learning for Science — Project N2**  
**Authors:** Jakob Fürst (`jakob.furst@epfl.ch`), Seyyed Erfan Mousavian (`erfan.mousavian@epfl.ch`), Maryam Tavasoli Naeini (`maryam.tavasolinaeini@epfl.ch`)

Welcome! This repository contains the complete, reproducible codebase, anonymized evaluation labels, model configuration logs, statistical analysis scripts, generated tables/figures, and LaTeX report (`report/main.pdf`) for our audit of Scholé's Ariadne automated open-answer grader.

Everything required to reproduce **every number, table, and figure in the report runs 100% offline** in ~2 minutes with **no API keys and no private student text**.

---

## 30-Second Quickstart (Offline Reproduction)

Requires **Python >= 3.10**. External libraries used: `numpy`, `pandas`, `matplotlib`, `tabulate`, and `pytest` (`google-genai` is only needed if re-running live Vertex AI inference against raw private data).

### Option A — Using `uv` (recommended)

```bash
uv sync
uv run pytest -v
uv run python scripts/reproduce_all.py
```

### Option B — Using standard `pip`

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
pytest -v
python scripts/reproduce_all.py
```

What this runs:
1. **`pytest -v`** executes all **16 unit tests** covering data hygiene classification, deterministic surface perturbations, RATE causal estimators, Dawid–Skene expectation-maximization recovery, Benjamini–Hochberg FDR control, calibration metrics, and experiment runner config checks.
2. **`scripts/reproduce_all.py`** runs all **28 offline evaluation scripts** across the unified 3-rater human benchmark (`n=100`), counterfactual robustness sample (`n=250` + `n=50` trajectories), bidirectional mitigation factorial (`n=98`), and full production corpus (`N=2,089`), regenerating all `.csv`/`.md`/`.tex` tables and `.pdf`/`.png` figures in `results/`.

---

## Key Takeaways at a Glance

- **Human baseline consistency & latent error modeling:** Across `n=100` overlapping items graded blindly by all three authors, raw inter-rater agreement is moderate (Fleiss' $\kappa = 0.520$, Krippendorff's $\alpha = 0.521$, `36/100` split items) mainly due to systematic strictness differences (`56%`, `52%`, `45%` pass rates) rather than erratic noise. Under Dawid–Skene EM, well-prompted models (`0.983` sensitivity, `0.929` specificity) outperform individual human raters (`0.714`–`0.797` specificity).
- **Prompt wording beats model scale & multi-agent loops:** An untuned meaning-first prompt (sampling temperature `T=1.0` by default; custom temperatures are ignored and default to `1.0` on *Gemini 4*) achieves **87.0% accuracy** ($\kappa = 0.742$ `[0.60, 0.86]`) on both *Gemini 3.5 Flash* (Med; `3.07s` mean latency) and *Gemini 4 Neon* (Low; `8.00s`), outperforming rigid rubrics (`54%`–`72%`, $\kappa=0.13$–`0.46`), live production (`86.0%`, $\kappa=0.721`), hand-calibrated variants (`86.0%`), and multi-agent deliberation (`77.8%`–`86.0%`, `35.7`–`105.5s`).
- **Causal understanding vs. presentation bias (RATE):** Observational pass rates spuriously credit polish and verbosity (`+0.33` to `+0.43`), whereas double-rewrite **RATE** isolates near-zero style bias (`ATE = +0.004`) and steep drops for injected factual contradictions (`ATE = -0.456` to `-0.716`); a 2×2 mitigation factorial (`n=98`, 5 repeats) confirms `98.0%`–`100%` unchanged majority verdicts with no significant improvement from High thinking or style-invariant prompts.
- **Behavioural validity & cost-aware routing:** After Benjamini–Hochberg FDR correction across `n=981` paired next-activity outcomes (`302` learners), no grader significantly predicts next-activity success ($q_{\text{BH}} = 0.482$). Escalating cheap disagreements or borderline margins cuts compute by `46%`–`63%` at `94%`–`95%` frontier fidelity.

---

## Report-to-Code Guide

| Report Section | Analysis Script(s) | Main Outputs Generated |
| :--- | :--- | :--- |
| **Sec. II** (Human Agreement, Dawid–Skene, Silver Proxy) | `analysis/rq0_human_agreement.py`<br>`analysis/rq0b_silver_validation.py`<br>`analysis/rq0c_dawid_skene.py` | `silver_batch100.*`, `dawid_skene_batch100.*`, `dawid_skene_batch_all.*`, `fig_dawid_skene_batch100.*` |
| **Sec. III** (Prompts, Models, Thinking, Calibration) | `analysis/prompt_ablation.py`<br>`analysis/rq2_stability.py`<br>`analysis/multi_agent_comparison.py` | `prompt_ablation_batch100.*`, `stability_batch1.*`, `multi_agent_comparison.tex`, `fig_prompt_ablation_batch100.*`, `fig_calibration_batch100.*` |
| **Sec. IV** (Perturbations, RATE, Mitigation Factorial) | `analysis/rq1_understanding_vs_presentation.py`<br>`rewrite_experiment/analyze_rate_results.py` | `perturbations_batch2.*`, `rate_batch2.*`, `chain_trajectories_batch1.*`, `fig_rate_batch2.*`, `rate_analysis_summary.csv`, `rate_factorial_contrasts.csv` |
| **Sec. V** (Error Breakdown, Behavioural Validity, Routing) | `analysis/rq4_error_analysis.py`<br>`analysis/rq5_behavioural_validity.py`<br>`analysis/rq3_routing_cascade.py`<br>`analysis/rq3_failure_cases.py` | `error_breakdown_batch_all.*`, `behavioural_validity_batch_all.*`, `routing_pareto_*.*`, `failure_flags_*.*`, `fig_error_breakdown_batch_all.*` |

---

## Repository Structure

```text
├── README.md                  # This quickstart guide
├── pyproject.toml / uv.lock   # Pinned Python dependencies (>= 3.10)
├── requirements.txt           # Standard pip dependency export
├── src/grader_audit/          # Core library (label loaders, EM/RATE/FDR metrics, LLM runner)
├── scripts/                   # reproduce_all.py (offline), build_batch100.py, perturbations, rewrites
├── analysis/                  # All statistical scripts (rq0..rq5 + prompt_ablation)
├── prompts/                   # Audited grading rubrics & counterfactual rewrite templates
├── configs/                   # Logged hyperparameters, thinking levels, latencies, & model_costs.json
├── data/
│   ├── samples/               # Anonymized structural metadata & next-activity outcomes (no raw text)
│   └── labels/                # Human binary/partial-credit ratings, AI verdicts/scores, & triage labels
├── results/
│   ├── tables/                # Generated LaTeX, Markdown, and CSV tables
│   └── figures/               # Publication-grade PDF and PNG figures
├── labeling/                  # Offline blind human-annotation tool (local use on private data)
├── rewrite_experiment/        # Standalone RATE rewrite-design scripts & anonymized summary CSVs
├── tests/                     # 16 automated unit tests (pytest)
└── report/                    # LaTeX source (main.tex, references.bib) and compiled main.pdf
```

---

## Privacy & NDA Compliance

All raw student answers, questions, reference solutions, LLM text rationales, rater notes, and API credentials are restricted under the Scholé dataset NDA and are **never stored in Git**. No user IDs, student names, or re-identification metadata are included in `data/`, making student attribution or profiling impossible while still enabling full numerical reproducibility.

---

## Optional: Recompiling the Report PDF

```bash
cd report
pdflatex -interaction=nonstopmode main.tex
bibtex main
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex
```
