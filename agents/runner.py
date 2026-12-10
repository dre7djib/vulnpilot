"""Exécution des questions et des validations, partagée par l'interface et la ligne de commande.

Le graphe garde son état en mémoire (checkpointer) : une question qui soumet un ticket reste
EN PAUSE dans le graphe jusqu'à la décision d'un autre compte. Le registre `pending` liste ces pauses.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from langgraph.types import Command

from agents.graph import build
from agents.observability import cost_usd, question_context


def summarize_cost(trace: list[dict]) -> dict:
    """Tokens et coût total d'une question, à partir du journal des étapes."""
    from agents import llm
    models = {"superviseur": llm.FAST, "vérificateur": llm.FAST, "agent métier": llm.STRONG}
    tin = tout = 0
    cost = 0.0
    for step in trace:
        i, o = step.get("input_tokens", 0), step.get("output_tokens", 0)
        tin, tout = tin + i, tout + o
        cost += cost_usd(models.get(step["step"], ""), i, o)
    return {"input_tokens": tin, "output_tokens": tout, "cost_usd": round(cost, 4)}


@dataclass
class Runtime:
    graph: object = field(default_factory=build)
    pending: dict = field(default_factory=dict)   # thread_id -> {"ticket", "author", "question"}

    async def ask(self, user_id: str, question: str) -> tuple[str, dict]:
        thread_id = str(uuid.uuid4())
        config = {"configurable": {"thread_id": thread_id}}
        with question_context(user_id, thread_id, question):
            state = await self.graph.ainvoke({"user_id": user_id, "question": question}, config)
        self._track(thread_id, state, user_id, question)
        return thread_id, state

    async def decide(self, thread_id: str, approver: str, decision: str, seen_hash: str, comment: str = "") -> dict:
        """Décision humaine sur un ticket en pause. Renvoie l'état ; state['approval'] contient le résultat."""
        info = self.pending[thread_id]
        config = {"configurable": {"thread_id": thread_id}}
        resume = {"approver": approver, "decision": decision, "seen_hash": seen_hash, "comment": comment}
        with question_context(approver, thread_id, f"validation {info['ticket']['id']}"):
            state = await self.graph.ainvoke(Command(resume=resume), config)
        self._track(thread_id, state, info["author"], info["question"])
        return state

    def _track(self, thread_id: str, state: dict, user_id: str, question: str) -> None:
        if "__interrupt__" in state:
            self.pending[thread_id] = {"ticket": state["__interrupt__"][0].value["ticket"],
                                       "author": user_id, "question": question}
        else:
            self.pending.pop(thread_id, None)
