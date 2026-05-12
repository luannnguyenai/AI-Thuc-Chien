# Testset Review Notes

Reviewed 12 questions from `testset_v1.csv` after live/fallback generation.

## Q01 - good
- Original: What is the purpose of defining baseline heuristics in RAG systems?
- Edited: What is the purpose of defining baseline heuristics in RAG systems?
- Notes: The wording already anchors the model on a concrete system role for `defining baseline heuristics`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, rag systems should be observable, benchmarked, and versioned. Engine...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q02 - good
- Original: What are the key engineering roles or purposes that vector databases serve in a mature pipeline?
- Edited: What are the key engineering roles or purposes that vector databases serve in a mature pipeline?
- Notes: The wording already anchors the model on a concrete system role for `What are the key engineering roles or purposes that vector databases serve`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, vector databases should be observable, benchmarked, and versioned. E...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q03 - needs-edit
- Original: What is the primary engineering purpose of ensuring a stable data contract during LLM fine-tuning?
- Edited: Which deployment trade-offs matter most when deciding whether an LLM fine-tuning change should ship to production instead of staying as a prompt-only update?
- Notes: The original wording was too broad for the topic, so the edited version adds an explicit production decision or operational constraint that better reflects how this concept appears in the corpus. The underlying source chunk emphasizes `In a mature pipeline, llm fine-tuning should be observable, benchmarked, and versioned. En...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q04 - good
- Original: What is the role of prompt engineering in ensuring a stable data contract during model upgrades?
- Edited: What is the role of prompt engineering in ensuring a stable data contract during model upgrades?
- Notes: The wording already anchors the model on a concrete system role for `prompt engineering`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, prompt engineering should be observable, benchmarked, and versioned....`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q05 - bad
- Original: What is the purpose of defining baseline heuristics in model evaluation?
- Edited: What is the purpose of defining baseline heuristics in model evaluation?
- Notes: The prompt still risks a shallow answer because it asks for a broad summary without naming the operational failure mode, evaluation criterion, or deployment constraint that the corpus actually discusses. The underlying source chunk emphasizes `In a mature pipeline, model evaluation should be observable, benchmarked, and versioned. E...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q06 - needs-edit
- Original: What is the role of telemetry in MLOps design, and why is it important for debugging?
- Edited: Which concrete MLOps controls are most important for keeping an AI system reproducible, observable, and safe after deployment?
- Notes: The original wording was too broad for the topic, so the edited version adds an explicit production decision or operational constraint that better reflects how this concept appears in the corpus. The underlying source chunk emphasizes `In a mature pipeline, mlops should be observable, benchmarked, and versioned. Engineers ty...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q07 - good
- Original: What are the key design concerns engineers should consider for deployment in an AI/ML system?
- Edited: What are the key design concerns engineers should consider for deployment in an AI/ML system?
- Notes: The wording already anchors the model on a concrete system role for `What are the key design concerns engineers should consider for deployment`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, deployment should be observable, benchmarked, and versioned. Enginee...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q08 - good
- Original: What is the purpose of monitoring in a mature AI/ML pipeline, and how does it relate to engineering roles?
- Edited: What is the purpose of monitoring in a mature AI/ML pipeline, and how does it relate to engineering roles?
- Notes: The wording already anchors the model on a concrete system role for `monitoring`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, monitoring should be observable, benchmarked, and versioned. Enginee...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q09 - needs-edit
- Original: What is the role of guardrails in ensuring the stability of a data contract during model upgrades in AI engineering?
- Edited: How should a production guardrail layer balance refusal strictness, latency, and false positives when protecting a RAG assistant?
- Notes: The original wording was too broad for the topic, so the edited version adds an explicit production decision or operational constraint that better reflects how this concept appears in the corpus. The underlying source chunk emphasizes `In a mature pipeline, guardrails should be observable, benchmarked, and versioned. Enginee...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q10 - good
- Original: What is the role of engineers in ensuring AI safety within a mature pipeline?
- Edited: What is the role of engineers in ensuring AI safety within a mature pipeline?
- Notes: The wording already anchors the model on a concrete system role for `engineers`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, ai safety should be observable, benchmarked, and versioned. Engineer...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q11 - bad
- Original: What is the purpose of defining success with offline metrics in the transformers architecture?
- Edited: What is the purpose of defining success with offline metrics in the transformers architecture?
- Notes: The prompt still risks a shallow answer because it asks for a broad summary without naming the operational failure mode, evaluation criterion, or deployment constraint that the corpus actually discusses. The underlying source chunk emphasizes `In a mature pipeline, transformers architecture should be observable, benchmarked, and ver...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q12 - good
- Original: What is the role of attention mechanisms in ensuring the stability and usability of AI systems during upgrades?
- Edited: What is the role of attention mechanisms in ensuring the stability and usability of AI systems during upgrades?
- Notes: The wording already anchors the model on a concrete system role for `AI systems during upgrades?`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, attention mechanisms should be observable, benchmarked, and versione...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.
