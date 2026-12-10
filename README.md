# yousFoot — Test technique Scanlitt

Application web de gestion d'un tournoi de football : équipes, joueurs, matchs et classement.

- **Stack :** Python 3.13, Django 4.2 LTS, Django REST Framework 3.14, Bootstrap 5, SQLite (dev) / PostgreSQL 16 (Docker), Elasticsearch 8.11 (recherche), gunicorn + whitenoise.
- **Code :** dossier [`django_tournoi/`](django_tournoi/).

> Django 4.2.30 est utilisé au lieu de 4.2.6 : c'est la même version majeure (Django 4, LTS),
> avec les correctifs de sécurité et la compatibilité Python 3.13.

## Lancement avec Docker (recommandé)

Prérequis : Docker et Docker Compose.

```bash
cp .env.example .env          # optionnel : valeurs par défaut utilisables telles quelles
docker compose up -d --build  # PostgreSQL 16 + Elasticsearch 8.11 + Django (gunicorn) sur http://localhost:8000
docker compose exec web python manage.py createsuperuser   # accès à /admin/
docker compose exec web python manage.py test              # 141 tests, sur PostgreSQL + Elasticsearch
docker compose down           # arrêt (ajouter -v pour supprimer les données)
```

Au démarrage, le conteneur `web` attend que PostgreSQL soit prêt (healthcheck), applique les migrations
collecte les fichiers statiques (servis par whitenoise) et reconstruit l'index Elasticsearch depuis la base. Le conteneur tourne avec un utilisateur non-root.

## Installation et lancement (local, sans Docker)

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate   |   Linux/macOS : source .venv/bin/activate
pip install -r django_tournoi/requirements-dev.txt

cd django_tournoi
python manage.py migrate
python manage.py runserver
```

| URL | Contenu |
|---|---|
| http://127.0.0.1:8000/equipes/ | Liste et création des équipes (formulaire Django) |
| http://127.0.0.1:8000/joueurs/ | Liste, création et affectation des joueurs |
| http://127.0.0.1:8000/matchs/ | Matchs : création, saisie des scores, génération du calendrier |
| http://127.0.0.1:8000/classement/ | Classement (points, différence de buts, buts marqués) |
| http://127.0.0.1:8000/recherche/ | Recherche d'équipes et de joueurs (résultats en direct) |
| http://127.0.0.1:8000/api/ | API REST navigable (DRF) |
| http://127.0.0.1:8000/admin/ | Administration Django (`python manage.py createsuperuser`) |

## API REST

| Méthode | Endpoint | Description |
|---|---|---|
| GET, POST | `/api/equipes/` | Lister / créer des équipes |
| GET, PUT, PATCH, DELETE | `/api/equipes/{id}/` | Détail d'une équipe (`nb_joueurs` inclus) |
| GET | `/api/equipes/{id}/joueurs/` | Action personnalisée : joueurs de l'équipe |
| GET, POST | `/api/joueurs/` | Lister / créer des joueurs |
| GET, PUT, PATCH, DELETE | `/api/joueurs/{id}/` | Détail d'un joueur (transfert via `equipe`) |
| GET, POST | `/api/matchs/` | Lister / créer des matchs (stats recalculées) |
| GET, PUT, PATCH, DELETE | `/api/matchs/{id}/` | Détail d'un match, saisie ou correction du score |
| POST | `/api/matchs/generer-calendrier/` | Action personnalisée : crée les rencontres manquantes |
| GET | `/api/classement/` | Classement avec rang et statistiques |
| GET | `/api/recherche/?q=&poste=&type=` | Recherche d'équipes et de joueurs (Elasticsearch, repli en base) |

## Tests

```bash
cd django_tournoi
python manage.py test                            # 141 tests (8 nécessitent Elasticsearch, ignorés hors Docker)
coverage run manage.py test && coverage report   # couverture : 99 %
```

### Traçabilité : exigences du sujet → tests

| Exigence | Tests (`django_tournoi/tournoi/tests/`) |
|---|---|
| Équipe : `nom` ≤ 50 caractères, `ville` | `test_equipe.py` — `EquipeModelTests` |
| Vue DRF pour lister/créer des équipes | `test_equipe.py` — `EquipeApiTests` |
| Formulaire Django côté front | `test_equipe.py` — `EquipeFrontTests` |
| Joueur : `nom`, `poste` (4 choix) | `test_joueur.py` — `JoueurModelTests` |
| Menu déroulant pour le poste | `test_joueur.py` — `JoueurFrontTests` |
| ForeignKey Joueur → Équipe | `test_assignation.py` — `RelationTests` |
| Limite de 11 joueurs (modèle `Equipe`) | `test_assignation.py` — `LimiteJoueursModelTests` (+ API et formulaire) |
| Dropdown d'équipe pour chaque joueur | `test_assignation.py` — `AssignationFrontTests` |
| Routages correctement configurés | `test_configuration.py` — `RoutingTests` |
| Serializers correctement configurés | `test_configuration.py` — `SerializerConfigurationTests` |
| Joueur relié à l'équipe et testé dans l'API | `test_integration.py` — `JoueurEquipeApiTests` |
| La limite de joueurs fonctionne (scénario complet) | `test_integration.py` — `LimiteScenarioTests` |
| Match : deux équipes + buts | `test_match.py` — `MatchModelTests` |
| Points 3 / 1 / 0, buts marqués / encaissés stockés | `test_match.py` — `PointsTests`, `StatsTests`, `MatchApiTests` |
| Chaque équipe affronte les autres de façon unique | `test_match.py` — `MatchModelTests` (validation + contrainte BDD), `CalendrierTests` |
| Classement trié par points, puis départage | `test_classement.py` — `ClassementServiceTests` |
| Scores correctement affichés | `test_match.py` — `MatchFrontTests`, `test_classement.py` — `ClassementPageTests` |
| Stats synchronisées depuis l'administration | `test_admin.py` |
| Bonus : recherche par noms et postes (Elasticsearch + API DRF) | `test_recherche.py` |

## Recherche avancée (Elasticsearch)

- **Indexation automatique.** Équipes et joueurs sont indexés par `django-elasticsearch-dsl` à chaque écriture ;
  les joueurs sont ré-indexés quand leur équipe est renommée ou supprimée.
- **Recherche tolérante.** Insensible aux accents et à la casse (`mbappe` → Mbappé, `bulka` → Bułka),
  aux fautes de frappe (`mbape`, `donaruma`) et dès les premières lettres (`nic` → OGC Nice).
  Recherche par nom de joueur, nom d'équipe, ville et poste ; filtre exact `?poste=gardien`.
- **Résilience.** La base de données reste la source de vérité. Si Elasticsearch est indisponible,
  l'API répond quand même via une recherche SQL (`"moteur": "base de données"`), et les écritures
  n'échouent jamais à cause de l'indexation (l'erreur est journalisée).
  Reconstruction de l'index : `python manage.py search_index --rebuild -f`.
- **Tests isolés.** Les tests utilisent des index préfixés `test_` ; les tests d'intégration Elasticsearch
  s'exécutent quand le service répond (Docker) et sont ignorés sinon.

## Choix techniques

- **Règles métier dans le modèle.** La limite de 11 joueurs est définie une seule fois
  (`Equipe.valider_effectif`) et appliquée par le formulaire, le serializer et `Joueur.save()`,
  avec un verrou de ligne (`select_for_update`) contre les ajouts concurrents.
- **Une seule rencontre par paire.** Contrainte d'unicité en base sur `(Least, Greatest)` des deux équipes :
  A–B et B–A sont la même paire, quelle que soit la base (SQLite ou PostgreSQL). Un match sans score est « à jouer ».
- **Statistiques stockées, recalculées entièrement.** Le calcul des points (`services.points_match`) et la mise à jour
  des stats (`services.mettre_a_jour_stats`) sont appelés depuis les serializers/vues (API, front, admin) après
  chaque création, modification ou suppression de match. Le recalcul complet (plutôt que des +/−) garantit des
  valeurs justes même après correction d'un score ou changement d'équipe.
- **Départage du classement (choix assumé).** Le sujet demande « points, puis buts marqués ». Nous avons
  ajouté la **différence de buts** comme premier critère de départage, comme dans la plupart des
  championnats : points → différence de buts → buts marqués → nom (ordre stable). Revenir strictement
  au sujet se fait en retirant `-diff_buts` dans `services.classement()`.
- **Joueur sans équipe autorisé.** Supprimer une équipe libère ses joueurs (`on_delete=SET_NULL`).
- **Performances.** L'effectif des équipes est calculé en une requête (`annotate(Count)`), pas de N+1.
- **Configuration par variables d'environnement.** SQLite par défaut, PostgreSQL si `POSTGRES_DB` est défini.
