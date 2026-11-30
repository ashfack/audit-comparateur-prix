# Modèle de données source

Analyse intégrale du fichier `grocery_audit_master_2026-11-29_v3.json` le
**30 novembre 2026**, version `3.3_STRICT_AUDIT_MASTER`, avant normalisation
par l’application. Le fichier personnel n’est pas recopié dans le dépôt.

| Ensemble | Effectif observé |
|---|---:|
| Base et récapitulatif | 1 chacun |
| Produits | 128 |
| Règles d’alias | 23, contenant 44 libellés |
| Tickets | 20 |
| Lignes | 143, dont 142 actives et 1 annulée |

Empreinte SHA-256 du fichier analysé :
`c7da7ed1ccec6821a7a195ddbcc632dab228aedeb730ac5b38332bec5eaddb4f`.
Les observations portent sur cet instantané, pas sur tous les fichiers futurs.

## Relations

```mermaid
classDiagram
    Master "1" *-- "1" SummaryStats : summary_stats
    Master "1" *-- "0..*" Product : products_catalog
    Master "1" *-- "0..*" AliasMapping : alias_mappings
    Master "1" *-- "0..*" Ticket : tickets_history
    Ticket "1" *-- "0..*" TicketLine : items
    TicketLine "0..*" --> "1" Product : canonical_id
    AliasMapping "0..1" --> "1" Product : canonical_id
```

Les produits et alias sont des **dictionnaires indexés par `canonical_id`**.
Les tickets et leurs lignes sont des tableaux. Les cardinalités autorisent
les collections vides ; cet instantané contient de 1 à 21 lignes par ticket.

Toutes les références produit des lignes et alias sont valides. Les clés des
dictionnaires correspondent au `canonical_id` de leur objet. Les 128 produits
sont référencés en comptant la ligne annulée. Les identifiants de ticket sont
uniques et les numéros de ligne sont uniques à l’intérieur de chaque ticket.
Ces relations ont été vérifiées sur le fichier ; le schéma ne les impose pas.

`group_id` est un attribut : aucune collection de groupes séparée n’existe.
Chaque alias répète les huit champs du produit, avec les mêmes valeurs que
le catalogue dans cet instantané.

## Convention de nommage des produits

Les identifiants du catalogue sont descriptifs, en **majuscules ASCII**, sans
accents ni espaces, avec des mots séparés par `_` (128 produits sur 128).
La clé du dictionnaire et le champ `canonical_id` portent le même identifiant ;
les lignes de ticket et les alias réutilisent exactement cette valeur.

La construction courante observée est :

```text
PRODUIT_VARIANTE_[MARQUE]_[CONDITIONNEMENT]_GAMME
```

Les éléments entre crochets sont facultatifs et les frontières ne sont pas
strictes : certains produits n’ont ni marque ni conditionnement dans leur ID.
La gamme correspond au champ `tier` en suffixe sur 124 produits sur 128.
Exemples du fichier source :

| Identifiant | Informations portées |
|---|---|
| `LAIT_DEMI_ECREME_VIVA_8X1L_NATIONAL` | Produit, variante, marque, pack, gamme |
| `EAU_PLATE_CRISTALINE_6X1_5L_NATIONAL` | Pack de 6 × 1,5 L ; décimale écrite avec `_` |
| `CAROTTE_VRAC_KG_UNBRANDED` | Produit en vrac vendu au kilo |
| `CAROTTE_SACHET_2KG_UNBRANDED` | Même famille, conditionnement distinct |

Les quantités utilisent notamment `8X1L`, `500G`, `250ML`, `X6` ou `KG`.
Le `group_id` désigne une famille plus large (`CAROTTE` pour les deux derniers
exemples) ; il n’est pas nécessairement un préfixe exact du `canonical_id`.
Le `canonical_name` reste le libellé lisible avec accents, espaces et ponctuation.

Il existe quatre exceptions au suffixe de gamme :
`PAIN_CHOCOLAT_BEURRE_BOULANGERIE`, `BAGUETTE_LOT_4_BOULANGERIE`,
`BOUCHERIE_NP_UNSPECIFIED` et `COUPON_REMISE_CAISSE` (tous de gamme `UNBRANDED`).
Cette convention ne permet donc pas de reconstruire tous les attributs en
analysant l’identifiant : les champs explicites restent la référence.
Le schéma ne contraint pas cette construction descriptive.

La démo applique la convention avec `LAIT_DEMI_ECREME_6X1L_MDD`,
`POMME_VRAC_KG_UNBRANDED` et `PAIN_PIECE_ARTISANAL`. Le caractère fictif des
données est indiqué dans la documentation et les enseignes, sans préfixer les
identifiants par `DEMO_`.

## Dictionnaire des champs

Chaque champ décrit est présent dans **100 % des objets de son ensemble**.
Cela ne suffit pas à le rendre obligatoire dans toute source future.
Seul `normalized_unit_price_ttc` contient un `null` explicite : 1 ligne sur 143.
Le type `number` accepte les entiers et décimaux JSON.

### Base

| Champ | Type | Signification |
|---|---|---|
| `schema_version` | string | Version du format source. |
| `generated_at` | string | Horodatage de génération de la base. |
| `summary_stats` | SummaryStats | Récapitulatif déclaré. |
| `products_catalog` | object | Dictionnaire de produits indexé par canonical_id ; les identifiants sont des clés dynamiques. |
| `alias_mappings` | object | Dictionnaire des règles d’alias ; les clés sont des canonical_id dans le fichier observé. |
| `tickets_history` | array de Ticket | Historique des tickets. |

### Récapitulatif — `summary_stats`

| Champ | Type | Signification |
|---|---|---|
| `total_tickets` | integer | Nombre déclaré de tickets. |
| `validated_tickets` | integer | Nombre déclaré de tickets validés. |
| `total_ttc_before_discounts_eur` | number | Somme déclarée des bruts, en euros. |
| `total_discounts_ttc_eur` | number | Somme déclarée des déductions, en euros. |
| `total_ttc_paid_eur` | number | Somme déclarée des nets payés, en euros. |
| `total_loyalty_cashback_ttc_eur` | number | Somme déclarée de la fidélité acquise, en euros. |

### Produit — `products_catalog.*`

| Champ | Type | Signification |
|---|---|---|
| `canonical_id` | string | Identifiant canonique ; identique à la clé du dictionnaire dans ce fichier. |
| `group_id` | string | Famille fonctionnelle de produits ; aucun objet groupe séparé dans la base. |
| `canonical_name` | string | Nom lisible du produit canonique. |
| `category` | string | Catégorie ou rayon du produit. |
| `tier` | string | Gamme du produit. Valeurs observées : NATIONAL, MDD, ARTISANAL, UNBRANDED. |
| `default_unit` | string | Unité de référence du produit. Valeurs observées : kg, L, u. |
| `unit_volume_or_weight` | number | Contenance ou nombre d’unités par quantité achetée ; nombre JSON, entier ou décimal. |
| `standard_measure` | string | Mesure standard ; identique à default_unit dans tous les produits observés. |

### Alias — `alias_mappings.*`

Contient aussi les huit champs du produit décrits ci-dessus.

| Champ | Type | Signification |
|---|---|---|
| `reason` | string | Motif du regroupement des libellés de caisse. |
| `raw_aliases` | array de string | Libellés bruts reconnus pour ce produit ; liste de chaînes. |

### Ticket — `tickets_history[]`

| Champ | Type | Signification |
|---|---|---|
| `ticket_id` | integer | Identifiant du ticket dans ce fichier ; unique parmi les tickets observés. |
| `enseigne` | string | Enseigne du ticket. |
| `ville` | string | Ville du magasin. |
| `date` | string | Date d’achat au format AAAA-MM-JJ. |
| `total_ttc_before_discounts` | number | Brut déclaré du ticket, pouvant inclure des lignes annulées. |
| `total_discounts_ttc` | number | Déductions déclarées du ticket, pouvant inclure des annulations. |
| `total_ttc_paid` | number | Net TTC déclaré comme payé. |
| `status` | string | Statut du ticket. Seule la valeur VALIDATED est observée ; ce n’est pas une enum exhaustive. |
| `items` | array de TicketLine | Lignes du ticket, actives ou annulées. |

### Ligne — `tickets_history[].items[]`

| Champ | Type | Signification |
|---|---|---|
| `line_number` | integer | Numéro de ligne dans le ticket ; unique à l’intérieur du ticket observé. |
| `raw_label` | string | Libellé brut de caisse. |
| `canonical_id` | string | Référence à products_catalog[canonical_id]. |
| `qty` | number | Quantité achetée exprimée en articles/packs ou en poids selon le produit. |
| `weight_or_volume` | number | Quantité totale normalisée de la ligne dans unit_measure ; pas la taille d’un seul pack. |
| `unit_measure` | string | Unité de la quantité totale. Valeurs observées : kg, L, u. |
| `unit_price_ttc_before_discount` | number | Prix TTC avant remise applicable à la quantité achetée. |
| `discount_amount_ttc` | number | Déduction TTC portée par la ligne ; peut représenter une annulation. |
| `line_total_ttc_after_discount` | number | Montant net TTC de la ligne ; un montant négatif est observé. |
| `loyalty_cashback_amount_ttc` | number | Fidélité acquise sur la ligne, distincte du net payé. |
| `is_voided` | boolean | Indique une ligne annulée. |
| `normalized_unit_price_ttc` | number ou null | Prix net par kg, litre ou unité. 142 nombres et un null, sur la ligne annulée ; le lien annulation/null n’est pas imposé comme règle universelle. |

## Particularités observées

- Unités des lignes : `kg` (86), `L` (22), `u` (35).
- Gammes des produits : `NATIONAL` (72), `MDD` (18), `UNBRANDED` (28), `ARTISANAL` (10).
- Les 20 tickets portent le statut `VALIDATED`.
- `default_unit` et `standard_measure` sont égaux sur les 128 produits.
- Un montant net de ligne et un prix normalisé sont négatifs : les montants
  ne sont pas contraints à être positifs dans le schéma.
- Le seul prix normalisé nul appartient à la ligne annulée. Ce cas unique
  ne suffit pas à imposer une équivalence entre annulation et prix nul.

Les unités, gammes et statuts sont des valeurs observées, pas des listes
fermées déduites d’un unique fichier.

`weight_or_volume` est la quantité totale de la ligne dans `unit_measure`.
`unit_volume_or_weight` est le facteur du produit ; ils ne sont pas
interchangeables. La fidélité est distincte des remises et du net payé.

## Passage au modèle de l’application

L’adaptateur `src/grocery_audit/data.py` conserve les champs source et ajoute
les champs utilisés par les calculs et les vues :

| Source | Représentation interne |
|---|---|
| Dictionnaire `products_catalog` | Liste de produits |
| Dictionnaire `alias_mappings` | Liste avec `mapping_id` |
| `ticket_id` entier | Chaîne |
| `enseigne`, `ville` | `store_brand`, `store_city` |
| `line_number` entier | `line_no` converti en chaîne |
| `weight_or_volume`, `unit_measure` | `norm_qty`, `unit` ; `u` devient `unit` |
| Montants source des lignes | `gross_amount`, `discount_amount`, `net_amount`, `loyalty_amount` |
| Référence produit des lignes | Enrichissement du nom, de la catégorie et de la gamme |

Les totaux des tickets sont normalisés. La fidélité au niveau ticket, absente
dans ce fichier, est calculée depuis les lignes actives. Les alias sont affichés
pour traçabilité ; ils ne réinterprètent pas les libellés des lignes.
La comparaison regroupe par `canonical_id` et unité, pas par `group_id`.

`generated_at` et `summary_stats.validated_tickets` sont conservés sans contrôle
spécifique ; les autres totaux du récapitulatif participent aux rapprochements.
Des champs pris en charge par le code, comme `brand`, `notes`, `description` ou
un total de fidélité au niveau ticket, ne figurent pas dans cet instantané.

## Exemple complet

Le fichier [demo.json](demo.json) contient uniquement des données fictives :
**3 tickets de 3 lignes**, 3 produits et 2 règles d’alias. Tous les champs du
modèle source y figurent, avec les unités `L`, `kg` et `u`, un pack acheté en
plusieurs exemplaires, des remises, de la fidélité et une ligne annulée dont
le prix normalisé est `null`.

Les totaux incluent le brut et la déduction de la ligne annulée, comme le
permet le contrat. Le diagnostic signale donc `VOIDED_INCLUDED` à titre
informatif ; aucun écart monétaire inexpliqué n’est attendu.
Ce fichier sert à lire et comprendre le format ; l’application continue de
charger ses données depuis Google Apps Script.

## Références et validation

- [Schéma JSON](grocery-audit.schema.json) : profil source en JSON Schema Draft
  2020-12. Les `required` reflètent les présences observées ; les propriétés
  supplémentaires restent autorisées. Ce schéma documentaire n’est pas branché
  sur le chargement et ne couvre pas toutes les variantes acceptées par l’adaptateur.
- [Contrat et règles de calcul](data-contract.md) : comportement de l’application,
  contrôles et conventions d’annulation, distincts de la structure observée.

Pour vérifier un fichier depuis la racine du dépôt, avec `jsonschema` installé
dans l’environnement d’analyse :

```bash
python - /chemin/vers/master.json <<'PYTHON'
import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

schema = json.loads(Path("docs/grocery-audit.schema.json").read_text())
source = json.loads(Path(sys.argv[1]).read_text())
Draft202012Validator.check_schema(schema)
Draft202012Validator(schema, format_checker=FormatChecker()).validate(source)
print("Structure conforme au profil source")
PYTHON
```

Cette validation ne contrôle pas les sommes, l’unicité des identifiants ni
l’intégrité des références. Le diagnostic `python -m grocery_audit` reste
l’outil de contrôle métier de l’application.
