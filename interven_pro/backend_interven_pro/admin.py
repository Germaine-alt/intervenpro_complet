"""
IntervenPro — Django admin (réservé au super admin = l'éditeur de la plateforme).

Permet, sans endpoint API dédié, de :
  - activer / suspendre / prolonger (+30 jours) le compte d'une entreprise ;
  - suivre les essais et abonnements (statut, dates de fin) ;
  - enregistrer manuellement un paiement d'abonnement.

Chaque action est tracée dans JournalAudit (même format que la vue web `admin_entreprise_action`).
Prérequis : un super admin créé avec `python manage.py createsuperuser` (is_staff et is_superuser = True).
"""
from datetime import timedelta

from django.contrib import admin, messages
from django.utils import timezone

from .models import Entreprise, JournalAudit, PaiementAbonnement, PlanAbonnement, Utilisateur


def _journaliser(request, ent, action):
    JournalAudit.objects.create(
        entreprise=ent, utilisateur=request.user, action=f"abonnement_{action}", type_objet="entreprise",
        objet_id=ent.pk,
        details={"statut": ent.statut,
                 "fin": str(ent.date_fin_abonnement) if ent.date_fin_abonnement else None},
        adresse_ip=request.META.get("REMOTE_ADDR"))


@admin.register(Entreprise)
class EntrepriseAdmin(admin.ModelAdmin):
    list_display = ("nom", "email", "telephone", "statut", "date_fin_essai", "date_fin_abonnement", "created_at")
    list_filter = ("statut", "secteur")
    search_fields = ("nom", "email", "telephone")
    ordering = ("-created_at",)
    readonly_fields = ("created_at", "updated_at")
    actions = ["activer", "suspendre", "prolonger_30_jours"]

    @admin.action(description="Activer (+30 jours d'abonnement)")
    def activer(self, request, queryset):
        self._prolonger(request, queryset, "activer")

    @admin.action(description="Prolonger de 30 jours")
    def prolonger_30_jours(self, request, queryset):
        self._prolonger(request, queryset, "prolonger")

    @admin.action(description="Suspendre (lecture seule)")
    def suspendre(self, request, queryset):
        for ent in queryset:
            ent.statut = Entreprise.Statut.SUSPENDU
            ent.save()
            _journaliser(request, ent, "suspendre")
        self.message_user(request, f"{queryset.count()} compte(s) suspendu(s).", messages.SUCCESS)

    def _prolonger(self, request, queryset, action):
        aujourdhui = timezone.localdate()
        for ent in queryset:
            base = max(ent.date_fin_abonnement or aujourdhui, aujourdhui)
            if action == "activer" or ent.statut != Entreprise.Statut.ACTIF:
                ent.statut = Entreprise.Statut.ACTIF
            ent.date_fin_abonnement = base + timedelta(days=30)
            ent.save()
            _journaliser(request, ent, action)
        self.message_user(request, f"{queryset.count()} compte(s) mis à jour.", messages.SUCCESS)


@admin.register(PlanAbonnement)
class PlanAbonnementAdmin(admin.ModelAdmin):
    list_display = ("nom", "prix_mensuel", "duree_essai_jours", "actif")


@admin.register(PaiementAbonnement)
class PaiementAbonnementAdmin(admin.ModelAdmin):
    list_display = ("entreprise", "montant", "mode", "statut", "periode_debut", "periode_fin", "created_at")
    list_filter = ("statut", "mode")
    search_fields = ("entreprise__nom", "reference_passerelle")
    autocomplete_fields = ("entreprise",)


@admin.register(Utilisateur)
class UtilisateurAdmin(admin.ModelAdmin):
    """Lecture/dépannage : activer ou désactiver un compte. Les mots de passe se changent via la commande
    `changepassword` ou le flux de réinitialisation, pas ici."""
    list_display = ("identifiant", "nom", "prenom", "role", "entreprise", "is_active", "derniere_connexion")
    list_filter = ("role", "is_active")
    search_fields = ("identifiant", "nom", "prenom", "email", "entreprise__nom")
    readonly_fields = ("password", "derniere_connexion", "created_at", "last_login")
    exclude = ("groups", "user_permissions")