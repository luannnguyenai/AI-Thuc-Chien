"""
Module 4: generator.py
=======================
LLM generation with strict grounding, citation extraction, and abstention pass-through.

Behaviour
---------
- Calls GPT-4o-mini (temperature=0) with a fixed Vietnamese system prompt.
- The LLM is instructed ONLY to use information inside <evidence> tags.
- Citations [Mã: {ma_thu_tuc}] in the answer are extracted automatically.
- If the retrieval pipeline abstained, this module returns the abstention message
  without calling the LLM.

Usage:
    from advanced_rag.generator import Generator
    gen = Generator()
    response = gen.generate(xml_context="<evidence …>…</evidence>", query="…")
    print(response.answer)
    print(response.citations)
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

# ---------------------------------------------------------------------------
# TODO: Configure in .env
# ---------------------------------------------------------------------------
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
LLM_MODEL: str = os.environ.get("LLM_MODEL", "gpt-4o-mini")

# ---------------------------------------------------------------------------
# System prompt — hardcoded as specified in the architecture
# ---------------------------------------------------------------------------
SYSTEM_PROMPT: str = """Bạn là trợ lý tư vấn thủ tục hành chính Việt Nam.

QUY TẮC BẮT BUỘC:
1. Chỉ trả lời dựa trên thông tin trong các thẻ <evidence>. TUYỆT ĐỐI không dùng kiến thức ngoài.
2. Sau mỗi thông tin quan trọng, trích dẫn nguồn: [Mã: {ma_thu_tuc}]
3. Nếu không tìm thấy thông tin trong <evidence>, trả lời: "Không tìm thấy thông tin về [chủ đề] trong dữ liệu hiện có. Vui lòng liên hệ cơ quan có thẩm quyền để được hỗ trợ."
4. Không suy diễn, không bịa số liệu, không giả định điều kiện không được ghi rõ.

Trả lời bằng tiếng Việt, rõ ràng, có cấu trúc."""

# Regex to extract in-text citations e.g. [Mã: 1.014065]
_CITATION_RE: re.Pattern = re.compile(r"\[Mã:\s*([^\]]+)\]")

# Abstention fallback message (used when the retrieval layer already abstained)
ABSTENTION_MESSAGE: str = (
    "Không tìm thấy thông tin liên quan trong dữ liệu hiện có. "
    "Vui lòng liên hệ cơ quan có thẩm quyền để được hỗ trợ."
)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class GenerationResponse:
    """Result returned by Generator.generate()."""
    answer: str
    citations: list[str] = field(default_factory=list)  # deduplicated ma_thu_tuc strings
    abstained: bool = False
    prompt_tokens: int = 0
    completion_tokens: int = 0


# ---------------------------------------------------------------------------
# Generator class
# ---------------------------------------------------------------------------

class Generator:
    """
    Calls GPT-4o-mini with a strict Vietnamese grounding prompt.

    The system prompt forbids the model from using knowledge outside
    the provided <evidence> blocks, and mandates in-text citations.
    """

    def __init__(self) -> None:
        if not OPENAI_API_KEY:
            raise EnvironmentError("OPENAI_API_KEY is not set.")
        self.client = OpenAI(api_key=OPENAI_API_KEY)

    def generate(
        self,
        xml_context: str,
        query: str,
        abstained: bool = False,
    ) -> GenerationResponse:
        """
        Generate a grounded answer for *query* given *xml_context*.

        Parameters
        ----------
        xml_context: XML-formatted evidence produced by ContextBuilder.
        query:       User's natural language question (Vietnamese).
        abstained:   Whether retrieval already abstained (skip LLM call).

        Returns
        -------
        GenerationResponse with answer, citations, and token usage stats.
        """
        # Pass-through if retrieval abstained
        if abstained or not xml_context.strip():
            logger.info("Generation skipped — retrieval abstained or empty context.")
            return GenerationResponse(
                answer=ABSTENTION_MESSAGE,
                citations=[],
                abstained=True,
            )

        user_message = (
            f"<context>\n{xml_context}\n</context>\n\n"
            f"<question>\n{query}\n</question>"
        )

        logger.info("Calling %s (temperature=0) …", LLM_MODEL)
        response = self.client.chat.completions.create(
            model=LLM_MODEL,
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
        )

        answer: str = response.choices[0].message.content or ""
        usage = response.usage

        # Extract citations from the answer text
        raw_citations = _CITATION_RE.findall(answer)
        # Deduplicate while preserving first-occurrence order
        seen: set[str] = set()
        citations: list[str] = []
        for c in raw_citations:
            c = c.strip()
            if c not in seen:
                seen.add(c)
                citations.append(c)

        logger.info(
            "Generated %d tokens; %d citation(s) extracted.",
            usage.completion_tokens if usage else 0,
            len(citations),
        )

        return GenerationResponse(
            answer=answer,
            citations=citations,
            abstained=False,
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
        )


# ---------------------------------------------------------------------------
# Quick demo
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sample_xml = (
        '<evidence id="p1" ma_thu_tuc="1.014065" ngay_hieu_luc="2023-01-01">\n'
        "Lệ phí đăng ký khai sinh: Miễn phí.\n"
        "Thời hạn giải quyết: 05 ngày làm việc kể từ ngày nhận đủ hồ sơ hợp lệ.\n"
        "Hồ sơ gồm: Tờ khai đăng ký khai sinh; Giấy chứng sinh.\n"
        "</evidence>"
    )

    gen = Generator()
    resp = gen.generate(xml_context=sample_xml, query="Lệ phí đăng ký khai sinh là bao nhiêu?")
    print("ANSWER:", resp.answer)
    print("CITATIONS:", resp.citations)
