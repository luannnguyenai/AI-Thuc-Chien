# Testset Review Notes

Reviewed 12 questions from `testset_v1.csv` after live/fallback generation.

## Q01 - good
- Original: Summarize the core engineering role of RAG systems in a production AI system.
- Edited: Summarize the core engineering role of RAG systems in a production AI system.
- Notes: The wording already anchors the model on a concrete system role for `RAG systems`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, rag systems should be observable, benchmarked, and versioned. Engine...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q02 - good
- Original: Summarize the core engineering role of vector databases in a production AI system.
- Edited: Summarize the core engineering role of vector databases in a production AI system.
- Notes: The wording already anchors the model on a concrete system role for `vector databases`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, vector databases should be observable, benchmarked, and versioned. E...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q03 - needs-edit
- Original: Summarize the core engineering role of LLM fine-tuning in a production AI system.
- Edited: Which deployment trade-offs matter most when deciding whether an LLM fine-tuning change should ship to production instead of staying as a prompt-only update?
- Notes: The original wording was too broad for the topic, so the edited version adds an explicit production decision or operational constraint that better reflects how this concept appears in the corpus. The underlying source chunk emphasizes `In a mature pipeline, llm fine-tuning should be observable, benchmarked, and versioned. En...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q04 - good
- Original: Summarize the core engineering role of prompt engineering in a production AI system.
- Edited: Summarize the core engineering role of prompt engineering in a production AI system.
- Notes: The wording already anchors the model on a concrete system role for `prompt engineering`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, prompt engineering should be observable, benchmarked, and versioned....`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q05 - bad
- Original: Summarize the core engineering role of model evaluation in a production AI system.
- Edited: Summarize the core engineering role of model evaluation in a production AI system.
- Notes: The prompt still risks a shallow answer because it asks for a broad summary without naming the operational failure mode, evaluation criterion, or deployment constraint that the corpus actually discusses. The underlying source chunk emphasizes `In a mature pipeline, model evaluation should be observable, benchmarked, and versioned. E...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q06 - needs-edit
- Original: Summarize the core engineering role of MLOps in a production AI system.
- Edited: Which concrete MLOps controls are most important for keeping an AI system reproducible, observable, and safe after deployment?
- Notes: The original wording was too broad for the topic, so the edited version adds an explicit production decision or operational constraint that better reflects how this concept appears in the corpus. The underlying source chunk emphasizes `In a mature pipeline, mlops should be observable, benchmarked, and versioned. Engineers ty...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q07 - good
- Original: Summarize the core engineering role of deployment in a production AI system.
- Edited: Summarize the core engineering role of deployment in a production AI system.
- Notes: The wording already anchors the model on a concrete system role for `deployment`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, deployment should be observable, benchmarked, and versioned. Enginee...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q08 - good
- Original: Summarize the core engineering role of monitoring in a production AI system.
- Edited: Summarize the core engineering role of monitoring in a production AI system.
- Notes: The wording already anchors the model on a concrete system role for `monitoring`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, monitoring should be observable, benchmarked, and versioned. Enginee...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q09 - needs-edit
- Original: Summarize the core engineering role of guardrails in a production AI system.
- Edited: How should a production guardrail layer balance refusal strictness, latency, and false positives when protecting a RAG assistant?
- Notes: The original wording was too broad for the topic, so the edited version adds an explicit production decision or operational constraint that better reflects how this concept appears in the corpus. The underlying source chunk emphasizes `In a mature pipeline, guardrails should be observable, benchmarked, and versioned. Enginee...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q10 - good
- Original: Summarize the core engineering role of AI safety in a production AI system.
- Edited: Summarize the core engineering role of AI safety in a production AI system.
- Notes: The wording already anchors the model on a concrete system role for `AI safety`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, ai safety should be observable, benchmarked, and versioned. Engineer...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q11 - bad
- Original: Summarize the core engineering role of transformers architecture in a production AI system.
- Edited: Summarize the core engineering role of transformers architecture in a production AI system.
- Notes: The prompt still risks a shallow answer because it asks for a broad summary without naming the operational failure mode, evaluation criterion, or deployment constraint that the corpus actually discusses. The underlying source chunk emphasizes `In a mature pipeline, transformers architecture should be observable, benchmarked, and ver...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.

## Q12 - good
- Original: Summarize the core engineering role of attention mechanisms in a production AI system.
- Edited: Summarize the core engineering role of attention mechanisms in a production AI system.
- Notes: The wording already anchors the model on a concrete system role for `attention mechanisms`, which should pull the answer toward implementation details and trade-offs. The underlying source chunk emphasizes `In a mature pipeline, attention mechanisms should be observable, benchmarked, and versione...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition.
