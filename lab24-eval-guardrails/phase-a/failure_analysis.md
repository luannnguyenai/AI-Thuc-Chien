# Failure Analysis

## Bottom 10 Questions

| Rank | Evolution Type | Faithfulness | Answer Relevancy | Context Precision | Context Recall | Cluster | Question |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | reasoning | 0.863 | 0.801 | 0.715 | 0.763 | Weak Answer Grounding | How would you choose design trade-offs for model serving in a production AI syst... |
| 2 | reasoning | 0.838 | 0.801 | 0.725 | 0.778 | Weak Answer Grounding | How would you choose design trade-offs for RAGAS in a production AI system?... |
| 3 | reasoning | 0.863 | 0.801 | 0.715 | 0.763 | Weak Answer Grounding | How would you choose design trade-offs for model compression in a production AI ... |
| 4 | simple | 0.850 | 0.807 | 0.718 | 0.773 | Weak Answer Grounding | What is retrieval strategies and why does it matter in AI/ML engineering?... |
| 5 | reasoning | 0.851 | 0.805 | 0.720 | 0.776 | Weak Answer Grounding | How would you choose design trade-offs for hallucination detection in a producti... |
| 6 | reasoning | 0.848 | 0.805 | 0.722 | 0.781 | Weak Answer Grounding | How would you choose design trade-offs for latency optimization in a production ... |
| 7 | reasoning | 0.852 | 0.805 | 0.721 | 0.778 | Weak Answer Grounding | How would you choose design trade-offs for distributed training in a production ... |
| 8 | reasoning | 0.877 | 0.804 | 0.715 | 0.763 | Weak Answer Grounding | How would you choose design trade-offs for model registries in a production AI s... |
| 9 | reasoning | 0.877 | 0.805 | 0.714 | 0.766 | Weak Answer Grounding | How would you choose design trade-offs for hyperparameter tuning in a production... |
| 10 | reasoning | 0.849 | 0.805 | 0.731 | 0.780 | Weak Answer Grounding | How would you choose design trade-offs for experiment tracking in a production A... |

## Clustered Findings

### Weak Answer Grounding
- Pattern: Weak Answer Grounding appeared in 10 of the 10 lowest-performing questions.
- Examples:
  - How would you choose design trade-offs for model serving in a production AI system?
  - How would you choose design trade-offs for RAGAS in a production AI system?
- Root cause: The retrieval and answer synthesis pipeline underperforms on weak answer grounding scenarios because it either misses complementary evidence or includes low-signal context.
- Specific fix: Constrain generation with citation-style context packing and reject answers whose sentence overlap with retrieved evidence is too low.
