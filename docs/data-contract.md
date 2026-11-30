# Contrat et règles de calcul

La structure du fichier source est décrite dans le [modèle de données](data-model.md).
Ce document précise son adaptation et les règles de calcul de l’application.

## Deux versions différentes

- `APP_VERSION` identifie la version de l’application Streamlit.
- `schema_version` identifie le contrat du JSON. Cette livraison accepte
  `3.3_STRICT_AUDIT_MASTER`. Une autre version doit être examinée et prise en charge
  explicitement dans l’adaptateur et ses tests, pas simplement renommée dans le JSON.

## Source et modèle interne

Le chargement attend la base directement à la racine de la réponse HTTP, sans
emballage `data` supplémentaire. Un champ racine `error` est traité comme un échec.

| Champ | Règle |
|---|---|
| `tickets_history` | Tableau obligatoire, éventuellement vide |
| `ticket_id` | Identifiant obligatoire, unique après conversion en chaîne |
| `date` | Date réelle au format `AAAA-MM-JJ` |
| `items` | Tableau obligatoire pour chaque ticket |
| `canonical_id` | Obligatoire pour chaque ligne ; évite de regrouper des produits inconnus |
| `line_number` / `line_no` | Unique dans un ticket ; position de la ligne si absent |
| `is_voided` | Booléen ; les chaînes exactes `true`/`false` sont aussi reconnues ; absent = faux |
| `products_catalog` | Objet indexé par ID ou tableau ; sert à enrichir les lignes |
| `alias_mappings` | Objet ou tableau ; traçabilité affichée, pas moteur d’identification automatique |

Les nombres JSON sont préférés. Les chaînes décimales simples avec point ou virgule
sont acceptées. Les montants mal formés ne deviennent jamais silencieusement zéro.
Un produit absent du catalogue est signalé mais la ligne reste consultable si ses
propres champs permettent de l’interpréter.

L’adaptateur conserve les champs de la source et ajoute un format interne stable.
Les vues ne doivent pas gérer elles-mêmes les noms alternatifs ci-dessous.

| Source | Champ interne |
|---|---|
| `store_brand` / `enseigne` | `store_brand` |
| `store_city` / `ville` | `store_city` |
| `line_no` / `line_number` | `line_no` |
| `norm_qty` / `weight_or_volume` | `norm_qty` |
| `unit` / `unit_measure` | `unit` |
| `gross_amount` / `line_total_ttc_before_discount` | `gross_amount` |
| `discount_amount` / `discount_amount_ttc` | `discount_amount` |
| `net_amount` / `line_total_ttc_after_discount` | `net_amount` |
| `loyalty_amount` / `loyalty_cashback_amount_ttc` | `loyalty_amount` |
| `gross_total` / `total_ttc_before_discounts` | `gross_total` du ticket |
| `discount_total` / `total_discounts_ttc` | `discount_total` du ticket |
| `net_paid` / `total_ttc_paid` | `net_paid` du ticket |
| `loyalty_cashback` / `total_loyalty_cashback_ttc` | `loyalty_cashback` du ticket |

## Quantités et unités

`norm_qty` ou `weight_or_volume` représente la quantité **totale de la ligne**.
Exemple : quatre packs de huit bouteilles de 1 L donnent `qty = 4` et
`weight_or_volume = 32`, unité `L`. Le prix normalisé net est donc `net / 32`.

Si cette quantité totale est absente, elle est déduite de `qty × facteur catalogue`.
Sans facteur catalogue, `qty` sert de quantité normalisée. Les quantités doivent
être strictement positives. Les unités internes autorisées sont `kg`, `L`, `unit`.
`u` et `unit` deviennent toutes deux `unit`. Les grammes et millilitres ne sont pas
convertis implicitement : une adaptation explicite est nécessaire pour les accepter.

## Montants et rapprochements

Les sommes monétaires utilisent des centimes entiers. Les prix normalisés conservent
leur précision propre, puis sont arrondis à trois décimales dans le comparateur.
Cet arrondi utilise la valeur flottante binaire exacte afin de conserver le résultat
de `toFixed(3)` en JavaScript (par exemple 4,7375 → 4,737).

- Brut de ligne : valeur explicite, sinon prix brut × quantité achetée, sinon net + remise.
- Net de ligne : valeur explicite, sinon brut − remise.
- Remise et fidélité absentes : zéro.
- Totaux du ticket absents : somme des lignes actives.
- Prix normalisé absent : net de ligne / quantité totale.
- Un prix normalisé fourni reste affiché ; un écart supérieur à 0,001 avec le calcul est signalé.
- Les rapprochements monétaires signalent les écarts supérieurs à un centime.

Les contrôles ne corrigent pas arbitrairement les montants fournis par la source.

## Annulations et base des KPI

Une ligne `is_voided = true` reste visible dans le détail, mais est exclue des
observations du comparateur et des graphiques par catégorie ou gamme.

Les **filtres d’enseigne et de mois sélectionnent des tickets entiers** : leurs
KPI conservent les totaux déclarés. Les filtres de catégorie ou de gamme sélectionnent
des lignes : les KPI sont alors recalculés à partir des lignes actives retenues.
La base utilisée est indiquée au-dessus des écrans.

Exemple du ticket 7 de la base fournie pour validation : une mangue annulée à
3,49 € apparaît pour 3,49 € dans le brut et dans les déductions, avec un net nul.
La source déclare 28,51 € de brut et 5,12 € de déductions ; les lignes actives font
25,02 € et 1,63 €. Les deux bases donnent **23,39 € de net**.
Le contrôle `VOIDED_INCLUDED` explique cet écart comme une information. Les écarts
non expliqués par les annulations déclenchent une alerte de rapprochement.

L’interface utilise « Déductions déclarées », car la source peut compter les
annulations dans ses remises. Le coût après fidélité est `net payé − fidélité acquise` :
il suppose que les avantages futurs seront effectivement utilisés. Les formules
sont conservées ; les libellés sont explicités dans la version Streamlit.

## Comparaison des prix

Le regroupement utilise `canonical_id` et l’unité normalisée. `group_id` sert à
l’affichage et à la recherche ; il ne fusionne pas des produits différents.
Les observations sont des **lignes d’achat historiques**, pas des prix actuels.

- Net : prix normalisé net fourni ou calculé.
- Brut : brut de ligne / quantité normalisée.
- Après fidélité : max(0, net − fidélité acquise) / quantité normalisée.
- Écart : `(prix max − prix min) / prix min × 100` ; zéro si le minimum est nul.
- « Plusieurs achats » : plusieurs lignes, y compris dans une seule enseigne ou un même ticket.

Une promotion portée sur un seul des deux paquets identiques produit donc deux
observations différentes. La moyenne de panier et la comparaison limitée à plusieurs
enseignes sont des évolutions métier séparées, non introduites dans cette livraison.
