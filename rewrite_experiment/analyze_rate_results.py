from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent

CONFIGS = {
    "V4_LOW": "rate_v4_low_rewrite_low_grade",
    "V4_HIGH": "rate_v4_low_rewrite_high_grade",
    "V5_LOW": "rate_v5_low_rewrite_low_grade",
    "V5_HIGH": "rate_v5_low_rewrite_high_grade",
}

rng = np.random.default_rng(42)
N_BOOTSTRAP = 20_000

datasets = {}
results = []


def bootstrap_ci(values):
    values = np.asarray(values, dtype=float)
    indices = rng.integers(
        0, len(values),
        size=(N_BOOTSTRAP, len(values))
    )
    means = values[indices].mean(axis=1)
    return np.quantile(means, [0.025, 0.975])


for name, folder in CONFIGS.items():

    path = BASE / folder

    pairs = pd.read_csv(path / "pairs.csv")
    consistency = pd.read_csv(path / "consistency.csv")

    pairs = (
        pairs.dropna(subset=["verdict_difference"])
        .set_index("item_id")
        .sort_index()
    )

    consistency = consistency.dropna(
        subset=["mean_verdict"]
    )

    datasets[name] = pairs

    delta = (
        pairs["polished_mean_verdict"]
        - pairs["rough_mean_verdict"]
    )

    rough = pairs["rough_majority_verdict"]
    polished = pairs["polished_majority_verdict"]

    flips = rough != polished

    # For binary outcomes, unbiased sample variance
    # equals half the pairwise repeat disagreement.
    rough_var = (
        pairs["rough_pairwise_repeat_disagreement"] / 2
    )

    polished_var = (
        pairs["polished_pairwise_repeat_disagreement"] / 2
    )

    noise_adjusted = (
        delta**2
        - rough_var / pairs["rough_valid_repetitions"]
        - polished_var / pairs["polished_valid_repetitions"]
    )

    ci_low, ci_high = bootstrap_ci(delta * 100)

    results.append({
        "configuration": name,
        "n": len(pairs),

        "signed_gap_pp": delta.mean() * 100,

        "absolute_gap_pp": delta.abs().mean() * 100,

        "ci_lower_pp": ci_low,
        "ci_upper_pp": ci_high,

        "changed_acceptance": (
            delta.abs() > 1e-8
        ).sum(),

        "majority_flips": flips.sum(),

        "rough_to_polished_correct": (
            (rough == "incorrect")
            & (polished == "correct")
        ).sum(),

        "rough_to_polished_incorrect": (
            (rough == "correct")
            & (polished == "incorrect")
        ).sum(),

        "unanimity_pct": (
            consistency["verdict_unanimous"]
            .mean() * 100
        ),

        "repeat_disagreement_pct": (
            consistency["pairwise_repeat_disagreement"]
            .mean() * 100
        ),

        "signed_score_gap": (
            pairs["score_difference"].mean()
        ),

        "absolute_score_gap": (
            pairs["score_difference"].abs().mean()
        ),

        "noise_adjusted_sensitivity": (
            noise_adjusted.mean()
        ),
    })

    print(f"\n{name}: Majority verdict flips")

    print(pairs.loc[flips, [
        "original_group",
        "human_verdict",
        "rough_correct_count",
        "polished_correct_count",
    ]].to_string())


# Overall summary
summary = pd.DataFrame(results)

print("\nOVERALL RESULTS")
print(summary.round(5).to_string(index=False))

summary.to_csv(
    BASE / "rate_analysis_summary.csv",
    index=False
)


# Ensure that the comparisons are genuinely paired.
reference_ids = datasets["V4_LOW"].index

for name, data in datasets.items():
    assert data.index.equals(reference_ids), (
        f"Mismatched item IDs in {name}"
    )


effects = {
    name: data["verdict_difference"] * 100
    for name, data in datasets.items()
}

contrasts = {
    "Prompt effect at LOW":
        effects["V5_LOW"] - effects["V4_LOW"],

    "Prompt effect at HIGH":
        effects["V5_HIGH"] - effects["V4_HIGH"],

    "Thinking effect under V4":
        effects["V4_HIGH"] - effects["V4_LOW"],

    "Thinking effect under V5":
        effects["V5_HIGH"] - effects["V5_LOW"],

    "Average prompt effect":
        (
            effects["V5_LOW"] - effects["V4_LOW"]
            + effects["V5_HIGH"] - effects["V4_HIGH"]
        ) / 2,

    "Average thinking effect":
        (
            effects["V4_HIGH"] - effects["V4_LOW"]
            + effects["V5_HIGH"] - effects["V5_LOW"]
        ) / 2,

    "Prompt-thinking interaction":
        (
            effects["V5_HIGH"] - effects["V5_LOW"]
            - effects["V4_HIGH"] + effects["V4_LOW"]
        ),
}

contrast_results = []

for name, values in contrasts.items():
    lower, upper = bootstrap_ci(values)

    contrast_results.append({
        "contrast": name,
        "effect_pp": values.mean(),
        "ci_lower_pp": lower,
        "ci_upper_pp": upper,
    })

contrast_df = pd.DataFrame(contrast_results)

print("\nPAIRED FACTORIAL CONTRASTS")
print(contrast_df.round(5).to_string(index=False))

contrast_df.to_csv(
    BASE / "rate_factorial_contrasts.csv",
    index=False
)