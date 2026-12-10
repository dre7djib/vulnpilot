"""Accès aux modèles Claude, en un seul endroit (facile à remplacer par un faux dans les tests).

- Modèle rapide (Haiku 5.5) : superviseur et vérificateur, effort bas.
- Modèle fort (Sonnet 5.5) : agent métier, effort moyen (raisonnement en plusieurs appels d'outils).
- Refus de sécurité : sur Sonnet 5.5, repli automatique côté serveur (« fallbacks: default »),
  utile pour un domaine cyber où un classifieur peut refuser à tort. Haiku 5.5 n'a pas de repli :
  un refus y est traité comme une abstention.
"""
from __future__ import annotations

import json
import os
from typing import Any

FAST = os.getenv("LLM_MODEL_FAST", "claude-haiku-5-5")
STRONG = os.getenv("LLM_MODEL_STRONG", "claude-sonnet-5-5")
TIMEOUT_S = float(os.getenv("LLM_TIMEOUT", "60"))
_client = None


def client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic(timeout=TIMEOUT_S)
    return _client


def create(model: str, system: str, messages: list, *, tools: list | None = None,
           schema: dict | None = None, effort: str = "low", max_tokens: int = 4000, no_more_tools: bool = False):
    """Un appel au modèle. Renvoie la réponse brute du SDK."""
    kwargs: dict[str, Any] = {"model": model, "system": system, "messages": messages, "max_tokens": max_tokens,
                              "output_config": {"effort": effort}}
    if tools:
        kwargs["tools"] = tools
        if no_more_tools:  # dernier tour : le modèle doit conclure (« none » est accepté par Sonnet 5.5)
            kwargs["tool_choice"] = {"type": "none"}
    if schema:
        kwargs["output_config"]["format"] = {"type": "json_schema", "schema": schema}
    from agents.observability import cost_usd, observation
    with observation("llm", "generation", model=model, input=messages[-1] if messages else None) as obs:
        if model.startswith("claude-sonnet-5-5"):
            response = client().beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                                                     **kwargs)
        else:
            response = client().messages.create(**kwargs)
        u = usage_of(response)
        obs.update(output=text_of(response) or response.stop_reason,
                   usage_details={"input": u["input_tokens"], "output": u["output_tokens"]},
                   cost_details={"total": cost_usd(model, u["input_tokens"], u["output_tokens"])})
    return response


def text_of(response) -> str:
    return "".join(b.text for b in response.content if getattr(b, "type", "") == "text")


def json_of(response) -> dict:
    return json.loads(text_of(response))


def usage_of(response) -> dict:
    return {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens}
