"""Traces Langfuse (OpenTelemetry) : une trace par question, un sous-élément par agent, appel LLM et outil.

Si les clés LANGFUSE_* ne sont pas définies, tout devient sans effet : le copilote marche sans Langfuse.
Les traces contiennent questions et logs (données fictives au jalon) ; rétention à régler à 90 jours
dans le projet Langfuse, comme le reste des données.
"""
from __future__ import annotations

import functools
import inspect
import os
from contextlib import contextmanager, nullcontext

PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.00, 10.00)}  # $ par million (entrée, sortie)


def enabled() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def _client():
    from langfuse import get_client
    return get_client()


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return round(input_tokens / 1e6 * price_in + output_tokens / 1e6 * price_out, 6)


class _Noop:
    def update(self, **kwargs):
        return self


@contextmanager
def observation(name: str, as_type: str = "span", **kwargs):
    """Ouvre un élément de trace ; sans Langfuse, renvoie un objet qui ignore update()."""
    if not enabled():
        yield _Noop()
        return
    with _client().start_as_current_observation(name=name, as_type=as_type, **kwargs) as obs:
        yield obs


def traced(name: str, as_type: str = "span"):
    """Décorateur pour les nœuds du graphe (fonctions synchrones ou asynchrones)."""
    def wrap(fn):
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def run_async(state, *a, **kw):
                with observation(name, as_type) as obs:
                    out = await fn(state, *a, **kw)
                    obs.update(output={k: v for k, v in out.items() if k != "trace"})
                    return out
            return run_async

        @functools.wraps(fn)
        def run(state, *a, **kw):
            with observation(name, as_type) as obs:
                out = fn(state, *a, **kw)
                obs.update(output={k: v for k, v in out.items() if k != "trace"})
                return out
        return run
    return wrap


def question_context(user_id: str, session_id: str, question: str):
    """Racine de trace d'une question : utilisateur et session rattachés à tous les éléments."""
    if not enabled():
        return nullcontext()
    from langfuse import propagate_attributes
    stack = _Stack(propagate_attributes(user_id=user_id, session_id=session_id, trace_name="question",
                                        tags=["jalon"]),
                   observation("question", "chain", input=question))
    return stack


class _Stack:
    def __init__(self, *cms):
        self.cms = cms

    def __enter__(self):
        return [cm.__enter__() for cm in self.cms]

    def __exit__(self, *exc):
        for cm in reversed(self.cms):
            cm.__exit__(*exc)
        _client().flush()
        return False
