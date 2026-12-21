# Surveillance des prises Type 2 — Carrefour Drive Annecy

Surveillance individuelle des quatre prises Type 2 22 kW du site PlugShare 717076 :

- FRALLEGO999071-1
- FRALLEGO999071-2
- FRALLEGO999073-1
- FRALLEGO999073-2

Source : PlugShare via API.SH, endpoint `GET /plugshare/v1/location?id=717076`.

## Activation / arrêt et consommation

La surveillance est exécutée toutes les cinq minutes uniquement si la variable GitHub Actions `SURVEILLANCE_ACTIVE` vaut exactement `true`. Si elle est absente ou vaut `false`, aucun appel API.SH n'est effectué.

Pour activer ou arrêter la surveillance : dépôt GitHub → Settings → Secrets and variables → Actions → Variables → créer ou modifier `SURVEILLANCE_ACTIVE` avec la valeur `true` ou `false`.

Chaque relevé consomme un crédit API.SH. La clé `APISH_KEY` doit être enregistrée dans Repository secrets, avec un plafond mensuel configuré sur la clé. Le plafond de la clé empêche les appels au-delà de cette limite. À cinq minutes d'intervalle, 900 crédits correspondent à 75 heures de surveillance par mois.

## Secrets requis

Dans Settings → Secrets and variables → Actions → Repository secrets :

- `APISH_KEY` : clé API.SH (ne jamais la publier).
- `NTFY_TOPIC` : sujet ntfy privé.

Les notifications sont envoyées uniquement lors d'une transition confirmée « occupée → disponible ». Le premier relevé après activation initialise l'état sans envoyer de fausse alerte.

## Tableau de bord

https://matandre2.github.io/surveillance-bornes-annecy/
