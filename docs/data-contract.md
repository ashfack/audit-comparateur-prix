# Contrat et règles de calcul v4

## Version et source

L’application 2.1.0 accepte exclusivement `schema_version = "4.0_GROCERY_AUDIT"`.
La v3 ou toute autre version déclenche une erreur explicite. Le
[modèle de données](data-model.md) décrit les entités ; le
[schéma JSON](grocery-audit.schema.json) formalise la structure du master complet.

Google Apps Script reste l’unique source de l’interface. Sa réponse contient
la base à la racine, sans enveloppe `data`. Un champ racine `error` indique un
échec. `_fetch_log` peut ajouter des métadonnées de lecture.
Les montants et prix sont implicitement en euros TTC.

## Normalisation et contrôles

Les noms v4 sont utilisés de bout en bout, sans table de correspondance v3.
Après lecture, les données et les résultats de consultation sont des objets
typés, définis dans `src/grocery_audit/models.py`.
`receipts` doit être un tableau ; chaque ticket contient un tableau `items`.
`products` et `product_aliases` sont des dictionnaires, pas des listes.
Leurs clés doivent correspondre à `canonical_id` et leurs identifiants être uniques.
Les `receipt_id`, obligatoires, sont comparés après conversion en chaîne ;
les `line_number` sont uniques dans leur ticket, avec position comme repli si absents.
`purchase_date` doit être une date réelle au format AAAA-MM-JJ.

Les nombres JSON sont préférés. L’adaptateur accepte aussi des chaînes décimales
simples, sans transformer un montant invalide en zéro. `is_voided` est un
booléen ; les chaînes exactes true/false sont aussi reconnues, et l’absence vaut
faux. Il s’agit de tolérances de lecture, pas d’une prise en charge du format v3.
Les valeurs monétaires négatives sont conservées.

Une référence produit manquante sur une ligne ou un alias déclenche une alerte.
Une ligne reste consultable si ses propres champs permettent de l’interpréter.
Les alias servent à la traçabilité, pas à réaffecter automatiquement des achats.
Leurs métadonnées produit sont lues dans products, sans duplication dans la base.
Les gammes, catégories et noms des lignes sont enrichis depuis le catalogue.

## Quantités et prix

`quantity` est la quantité achetée, en packs/articles ou en poids pour le vrac.
`quantity_per_item` est le facteur du produit. `total_quantity` est la quantité
**totale de la ligne** dans `unit`, qui vaut kg, L ou unit. Les anciennes valeurs
source `u`, g ou mL ne sont pas converties implicitement.
Ces quantités doivent être strictement positives.

Exemple : deux packs de six bouteilles de 1 L donnent quantity = 2,
quantity_per_item = 6, total_quantity = 12 et unit = L.
Si la quantité totale manque, l’adaptateur utilise quantity × facteur du
catalogue, ou quantity sans facteur. Une quantité totale explicite est prioritaire.

`gross_price_per_item` multiplie quantity ; ce n’est pas nécessairement un prix
par kg/L/unité. Le brut explicite de la ligne est prioritaire sur ce calcul.
`net_price_per_unit` est le prix net par quantité normalisée. Il conserve sa
précision ; un écart supérieur à 0,001 avec net_amount / total_quantity est
signalé sur une ligne active. S’il manque ou vaut null sur une ligne active,
il est calculé. Un prix null sur une ligne annulée reste null.

## Montants et rapprochements

Les quatre champs partagés par les lignes et tickets sont gross_amount,
discount_amount, net_amount et loyalty_amount. Ils représentent respectivement
le brut, les déductions, le net payé et la fidélité acquise.

Les sommes monétaires utilisent des centimes entiers avec arrondi HALF_UP.
Les prix comparés sont arrondis à trois décimales selon le comportement binaire
historique de JavaScript, notamment 4,7375 → 4,737.

- Brut de ligne : explicite, sinon gross_price_per_item × quantity, sinon net + déduction.
- Net de ligne : explicite, sinon brut − déduction.
- Déduction et fidélité absentes sur une ligne : zéro.
- Montants de ticket absents, dont fidélité : somme des lignes actives.
- summary : non utilisé pour les indicateurs, calculés depuis les tickets.
- Les écarts monétaires strictement supérieurs à un centime sont signalés.

La normalisation ne réécrit pas les montants explicites pour masquer un écart.
Les totaux du summary sont un récapitulatif ; ils ne pilotent pas les calculs des vues.

## Annulations et indicateurs

Les lignes annulées restent visibles dans les tickets. Elles sont exclues des
observations de prix et des graphiques par catégorie/gamme.

Les filtres d’enseigne et de mois sélectionnent des tickets entiers ; leurs
indicateurs utilisent les montants déclarés, qui peuvent inclure des annulations
dans le brut et les déductions. Les filtres de catégorie et de gamme recalculent
les indicateurs depuis les lignes actives retenues. La base est indiquée à l’écran.

Si l’écart entre le ticket et ses lignes actives est expliqué par ses lignes
annulées, aucune alerte n’est affichée. Sinon, une alerte est émise. La démo contient ce cas : pain annulé, brut et déduction de 2 €, net nul.
Les annulations ne sont pas présentées comme des économies commerciales.
La fidélité acquise est un avantage futur, distinct du net réellement payé.

## Comparaison des prix

Le regroupement utilise canonical_id et unit. group_id facilite l’affichage
et la recherche, sans fusionner des produits. Les observations sont des lignes
d’achat historiques, pas des prix actuels. Deux promotions différentes sur un
même produit dans un ticket restent deux observations.

- Net : net_price_per_unit fourni ou calculé.
- Brut : gross_amount / total_quantity.
- Après fidélité : max(0, net_amount − loyalty_amount) / total_quantity.
- Écart : (prix max − prix min) / prix min × 100 ; zéro si le minimum est nul ou négatif.
- Plusieurs achats : plusieurs lignes, même dans une seule enseigne ou un ticket.
