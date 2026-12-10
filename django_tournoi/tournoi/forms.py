from django import forms

from .models import Equipe, Joueur


class BootstrapFormMixin:
    """Add Bootstrap 5 CSS classes to every widget."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs.setdefault("class", css)

    def full_clean(self):
        super().full_clean()
        # Highlight invalid fields with Bootstrap's validation style.
        for name in self.errors:
            if name in self.fields:
                widget = self.fields[name].widget
                widget.attrs["class"] = f"{widget.attrs.get('class', '')} is-invalid".strip()


class EquipeChoiceField(forms.ModelChoiceField):
    """Team dropdown showing the squad size, e.g. "OGC Nice (11/11, complète)"."""

    def label_from_instance(self, equipe):
        nb = equipe.effectif
        suffix = ", complète" if nb >= Equipe.MAX_JOUEURS else ""
        return f"{equipe.nom} ({nb}/{Equipe.MAX_JOUEURS}{suffix})"


class EquipeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Equipe
        fields = ["nom", "ville"]
        widgets = {
            "nom": forms.TextInput(attrs={"placeholder": "Ex. OGC Nice"}),
            "ville": forms.TextInput(attrs={"placeholder": "Ex. Nice"}),
        }


class JoueurForm(BootstrapFormMixin, forms.ModelForm):
    equipe = EquipeChoiceField(
        queryset=Equipe.objects.avec_effectif(), required=False, empty_label="— Sans équipe —", label="Équipe"
    )

    class Meta:
        model = Joueur
        fields = ["nom", "poste", "equipe"]  # poste and equipe render as <select>
        widgets = {"nom": forms.TextInput(attrs={"placeholder": "Ex. Hugo Lloris"})}


class ChangerEquipeForm(BootstrapFormMixin, forms.ModelForm):
    """Per-player dropdown used in the players table to (re)assign a team."""

    equipe = EquipeChoiceField(
        queryset=Equipe.objects.avec_effectif(), required=False, empty_label="— Sans équipe —", label="Équipe"
    )

    class Meta:
        model = Joueur
        fields = ["equipe"]
