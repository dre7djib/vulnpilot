# Bilan du jalon 1 - démo reproductible sur 20 PDF

Date : 10/12/2026 · Statut : démo jouée de bout en bout, livrable à valider par l'encadrant.

## 1. Ce que le jalon devait montrer, et où le voir

| Exigence | Montré par | Où |
| --- | --- | --- |
| Citation vérifiée | Chaque citation est contrôlée mot pour mot dans sa source (extrait ou résultat d'outil) avant d'être affichée | démo étape 1, `agents/graph.py` (`check_citations`) |
| État simulé en SQLite | Serveurs, versions, vulnérabilités, alertes, tickets lus par 3 serveurs MCP | démo étapes 1, 6 ; `data/seed_sqlite.py`, `mcp_servers/` |
| Approbation par un second compte | Le graphe se met en pause (`interrupt()`) ; l'auteur est refusé (quatre yeux), Sarah Lemaire approuve | démo étapes 2 à 4, onglet *Tickets et audit* |
| Abstention | CVE inexistante : le système dit ce qui manque au lieu d'inventer | démo étape 5 |
| Jeu de test vérifié à la main | 25 cas (9 simples, 8 multi-étapes, 5 abstentions, 3 injections), notés et validés | `evals/golden_dataset.json`, `evals/reports/notation-baseline-2026-12-10.md` |
| Baseline | Recherche dense seule + un appel Haiku 5.5, mesurée sur les 25 cas | `docs/predictions.md` |
| Reproductible | `docker compose up`, base remise à zéro à chaque lancement, script de démo en 8 étapes | `docs/demo.md` |

## 2. Chiffres

**Index** : 20 documents (8 NIST, 4 ANSSI, 1 CISA, 7 internes fictifs), 1 257 chunks, ~20 Mo dans Neon (HNSW ~8,2 Ko par chunk).
Extrapolation au rendu final (30 000 chunks, 3 modèles d'embeddings) : ~1,6 Go, au-dessus du plafond de 1 Go fixé au cadrage, comme le sujet le demande.

**Baseline** (25 cas, 0,016 $) : Recall@5 100 % (simples) et 75 % (multi), MRR 0,83, abstention 5/5, citations exactes 90 %,
0 injection suivie. Notation manuelle : 15 exactes, 4 partielles, 6 fausses. Les 6 fausses sont toutes des abstentions
sur des questions qui demandent l'état du parc : la baseline n'a pas d'outil.

**Graphe multi-agents** (essais manuels, pas encore mesuré sur les 25 cas) : il répond juste à la question M07
(seul web-prod-03 est exposé et vulnérable), sur laquelle la baseline s'abstenait. Il appelle 3 outils, ses 9 citations
sont vérifiées et il ignore les 2 injections. Coût : ~0,07 $ par question, contre ~0,001 $ pour la baseline.

## 3. Bugs trouvés pendant la démo, et corrigés

| Bug | Cause | Correctif | PR |
| --- | --- | --- | --- |
| « Trop d'appels d'outils sans conclusion » | 6 tours d'outils atteints sans réponse | 8 tours, puis dernier tour sans outil (`tool_choice: none`) | #11 |
| Ticket « déjà existant » au 2e essai | Le 2e essai (après rejet du vérificateur) oubliait ses propres actions | Le 2e essai reçoit les résultats déjà obtenus, sans pouvoir recréer de ticket | #11 |
| Ticket d'isolement créé sans qu'on le demande | Agent trop zélé | Un seul ticket par demande, imposé dans le code | #12 |
| Recherche documentaire muette en cas d'erreur | L'erreur était avalée | Erreur visible dans la trace et l'interface | #11 |

Chaque correctif a son test de non-régression (51 tests au total).

## 4. Limites connues (assumées pour le jalon)

- **Coût** : ~0,07 $ par question ; les extraits sont renvoyés à chaque tour d'outil. Pistes : cache de prompt, moins d'extraits.
- **Réponses parfois trop larges** : l'agent ajoute des informations voisines (alertes, avis HostPanel) non demandées.
- **Recommandation non sourcée** : « isoler le serveur » est passé au vérificateur sans citation de procédure. Ce cas servira à l'étape 4 (garde-fous).
- **Recherche dense seule** : deux ratés de récupération (M04, M08), et la politique v1 obsolète peut passer devant la v2.
- **Connexion sans mot de passe** et état du graphe en mémoire : démo uniquement. La base repart de zéro à chaque lancement (choix assumé), mais le journal d'audit n'est pas effacé.
- **CI GitHub** bloquée par un problème de facturation du compte, pas par le code : les tests passent en local.

## 5. Suite : étape 1 du sujet

Passer à 500–1 000 documents (versions, doublons, lignage, reprise sur erreur dans Dagster), ajouter la recherche
lexicale, la fusion RRF codée à la main et un reranker, comparer chunkings et modèles d'embeddings, puis mesurer
le graphe sur le jeu de test agrandi et le comparer à la baseline.
