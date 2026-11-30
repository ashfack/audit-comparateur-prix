# Stratégies de lecture des tickets

Le scanner lit directement le texte d’un PDF lorsque celui-ci en contient ; il utilise PaddleOCR pour les photos et les pages dont le texte extractible est trop court. Il regroupe ensuite les blocs détectés par ligne, puis choisit **une stratégie par document** dans `src/grocery_audit/receipt_strategies.py`. La stratégie prépare les lignes pour l’interprétation commune des articles, totaux et remises dans `src/grocery_audit/scan.py`. Le texte d’origine reste disponible dans l’interface pour vérification.

## Stratégies actuelles

| Ordre | Stratégie | Critères et traitement |
|---|---|---|
| 1 | `ScaleReceipt` | Repère un en-tête contenant « article » et « kg », puis au moins une ligne de nom suivie d’une ligne code, poids, prix au kilo et montant. Le poids et le prix doivent être positifs et leur produit ne doit pas différer du montant de plus de 0,05 €. Elle prend aussi en charge les chiffres répartis sur les deux lignes par l’OCR, à condition de retrouver un seul poids et un montant cohérent. Les deux lignes sont préparées pour l’analyse commune. |
| 2 | `StandardReceipt` | Accepte tous les documents et conserve les lignes telles quelles. C’est la stratégie de repli. |

Le premier élément de `STRATEGIES` dont `matches(lines)` renvoie vrai est utilisé. `StandardReceipt` doit donc rester en dernière position : elle correspond aussi aux documents qui correspondent à une stratégie spécialisée. Le choix est silencieux ; il ne détecte pas automatiquement plusieurs stratégies spécialisées compatibles. Une stratégie de balance peut aussi ne pas être choisie si l’OCR altère son en-tête ou ses données numériques : le scanner revient alors au traitement standard.

## Ajouter un format

1. Vérifier si une stratégie existante peut traiter le ticket ; une nouvelle stratégie n’est pas nécessaire pour chaque enseigne.
2. Dans `receipt_strategies.py`, ajouter une stratégie avec un `name`, une méthode `matches(lines)` qui reconnaît le format à partir d’indices suffisamment spécifiques, et une méthode `prepare(lines)` qui prépare ses lignes pour l’analyse commune. Ne pas modifier le texte d’origine affiché à l’utilisateur.
3. L’ajouter à `STRATEGIES` avant `StandardReceipt`. L’ordre détermine la priorité : si plusieurs stratégies spécialisées correspondent, seule la première est utilisée.
4. Ajouter des tests avec des exemples fictifs pour la sélection, la lecture, les données incomplètes ou incohérentes et les collisions possibles avec les autres stratégies. Vérifier aussi que les formats existants conservent leurs résultats.
5. Lancer les tests du projet et, si disponibles, comparer les résultats sur des tickets sources. Ne pas ajouter de tickets personnels au dépôt sans nécessité.

Les stratégies produisent des **propositions à vérifier**. Elles ne garantissent pas la lecture de toutes les variantes d’un format, notamment si l’OCR mélange des lignes ou si un document contient plusieurs formats.
