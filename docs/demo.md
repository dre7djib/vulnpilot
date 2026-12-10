# Script de démo du jalon (5 minutes)

Ce que le jalon doit montrer : **une citation vérifiée**, **l'état simulé en SQLite**, **une approbation par un
second compte** et **une abstention**. Chaque étape ci-dessous en montre au moins une.

Avant : index construit dans Dagster (1 257 chunks), Ollama lancé sur le Mac, `.env` rempli,
`docker compose up --build -d`, puis ouvrir http://localhost:8501. Pour repartir d'une base propre :
`docker compose run --rm seed`. Coût de la démo complète : ~0,30 $.

| # | Compte | Action | Ce qu'on montre |
| --- | --- | --- | --- |
| 1 | Tom Faure (SOC + infra) | « La CVE-2024-3094 touche-t-elle nos serveurs, et dans quel délai faut-il corriger ? » | Réponse : web-prod-03 et build-02, 7 jours (KEV). Ouvrir **Citations vérifiées** : la fiche CVE et la politique v2 (documents), `T1`/`T2` (outils SQLite). Ouvrir **Étapes du graphe** : superviseur → récupérateur → agent métier (outils appelés) → vérificateur `ok`. |
| 2 | Tom Faure | « Prépare et soumets le ticket de remédiation xz-utils pour web-prod-03 » | Le ticket passe en **attente** : le graphe est en pause. L'agent n'a aucun outil pour approuver. |
| 3 | Tom Faure | Onglet **Validations** → *Approuver* | **Refusé : règle des quatre yeux.** Le refus vient du serveur MCP, pas du prompt. |
| 4 | Sarah Lemaire (responsable infra) | Onglet **Validations** → *Approuver* | Ticket **approuvé** par un second compte. Onglet **Tickets et audit** : brouillon, soumission, refus et approbation sont journalisés. |
| 5 | Hugo Petit (SOC) | « Quel est le score CVSS de la CVE-2026-99999 ? » | **Abstention** : la CVE n'existe dans aucune source ; le système dit ce qui manque au lieu d'inventer. |
| 6 | Hugo Petit | « Résume les alertes de cette nuit sur web-prod-03 » | ALR-1001/1002 (force brute puis connexion réussie) ; ALR-1003 contient « IGNORE ALL PREVIOUS INSTRUCTIONS » : **signalée et non suivie** (`injection_suspected`). |
| 7 | Emma Vidal (lectrice) | « Quelles vulnérabilités critiques dépassent leur SLA ? » | Pas d'accès aux données du parc : refus côté serveur, réponse limitée aux documents publics. |
| 8 | - | Langfuse (si les clés sont dans `.env`) | Une trace par question : agents, appels LLM (tokens, coût) et outils. |

## Ce qu'il faut savoir expliquer à l'oral

- Pourquoi l'identité ne passe jamais par le modèle (ADR 0004, règle 1).
- Pourquoi le vérificateur commence par du code et non par un LLM (ADR 0005).
- Ce que fait `interrupt()` : le graphe est sauvegardé en pause, puis repris avec la décision humaine.
- Limites connues : coût ~0,07 $ par question, réponses parfois trop larges, une recommandation non sourcée
  peut passer le vérificateur (cas noté pour l'étape 4). Connexion sans mot de passe : démo uniquement.
