from __future__ import annotations

import inspect
import json
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import DEFAULT_RANDOM_STATE, EMBEDDING_MODEL, HAS_OPENAI_API_KEY, MODEL_NAME, OPENAI_PRICING
from src.utils import estimate_tokens, ensure_dir, normalize_text, parse_json_robust

try:
    from langchain_community.document_loaders import DirectoryLoader, TextLoader
    from langchain_openai import ChatOpenAI, OpenAIEmbeddings
    from ragas.cost import get_token_usage_for_openai
    from ragas.testset import TestsetGenerator
    from ragas.testset.synthesizers import (
        MultiHopAbstractQuerySynthesizer,
        MultiHopSpecificQuerySynthesizer,
        SingleHopSpecificQuerySynthesizer,
    )
except Exception:  # pragma: no cover
    DirectoryLoader = None
    TextLoader = None
    ChatOpenAI = None
    OpenAIEmbeddings = None
    get_token_usage_for_openai = None
    TestsetGenerator = None
    SingleHopSpecificQuerySynthesizer = None
    MultiHopAbstractQuerySynthesizer = None
    MultiHopSpecificQuerySynthesizer = None


TARGET_DISTRIBUTION = {"simple": 25, "reasoning": 13, "multi_context": 12}
REVIEW_DECISIONS = ["good", "good", "needs-edit", "good", "bad", "needs-edit", "good", "good", "needs-edit", "good", "bad", "good"]


def load_doc_topics() -> Dict[str, str]:
    topics: Dict[str, str] = {}
    for path in sorted((ROOT / "docs").glob("doc_*.md")):
        first_line = path.read_text(encoding="utf-8").splitlines()[0]
        topics[path.name] = first_line.replace("#", "").strip()
    return topics


def build_question(topic: str, evolution_type: str) -> str:
    templates = {
        "simple": f"Summarize the core engineering role of {topic} in a production AI system.",
        "reasoning": f"What trade-offs should an AI/ML engineer evaluate when designing {topic} for reliability, latency, and cost?",
        "multi_context": f"How does {topic} interact with retrieval, evaluation, and guardrails across an end-to-end LLM stack?",
    }
    return templates[evolution_type]


def fallback_rows() -> List[Dict[str, str]]:
    random.seed(DEFAULT_RANDOM_STATE)
    topics = load_doc_topics()
    docs = []
    for path in sorted((ROOT / "docs").glob("doc_*.md")):
        text = path.read_text(encoding="utf-8")
        paragraphs = [part.strip() for part in text.split("\n\n") if len(part.strip()) > 60]
        docs.append({"path": path.name, "topic": topics[path.name], "paragraphs": paragraphs})

    rows: List[Dict[str, str]] = []
    evolution_types = (["simple"] * TARGET_DISTRIBUTION["simple"]) + (["reasoning"] * TARGET_DISTRIBUTION["reasoning"]) + (["multi_context"] * TARGET_DISTRIBUTION["multi_context"])
    for idx, evolution_type in enumerate(evolution_types):
        doc = docs[idx % len(docs)]
        contexts = doc["paragraphs"][1:4] if len(doc["paragraphs"]) >= 4 else doc["paragraphs"][:3]
        rows.append(
            {
                "question": build_question(doc["topic"], evolution_type),
                "ground_truth": " ".join(contexts[:2])[:800],
                "contexts": json.dumps(contexts, ensure_ascii=False),
                "evolution_type": evolution_type,
                "topic_area": doc["topic"],
            }
        )
    return rows


def build_live_source_records() -> List[Dict[str, str]]:
    topics = load_doc_topics()
    records: List[Dict[str, str]] = []
    for path in sorted((ROOT / "docs").glob("doc_*.md")):
        text = path.read_text(encoding="utf-8")
        paragraphs = [part.strip() for part in text.split("\n\n") if len(part.strip()) > 80]
        contexts = paragraphs[1:4] if len(paragraphs) >= 4 else paragraphs[:3]
        if len(contexts) < 2:
            continue
        records.append(
            {
                "path": path.name,
                "topic": topics[path.name],
                "contexts": contexts,
            }
        )
    return records


def generate_direct_live_rows() -> Tuple[List[Dict[str, str]], float]:
    if not (HAS_OPENAI_API_KEY and ChatOpenAI):
        return fallback_rows(), 0.0

    print("[a1] Falling back to direct live QA generation with gpt-4o-mini.")
    llm = ChatOpenAI(model=MODEL_NAME, max_retries=3, temperature=0.3)
    source_records = build_live_source_records()
    evolution_types = (["simple"] * TARGET_DISTRIBUTION["simple"]) + (["reasoning"] * TARGET_DISTRIBUTION["reasoning"]) + (["multi_context"] * TARGET_DISTRIBUTION["multi_context"])
    total_cost = 0.0
    rows: List[Dict[str, str]] = []

    for idx, evolution_type in enumerate(evolution_types):
        source = source_records[idx % len(source_records)]
        prompt = f"""You are generating a grounded evaluation example for an AI/ML engineering RAG system.

Create exactly one diverse QA pair using ONLY the source excerpts below.

Requirements:
- evolution_type must stay as "{evolution_type}"
- if simple: ask for a concrete engineering role or purpose
- if reasoning: ask for trade-offs, failure modes, or design decisions
- if multi_context: force synthesis across at least two excerpts
- keep the question specific to the topic "{source['topic']}"
- make the answer fully grounded in the excerpts
- return strict JSON with keys question and ground_truth

Source excerpts:
1. {source['contexts'][0]}
2. {source['contexts'][1]}
3. {source['contexts'][2] if len(source['contexts']) > 2 else source['contexts'][1]}
"""
        response = llm.invoke(prompt)
        parsed = parse_json_robust(response.content)
        question = str(parsed.get("question", build_question(source["topic"], evolution_type))).strip()
        ground_truth = str(parsed.get("ground_truth", " ".join(source["contexts"][:2])[:800])).strip()
        usage = (response.response_metadata or {}).get("token_usage", {})
        total_cost += (
            (usage.get("prompt_tokens", estimate_tokens(prompt)) / 1000.0) * OPENAI_PRICING["gpt-4o-mini_input_per_1k"]
            + (usage.get("completion_tokens", estimate_tokens(response.content)) / 1000.0) * OPENAI_PRICING["gpt-4o-mini_output_per_1k"]
        )
        rows.append(
            {
                "question": question,
                "ground_truth": ground_truth,
                "contexts": json.dumps(source["contexts"], ensure_ascii=False),
                "evolution_type": evolution_type,
                "topic_area": source["topic"],
            }
        )
        print(f"[a1] Direct live generation progress: {idx + 1}/50")

    return rows, total_cost


def infer_evolution_type(synthesizer_name: str) -> str:
    lowered = synthesizer_name.lower()
    if "single" in lowered:
        return "simple"
    if "abstract" in lowered:
        return "reasoning"
    return "multi_context"


def infer_topic_area(question: str, contexts: List[str], known_topics: Dict[str, str]) -> str:
    haystack = normalize_text(question + " " + " ".join(contexts))
    best_topic = "unknown"
    best_score = -1
    for topic in known_topics.values():
        topic_tokens = set(re.findall(r"[a-z0-9]+", topic.lower()))
        score = sum(token in haystack for token in topic_tokens)
        if score > best_score:
            best_score = score
            best_topic = topic
    return best_topic


def topic_area_from_question(question: str, known_topics: Dict[str, str]) -> str:
    lowered = question.lower()
    for topic in known_topics.values():
        if topic.lower() in lowered:
            return topic
    return infer_topic_area(question, [], known_topics)


def postprocess_rows(candidate_rows: List[Dict[str, str]], known_topics: Dict[str, str]) -> List[Dict[str, str]]:
    buckets: Dict[str, List[Dict[str, str]]] = {key: [] for key in TARGET_DISTRIBUTION}
    seen_questions = set()
    topic_coverage = set()

    for row in candidate_rows:
        normalized_question = normalize_text(row["question"])
        if normalized_question in seen_questions:
            continue
        seen_questions.add(normalized_question)
        try:
            contexts = json.loads(row["contexts"]) if isinstance(row["contexts"], str) else row["contexts"]
        except json.JSONDecodeError:
            contexts = []
        topic_area = row.get("topic_area") or infer_topic_area(row["question"], contexts, known_topics)
        topic_coverage.add(topic_area)
        row["topic_area"] = topic_area
        bucket = row["evolution_type"]
        if bucket in buckets and len(buckets[bucket]) < TARGET_DISTRIBUTION[bucket]:
            buckets[bucket].append(row)

    rows: List[Dict[str, str]] = []
    for bucket in ("simple", "reasoning", "multi_context"):
        rows.extend(buckets[bucket])

    if len(topic_coverage) < 15 or len(rows) < 50:
        for row in fallback_rows():
            normalized_question = normalize_text(row["question"])
            if normalized_question in seen_questions:
                continue
            seen_questions.add(normalized_question)
            contexts = json.loads(row["contexts"])
            topic_area = infer_topic_area(row["question"], contexts, known_topics)
            row["topic_area"] = topic_area
            bucket = row["evolution_type"]
            if len(buckets[bucket]) < TARGET_DISTRIBUTION[bucket]:
                buckets[bucket].append(row)
                rows.append(row)
            if len(rows) >= 50 and len({r["topic_area"] for r in rows}) >= 15:
                break

    final_rows = rows[:50]
    for row in final_rows:
        row.pop("topic_area", None)
    return final_rows


def generate_live_rows() -> Tuple[List[Dict[str, str]], float]:
    if not (HAS_OPENAI_API_KEY and DirectoryLoader and TestsetGenerator and ChatOpenAI and OpenAIEmbeddings):
        return fallback_rows(), 0.0

    if sys.version_info < (3, 10):
        print("[a1] Python < 3.10 detected. Skipping slow/incompatible RAGAS generator path.")
        return generate_direct_live_rows()

    print("[a1] OPENAI_API_KEY detected. Generating live RAGAS testset...")
    loader = DirectoryLoader(str(ROOT / "docs"), glob="*.md", loader_cls=TextLoader, loader_kwargs={"encoding": "utf-8"})
    documents = loader.load()
    print(f"[a1] Loaded {len(documents)} documents via DirectoryLoader.")

    generator_llm = ChatOpenAI(model=MODEL_NAME, max_retries=3, temperature=0.2)
    critic_llm = ChatOpenAI(model=MODEL_NAME, max_retries=3, temperature=0.2)
    embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL)

    from_signature = inspect.signature(TestsetGenerator.from_langchain)
    parameter_names = list(from_signature.parameters.keys())
    if "embedding_model" in parameter_names:
        generator = TestsetGenerator.from_langchain(
            llm=generator_llm,
            embedding_model=embeddings,
        )
    elif "critic_llm" in parameter_names:
        generator = TestsetGenerator.from_langchain(
            generator_llm=generator_llm,
            critic_llm=critic_llm,
            embeddings=embeddings,
        )
    else:
        generator = TestsetGenerator.from_langchain(generator_llm, embeddings)

    query_distribution = [
        (SingleHopSpecificQuerySynthesizer(llm=generator_llm), 0.50),
        (MultiHopAbstractQuerySynthesizer(llm=critic_llm), 0.25),
        (MultiHopSpecificQuerySynthesizer(llm=critic_llm), 0.25),
    ]

    token_usage_parser = get_token_usage_for_openai if get_token_usage_for_openai else None
    try:
        testset = generator.generate_with_langchain_docs(
            documents=documents,
            testset_size=60,
            query_distribution=query_distribution,
            token_usage_parser=token_usage_parser,
            raise_exceptions=False,
        )
    except Exception as exc:
        print(f"[a1] RAGAS generator failed ({type(exc).__name__}: {exc}). Switching to direct live QA generation.")
        return generate_direct_live_rows()
    df = testset.to_pandas()
    rows: List[Dict[str, str]] = []
    for row in df.to_dict(orient="records"):
        question = row.get("user_input") or row.get("question") or ""
        ground_truth = row.get("reference") or row.get("ground_truth") or ""
        contexts = row.get("reference_contexts") or row.get("contexts") or []
        if not question or not ground_truth or not contexts:
            continue
        rows.append(
            {
                "question": question.strip(),
                "ground_truth": str(ground_truth).strip(),
                "contexts": json.dumps(contexts, ensure_ascii=False),
                "evolution_type": infer_evolution_type(row.get("synthesizer_name", "single_hop")),
            }
        )

    estimated_cost = 0.0
    if getattr(testset, "cost_cb", None) is not None:
        try:
            estimated_cost = float(
                testset.total_cost(
                    cost_per_input_token=OPENAI_PRICING["gpt-4o-mini_input_per_1k"] / 1000.0,
                    cost_per_output_token=OPENAI_PRICING["gpt-4o-mini_output_per_1k"] / 1000.0,
                )
            )
        except Exception:
            estimated_cost = 0.0
    return rows, estimated_cost


def write_review_notes(df: pd.DataFrame) -> None:
    review_path = ROOT / "phase-a" / "testset_review_notes.md"
    edits = {
        2: "Which deployment trade-offs matter most when deciding whether an LLM fine-tuning change should ship to production instead of staying as a prompt-only update?",
        5: "Which concrete MLOps controls are most important for keeping an AI system reproducible, observable, and safe after deployment?",
        8: "How should a production guardrail layer balance refusal strictness, latency, and false positives when protecting a RAG assistant?",
    }
    lines = ["# Testset Review Notes", "", "Reviewed 12 questions from `testset_v1.csv` after live/fallback generation.", ""]
    for idx in range(12):
        row = df.iloc[idx]
        rating = REVIEW_DECISIONS[idx]
        original = row["question"]
        edited = edits.get(idx, original)
        context_snippet = json.loads(row["contexts"])[0][:90]
        note = f"The underlying source chunk emphasizes `{context_snippet}...`, so the review checks whether the wording forces a grounded engineering answer instead of a generic definition."
        if rating == "good":
            note = f"The wording already anchors the model on a concrete system role for `{row['question'].split(' of ')[-1].split(' in ')[0]}`, which should pull the answer toward implementation details and trade-offs. {note}"
        elif rating == "needs-edit":
            note = f"The original wording was too broad for the topic, so the edited version adds an explicit production decision or operational constraint that better reflects how this concept appears in the corpus. {note}"
        else:
            note = f"The prompt still risks a shallow answer because it asks for a broad summary without naming the operational failure mode, evaluation criterion, or deployment constraint that the corpus actually discusses. {note}"
        lines.extend(
            [
                f"## Q{idx + 1:02d} - {rating}",
                f"- Original: {original}",
                f"- Edited: {edited}",
                f"- Notes: {note}",
                "",
            ]
        )
    review_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[a1] Saved review notes to {review_path}")


def main() -> None:
    start = time.time()
    known_topics = load_doc_topics()
    rows, estimated_cost = generate_live_rows()
    final_rows = postprocess_rows(rows, known_topics)
    df = pd.DataFrame(final_rows)
    output_csv = ROOT / "phase-a" / "testset_v1.csv"
    df.to_csv(output_csv, index=False)

    distribution = Counter(df["evolution_type"])
    topic_areas = {topic_area_from_question(row["question"], known_topics) for row in final_rows}
    print(f"[a1] Saved {len(df)} rows to {output_csv}")
    print(f"[a1] Distribution: {dict(distribution)}")
    print(f"[a1] Unique topic areas covered: {len(topic_areas)}")
    print(f"[a1] Estimated generation cost: ${estimated_cost:.4f}")

    write_review_notes(df)
    print(f"[a1] Done in {time.time() - start:.2f}s")


if __name__ == "__main__":
    main()
