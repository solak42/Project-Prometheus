"""Optional, disabled-by-default, strictly local read-only Ollama narration adapter (v0.9)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import List, Optional, Tuple

from app.core.config import (
    OLLAMA_DEFAULT_BASE_URL,
    OLLAMA_DEFAULT_MODEL,
    OLLAMA_GENERATE_TIMEOUT_SECONDS,
    OLLAMA_HEALTH_TIMEOUT_SECONDS,
)
from app.models.schemas import OllamaStatusResponse

_ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def validate_loopback_url(base_url: str) -> str:
    """Strictly enforce local loopback URLs only — never allow external or cloud hosts."""
    cleaned = (base_url or "").strip().rstrip("/")
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Ollama URL must use http:// or https:// on localhost/127.0.0.1.")
    host = (parsed.hostname or "").lower()
    if host not in _ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Refused non-local Ollama host '{host}'. Project Prometheus strictly prohibits external AI APIs; "
            f"only 127.0.0.1 or localhost is permitted."
        )
    if parsed.username or parsed.password:
        raise ValueError("Credentials in Ollama URL are not permitted.")
    return cleaned


class LocalOllamaClient:
    """
    Strictly read-only, disabled-by-default local Ollama adapter.
    Receives ONLY an immutable factual brief + deterministic fallback text;
    never mutates simulation state, never invents authoritative facts, and always falls back cleanly.
    """

    def __init__(
        self,
        enabled: bool = False,
        base_url: str = OLLAMA_DEFAULT_BASE_URL,
        model: str = OLLAMA_DEFAULT_MODEL,
    ) -> None:
        self.enabled: bool = bool(enabled)
        self.base_url: str = validate_loopback_url(base_url)
        self.model: str = (model or OLLAMA_DEFAULT_MODEL).strip() or OLLAMA_DEFAULT_MODEL

    def configure(self, enabled: bool, base_url: str, model: str) -> OllamaStatusResponse:
        validated_url = validate_loopback_url(base_url)
        self.enabled = bool(enabled)
        self.base_url = validated_url
        self.model = (model or OLLAMA_DEFAULT_MODEL).strip() or OLLAMA_DEFAULT_MODEL
        return self.check_status()

    def check_status(self) -> OllamaStatusResponse:
        if not self.enabled:
            return OllamaStatusResponse(
                enabled=False,
                base_url=self.base_url,
                model=self.model,
                available=False,
                installed_models=[],
                read_only_enforced=True,
                status_message="Local Ollama narration is disabled (100% offline deterministic narrator active).",
            )
        try:
            req = urllib.request.Request(
                f"{self.base_url}/api/tags",
                method="GET",
                headers={"Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=OLLAMA_HEALTH_TIMEOUT_SECONDS) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            payload = json.loads(raw)
            models = [
                str(m.get("name"))
                for m in (payload.get("models") or [])
                if isinstance(m, dict) and m.get("name")
            ]
            has_model = any(
                m == self.model or m.startswith(f"{self.model}:") for m in models
            )
            msg = (
                f"Local Ollama connected at {self.base_url} (read-only; model '{self.model}' ready)."
                if has_model or not models
                else f"Local Ollama connected at {self.base_url}; model '{self.model}' not listed (available: {', '.join(models[:4])})."
            )
            return OllamaStatusResponse(
                enabled=True,
                base_url=self.base_url,
                model=self.model,
                available=True,
                installed_models=models,
                read_only_enforced=True,
                status_message=msg,
            )
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            return OllamaStatusResponse(
                enabled=True,
                base_url=self.base_url,
                model=self.model,
                available=False,
                installed_models=[],
                read_only_enforced=True,
                status_message=(
                    f"Local Ollama unreachable at {self.base_url} ({type(exc).__name__}). "
                    f"Falling back automatically to the built-in deterministic offline narrator."
                ),
            )

    def narrate_from_fact_sheet(
        self,
        title: str,
        style: str,
        fact_sheet_json: str,
        deterministic_fallback: str,
    ) -> Tuple[str, str, Optional[str]]:
        """
        Attempt read-only local Ollama prose polishing grounded strictly in fact_sheet_json.
        Returns (narrative_text, narrator_mode, model_name).
        Always falls back cleanly to (deterministic_fallback, 'deterministic', None) on any failure or when disabled.
        """
        if not self.enabled:
            return deterministic_fallback, "deterministic", None

        style_guidance = {
            "archival_telemetry": "Write as a crisp planetary research terminal archival briefing with precise dates and counts.",
            "chronicler_annals": "Write as a restrained, dignified historical chronicle suited for a fantasy-sci-fi observation archive.",
            "biographical_dossier": "Write as a focused biographical dossier tracing lineage, struggles, and recorded achievements.",
        }.get(style, "Write a concise, grounded historical chronicle.")

        prompt = (
            "You are a strictly read-only historical narrator for Project Prometheus.\n"
            "RULES:\n"
            "1. Use ONLY facts present in the JSON FACT SHEET below.\n"
            "2. NEVER invent names, dates, battles, deaths, items, or achievements not listed in the fact sheet.\n"
            "3. Keep organic history clearly distinct from observer interventions if any interventions are listed.\n"
            "4. Keep the response concise (2 to 4 short paragraphs, plain text without markdown code blocks).\n"
            f"5. Style: {style_guidance}\n\n"
            f"TITLE: {title}\n"
            f"FACT SHEET:\n{fact_sheet_json}\n"
        )
        body = json.dumps(
            {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.3, "num_predict": 420},
            }
        ).encode("utf-8")

        try:
            req = urllib.request.Request(
                f"{self.base_url}/api/generate",
                data=body,
                method="POST",
                headers={"Content-Type": "application/json", "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=OLLAMA_GENERATE_TIMEOUT_SECONDS) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            text = str(data.get("response") or "").strip()
            if len(text) < 25:
                return deterministic_fallback, "deterministic", None
            return text, "ollama_readonly", self.model
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            return deterministic_fallback, "deterministic", None
