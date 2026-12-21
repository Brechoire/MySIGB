# Fiche adhérent et visibilité du message

## Demande
Mieux distinguer les titres et placer le message en rouge entre l’identité et les deux rubriques principales.

## Objectif
Repérer une consigne dès l’ouverture de la fiche sur ordinateur et mobile.

## Todolist
- [x] Déplacer le message et masquer les messages vides.
- [x] Harmoniser les titres et les libellés.
- [x] Vérifier les deux états sur plusieurs tailles d’écran.

## Fait
Le message occupe toute la largeur sous l’identité. Le texte conserve ses sauts de ligne. Les rubriques ont un bandeau teinté avec une icône décorative. Les colonnes s’adaptent à l’espace disponible.

## Vérification
Tests Django de position, d’unicité, d’échappement et d’absence du message. Compilation Tailwind, Ruff et contrôle Django. Vérification avec Playwright et axe sur données fictives avec et sans message de 320 à 1 440 px, sans débordement horizontal ni violation détectée.
