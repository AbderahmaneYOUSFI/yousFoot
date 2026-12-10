"""Elasticsearch documents (django-elasticsearch-dsl), kept in sync by signals."""
from django.conf import settings
from django_elasticsearch_dsl import Document, fields
from django_elasticsearch_dsl.registries import registry
from elasticsearch_dsl import analyzer, tokenizer

from .models import Equipe, Joueur

# Case- and accent-insensitive analysis: "mbappe" matches "Mbappé".
folding = analyzer("folding", tokenizer="standard", filter=["lowercase", "asciifolding"])

# Search-as-you-type on names: "nic" matches "Nice".
autocomplete = analyzer(
    "autocomplete",
    tokenizer=tokenizer("edge_ngram_tokenizer", "edge_ngram", min_gram=2, max_gram=15, token_chars=["letter", "digit"]),
    filter=["lowercase", "asciifolding"],
)


def nom_field():
    return fields.TextField(
        analyzer=folding,
        fields={
            "autocomplete": fields.TextField(analyzer=autocomplete, search_analyzer=folding),
            "raw": fields.KeywordField(),
        },
    )


def index_name(base):
    return f"{settings.ELASTICSEARCH_INDEX_PREFIX}{base}"


@registry.register_document
class EquipeDocument(Document):
    nom = nom_field()
    ville = fields.TextField(analyzer=folding)

    class Index:
        name = index_name("equipes")

    class Django:
        model = Equipe


@registry.register_document
class JoueurDocument(Document):
    nom = nom_field()
    poste = fields.KeywordField()
    poste_display = fields.TextField(attr="get_poste_display", analyzer=folding)
    equipe = fields.ObjectField(properties={"id": fields.IntegerField(), "nom": fields.TextField(analyzer=folding)})

    class Index:
        name = index_name("joueurs")

    class Django:
        model = Joueur
        related_models = [Equipe]  # re-index players when their team is renamed/deleted

    def get_queryset(self):
        return super().get_queryset().select_related("equipe")

    def get_instances_from_related(self, related_instance):
        if isinstance(related_instance, Equipe):
            return related_instance.joueurs.all()
        return None
