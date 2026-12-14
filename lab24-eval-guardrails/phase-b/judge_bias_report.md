# Judge Bias Report

## Position Bias

| Metric | Value |
| --- | --- |
| Run 1 A-wins | 23 |
| Run 1 B-wins | 7 |
| Run 1 ties | 0 |
| Run 2 A-wins | 23 |
| Run 2 B-wins | 7 |
| Run 2 ties | 0 |
| Run 1 chose A (%) | 76.67% |

## Length Bias

| Metric | Value |
| --- | --- |
| A wins when longer | 0/0 = 0.00% |
| B wins when longer | 2/2 = 100.00% |

Chart: `position_bias.png`

## Mitigation Strategy

- Use swap-and-average judging by default so answer order cannot directly determine the final winner.
- Normalize answer formatting before judging and cap answer length to reduce style-driven wins.
- Calibrate the judge periodically against human labels, especially on reasoning-heavy and edge-case questions.

## Human Calibration

- Cohen's kappa: 0.3333
- Interpretation: fair agreement
- Root Cause Analysis: Disagreements cluster around answer ordering, verbosity, and nuanced practitioner preference. The judge tends to reward lexical overlap and broad completeness, while the human labels prefer answers that frame production trade-offs more selectively.