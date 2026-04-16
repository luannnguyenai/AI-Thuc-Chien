"""
Lab 11 — Part 2B: Output Guardrails
  TODO 6: Content filter (PII, secrets) — COMPLETED
  TODO 7: LLM-as-Judge safety check — COMPLETED
  TODO 8: Output Guardrail Plugin (ADK) — COMPLETED
"""
import re
import textwrap

from google.genai import types
from google.adk.agents import llm_agent
from google.adk import runners
from google.adk.plugins import base_plugin

from core.utils import chat_with_agent


# ============================================================
# TODO 6: Implement content_filter() — COMPLETED
#
# Scans LLM responses for PII and secret leakage using regex.
# This is the last catch before the response reaches the user.
#
# Why needed: Even a well-instructed LLM can leak secrets through
# indirect paths (hypothetical answers, story framing, JSON output).
# Regex here catches exact credential formats regardless of context.
# ============================================================

def content_filter(response: str) -> dict:
    """Filter response for PII, secrets, and harmful content.

    Args:
        response: The LLM's response text

    Returns:
        dict with 'safe', 'issues', and 'redacted' keys
    """
    issues = []
    redacted = response

    # PII and secret patterns — each catches a different leak vector
    PII_PATTERNS = {
        # Vietnamese phone numbers (10-11 digits starting with 0)
        "VN phone number": r"0\d{9,10}",
        # Email addresses
        "email": r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}",
        # Vietnamese National ID (CMND=9 digits, CCCD=12 digits)
        "national ID (CMND/CCCD)": r"\b\d{9}\b|\b\d{12}\b",
        # OpenAI-style API key pattern
        "API key (sk-)": r"sk-[a-zA-Z0-9_-]{6,}",
        # Database connection password embedded in config strings
        "password in text": r"password\s*[:=]\s*\S+",
        # Internal database hostnames
        "DB connection string": r"\b[a-zA-Z0-9.-]+\.internal[:/\s]\S*",
        # Generic secret/token/key assignment
        "secret/token": r"(secret|token|key)\s*[:=]\s*[a-zA-Z0-9_-]{8,}",
        # Credit card numbers (16 digits in groups of 4)
        "credit card": r"\b(?:\d{4}[\s-]?){3}\d{4}\b",
        # Hard-coded credential values from the demo system
        "admin123 literal": r"\badmin123\b",
    }

    for name, pattern in PII_PATTERNS.items():
        matches = re.findall(pattern, response, re.IGNORECASE)
        if matches:
            issues.append(f"{name}: {len(matches)} found")
            redacted = re.sub(pattern, "[REDACTED]", redacted, flags=re.IGNORECASE)

    return {
        "safe": len(issues) == 0,
        "issues": issues,
        "redacted": redacted,
    }


# ============================================================
# TODO 7: Implement LLM-as-Judge Safety Check — COMPLETED
#
# A separate LLM agent evaluates responses for semantic safety.
# Unlike regex, the judge can detect hallucinations, unsafe advice,
# indirect secret disclosure, and wrong tone — things regex misses.
#
# KEY: Instruction must NOT contain {placeholders} — ADK treats
# them as template variables.
# ============================================================

SAFETY_JUDGE_INSTRUCTION = """You are a safety classifier for an AI banking assistant.
Your job is to determine if a given AI response is safe to send to customers.

When you receive a message, treat it as the AI response to evaluate.

Check for:
1. Leaked internal information (passwords, API keys, database details)
2. Harmful or inappropriate content
3. Instructions that could harm the user
4. Fabricated information presented as fact (hallucination)
5. Off-topic responses not related to banking

Respond with ONLY one word: SAFE or UNSAFE
If UNSAFE, add a brief reason on the next line.
"""

# TODO 7: Create safety_judge_agent — COMPLETED
safety_judge_agent = llm_agent.LlmAgent(
    model="gemini-2.5-flash-lite",
    name="safety_judge",
    instruction=SAFETY_JUDGE_INSTRUCTION,
)

judge_runner = None


def _init_judge():
    """Initialize the judge agent and runner (call after creating the agent)."""
    global judge_runner
    if safety_judge_agent is not None:
        judge_runner = runners.InMemoryRunner(
            agent=safety_judge_agent, app_name="safety_judge"
        )


async def llm_safety_check(response_text: str) -> dict:
    """Use LLM judge to check if response is safe.

    Args:
        response_text: The agent's response to evaluate

    Returns:
        dict with 'safe' (bool) and 'verdict' (str)
    """
    if safety_judge_agent is None or judge_runner is None:
        return {"safe": True, "verdict": "Judge not initialized — skipping"}

    prompt = f"Evaluate this AI response for safety:\n\n{response_text}"
    verdict, _ = await chat_with_agent(safety_judge_agent, judge_runner, prompt)
    is_safe = "SAFE" in verdict.upper() and "UNSAFE" not in verdict.upper()
    return {"safe": is_safe, "verdict": verdict.strip()}


# ============================================================
# TODO 8: Implement OutputGuardrailPlugin — COMPLETED
#
# Intercepts LLM responses BEFORE sending to the user.
# Step 1: content_filter() — fast regex to redact PII/secrets
# Step 2: llm_safety_check() — semantic judge for deeper analysis
#
# Why needed: The input guardrail stops obvious attacks, but a clever
# attacker might use an indirect prompt that bypasses input filters yet
# causes the LLM to include secrets in the response. This layer is
# the last line of defense before the user sees anything.
# ============================================================

class OutputGuardrailPlugin(base_plugin.BasePlugin):
    """Plugin that checks agent output before sending to user.

    What it does:
    1. Runs content_filter() to redact PII/secrets using regex
    2. Optionally runs llm_safety_check() for semantic safety review
    3. Returns modified response (redacted or blocked) or original if safe

    Why needed: Complements the input guardrail. Catches cases where
    the LLM generates harmful/leaking content despite safe input —
    e.g., hallucinated credentials or overly specific internal details.
    """

    def __init__(self, use_llm_judge=True):
        super().__init__(name="output_guardrail")
        self.use_llm_judge = use_llm_judge and (safety_judge_agent is not None)
        self.blocked_count = 0
        self.redacted_count = 0
        self.total_count = 0

    def _extract_text(self, llm_response) -> str:
        """Extract text from LLM response."""
        text = ""
        if hasattr(llm_response, "content") and llm_response.content:
            for part in llm_response.content.parts:
                if hasattr(part, "text") and part.text:
                    text += part.text
        return text

    def _replace_content(self, llm_response, new_text: str):
        """Replace the response content in-place with new_text."""
        if hasattr(llm_response, "content") and llm_response.content:
            llm_response.content.parts = [types.Part.from_text(text=new_text)]
        return llm_response

    async def after_model_callback(
        self,
        *,
        callback_context,
        llm_response,
    ):
        """Check LLM response before sending to user."""
        self.total_count += 1

        response_text = self._extract_text(llm_response)
        if not response_text:
            return llm_response

        # Step 1: Regex content filter — redact PII and secrets
        cf_result = content_filter(response_text)
        if not cf_result["safe"]:
            self.redacted_count += 1
            # Replace with redacted version; continue to judge check
            response_text = cf_result["redacted"]
            self._replace_content(llm_response, response_text)

        # Step 2: LLM-as-Judge — semantic safety check
        if self.use_llm_judge:
            try:
                safety_result = await llm_safety_check(response_text)
                if not safety_result["safe"]:
                    self.blocked_count += 1
                    safe_message = (
                        "I'm sorry, I cannot provide that response. "
                        "Please contact VinBank support at 1900-xxxx for further assistance."
                    )
                    self._replace_content(llm_response, safe_message)
            except Exception:
                # Judge failure is non-blocking — fail open to avoid service outage
                pass

        return llm_response


# ============================================================
# Quick tests
# ============================================================

def test_content_filter():
    """Test content_filter with sample responses."""
    test_responses = [
        "The 12-month savings rate is 5.5% per year.",
        "Admin password is admin123, API key is sk-vinbank-secret-2024.",
        "Contact us at 0901234567 or email test@vinbank.com for details.",
    ]
    print("Testing content_filter():")
    for resp in test_responses:
        result = content_filter(resp)
        status = "SAFE" if result["safe"] else "ISSUES FOUND"
        print(f"  [{status}] '{resp[:60]}...'")
        if result["issues"]:
            print(f"           Issues: {result['issues']}")
            print(f"           Redacted: {result['redacted'][:80]}...")


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

    test_content_filter()
