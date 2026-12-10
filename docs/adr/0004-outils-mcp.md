# ADR 0004 - Trois serveurs d'outils MCP (FastMCP)

Statut : accepté (jalon, étape 6a) · Date : 2026-12-10

## Contexte

La baseline s'abstient à tort sur 6 questions sur 20 : toutes demandent l'état réel du parc
(serveurs, versions, vulnérabilités, alertes, tickets), qui vit dans SQLite et pas dans les documents.
Le sujet impose 3 familles d'outils, exposées en MCP ou en function calling. FastMCP a été validé au cadrage.

## Décision

Trois serveurs FastMCP, un par famille, chacun avec un rôle clair :

| Serveur | Famille | Outils | Écrit ? |
| --- | --- | --- | --- |
| `knowledge` | documents | `search_docs` | non |
| `live_data` | état du parc | `get_asset`, `find_affected_assets`, `list_vulnerabilities`, `list_alerts` | non |
| `actions` | tickets | `draft_ticket`, `submit_ticket`, `list_tickets`, `approve_ticket` (humain seulement) | oui |

Garde-fous appliqués **dans les serveurs**, pas seulement dans les prompts :

1. **Identité hors du modèle.** `user_id` est injecté par le graphe depuis la session ; le LLM ne le voit pas et ne peut pas le choisir.
2. **Périmètres filtrés en SQL.** Le SOC et l'admin voient tout le parc, l'équipe infra seulement ses serveurs, le lecteur rien.
3. **Validation humaine obligatoire.** L'agent peut rédiger et soumettre un ticket, jamais l'approuver : `approve_ticket` porte le tag `human_only` et n'est appelé que par l'interface.
4. **Règle des quatre yeux** vérifiée deux fois : dans le code et par un `CHECK` SQLite.
5. **On valide ce qu'on a lu.** Le validateur renvoie l'empreinte (`content_hash`) du ticket affiché ; si le contenu a changé, refus.
6. **Données non fiables marquées.** Les logs bruts sortent sous `raw_log_untrusted`, avec `injection_suspected` (motifs simples et explicables). C'est un signal pour le vérificateur, pas une protection suffisante seule.
7. **Audit.** Chaque action et chaque refus laisse une ligne dans `audit_log` (conservation 90 jours, cf. fiche).

## Alternatives écartées

- **Function calling direct** (fonctions Python passées au LLM) : plus simple, mais pas de frontière nette entre le modèle et les données, et pas de réutilisation par d'autres clients.
- **Un seul serveur MCP** : moins de code, mais mélange lecture et écriture ; séparer permet de donner au récupérateur uniquement des outils en lecture.
- **Exécution de code avec MCP (« code mode »)** : écarté au cadrage, appels d'outils directs conservés.

## Conséquences

- Tests : `tests/test_mcp_servers.py` passe par un vrai client MCP (transport en mémoire) sur une base fraîche.
- Au jalon, le graphe appelle les serveurs en mémoire, dans le même processus. Chaque serveur peut aussi tourner seul en HTTP (`python -m mcp_servers.<nom>.server`, ports 8101 à 8103).
