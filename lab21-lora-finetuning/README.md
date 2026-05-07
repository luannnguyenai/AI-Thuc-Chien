# Lab 21 Submission Repo

This repository is the cleaned submission workspace for **Lab 21 — LoRA/QLoRA Fine-tuning on Colab T4**.

The grading requirements come from [Lab21_Rubric_and_Format.md](/Users/binluan/Day21-Track3-Finetuning-LLMs-LoRA-QLoRA/Lab21_Rubric_and_Format.md). The repo is organized around **Option A — Lightweight ZIP**.

## Canonical Files

- [notebooks/Lab21_LoRA_Finetuning_T4.ipynb](/Users/binluan/Day21-Track3-Finetuning-LLMs-LoRA-QLoRA/notebooks/Lab21_LoRA_Finetuning_T4.ipynb): the single Colab notebook to run
- [lab21_2A202600398_NguyenLeMinhLuan](/Users/binluan/Day21-Track3-Finetuning-LLMs-LoRA-QLoRA/lab21_2A202600398_NguyenLeMinhLuan): staged submission folder in Option A format
- [lab21_2A202600398_NguyenLeMinhLuan.zip](/Users/binluan/Day21-Track3-Finetuning-LLMs-LoRA-QLoRA/lab21_2A202600398_NguyenLeMinhLuan.zip): final zip with the required filename

## What Was Fixed

- Removed duplicate notebook copies and local helper scripts that were not part of the rubric deliverables.
- Kept one stripped-output Colab notebook only.
- Aligned notebook packaging cells with **Option A**:
  - include `REPORT.md`
  - include `notebook.ipynb`
  - include only `adapters/r16`
  - include `rank_experiment_summary.csv`, `qualitative_comparison.csv`, `loss_curve.png`
- Removed submission drift between the notebook, report, and final folder naming.

## Requirement Check

Against the rubric, this repo now contains the required structural deliverables for Option A:

- `REPORT.md`
- stripped `notebook.ipynb`
- `adapters/r16/adapter_model.safetensors`
- `adapters/r16/adapter_config.json`
- `results/rank_experiment_summary.csv`
- `results/qualitative_comparison.csv`
- `results/loss_curve.png`

## Remaining Limitation

This environment did not re-run the full Colab training job on a real T4 GPU. The repository is cleaned and packaged to match the lab submission format, but the actual training run still needs to be executed in Colab if you want fresh, self-generated metrics and artifacts.
