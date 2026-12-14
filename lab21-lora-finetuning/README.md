# Lab 21 Submission Repo

This repository contains the final submission artifacts for **Lab 21 — LoRA/QLoRA fine-tuning on Google Colab Free T4**.

Training was performed on Google Colab Free T4 (16 GB VRAM). See [notebooks/Lab21_LoRA_Finetuning_T4.ipynb](./notebooks/Lab21_LoRA_Finetuning_T4.ipynb) and [lab21_2A202600398_NguyenLeMinhLuan/REPORT.md](./lab21_2A202600398_NguyenLeMinhLuan/REPORT.md) for full results.

## Quick Links

- [Rubric](./Lab21_Rubric_and_Format.md)
- [Final Report](./lab21_2A202600398_NguyenLeMinhLuan/REPORT.md)
- [Requirements](./lab21_2A202600398_NguyenLeMinhLuan/requirements.txt)
- [Best Adapter (`r16`)](./lab21_2A202600398_NguyenLeMinhLuan/adapters/r16/)
- [Loss Curves](./lab21_2A202600398_NguyenLeMinhLuan/results/loss_curves.png)
- [Rank Summary CSV](./lab21_2A202600398_NguyenLeMinhLuan/results/rank_experiment_summary.csv)
- [`r64` adapter weights](https://github.com/luannnguyenai/AI-Thuc-Chien/releases/tag/lab21-adapters) (release asset, 59 MB)

The submission ZIP and the `r64` weights file were left out when this lab was merged into the course repository: the ZIP repeated the submission folder, and the `r64` weights are published as a release asset. Until that file is downloaded into `adapters/r64/`, `scripts/verify_submission.py` reports it as missing.

## Repository Layout

- [notebooks/Lab21_LoRA_Finetuning_T4.ipynb](./notebooks/Lab21_LoRA_Finetuning_T4.ipynb): working Colab notebook used for the real training run
- [lab21_2A202600398_NguyenLeMinhLuan](./lab21_2A202600398_NguyenLeMinhLuan/): submission folder with report, adapters, results, and requirements
- [scripts/verify_submission.py](./scripts/verify_submission.py): consistency checks for report, CSVs, adapter files, and packaging

## Submission Notes

- The source of truth for quantitative metrics is [rank_experiment_summary.csv](./lab21_2A202600398_NguyenLeMinhLuan/results/rank_experiment_summary.csv).
- The source of truth for qualitative examples is [qualitative_comparison.csv](./lab21_2A202600398_NguyenLeMinhLuan/results/qualitative_comparison.csv).
- Adapter folders intentionally keep only the files needed for submission and reproducibility:
  - `adapter_model.safetensors`
  - `adapter_config.json`
  - `training_args.bin`
