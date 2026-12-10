"""Poser une question au graphe en ligne de commande (avant l'interface Streamlit).

Usage : python -m agents.cli --user tfaure "La CVE-2024-3094 touche-t-elle nos serveurs ?"
Si un ticket est soumis, le script demande la décision d'un validateur (autre compte).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import uuid

from langgraph.types import Command

from agents.graph import build


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", required=True)
    parser.add_argument("question")
    args = parser.parse_args()
    graph = build()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    state = await graph.ainvoke({"user_id": args.user, "question": args.question}, config)
    while "__interrupt__" in state:
        ticket = state["__interrupt__"][0].value["ticket"]
        print("\nTicket en attente de validation :\n" + json.dumps(ticket, ensure_ascii=False, indent=2))
        approver = input("Validateur (id, ou vide pour annuler) : ").strip()
        if not approver:
            resume = {"decision": "cancel"}
        else:
            decision = "approve" if input("Approuver ? [o/n] ").strip().lower() == "o" else "reject"
            resume = {"approver": approver, "decision": decision, "seen_hash": ticket["content_hash"]}
        state = await graph.ainvoke(Command(resume=resume), config)
        if state.get("approval", {}).get("error"):
            print("Refusé par le serveur :", state["approval"]["error"])
    print("\n" + state["answer"]["answer"])
    for c in state["answer"]["citations"]:
        print(f"  [{c['source_id']}] « {c['quote']} »")
    print("\nÉtapes :")
    for t in state["trace"]:
        print(" ", json.dumps(t, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
