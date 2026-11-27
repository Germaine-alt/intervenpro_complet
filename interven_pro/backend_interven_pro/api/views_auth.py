"""
IntervenPro — profil et mots de passe.

  GET/PATCH  /api/v1/auth/me/                                    mon profil (modifiable même en lecture seule)
  POST       /api/v1/auth/mot-de-passe/changer/                  changer MON mot de passe (connecté)
  POST       /api/v1/auth/mot-de-passe/oublie/                   demander un code par e-mail (public)
  POST       /api/v1/auth/mot-de-passe/reinitialiser/            code + nouveau mot de passe (public)
  POST       /api/v1/utilisateurs/<id>/reinitialiser-mot-de-passe/   le gérant dépanne un collègue

Règles de sécurité :
  - toute modification de mot de passe révoque les refresh tokens existants (déconnexion des autres appareils) ;
  - « mot de passe oublié » répond TOUJOURS la même chose : on ne révèle pas si un compte existe ;
  - code à 6 chiffres, 15 minutes, 5 essais, usage unique, un seul envoi par minute et par compte ;
  - ces actions restent possibles quand l'abonnement est expiré (sinon l'utilisateur serait enfermé dehors) ;
  - le super admin n'utilise pas ces routes (python manage.py changepassword).
"""
import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from backend_interven_pro.models import CodeReinitialisation, JournalAudit, Utilisateur

from .permissions import EstGerant, EstMembreEntreprise
from .serializers import UtilisateurSerializer
from .serializers_auth import (
    ChangerMotDePasseSerializer, MotDePasseOublieSerializer, ProfilSerializer,
    ReinitialiserMotDePasseSerializer, verifier_mot_de_passe,
)

logger = logging.getLogger(__name__)

DUREE_CODE = timedelta(minutes=15)
DELAI_ENTRE_ENVOIS = timedelta(seconds=60)
ESSAIS_MAX = 5
MESSAGE_GENERIQUE = (
    "Si un compte avec une adresse e-mail correspond à cet identifiant, un code de réinitialisation "
    "vient d'être envoyé. Sans adresse e-mail, demandez à votre gérant de réinitialiser votre mot de passe."
)


# ---------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------
def revoquer_sessions(utilisateur):
    """Met tous les refresh tokens de l'utilisateur sur liste noire. Les access tokens déjà émis
    expirent d'eux-mêmes (30 minutes)."""
    a_bloquer = OutstandingToken.objects.filter(user=utilisateur, blacklistedtoken__isnull=True)
    BlacklistedToken.objects.bulk_create([BlacklistedToken(token=t) for t in a_bloquer], ignore_conflicts=True)


def _journaliser(request, utilisateur, action_nom, **details):
    JournalAudit.objects.create(
        entreprise=utilisateur.entreprise, utilisateur=utilisateur, action=action_nom,
        type_objet="utilisateur", objet_id=utilisateur.pk, details=details or None,
        adresse_ip=request.META.get("REMOTE_ADDR"))


def _hacher(utilisateur, code):
    return hmac.new(settings.SECRET_KEY.encode(), f"{utilisateur.pk}:{code}".encode(), hashlib.sha256).hexdigest()


def _trouver_utilisateur(identifiant):
    return (Utilisateur.objects.select_related("entreprise")
            .filter(identifiant=identifiant.strip(), is_active=True)
            .exclude(role=Utilisateur.Role.SUPER_ADMIN).first())


def _adresse_email(utilisateur):
    if utilisateur.email:
        return utilisateur.email
    return utilisateur.identifiant if "@" in utilisateur.identifiant else ""


def _mot_de_passe_temporaire():
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans 0/O/1/l/I (lisible)
    return "".join(secrets.choice(alphabet) for _ in range(10))


def _envoyer_code(utilisateur):
    """Crée un code et l'envoie par e-mail. Silencieux (aucune erreur visible) pour ne rien révéler."""
    email = _adresse_email(utilisateur)
    if not email:
        return
    maintenant = timezone.now()
    if CodeReinitialisation.objects.filter(
            utilisateur=utilisateur, created_at__gte=maintenant - DELAI_ENTRE_ENVOIS).exists():
        return
    code = f"{secrets.randbelow(10 ** 6):06d}"
    with transaction.atomic():
        CodeReinitialisation.objects.filter(utilisateur=utilisateur, utilise=False).update(utilise=True)
        CodeReinitialisation.objects.create(
            utilisateur=utilisateur, code_hash=_hacher(utilisateur, code), expire_le=maintenant + DUREE_CODE)
    try:
        send_mail(
            "Votre code de réinitialisation IntervenPro",
            f"Bonjour {utilisateur.nom},\n\n"
            f"Votre code de réinitialisation est : {code}\n"
            f"Il est valable 15 minutes et ne peut servir qu'une fois.\n\n"
            f"Si vous n'avez pas demandé ce code, ignorez ce message : votre mot de passe reste inchangé.",
            None, [email])
    except Exception:  # noqa: BLE001 — un échec d'envoi ne doit pas se voir côté client
        logger.exception("Envoi du code de réinitialisation impossible (utilisateur #%s)", utilisateur.pk)


# ---------------------------------------------------------------------
# Mon profil
# ---------------------------------------------------------------------
class MonProfilView(APIView):
    """Infos de l'utilisateur connecté et état de l'abonnement de son entreprise.
    PATCH : nom, prénom, téléphone, e-mail."""
    permission_classes = [EstMembreEntreprise]

    @staticmethod
    def _donnees(user):
        ent = user.entreprise
        return {
            "id": user.id,
            "identifiant": user.identifiant,
            "nom": user.nom,
            "prenom": user.prenom,
            "telephone": user.telephone,
            "email": user.email,
            "role": user.role,
            "entreprise": {
                "id": ent.id,
                "nom": ent.nom,
                "devise": ent.devise,
                "statut": ent.statut,
                "lecture_seule": ent.lecture_seule,
                "date_fin_essai": ent.date_fin_essai,
                "date_fin_abonnement": ent.date_fin_abonnement,
            },
        }

    def get(self, request):
        return Response(self._donnees(request.user))

    @extend_schema(request=ProfilSerializer, responses={200: OpenApiTypes.OBJECT})
    def patch(self, request):
        serializer = ProfilSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        _journaliser(request, request.user, "modification_profil", champs=sorted(serializer.validated_data))
        return Response(self._donnees(request.user))


# ---------------------------------------------------------------------
# Changer mon mot de passe
# ---------------------------------------------------------------------
class ChangementMotDePasseThrottle(UserRateThrottle):
    scope = "mot_de_passe"
    rate = "10/hour"


class ChangerMotDePasseView(APIView):
    permission_classes = [EstMembreEntreprise]
    throttle_classes = [ChangementMotDePasseThrottle]

    @extend_schema(request=ChangerMotDePasseSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = ChangerMotDePasseSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        with transaction.atomic():
            user.set_password(serializer.validated_data["nouveau_password"])
            user.save(update_fields=["password"])
            revoquer_sessions(user)
            _journaliser(request, user, "mot_de_passe_change")
        refresh = RefreshToken.for_user(user)  # l'appareil courant reste connecté
        return Response({
            "detail": "Mot de passe modifié. Vos autres appareils ont été déconnectés.",
            "tokens": {"access": str(refresh.access_token), "refresh": str(refresh)},
        })


# ---------------------------------------------------------------------
# Mot de passe oublié (public)
# ---------------------------------------------------------------------
class MotDePasseOublieThrottle(AnonRateThrottle):
    scope = "mot_de_passe_oublie"
    rate = "5/hour"


class ReinitialisationThrottle(AnonRateThrottle):
    scope = "mot_de_passe_reinit"
    rate = "10/hour"


class MotDePasseOublieView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [MotDePasseOublieThrottle]

    @extend_schema(request=MotDePasseOublieSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = MotDePasseOublieSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        utilisateur = _trouver_utilisateur(serializer.validated_data["identifiant"])
        if utilisateur:
            _envoyer_code(utilisateur)
        return Response({"detail": MESSAGE_GENERIQUE})  # identique que le compte existe ou non


class ReinitialiserMotDePasseView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ReinitialisationThrottle]

    @extend_schema(request=ReinitialiserMotDePasseSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        serializer = ReinitialiserMotDePasseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        donnees = serializer.validated_data
        utilisateur = _trouver_utilisateur(donnees["identifiant"])

        # Mot de passe trop faible : refusé AVANT de consommer le code (l'utilisateur peut corriger)
        verifier_mot_de_passe(donnees["nouveau_password"], "nouveau_password", utilisateur)

        valide = False
        if utilisateur:
            with transaction.atomic():
                enregistrement = (CodeReinitialisation.objects.select_for_update()
                                  .filter(utilisateur=utilisateur, utilise=False, expire_le__gt=timezone.now())
                                  .order_by("-created_at").first())
                if enregistrement and enregistrement.tentatives < ESSAIS_MAX:
                    if hmac.compare_digest(enregistrement.code_hash, _hacher(utilisateur, donnees["code"])):
                        valide = True
                        enregistrement.utilise = True
                        enregistrement.save(update_fields=["utilise"])
                    else:
                        enregistrement.tentatives += 1
                        enregistrement.save(update_fields=["tentatives"])
        if not valide:  # levée hors du bloc atomique pour que le compteur d'essais soit bien enregistré
            raise ValidationError({"code": "Code invalide ou expiré. Demandez un nouveau code."})

        with transaction.atomic():
            utilisateur.set_password(donnees["nouveau_password"])
            utilisateur.save(update_fields=["password"])
            revoquer_sessions(utilisateur)
            _journaliser(request, utilisateur, "mot_de_passe_reinitialise")
        return Response({"detail": "Mot de passe réinitialisé. Vous pouvez vous connecter."})


# ---------------------------------------------------------------------
# Le gérant dépanne un collègue (technicien sans e-mail, par exemple)
# ---------------------------------------------------------------------
class ReinitialiserMotDePasseUtilisateurView(APIView):
    """Génère un mot de passe temporaire, affiché une seule fois, à communiquer à la personne."""
    permission_classes = [EstGerant]

    @extend_schema(request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, pk):
        cible = get_object_or_404(
            Utilisateur.objects.filter(entreprise=request.user.entreprise,
                                       role__in=UtilisateurSerializer.ROLES_AUTORISES), pk=pk)
        mot_de_passe = _mot_de_passe_temporaire()
        with transaction.atomic():
            cible.set_password(mot_de_passe)
            cible.save(update_fields=["password"])
            revoquer_sessions(cible)
            JournalAudit.objects.create(
                entreprise=request.user.entreprise, utilisateur=request.user,
                action="mot_de_passe_reinitialise_par_gerant", type_objet="utilisateur", objet_id=cible.pk,
                adresse_ip=request.META.get("REMOTE_ADDR"))
        return Response({
            "mot_de_passe_temporaire": mot_de_passe,
            "detail": "Communiquez ce mot de passe à la personne : il ne sera plus affiché. "
                      "Elle pourra le changer depuis son profil.",
        }, status=status.HTTP_200_OK)