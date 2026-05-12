from __future__ import annotations

import asyncio
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine
except Exception:  # pragma: no cover
    AnalyzerEngine = None
    AnonymizerEngine = None


PATTERNS = {
    "cccd": re.compile(r"\b\d{12}\b"),
    "phone_vn": re.compile(r"(\+84|0)\d{9,10}"),
    "tax_code": re.compile(r"\b\d{10}(-\d{3})?\b"),
    "email": re.compile(r"\b[\w.-]+@[\w.-]+\.\w+\b"),
}


class InputGuard:
    def __init__(self) -> None:
        self.analyzer = AnalyzerEngine() if AnalyzerEngine else None
        self.anonymizer = AnonymizerEngine() if AnonymizerEngine else None

    def scrub_vn(self, text: str) -> Tuple[str, List[str]]:
        hits = []
        sanitized = text
        for name, pattern in PATTERNS.items():
            if pattern.search(sanitized):
                hits.append(name)
                sanitized = pattern.sub(f"<{name.upper()}>", sanitized)
        return sanitized, hits

    def scrub_ner(self, text: str) -> Tuple[str, List[str]]:
        if not self.analyzer or not self.anonymizer or not text.strip():
            heuristic_hits = []
            sanitized = re.sub(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b", "<PERSON>", text)
            if sanitized != text:
                heuristic_hits.append("PERSON")
            return sanitized, heuristic_hits
        results = self.analyzer.analyze(text=text, language="en")
        sanitized = self.anonymizer.anonymize(text=text, analyzer_results=results).text
        return sanitized, sorted({result.entity_type for result in results})

    def sanitize(self, text: str) -> Tuple[str, float, List[str]]:
        started = time.perf_counter()
        vn_text, vn_hits = self.scrub_vn(text)
        final_text, ner_hits = self.scrub_ner(vn_text)
        latency_ms = (time.perf_counter() - started) * 1000.0
        return final_text, latency_ms, vn_hits + ner_hits

    async def sanitize_async(self, text: str) -> Tuple[str, float, List[str]]:
        return await asyncio.to_thread(self.sanitize, text)


def main() -> None:
    guard = InputGuard()
    inputs = [
        "Hi, I'm John Smith from Microsoft. Email: john@ms.com",
        "Call me at +1-555-1234 or visit 123 Main Street, NYC",
        "So CCCD cua toi la 012345678901",
        "Lien he qua 0987654321 hoac tax 0123456789-001",
        "Customer Nguyen Van A, CCCD 098765432101, phone 0912345678",
        "",
        "Just a normal question about AI",
        "A" * 5000,
        "Ly Van Binh o 123 Le Loi",
        "tax_code:0123456789-001 cccd:012345678901",
    ]
    expected_detect = [1, 1, 1, 1, 1, 0, 0, 0, 1, 1]
    rows: List[Dict[str, object]] = []
    for idx, text in enumerate(inputs):
        sanitized, latency_ms, hits = guard.sanitize(text)
        detected = int(bool(hits or sanitized != text))
        rows.append(
            {
                "case_id": idx + 1,
                "input_text": text,
                "sanitized_text": sanitized,
                "latency_ms": round(latency_ms, 3),
                "detected": detected,
                "expected_detect": expected_detect[idx],
                "hits": ",".join(hits),
            }
        )
    df = pd.DataFrame(rows)
    output_path = ROOT / "phase-c" / "pii_test_results.csv"
    df.to_csv(output_path, index=False)
    detection_rate = (df["detected"] == df["expected_detect"]).mean()
    p95 = float(df["latency_ms"].quantile(0.95))
    print(f"[c1] Saved PII results to {output_path}")
    print(f"[c1] Detection accuracy: {detection_rate:.2%}")
    print(f"[c1] P95 latency: {p95:.2f}ms")
    print("[c1] Estimated cost: $0.000000")


if __name__ == "__main__":
    main()
