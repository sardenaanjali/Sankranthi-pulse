"""LangChain + Gemini structured-output chains."""
from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel

from .config import Settings
from .contracts import LiveStateOutput, SouthIndiaSummary
from .diagnostics import classify
from .errors import ProviderError
from .prompts import LIVE_PROMPT, SUMMARY_PROMPT

T = TypeVar("T", bound=BaseModel)


def build_llm(settings: Settings) -> Any:
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=settings.model,
        google_api_key=settings.api_key,
        temperature=settings.temperature,
        max_retries=settings.max_retries,  # retries transient / rate-limit errors
    )


def build_chain(settings: Settings, llm: Any | None = None) -> Any:
    """prompt | Gemini.with_structured_output(LiveStateOutput) for one state."""
    llm = llm or build_llm(settings)
    return LIVE_PROMPT | llm.with_structured_output(LiveStateOutput)


def build_summary_chain(settings: Settings, llm: Any | None = None) -> Any:
    """prompt | Gemini.with_structured_output(SouthIndiaSummary)."""
    llm = llm or build_llm(settings)
    return SUMMARY_PROMPT | llm.with_structured_output(SouthIndiaSummary)


def invoke_structured(chain: Any, variables: dict[str, str], schema: type[T]) -> T:
    try:
        result = chain.invoke(variables)
    except Exception as exc:  # noqa: BLE001 - SDKs raise many types; classify safely
        raise classify(exc) from None
    if isinstance(result, dict):
        try:
            result = schema.model_validate(result)
        except Exception as exc:  # noqa: BLE001
            raise classify(exc) from None
    if not isinstance(result, schema):
        raise ProviderError("format", f"[format] Model returned no {schema.__name__}.")
    return result


def invoke_state(chain: Any, variables: dict[str, str]) -> LiveStateOutput:
    return invoke_structured(chain, variables, LiveStateOutput)


def invoke_summary(chain: Any, variables: dict[str, str]) -> SouthIndiaSummary:
    return invoke_structured(chain, variables, SouthIndiaSummary)
