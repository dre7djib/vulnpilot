"""Poser une question au graphe en ligne de commande (même moteur que l'interface Streamlit).

Usage : python -m agents.cli --user tfaure "La CVE-2024-3094 touche-t-elle nos serveurs ?"
Si un ticket est soumis, le script demande la décision d'un validateur (autre compte).
"""
from __future__ import annotations

import argparse
import asyncio
import json

from agents.runner import Runtime, summarize_cost


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", required=True)
    parser.add_argument("question")
    args = parser.parse_args()
    rt = Runtime()
    thread_id, state = await rt.ask(args.user, args.question)
    while thread_id in rt.pending:
        ticket = rt.pending[thread_id]["ticket"]
        print("\nTicket en attente de validation :\n" + json.dumps(ticket, ensure_ascii=False, indent=2))
        approver = input("Validateur (id, ou vide pour laisser en attente) : ").strip()
        if not approver:
            break
        decision = "approve" if input("Approuver ? [o/n] ").strip().lower() == "o" else "reject"
        state = await rt.decide(thread_id, approver, decision, ticket["content_hash"])
        if state.get("approval", {}).get("error"):
            print("Refusé par le serveur :", state["approval"]["error"])
    print("\n" + state["answer"]["answer"])
    for c in state["answer"]["citations"]:
        print(f"  [{c['source_id']}] « {c['quote']} »")
    print("\nÉtapes :")
    for t in state["trace"]:
        print(" ", json.dumps(t, ensure_ascii=False))
    print("Coût :", json.dumps(summarize_cost(state["trace"])))


if __name__ == "__main__":
    asyncio.run(main())
