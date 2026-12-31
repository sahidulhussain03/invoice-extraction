import os
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

PROMPTS = Path(__file__).parent / "prompts"


@dataclass(frozen=True)
class MapperConfig:
    model: str = "openai/gpt-oss-120b"
    # Extra request parameters; reasoning_effort is specific to the GPT-OSS models.
    request_options: dict = field(default_factory=lambda: {"reasoning_effort": "low"})
    system_prompt_path: str = str(PROMPTS / "systemPrompt.md")
    canonical_json_path: str = str(PROMPTS / "expectedJsonResponse.md")
    # Groq free-plan limit for the model; prompt plus output of one request must fit.
    tokens_per_minute: int = 8000
    max_output_tokens: int = 2500
    # Rough size estimate used to split the canonical structure across requests.
    chars_per_token: float = 3.5
    max_retries: int = 5
    tolerance: Decimal = Decimal("0.05")


def groq_api_key() -> str:
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set")
    return key
