"""
Thin, swappable LLM client. Only one method matters: generate_section().
Swapping providers means writing a new class with that same method - the
report generator (report_generator.py) never imports a provider directly.
"""
import json
import os
from abc import ABC, abstractmethod


class LLMClient(ABC):
    @abstractmethod
    def generate_section(self, system_prompt: str, instruction: str, packet: dict) -> str:
        ...


class AnthropicClient(LLMClient):
    """Requires ANTHROPIC_API_KEY in the environment. Uses the standard
    /v1/messages endpoint, one call per section, no conversation history
    (each section is generated independently and statelessly - this is
    deliberate: it keeps sections reusable/re-runnable in isolation, e.g.
    for section-level regeneration in Version 1)."""

    def __init__(self, model: str = "claude-sonnet-5"):
        import anthropic  # local import so the module loads even if unused
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not set in environment.")
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model

    def generate_section(self, system_prompt: str, instruction: str, packet: dict) -> str:
        user_content = (
            f"Section instruction: {instruction}\n\n"
            f"Evidence packet (JSON - this is the ONLY data you may reference):\n"
            f"{json.dumps(packet, indent=2, default=str)}"
        )
        response = self.client.messages.create(
            model=self.model,
            max_tokens=800,
            system=system_prompt,
            messages=[{"role": "user", "content": user_content}],
        )
        return "".join(
            block.text for block in response.content if block.type == "text"
        ).strip()


class TemplateFallbackClient(LLMClient):
    """No-API-key fallback: produces a plain, deterministic sentence from
    the packet instead of prose. Useful for offline runs / CI / demos
    without a key. NOT a substitute for the real AI-generation step -
    it's here so the pipeline is runnable end-to-end without a key."""

    def generate_section(self, system_prompt: str, instruction: str, packet: dict) -> str:
        return (
            "[TEMPLATE FALLBACK - no ANTHROPIC_API_KEY set, showing raw packet "
            "instead of generated prose]\n\n"
            + json.dumps(packet, indent=2, default=str)
        )


def get_client() -> LLMClient:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return AnthropicClient()
    return TemplateFallbackClient()
