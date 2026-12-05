import django_filters

from backend_interven_pro.models import Client, Devis, Facture, Intervention


class ModifieDepuisMixin(django_filters.FilterSet):
    """Synchronisation hors-ligne (Flutter) : `?modifie_depuis=2026-12-01T08:00:00Z` ne renvoie que
    ce qui a changé depuis cette date (champ `updated_at`). Dans l'URL, encoder le « + » d'un décalage
    horaire en %2B, ou utiliser « Z »."""
    modifie_depuis = django_filters.IsoDateTimeFilter(field_name="updated_at", lookup_expr="gte")


class InterventionFilter(ModifieDepuisMixin):
    """Filtres de la liste des interventions et du calendrier.

    Exemples :
      /interventions/?date_min=2026-12-01&date_max=2026-12-07&technicien=4   (planning d'une semaine)
      /interventions/?modifie_depuis=2026-12-01T08:00:00Z                    (synchronisation mobile)
    """
    date_min = django_filters.DateFilter(field_name="date_prevue", lookup_expr="date__gte")
    date_max = django_filters.DateFilter(field_name="date_prevue", lookup_expr="date__lte")
    date_prevue = django_filters.DateFilter(field_name="date_prevue", lookup_expr="date")

    class Meta:
        model = Intervention
        fields = ["statut", "technicien", "priorite", "client", "date_min", "date_max", "date_prevue", "modifie_depuis"]


class ClientFilter(ModifieDepuisMixin):
    class Meta:
        model = Client
        fields = ["type", "modifie_depuis"]


class DevisFilter(ModifieDepuisMixin):
    class Meta:
        model = Devis
        fields = ["statut", "client", "modifie_depuis"]


class FactureFilter(ModifieDepuisMixin):
    class Meta:
        model = Facture
        fields = ["statut", "client", "modifie_depuis"]