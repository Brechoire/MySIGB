# 058 — Circulation, adhérents et accès OPAC

## Demande

Compléter l'import des lecteurs et permettre la consultation par médiathèque.
Distinguer Catalogue et Circulation et gérer les mots de passe lecteurs.

## Objectif

Conserver le rattachement PMB, les données de naissance et les préférences
sans exposer de secrets ni donner aux lecteurs un compte agent.

## Todolist

- [x] Reprendre les six champs personnalisés, le réglage SMS et l'identifiant OPAC.
- [x] Contrôler les sites et les identifiants avant écriture.
- [x] Relier la fiche et les médiathèques à la liste filtrée.
- [x] Protéger la gestion OPAC et tester le code temporaire à usage unique.
- [x] Ajouter les couleurs personnalisables et documenter les commandes Windows.

## Fait

- Circulation → Prêt → Recherche emprunteur et Médiathèques. Les comptes
  peuvent inverser le bleu et l'orange depuis la barre latérale.
- Identifiant OPAC obligatoire à l'import. Un site absent ou un identifiant
  manquant ou doublonné bloque l'écriture. Les dates courtes utilisent l'année
  PMB uniquement quand elle correspond. Les valeurs absentes de mailing et
  portage restent distinctes d'un refus.
- La gestion OPAC exige le droit Adhérents et le droit Gestion des mots de
  passe OPAC. L'agent peut saisir un mot de passe ou envoyer un code temporaire.
  Le lecteur choisit son mot de passe sur la page d'activation publique.
  Le mot de passe est haché et indépendant des données importées.
- Aucun envoi groupé, aucune synchronisation vers PMB. Le portail de consultation
  lecteur, les prêts, les réservations et les finances restent hors périmètre.

## Vérification

- [x] Migrations appliquées, contrôles Django, Ruff, CSS et 589 tests réussis.
- [x] Simulation sur le dump local puis double chargement des tables utiles
  dans une base isolée en mémoire. Aucun doublon créé au second passage.
  Une référence de groupe pointe vers un lecteur absent. Aucun site manquant.
- [x] Contrôle Chrome et axe à 320 et 1 280 px avec fiche fictive.
- [x] E-mails testés en mémoire. Pas d'envoi réel ni de chargement des
  adhérents dans la base de travail.
