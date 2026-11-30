# Vérification de la livraison 1.2.0

Date : 30 novembre 2026.

## Vérifications automatisées locales

Commande depuis le dossier du projet :

```bash
node --test tests/*.test.js
node build.mjs
```

Sur le poste de réalisation, les commandes ont été exécutées avec
`/opt/homebrew/bin/node` v25.6.1 pour contourner le Node v10 du PATH.

Résultat : **30 tests réussis, 0 échec, 0 ignoré**. Génération du HTML réussie.
La couverture de lignes n’a pas été mesurée.

## Vérification du fichier fourni

Commande :

```bash
node audit-data.mjs /chemin/vers/grocery_audit_master_2026-11-29_v3.json
```

| Indicateur | Résultat |
|---|---:|
| Tickets | 20 |
| Lignes actives | 142 |
| Brut déclaré | 883,66 € |
| Déductions déclarées | 66,42 € |
| Net payé | 817,24 € |
| Fidélité acquise | 17,51 € |
| Net après fidélité acquise | 799,73 € |
| Alertes de données | 0 |
| Informations | 1 : annulation incluse dans les totaux du ticket 7 |

Le fichier personnel n’est pas copié dans le projet. Le fixture des tests est fictif.

## Vérification navigateur

Le script `tests/browser-smoke.mjs` a été exécuté avec Chrome headless et Playwright,
sur le HTML généré servi localement et intégré dans une iframe. La réponse Apps
Script est simulée à partir du fichier fourni ; aucun appel au service réel n’est effectué.

Contrôles :

- Démarrage, badge Drive OK et nombre de tickets.
- Absence de champ d’import de fichier.
- Filtre à l’unité : **33 produits**, sans disparition des observations `u`.
- Navigation des quatre onglets et dépliage d’un ticket.
- Présence du catalogue.
- Téléchargement JSON strictement identique au JSON reçu de la source.
- Captures aux largeurs 1440 et 390 pixels.
- Échec HTTP simulé : retrait des anciens montants et désactivation des exports.
- Nouvelle tentative : données et état Drive OK rétablis.
- Aucune erreur JavaScript relevée par le navigateur.

## Comparaison avant/après réduction des répétitions

Le HTML de la version 1.1.0 a été conservé temporairement hors du projet, puis
comparé au HTML 1.2.0 avec le même fichier JSON fourni et les réponses HTTP simulées.

```bash
node tests/browser-parity.mjs /chemin/vers/ancien.html /chemin/vers/master.json
```

Résultat : **16 scénarios identiques** sur les valeurs des KPI, en-têtes, lignes des
tableaux, catalogue, tickets dépliés, séries des quatre graphiques et infobulles.
Scénarios : état initial ; filtres enseigne, mois, catégorie et gamme ; unités pièce/kg/L ;
prix brut/net/après fidélité ; plusieurs achats ; recherches produit, ticket et catalogue ;
dépliage des tickets.

Le test ne compare pas l’identité du HTML ou toutes ses classes CSS : les composants
partagés harmonisent notamment le style des en-têtes. Il vérifie les résultats
visibles et les données graphiques. Les règles métier restent les mêmes.

Le fichier assemblé reste non minifié : **1 797 → 1 710 lignes**, **95 582 → 90 764 octets**.

## Limites

Le déploiement Apps Script, ses droits et l’intégration dans le vrai Google Sites
n’ont pas été modifiés ni testés en direct. La publication du HTML reste à effectuer
dans Google Sites, puis à vérifier dans son aperçu. Les bibliothèques graphiques,
le style Tailwind et les polices restent chargés par réseau comme dans la page initiale.
