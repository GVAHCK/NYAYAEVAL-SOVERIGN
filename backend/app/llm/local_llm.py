"""Local LLM client using llama-cpp-python for air-gapped inference."""

from __future__ import annotations

import json
import re
import time
from functools import lru_cache
from typing import Any, Dict, List, Optional

import structlog

from app.core.config import get_settings
from app.llm.prompts import (
    CRITERIA_USER_TEMPLATE,
    SYSTEM_PROMPT_CRITERIA,
    SYSTEM_PROMPT_VALUE,
    VALUE_USER_TEMPLATE,
)

logger = structlog.get_logger(__name__)


class LLMParseError(Exception):
    """Raised when LLM output cannot be parsed as JSON."""


class LLMClient:
    """Singleton LLM client wrapping llama-cpp-python."""

    def __init__(self) -> None:
        settings = get_settings()
        try:
            from llama_cpp import Llama
            self._model = Llama(
                model_path=settings.llm.LLM_MODEL_PATH,
                n_ctx=settings.llm.LLM_N_CTX,
                n_threads=settings.llm.LLM_N_THREADS,
                n_gpu_layers=settings.llm.LLM_N_GPU_LAYERS,
                verbose=False,
            )
            logger.info(
                "llm_loaded",
                model_path=settings.llm.LLM_MODEL_PATH,
                n_ctx=settings.llm.LLM_N_CTX,
            )
        except Exception as exc:
            logger.error("llm_load_failed", error=str(exc))
            self._model = None

        self._max_tokens = settings.llm.LLM_MAX_TOKENS
        self._temperature = settings.llm.LLM_TEMPERATURE

    def _call(
        self,
        prompt: str,
        max_tokens: int = 0,
        temperature: float = 0.0,
    ) -> str:
        """Raw LLM completion call with telemetry."""
        if self._model is None:
            logger.warning("llm_not_available")
            return "{}"

        tokens = max_tokens or self._max_tokens
        temp = temperature or self._temperature

        start = time.monotonic()
        response = self._model(
            prompt,
            max_tokens=tokens,
            temperature=temp,
            stop=["```\n", "\n\n\n"],
        )
        elapsed_ms = round((time.monotonic() - start) * 1000, 1)

        text = response["choices"][0]["text"]
        usage = response.get("usage", {})

        logger.info(
            "llm_call_completed",
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            latency_ms=elapsed_ms,
        )
        return text

    def _parse_json_response(
        self, raw: str, retry_prompt: Optional[str] = None
    ) -> Any:
        """Parse JSON from LLM response, stripping markdown fences."""
        cleaned = raw.strip()
        # Strip markdown code fences
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()

        for attempt in range(3):
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError:
                if attempt < 2 and retry_prompt:
                    logger.warning(
                        "llm_json_parse_retry",
                        attempt=attempt + 1,
                    )
                    retry_suffix = "\n\nReturn valid JSON only. No markdown, no explanation."
                    raw_retry = self._call(retry_prompt + retry_suffix)
                    cleaned = raw_retry.strip()
                    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
                    cleaned = re.sub(r"\s*```$", "", cleaned)
                    cleaned = cleaned.strip()
                else:
                    logger.error("llm_json_parse_failed", raw=raw[:200])
                    raise LLMParseError(f"Could not parse JSON: {raw[:200]}")

        return {}

    def extract_criteria(self, tender_text: str) -> List[Dict[str, Any]]:
        """Extract eligibility criteria from tender text."""
        # Chunk to ~3000 tokens (approx 4 chars per token)
        max_chars = 3000 * 4
        text_chunk = tender_text[:max_chars]

        prompt = (
            f"<s>[INST] {SYSTEM_PROMPT_CRITERIA}\n\n"
            f"{CRITERIA_USER_TEMPLATE.format(tender_text=text_chunk)} [/INST]"
        )

        raw = self._call(prompt)
        parsed = self._parse_json_response(raw, prompt)

        if isinstance(parsed, dict) and "criteria" in parsed:
            return parsed["criteria"]
        if isinstance(parsed, list):
            return parsed
        return []

    def extract_value(
        self, criterion_text: str, doc_chunk: str
    ) -> Optional[Dict[str, Any]]:
        """Extract value for a criterion from a document chunk."""
        prompt = (
            f"<s>[INST] {SYSTEM_PROMPT_VALUE}\n\n"
            f"{VALUE_USER_TEMPLATE.format(criterion_text=criterion_text, doc_chunk=doc_chunk)} [/INST]"
        )

        raw = self._call(prompt, max_tokens=512)

        try:
            parsed = self._parse_json_response(raw, prompt)
            if isinstance(parsed, dict):
                return parsed
        except LLMParseError:
            return None

        return None


@lru_cache(maxsize=1)
def get_llm_client() -> LLMClient:
    """Singleton LLM client instance."""
    return LLMClient()
