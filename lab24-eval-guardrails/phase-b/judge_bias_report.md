# Judge Bias Report

## Position Bias

| Metric | Value |
| --- | --- |
| Run 1 chose A | 83.33% |
| Run 1 chose B | 16.67% |
| Run 1 ties | 0.00% |

## Length Bias

| Metric | Value |
| --- | --- |
| Longer answer won | 0.00% |
| Comparable non-tie samples | 0 |

Chart: `position_bias.png`

## Mitigation

Use answer-order swapping, blind formatting, and pairwise calibration against human labels. The current heuristic judge still shows mild sensitivity to initial position and answer length, so future revisions should add a stronger groundedness check before making final winner decisions.