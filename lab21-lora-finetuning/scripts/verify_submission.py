#!/usr/bin/env python3
from pathlib import Path
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SUBMISSION = ROOT / "lab21_2A202600398_NguyenLeMinhLuan"
RESULTS = SUBMISSION / "results"
REPORT = SUBMISSION / "REPORT.md"


def fail(message: str) -> None:
    raise SystemExit(f"Verification failed: {message}")


rank_csv = RESULTS / "rank_experiment_summary.csv"
qual_csv = RESULTS / "qualitative_comparison.csv"
if not rank_csv.exists():
    fail(f"Missing {rank_csv}")
if not qual_csv.exists():
    fail(f"Missing {qual_csv}")
if not REPORT.exists():
    fail(f"Missing {REPORT}")

rank_df = pd.read_csv(rank_csv, dtype={"rank": str, "alpha": str})
qual_df = pd.read_csv(qual_csv)
report_text = REPORT.read_text(encoding="utf-8")

required_substrings = [
    "4.6149",
    "4.5272",
    "4.4657",
    "5.4938",
    "3.46",
    "4.05",
    "4.81",
    "5.65",
    "5.31",
    "5.32",
    "1,843,200",
    "3,686,400",
    "14,745,600",
    "results/loss_curves.png",
]
for token in required_substrings:
    if token not in report_text:
        fail(f"REPORT.md is missing expected token: {token}")

if "loss_curve.png" in report_text:
    fail("REPORT.md references loss_curve.png instead of loss_curves.png")

if len(qual_df) != 6:
    fail(f"qualitative_comparison.csv must have 6 rows, found {len(qual_df)}")

row2 = qual_df.loc[qual_df["prompt_id"] == 2]
if row2.empty or row2.iloc[0]["verdict"] != "tie":
    fail("prompt_id=2 must have verdict=tie")

row6 = qual_df.loc[qual_df["prompt_id"] == 6]
if row6.empty or row6.iloc[0]["verdict"] != "loss":
    fail("prompt_id=6 must have verdict=loss")

if not (RESULTS / "loss_curves.png").exists():
    fail("Missing results/loss_curves.png")

for rank in ("8", "16", "64"):
    adapter_dir = SUBMISSION / "adapters" / f"r{rank}"
    model_path = adapter_dir / "adapter_model.safetensors"
    if not model_path.exists():
        fail(f"Missing {model_path}")
    if model_path.stat().st_size <= 1_000_000:
        fail(f"{model_path} is too small: {model_path.stat().st_size} bytes")

    for forbidden in ("tokenizer.json", "tokenizer_config.json", "README.md"):
        bad_path = adapter_dir / forbidden
        if bad_path.exists():
            fail(f"Forbidden adapter file still present: {bad_path}")

# Cross-check the exact rounded numeric values against the CSV source of truth.
def rounded_strings():
    ft_df = rank_df[rank_df["rank"] != "Base"].copy()
    for col in ("trainable_params", "train_time_min", "peak_vram_gb", "eval_loss", "perplexity"):
        ft_df[col] = pd.to_numeric(ft_df[col])
    base_row = rank_df[rank_df["rank"] == "Base"].iloc[0]

    tokens = []
    for _, row in ft_df.iterrows():
        tokens.extend(
            [
                f"{int(row['trainable_params']):,}",
                f"{row['train_time_min']:.2f}",
                f"{row['peak_vram_gb']:.2f}",
                f"{row['eval_loss']:.4f}",
                f"{row['perplexity']:.4f}",
            ]
        )
    tokens.extend(
        [
            f"{float(base_row['eval_loss']):.4f}",
            f"{float(base_row['perplexity']):.4f}",
        ]
    )
    return tokens


for token in rounded_strings():
    if token not in report_text:
        fail(f"Rounded CSV value missing from REPORT.md: {token}")

print("✅ Submission verified")
