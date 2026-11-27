from django.utils import timezone
from rest_framework import permissions
from backend_interven_pro.models import Entreprise, Utilisateur

R = Utilisateur.Role


def actualiser_abonnement(ent):
    """Met à jour le statut de l'entreprise si la date limite est dépassée."""
    if not ent:
        return
    aujourdhui = timezone.localdate()
    if ent.statut == Entreprise.Statut.ESSAI and ent.date_fin_essai and ent.date_fin_essai < aujourdhui:
        ent.statut = Entreprise.Statut.EXPIRE
        ent.save(update_fields=["statut", "updated_at"])
    elif ent.statut == Entreprise.Statut.ACTIF and ent.date_fin_abonnement and ent.date_fin_abonnement < aujourdhui:
        ent.statut = Entreprise.Statut.EXPIRE
        ent.save(update_fields=["statut", "updated_at"])


class EstUtilisateurEntreprise(permissions.BasePermission):
    """Vérifie que l'utilisateur est lié à une entreprise et bloque les écritures si expiré."""
    message = "Abonnement expiré ou suspendu : votre compte est en lecture seule."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or user.role == R.SUPER_ADMIN:
            return False
        if not user.entreprise:
            return False

        actualiser_abonnement(user.entreprise)

        # Autorise la lecture (GET, HEAD, OPTIONS), bloque l'écriture si lecture_seule
        if request.method not in permissions.SAFE_METHODS and user.entreprise.lecture_seule:
            return False
        return True


class EstMembreEntreprise(permissions.BasePermission):
    """Utilisateur d'une entreprise, y compris en lecture seule (ex. marquer ses notifications comme lues)."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or user.role == R.SUPER_ADMIN or not user.entreprise:
            return False
        actualiser_abonnement(user.entreprise)
        return True


class EstGerant(EstUtilisateurEntreprise):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == R.GERANT


class EstGestion(EstUtilisateurEntreprise):
    """Gérant ou Secrétaire."""
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role in (R.GERANT, R.SECRETAIRE)


class EstTechnicien(EstUtilisateurEntreprise):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == R.TECHNICIEN