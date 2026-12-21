# 066 — Rayons des champs dans Adhésion et lecture

## Demande

Le bloc « Adhésion et lecture » n'a pas le même rayon de bordure que le reste
de la page de modification ; vérifier aussi le responsive, RGAA et WCAG.

## Objectif

Uniformiser le rayon des champs de formulaire et contrôler les pages fiche et
modification aux largeurs mobile et desktop.

## Fait

- Cause : la base du plugin de formulaires Tailwind remettait `border-radius:
  0` sur `select` et `textarea`, alors que les `input` gardaient `rounded-lg`
  (8 px). Le bloc « Adhésion et lecture », composé surtout de listes
  déroulantes et du textarea du message, ressortait donc avec des angles carrés.
- `assets/css/input.css` : règle `select, textarea { @apply rounded-lg; }` dans
  la couche composants pour rétablir 8 px comme les champs texte et date.
- `static/css/app.css` reconstruit.

## Vérification

- Contrôle navigateur : `select`, `textarea`, `input text` et `input date` à
  8 px sur la page de modification, aucun débordement horizontal à 320 px et
  1 440 px.
- Axe WCAG 2.2 AA : aucune violation sur la fiche et la page de modification à
  320 px et 1 440 px.
- Cartes de la fiche : 12 px (16 px pour l'en-tête), y compris « Adhésion et
  lecture ».
