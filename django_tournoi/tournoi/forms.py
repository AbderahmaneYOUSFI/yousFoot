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


class EquipeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Equipe
        fields = ["nom", "ville"]
        widgets = {
            "nom": forms.TextInput(attrs={"placeholder": "Ex. OGC Nice"}),
            "ville": forms.TextInput(attrs={"placeholder": "Ex. Nice"}),
        }


class JoueurForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Joueur
        fields = ["nom", "poste"]  # "poste" renders as a <select> (model choices)
        widgets = {"nom": forms.TextInput(attrs={"placeholder": "Ex. Hugo Lloris"})}
