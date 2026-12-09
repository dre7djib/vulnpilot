# ADR 0003 - LLM via l'API OpenAI : GPT-5.6 Luna et Terra

- Date : 2026-12-09
- Statut : accepté

## Contexte
Le Mac de développement a 8 Go de RAM : un LLM local assez bon pour l'appel d'outils et les citations n'y tient pas. Budget LLM : plafond volontaire de 50 €. La fiche (annexe A) prévoyait déjà GPT-5.6 Luna et Terra.

## Décision
- `gpt-5.6-luna` (0,20 $ en entrée, 1,20 $ en sortie par million de tokens) : superviseur, récupérateur, vérificateur et baseline.
- `gpt-5.6-terra` (2,00 $ / 12,00 $) : agent métier seulement, là où la synthèse multi-étapes demande plus de raisonnement.
- Toujours appeler un nom de modèle explicite : l'alias `gpt-5.6` pointe vers Sol, facturé 5 $ / 30 $.
- Le juge LLM de l'évaluation sera d'une autre famille que GPT (choix à l'étape d'évaluation).

## Conséquences
- Coût estimé : baseline sur 25 cas ≈ 0,05 $ ; benchmark final (80 cas × 3 versions, chemin multi-étapes) ≈ 11 $, dominé par Terra. Marge large sous 50 €.
- Les données envoyées à l'API sont fictives ou publiques ; IP et comptes masqués avant envoi (fiche, section confidentialité).
- Dépendance à un fournisseur : l'appel LLM passe par une seule fonction, pour pouvoir comparer d'autres modèles au benchmark.

Prix vérifiés le 9 décembre 2026 : https://developers.openai.com/api/docs/models/gpt-5.6-luna.md et https://www.cloudzero.com/blog/gpt-5-6-pricing
