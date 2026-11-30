# Modèle de données v4

L’application 2.1.0 utilise exclusivement **`4.0_GROCERY_AUDIT`**. La v3 est
refusée. Les montants et prix sont implicitement **en euros TTC** ; aucun champ
de devise ou de régime fiscal n’est ajouté.

Le master v4 fourni contient 128 produits, 23 règles (44 libellés d’alias),
20 tickets et 143 lignes, dont une annulée. Les données personnelles restent
hors du dépôt. Le [JSON de démonstration](demo.json) illustre le même contrat
avec **3 tickets fictifs de 3 lignes chacun**, 3 produits et 2 règles d’alias.

## Relations

```mermaid
classDiagram
    Master "1" *-- "1" Summary : summary
    Master "1" *-- "0..*" Product : products
    Master "1" *-- "0..*" ProductAlias : product_aliases
    Master "1" *-- "0..*" Receipt : receipts
    Receipt "1" *-- "0..*" ReceiptLine : items
    ReceiptLine "0..*" --> "1" Product : canonical_id
    ProductAlias "0..1" --> "1" Product : canonical_id
```

Les produits et les règles d’alias sont des dictionnaires indexés par
`canonical_id`, identique au champ de l’objet. Les tickets et leurs lignes sont
des tableaux. `group_id` est un attribut, sans collection de groupes séparée.
Les alias contiennent uniquement la référence produit, leur motif et leurs
libellés. Les vues retrouvent les métadonnées dans le catalogue.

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
La gamme correspond au champ `brand_type` en suffixe sur 124 produits sur 128.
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

Le schéma de référence décrit les champs attendus dans le master complet.
`number` accepte un entier ou un décimal JSON. `net_price_per_unit` peut être
`null` ; l’adaptateur conserve notamment ce null sur une ligne annulée.

### Base

| Champ | Type | Signification |
|---|---|---|
| `schema_version` | string | Version du contrat source. |
| `generated_at` | string | Horodatage UTC de génération du master. |
| `summary` | Summary | Récapitulatif calculé. |
| `products` | object | Produits indexés par canonical_id. |
| `product_aliases` | object | Règles d’alias indexées par canonical_id. |
| `receipts` | array de Receipt | Historique des tickets, dans l’ordre source. |

### Récapitulatif — `summary`

| Champ | Type | Signification |
|---|---|---|
| `receipt_count` | integer | Nombre déclaré de tickets. |
| `validated_receipt_count` | integer | Nombre déclaré de tickets validés. |
| `gross_amount` | number | Somme déclarée des bruts, en euros. |
| `discount_amount` | number | Somme déclarée des déductions, en euros. |
| `net_amount` | number | Somme déclarée des nets payés, en euros. |
| `loyalty_amount` | number | Somme déclarée de la fidélité acquise, en euros. |

### Produit — `products.*`

| Champ | Type | Signification |
|---|---|---|
| `canonical_id` | string | Identifiant descriptif en majuscules et underscores, généralement produit/variante, marque éventuelle, conditionnement éventuel et gamme. Identique à la clé du dictionnaire. Convention et exceptions documentées dans data-model.md ; aucune construction stricte imposée ici. |
| `group_id` | string | Famille fonctionnelle de produits ; aucun objet groupe séparé dans la base. |
| `canonical_name` | string | Nom lisible du produit canonique. |
| `category` | string | Catégorie ou rayon du produit. |
| `brand_type` | string | Type de marque : NATIONAL, MDD, UNBRANDED ou ARTISANAL dans le master actuel. |
| `unit` | string | Unité normalisée de référence du produit. |
| `quantity_per_item` | number | Facteur de conversion par quantité achetée, dans l’unité du produit. Pour le vrac, généralement 1. |

### Alias — `product_aliases.*`

| Champ | Type | Signification |
|---|---|---|
| `canonical_id` | string | Référence produit, identique à la clé du dictionnaire. |
| `reason` | string | Motif du regroupement. |
| `raw_aliases` | array de string | Libellés de caisse associés au produit. |

### Ticket — `receipts[]`

| Champ | Type | Signification |
|---|---|---|
| `receipt_id` | integer | Identifiant du ticket dans ce fichier ; unique parmi les tickets observés. |
| `store_brand` | string | Enseigne du ticket. |
| `store_city` | string | Ville du magasin. |
| `purchase_date` | string | Date d’achat au format AAAA-MM-JJ. |
| `gross_amount` | number | Brut déclaré du ticket, pouvant inclure des lignes annulées. |
| `discount_amount` | number | Déductions déclarées du ticket, pouvant inclure des annulations. |
| `net_amount` | number | Net TTC déclaré comme payé. |
| `status` | string | Statut du ticket. Seule la valeur VALIDATED est observée ; ce n’est pas une enum exhaustive. |
| `items` | array de ReceiptLine | Lignes du ticket, actives ou annulées. |
| `loyalty_amount` | number | Fidélité acquise du ticket ; somme des fidélités de ses lignes actives. |

### Ligne — `receipts[].items[]`

| Champ | Type | Signification |
|---|---|---|
| `line_number` | integer | Numéro de ligne dans le ticket ; unique à l’intérieur du ticket observé. |
| `raw_label` | string | Libellé brut de caisse. |
| `canonical_id` | string | Référence à products[canonical_id]. |
| `quantity` | number | Quantité achetée : articles/packs, ou poids pour le vrac selon le mode de vente. |
| `total_quantity` | number | Quantité totale de la ligne dans unit ; pas la taille d’un seul pack. |
| `unit` | string | Unité de la quantité totale normalisée. |
| `gross_price_per_item` | number | Prix brut multiplié par quantity ; distinct du prix par unité normalisée. |
| `discount_amount` | number | Déduction TTC portée par la ligne ; peut représenter une annulation. |
| `net_amount` | number | Montant net TTC de la ligne ; un montant négatif est observé. |
| `loyalty_amount` | number | Fidélité acquise sur la ligne, distincte du net payé. |
| `is_voided` | boolean | Indique une ligne annulée. |
| `net_price_per_unit` | number ou null | Prix net par kg, litre ou unité ; conserver la précision fournie et les valeurs nulles des annulations. |
| `gross_amount` | number | Brut TTC de la ligne : gross_price_per_item × quantity, arrondi au centime HALF_UP. |

## Source et représentation en mémoire

`src/grocery_audit/data.py` accepte seulement la version v4, conserve les noms
de champs et les dictionnaires, normalise les valeurs et enrichit les lignes
avec `canonical_name`, `category` et `brand_type`. Les identifiants de ticket
et numéros de ligne deviennent des chaînes pour leur usage interne ; le fichier
source garde ses entiers. Aucun ancien nom de champ n’est ajouté comme alias.

Les calculs et les vues partagent les mêmes noms monétaires : `gross_amount`,
`discount_amount`, `net_amount`, `loyalty_amount`, quel que soit le niveau.
Le catalogue conserve les règles d’alias séparées ; leur rapprochement pour
l’affichage ou la recherche est réalisé par la vue.
`_fetch_log`, lorsqu’il est ajouté par Apps Script, reste accessible comme
métadonnée de transport ; il n’appartient pas aux entités métier.

Les quantités, annulations, valeurs négatives et contrôles sont précisés dans
le [contrat et les règles de calcul](data-contract.md). Les déductions peuvent
inclure une annulation ; elles ne représentent donc pas toutes une promotion.

## Schéma et migration

Le [schéma JSON](grocery-audit.schema.json) décrit le contrat source v4 en
JSON Schema Draft 2020-12. Il sert à documenter et valider un master complet ;
le chargement n’exécute pas ce schéma et conserve des règles de calcul de repli
pour certains champs absents. Les propriétés supplémentaires restent autorisées.
Il ne vérifie ni les équations, ni l’unicité ni les références entre objets.

La [liste exhaustive des changements](format-v4.md) et le
[prompt de migration pour Gemini](gemini-format-v4-prompt.md) gardent la
correspondance avec l’ancien format. Ils ne constituent pas une prise en charge
runtime de la v3.

Pour contrôler les montants et les données d’un master local :

```bash
python -m grocery_audit /chemin/vers/grocery_audit_master_v4.json
```

Pour vérifier sa structure, avec `jsonschema` installé dans l’environnement
d’analyse, depuis la racine du dépôt :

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
print("Structure conforme au contrat v4")
PYTHON
```
