# Surveillance des prises Type 2 — Carrefour Énergies Annecy

Surveillance des quatre points Type 2 22 kW uniquement :

- FREVCE9990711
- FREVCE9990712
- FREVCE9990731
- FREVCE9990732

Source : base nationale consolidée IRVE, ressource dynamique officielle :
https://transport.data.gouv.fr/resources/84098/download

Le statut affiché dépend des informations publiées par l'opérateur. « Inconnu » ne signifie pas « en panne ». Le rythme GitHub Actions est indicatif et n'est pas garanti en temps réel.

## Configuration requise

Dans Settings → Secrets and variables → Actions → Repository secrets :

- NTFY_TOPIC : sujet ntfy privé créé dans l'application.

Le sujet ne doit jamais être ajouté au code, à un fichier du dépôt ou à une capture publique.

## Tableau de bord

Une fois GitHub Pages activé, l'adresse sera :
https://matandre2.github.io/surveillance-bornes-annecy/

Le dépôt est public pour permettre l'hébergement GitHub Pages gratuit. Ne jamais y placer de secret.
