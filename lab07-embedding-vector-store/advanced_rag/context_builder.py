"""
Module 3: context_builder.py
=============================
Build structured, XML-wrapped context from retrieved parent sections.

Pipeline
--------
    RetrievedParent list
        │
        ├── Section detection  (regex heading patterns → extract named sections)
        │       └── Fallback  (no sections found → truncated full text)
        │
        ├── Context reordering (priority: Lệ phí > Thời hạn > Hồ sơ > Trình tự > other)
        │       └── Lost-in-middle mitigation: highest priority at index 0 AND -1
        │
        ├── Token cap          (3000 words total; truncate low-priority sections first)
        │
        └── XML wrapping       (<evidence id=… ma_thu_tuc=… ngay_hieu_luc=…>…</evidence>)

Usage:
    from advanced_rag.context_builder import ContextBuilder
    from advanced_rag.retrieval import HybridRetriever

    parents = HybridRetriever().retrieve("Lệ phí khai sinh là bao nhiêu?").parents
    xml_ctx = ContextBuilder().build(parents)
"""

from __future__ import annotations

import re
import logging
from dataclasses import dataclass
from typing import NamedTuple

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Maximum total words in the context block fed to the LLM.
# 3000 words ≈ 60% of a 4096-word window, leaving room for system prompt + output.
MAX_CONTEXT_WORDS: int = 3000

# Fallback truncation limit when no sections are detected (words)
FALLBACK_TRUNCATION_WORDS: int = 1200

# ---------------------------------------------------------------------------
# Section detection patterns (Vietnamese administrative document headings)
# ---------------------------------------------------------------------------

# Ordered list of (priority, label, regex_pattern) tuples.
# Lower priority index = higher importance.
SECTION_PATTERNS: list[tuple[int, str, str]] = [
    (0, "Lệ phí / Phí",  r"(Lệ phí|Phí|Chi phí|Mức phí)"),
    (1, "Thời hạn",      r"(Thời hạn|Thời gian giải quyết|Hạn giải quyết)"),
    (2, "Hồ sơ",         r"(Hồ sơ|Thành phần hồ sơ|Giấy tờ cần nộp)"),
    (3, "Trình tự",      r"(Trình tự|Các bước|Quy trình thực hiện|Thủ tục)"),
    (4, "Kết quả",       r"(Kết quả|Kết quả giải quyết)"),
    (5, "Khác",          r"(.+)"),  # catch-all for remaining text
]

# Compiled combined pattern (used to split text on heading boundaries)
_HEADING_SPLIT_RE: re.Pattern = re.compile(
    r"(?=(?:Hồ sơ|Thành phần hồ sơ|Giấy tờ cần nộp"
    r"|Trình tự|Các bước|Quy trình thực hiện|Thủ tục"
    r"|Lệ phí|Phí|Chi phí|Mức phí"
    r"|Thời hạn|Thời gian giải quyết|Hạn giải quyết"
    r"|Kết quả|Kết quả giải quyết)"
    r")",
    re.IGNORECASE | re.UNICODE,
)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class SectionBlock:
    """A single named section extracted from a parent section text."""
    label: str        # human-readable heading group name
    priority: int     # lower = higher importance
    content: str      # section body text
    parent_id: str    # parent section ID (for XML tagging)
    ma_thu_tuc: str
    ngay_hieu_luc: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _word_count(text: str) -> int:
    return len(text.split())


def _truncate_words(text: str, max_words: int) -> str:
    """Truncate *text* to at most *max_words* words."""
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]) + " …"


def _detect_priority(heading: str) -> tuple[int, str]:
    """
    Return (priority, label) for a detected section heading.
    Lower priority number = higher importance.
    """
    for priority, label, pattern in SECTION_PATTERNS[:-1]:  # skip catch-all
        if re.search(pattern, heading, re.IGNORECASE | re.UNICODE):
            return priority, label
    return SECTION_PATTERNS[-1][0], SECTION_PATTERNS[-1][1]  # catch-all


def _extract_sections(text: str, parent_id: str, ma_thu_tuc: str, ngay_hieu_luc: str) -> list[SectionBlock]:
    """
    Split *text* on Vietnamese administrative headings and return SectionBlock list.

    Fallback: if no headings found, return a single SectionBlock with priority=5.
    """
    segments = _HEADING_SPLIT_RE.split(text)
    # Filter out empty/whitespace-only segments
    segments = [s.strip() for s in segments if s.strip()]

    if not segments:
        return []

    blocks: list[SectionBlock] = []
    for segment in segments:
        # The heading is the first line (or first N characters before a newline / colon)
        first_line = segment.split("\n")[0][:80]
        priority, label = _detect_priority(first_line)
        blocks.append(
            SectionBlock(
                label=label,
                priority=priority,
                content=segment,
                parent_id=parent_id,
                ma_thu_tuc=ma_thu_tuc,
                ngay_hieu_luc=ngay_hieu_luc,
            )
        )
    return blocks


def _reorder_for_lost_in_middle(blocks: list[SectionBlock]) -> list[SectionBlock]:
    """
    Reorder blocks to mitigate the "lost-in-the-middle" effect.

    Strategy:
    - Sort by ascending priority (high-importance first).
    - Then interleave so that the BEST block is at index 0 AND duplicated at index -1.
    - This ensures the LLM sees critical info at both ends of the context window.
    """
    if not blocks:
        return blocks

    sorted_blocks = sorted(blocks, key=lambda b: b.priority)

    if len(sorted_blocks) == 1:
        return sorted_blocks

    # Place the best at the front AND back; fill the middle with the rest.
    best = sorted_blocks[0]
    rest = sorted_blocks[1:]

    # Interleave "rest" in reverse so that the second-best ends up near the end too.
    reordered = [best] + rest + [best]
    return reordered


def _apply_token_cap(blocks: list[SectionBlock], max_words: int = MAX_CONTEXT_WORDS) -> list[SectionBlock]:
    """
    Truncate content so total word count ≤ max_words.
    Lower-priority sections are truncated / dropped first.

    Operates on a *copy* of each block's content to avoid mutation.
    """
    # Work on a priority-ascending copy for truncation decisions
    priority_order = sorted(range(len(blocks)), key=lambda i: blocks[i].priority, reverse=True)  # high priority last → drop low first

    # Calculate current usage
    word_counts = [_word_count(b.content) for b in blocks]
    total = sum(word_counts)

    if total <= max_words:
        return blocks

    # Drop or truncate from least-important blocks until we're within budget.
    result_content: list[str] = [b.content for b in blocks]

    for idx in priority_order:
        if total <= max_words:
            break
        excess = total - max_words
        if word_counts[idx] <= excess:
            # Drop the whole section
            total -= word_counts[idx]
            word_counts[idx] = 0
            result_content[idx] = ""
        else:
            # Truncate to what fits
            keep = word_counts[idx] - excess
            result_content[idx] = _truncate_words(result_content[idx], keep)
            total -= excess
            word_counts[idx] = keep

    # Rebuild blocks, filtering out empty ones
    final: list[SectionBlock] = []
    for i, block in enumerate(blocks):
        if result_content[i].strip():
            import copy
            b = copy.copy(block)
            b.content = result_content[i]
            final.append(b)
    return final


def _wrap_xml(block: SectionBlock, index: int) -> str:
    """
    Wrap *block* content in an <evidence> XML tag.

    Format:
        <evidence id="{chunk_id}" ma_thu_tuc="{ma_thu_tuc}" ngay_hieu_luc="{ngay_hieu_luc}">
        {section_content}
        </evidence>
    """
    return (
        f'<evidence id="{block.parent_id}" '
        f'ma_thu_tuc="{block.ma_thu_tuc}" '
        f'ngay_hieu_luc="{block.ngay_hieu_luc}">\n'
        f"{block.content}\n"
        f"</evidence>"
    )


# ---------------------------------------------------------------------------
# Main builder class
# ---------------------------------------------------------------------------

class ContextBuilder:
    """
    Convert a list of RetrievedParent objects into an XML-formatted context string
    ready to be injected into the LLM prompt.
    """

    def build(self, parents: "list") -> str:  # noqa: F821 – avoid circular import
        """
        Build the final XML evidence context string from *parents*.

        Parameters
        ----------
        parents: list[RetrievedParent]  – output from HybridRetriever.retrieve()

        Returns
        -------
        A multi-line string of concatenated <evidence> blocks.
        """
        from advanced_rag.retrieval import RetrievedParent  # local import to avoid circular

        all_blocks: list[SectionBlock] = []

        for parent in parents:
            # --- Section detection ----------------------------------------
            blocks = _extract_sections(
                parent.text,
                parent_id=parent.parent_id,
                ma_thu_tuc=parent.ma_thu_tuc,
                ngay_hieu_luc=parent.ngay_hieu_luc,
            )

            if not blocks:
                # Fallback: use full parent text, truncated
                logger.debug(
                    "No sections detected in parent '%s' — using fallback full text.",
                    parent.parent_id,
                )
                fallback_text = _truncate_words(parent.text, FALLBACK_TRUNCATION_WORDS)
                blocks = [
                    SectionBlock(
                        label="Khác",
                        priority=5,
                        content=fallback_text,
                        parent_id=parent.parent_id,
                        ma_thu_tuc=parent.ma_thu_tuc,
                        ngay_hieu_luc=parent.ngay_hieu_luc,
                    )
                ]

            all_blocks.extend(blocks)

        if not all_blocks:
            return ""

        # --- Context reordering -------------------------------------------
        reordered = _reorder_for_lost_in_middle(all_blocks)

        # --- Token cap -------------------------------------------------------
        capped = _apply_token_cap(reordered, MAX_CONTEXT_WORDS)

        # --- XML wrapping ----------------------------------------------------
        xml_parts = [_wrap_xml(block, i) for i, block in enumerate(capped) if block.content.strip()]

        return "\n\n".join(xml_parts)


# ---------------------------------------------------------------------------
# Quick demo
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Synthetic parent for testing without live Qdrant
    from advanced_rag.retrieval import RetrievedParent

    dummy_parent = RetrievedParent(
        parent_id="test-parent-001",
        ma_thu_tuc="1.014065",
        linh_vuc="Hộ tịch",
        ngay_hieu_luc="2023-01-01",
        co_quan="UBND xã",
        ten_thu_tuc="Đăng ký khai sinh",
        text=(
            "Hồ sơ cần nộp gồm: Tờ khai đăng ký khai sinh, "
            "Giấy chứng sinh do cơ sở y tế cấp.\n\n"
            "Lệ phí: Miễn phí.\n\n"
            "Thời hạn giải quyết: 05 ngày làm việc.\n\n"
            "Trình tự thực hiện: Nộp hồ sơ tại UBND cấp xã, "
            "nhận kết quả sau thời hạn quy định."
        ),
        rrf_score=0.05,
    )

    builder = ContextBuilder()
    xml_ctx = builder.build([dummy_parent])
    print(xml_ctx)
