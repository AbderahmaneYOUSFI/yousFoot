# yousFoot — Test technique Scanlitt

Application web de gestion d'un tournoi de football : équipes, joueurs, matchs, classement et recherche avancée.

| | |
|---|---|
| **Stack** | Python 3.13 · Django 4.2 LTS · Django REST Framework 3.14 · Bootstrap 5 |
| **Données** | SQLite (développement) · PostgreSQL 16 (Docker) · Elasticsearch 8.11 (recherche) |
| **Qualité** | 160 tests (unitaires et d'intégration) · couverture 97 % en local, suite complète verte sur PostgreSQL + Elasticsearch |
| **Doc API** | Swagger `/api/docs/` · ReDoc `/api/redoc/` · schéma OpenAPI `/api/schema/` |
| **Code** | [`django_tournoi/`](django_tournoi/) |

## Sommaire

1. [Démarrage rapide (Docker)](#démarrage-rapide-docker)
2. [Lancement local (sans Docker)](#lancement-local-sans-docker)
3. [Fonctionnalités](#fonctionnalités)
4. [API REST](#api-rest)
5. [Tests](#tests)
6. [Architecture](#architecture)
7. [Choix techniques](#choix-techniques)
8. [Écarts assumés par rapport au sujet](#écarts-assumés-par-rapport-au-sujet)

## Démarrage rapide (Docker)

Prérequis : Docker et Docker Compose.

```bash
cp .env.example .env          # optionnel : les valeurs par défaut fonctionnent telles quelles
docker compose up -d --build  # PostgreSQL + Elasticsearch + Django (gunicorn)
```

L'application est disponible sur **http://localhost:8000** (environ 30 s au premier démarrage, le temps qu'Elasticsearch soit prêt).

```bash
docker compose exec web python manage.py createsuperuser   # compte pour /admin/
docker compose exec web python manage.py test              # 160 tests sur PostgreSQL + Elasticsearch
docker compose logs -f web                                 # logs
docker compose down                                        # arrêt (ajouter -v pour effacer les données)
```

Au démarrage, le conteneur `web` attend que PostgreSQL et Elasticsearch soient prêts (healthchecks),
applique les migrations, collecte les fichiers statiques (servis par whitenoise) et reconstruit l'index
de recherche depuis la base. Il tourne avec un utilisateur non-root.

## Lancement local (sans Docker)

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate   |   Linux/macOS : source .venv/bin/activate
pip install -r django_tournoi/requirements-dev.txt

cd django_tournoi
python manage.py migrate
python manage.py runserver    # http://127.0.0.1:8000
```

Sans Docker, la base est SQLite et la recherche utilise automatiquement des requêtes SQL à la place d'Elasticsearch.
Variables d'environnement disponibles : voir [`.env.example`](.env.example) (`POSTGRES_*` active PostgreSQL,
`ELASTICSEARCH_URL` active Elasticsearch).

## Fonctionnalités

| Page | Contenu |
|---|---|
| `/equipes/` | Créer une équipe (formulaire Django) et voir les équipes avec leur effectif (x/11) |
| `/joueurs/` | Créer un joueur (menus déroulants poste et équipe) et changer l'équipe de chaque joueur |
| `/matchs/` | Créer un match, saisir ou corriger les scores, générer le calendrier complet |
| `/classement/` | Classement : J, G, N, P, buts marqués et encaissés, différence, points |
| `/recherche/` | Recherche d'équipes et de joueurs (résultats en direct, filtres Tout/Équipes/Joueurs et poste) |
| `/api/` · `/api/docs/` | API REST navigable · documentation Swagger interactive |
| `/admin/` | Administration Django (les statistiques y restent synchronisées) |

**Règles métier**

- Une équipe a un `nom` (50 caractères maximum, unique) et une `ville`, et compte **11 joueurs au maximum**.
- Un joueur a un `nom` et un `poste` (Gardien, Défenseur, Milieu, Attaquant). Il peut être sans équipe.
- Un match oppose deux équipes différentes. **Chaque paire ne se rencontre qu'une fois** (A–B et B–A sont la même paire).
  Un match sans score est « à jouer ».
- Victoire 3 points, nul 1, défaite 0. Les statistiques (points, buts marqués, buts encaissés…) sont stockées sur l'équipe
  et recalculées après chaque création, modification ou suppression de match.
- Classement : points, puis différence de buts, puis buts marqués (voir [écarts](#écarts-assumés-par-rapport-au-sujet)).

## API REST

Documentation interactive complète : **http://localhost:8000/api/docs/** (Swagger) ou `/api/redoc/`.

| Méthode | Endpoint | Description |
|---|---|---|
| GET, POST | `/api/equipes/` | Lister / créer des équipes · `?search=` `?ordering=nom\|ville\|points` |
| GET, PUT, PATCH, DELETE | `/api/equipes/{id}/` | Détail d'une équipe (effectif et statistiques) |
| GET | `/api/equipes/{id}/joueurs/` | Action personnalisée : joueurs de l'équipe |
| GET, POST | `/api/joueurs/` | Lister / créer des joueurs · `?equipe=` `?poste=` `?sans_equipe=true` `?search=` `?ordering=` |
| GET, PUT, PATCH, DELETE | `/api/joueurs/{id}/` | Détail d'un joueur (transfert via le champ `equipe`) |
| GET, POST | `/api/matchs/` | Lister / créer des matchs · `?equipe=` `?joue=true\|false` |
| GET, PUT, PATCH, DELETE | `/api/matchs/{id}/` | Détail d'un match, saisie ou correction du score |
| POST | `/api/matchs/generer-calendrier/` | Action personnalisée : crée les rencontres manquantes |
| GET | `/api/classement/` | Classement avec rang et statistiques |
| GET | `/api/recherche/` | Recherche · `?q=` `?poste=` `?type=equipes\|joueurs` (Elasticsearch, repli SQL) |

Les erreurs de validation renvoient un code **400** avec un message explicite en français, par exemple :

```json
{"equipe": ["L'équipe « OGC Nice » a déjà 11 joueurs (maximum atteint)."]}
{"non_field_errors": ["Ces deux équipes se sont déjà affrontées (un seul match par paire)."]}
```

## Tests

```bash
cd django_tournoi
python manage.py test                            # 160 tests (8 nécessitent Elasticsearch : ignorés hors Docker)
coverage run manage.py test && coverage report   # couverture
```

Dans Docker, les 160 tests passent sur PostgreSQL et Elasticsearch (index de test séparés, préfixés `test_`).

### Traçabilité : exigences du sujet → tests

| Exigence | Tests (`django_tournoi/tournoi/tests/`) |
|---|---|
| Équipe : `nom` ≤ 50 caractères, `ville` | `test_equipe.py` — `EquipeModelTests` |
| Vue DRF pour lister/créer des équipes | `test_equipe.py` — `EquipeApiTests` |
| Formulaire Django côté front | `test_equipe.py` — `EquipeFrontTests` |
| Joueur : `nom`, `poste` (4 choix) | `test_joueur.py` — `JoueurModelTests` |
| Menu déroulant pour le poste | `test_joueur.py` — `JoueurFrontTests` |
| ForeignKey Joueur → Équipe | `test_assignation.py` — `RelationTests` |
| Limite de 11 joueurs (validée dans le modèle `Equipe`) | `test_assignation.py` — `LimiteJoueursModelTests` (+ API et formulaire) |
| Menu déroulant d'équipe pour chaque joueur | `test_assignation.py` — `AssignationFrontTests` |
| Routages correctement configurés | `test_configuration.py` — `RoutingTests` |
| Serializers correctement configurés | `test_configuration.py` — `SerializerConfigurationTests` |
| Joueur relié à l'équipe et testé dans l'API | `test_integration.py` — `JoueurEquipeApiTests` |
| La limite de joueurs fonctionne (scénario complet) | `test_integration.py` — `LimiteScenarioTests` |
| Match : deux équipes et leurs buts | `test_match.py` — `MatchModelTests` |
| Points 3 / 1 / 0, buts marqués / encaissés stockés | `test_match.py` — `PointsTests`, `StatsTests`, `MatchApiTests` |
| Chaque équipe affronte les autres de façon unique | `test_match.py` — `MatchModelTests` (validation + contrainte en base), `CalendrierTests` |
| Classement trié par points, puis départage | `test_classement.py` — `ClassementServiceTests` |
| Scores correctement calculés et affichés | `test_match.py` — `MatchFrontTests`, `test_classement.py` — `ClassementPageTests` |
| Statistiques synchronisées depuis l'administration | `test_admin.py` |
| Bonus : recherche par noms et postes (Elasticsearch + API DRF) | `test_recherche.py` |
| Bonus : documentation de l'API, filtres | `test_api_docs_filtres.py` |

## Architecture

```
.
├── docker-compose.yml          # db (PostgreSQL) + elasticsearch + web
├── .env.example
└── django_tournoi/
    ├── Dockerfile, docker-entrypoint.sh
    ├── requirements.txt, requirements-dev.txt
    ├── config/                 # settings (variables d'environnement), urls
    └── tournoi/
        ├── models.py           # Equipe, Joueur, Match + règles et contraintes
        ├── services.py         # points, statistiques, calendrier, classement
        ├── search.py           # recherche Elasticsearch + repli SQL
        ├── documents.py        # index Elasticsearch (django-elasticsearch-dsl)
        ├── serializers.py      # API : sérialisation et validation
        ├── views.py            # ViewSets DRF + vues front
        ├── forms.py            # formulaires Django (Bootstrap)
        ├── admin.py
        ├── templates/tournoi/  # pages Bootstrap 5
        └── tests/              # un fichier par étape du sujet
```

## Choix techniques

- **Règles métier dans le modèle, jamais dupliquées.** La limite de 11 joueurs est définie une seule fois
  (`Equipe.valider_effectif`) et appliquée par le formulaire, le serializer et `Joueur.save()`. Un verrou
  de ligne (`select_for_update`) empêche deux ajouts simultanés de dépasser la limite.
- **Une seule rencontre par paire, garantie par la base.** Contrainte d'unicité sur `(Least, Greatest)` des
  deux équipes, valable sur SQLite comme sur PostgreSQL ; Django la vérifie aussi lors de la validation.
- **Statistiques stockées, recalculées entièrement.** Le calcul des points (`services.points_match`) et la mise
  à jour des statistiques (`services.mettre_a_jour_stats`) sont appelés depuis les serializers et les vues
  (API, front, admin). Recalculer à partir des matchs, plutôt qu'ajouter ou retirer des points, garde des
  valeurs justes après une correction de score ou un changement d'équipe.
- **Recherche résiliente.** La base de données reste la source de vérité. Elasticsearch est synchronisé à chaque
  écriture (joueurs ré-indexés si leur équipe change) et tolère accents, fautes de frappe et saisie partielle.
  S'il est indisponible, la recherche bascule sur SQL (`"moteur": "base de données"`) et les écritures
  n'échouent pas. Reconstruction de l'index : `python manage.py search_index --rebuild -f`.
- **Performances.** L'effectif des équipes et le classement sont calculés en une requête SQL (`annotate`), sans N+1.
- **Configuration par variables d'environnement**, prête pour Docker : SQLite par défaut, PostgreSQL si `POSTGRES_DB`
  est défini, Elasticsearch si `ELASTICSEARCH_URL` est défini.
- **Démarche.** Tests écrits avant le code pour chaque règle, un commit par étape du sujet (voir l'historique git).

## Écarts assumés par rapport au sujet

- **Django 4.2.30 au lieu de 4.2.6.** Même version majeure (Django 4, LTS), avec les correctifs de sécurité
  et la compatibilité Python 3.13.
- **Départage du classement.** Le sujet demande « points, puis buts marqués ». La **différence de buts** a été ajoutée
  comme premier critère de départage, comme dans la plupart des championnats :
  points → différence de buts → buts marqués → nom (ordre stable). Pour revenir strictement au sujet, il suffit
  de retirer `-diff_buts` dans `services.classement()`.
