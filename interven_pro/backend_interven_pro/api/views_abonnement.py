"""
IntervenPro — abonnement et paiement FedaPay.

  GET   /api/v1/public/plans/                  plans et prix (page Tarifs, sans compte)
  GET   /api/v1/abonnement/                    état de l'abonnement de mon entreprise
  POST  /api/v1/abonnement/payer/              {plan} -> {url_paiement} (redirection vers FedaPay)
  POST  /api/v1/abonnement/verifier/           {paiement} -> relit le statut chez FedaPay (retour navigateur)
  POST  /api/v1/webhooks/fedapay/              notification FedaPay (signature vérifiée)

Seul le gérant peut payer. Les endpoints restent utilisables quand le compte est expiré
(lecture seule) : c'est justement là qu'il faut pouvoir payer.
"""
import json
import logging

from django.conf import settings
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from backend_interven_pro.models import Entreprise, PaiementAbonnement, PlanAbonnement, Utilisateur
from backend_interven_pro.services import fedapay
from backend_interven_pro.services.abonnement import synchroniser_paiement

from .permissions import EstMembreEntreprise, actualiser_abonnement

logger = logging.getLogger(__name__)


class EstGerantAbonnement(EstMembreEntreprise):
    """Gérant de l'entreprise, même si le compte est expiré (contrairement à EstGerant)."""
    message = "Seul le gérant peut gérer l'abonnement."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == Utilisateur.Role.GERANT


# ---------------------------------------------------------------------
# Plans (publics)
# ---------------------------------------------------------------------
class PlanPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanAbonnement
        fields = ["id", "nom", "prix_mensuel", "duree_essai_jours"]


class PlanPublicListView(ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = PlanPublicSerializer
    pagination_class = None
    filter_backends = []
    queryset = PlanAbonnement.objects.filter(actif=True).order_by("prix_mensuel")


# ---------------------------------------------------------------------
# État de l'abonnement
# ---------------------------------------------------------------------
class PaiementAbonnementSerializer(serializers.ModelSerializer):
    plan_nom = serializers.CharField(source="plan.nom", read_only=True, default=None)

    class Meta:
        model = PaiementAbonnement
        fields = ["id", "plan", "plan_nom", "montant", "mode", "statut", "periode_debut", "periode_fin",
                  "date_paiement", "created_at"]


class AbonnementView(APIView):
    permission_classes = [EstMembreEntreprise]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        ent = request.user.entreprise
        actualiser_abonnement(ent)
        ent.refresh_from_db()
        aujourdhui = timezone.localdate()
        fin = ent.date_fin_abonnement if ent.statut == Entreprise.Statut.ACTIF else ent.date_fin_essai
        dernier = (ent.paiements_abonnement.filter(statut=PaiementAbonnement.Statut.CONFIRME)
                   .select_related("plan").order_by("-date_paiement").first())
        historique = ent.paiements_abonnement.select_related("plan").order_by("-created_at")[:20]
        return Response({
            "statut": ent.statut,
            "lecture_seule": ent.lecture_seule,
            "date_fin": fin,
            "jours_restants": max((fin - aujourdhui).days, 0) if fin else 0,
            "plan_actuel": dernier.plan.nom if dernier and dernier.plan else None,
            "paiements": PaiementAbonnementSerializer(historique, many=True).data,
        })


# ---------------------------------------------------------------------
# Payer
# ---------------------------------------------------------------------
class PayerAbonnementSerializer(serializers.Serializer):
    plan = serializers.PrimaryKeyRelatedField(queryset=PlanAbonnement.objects.filter(actif=True))


class PayerAbonnementView(APIView):
    permission_classes = [EstGerantAbonnement]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "paiement"

    @extend_schema(request=PayerAbonnementSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        s = PayerAbonnementSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        plan = s.validated_data["plan"]  # le montant vient TOUJOURS du plan en base, jamais du client
        user = request.user
        ent = user.entreprise

        if ent.statut == Entreprise.Statut.SUSPENDU:
            return Response({"detail": "Votre compte est suspendu : contactez le support IntervenPro."},
                            status=status.HTTP_403_FORBIDDEN)

        paiement = PaiementAbonnement.objects.create(
            entreprise=ent, plan=plan, montant=plan.prix_mensuel, mode="mobile_money")
        callback = f"{settings.FRONTEND_URL}/abonnement/retour?paiement={paiement.pk}"
        try:
            tx_id, url = fedapay.creer_transaction(
                montant=plan.prix_mensuel,
                description=f"Abonnement IntervenPro {plan.nom} — {ent.nom}",
                callback_url=callback,
                prenom=user.prenom, nom=user.nom,
                email=user.email or ent.email, telephone=user.telephone or ent.telephone)
        except fedapay.FedaPayError as exc:
            paiement.statut = PaiementAbonnement.Statut.ECHOUE
            paiement.save(update_fields=["statut"])
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        paiement.reference_passerelle = tx_id
        paiement.save(update_fields=["reference_passerelle"])
        return Response({"paiement": paiement.pk, "montant": paiement.montant, "plan": plan.nom,
                         "url_paiement": url}, status=status.HTTP_201_CREATED)


class VerifierPaiementSerializer(serializers.Serializer):
    paiement = serializers.IntegerField()


class VerifierPaiementView(APIView):
    """Appelé par la page de retour : relit le vrai statut chez FedaPay (on ignore ?status= de l'URL)."""
    permission_classes = [EstMembreEntreprise]

    @extend_schema(request=VerifierPaiementSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        s = VerifierPaiementSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            paiement = PaiementAbonnement.objects.get(pk=s.validated_data["paiement"],
                                                      entreprise=request.user.entreprise)
        except PaiementAbonnement.DoesNotExist:
            return Response({"detail": "Paiement introuvable."}, status=status.HTTP_404_NOT_FOUND)
        try:
            paiement = synchroniser_paiement(paiement)
        except fedapay.FedaPayError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(PaiementAbonnementSerializer(paiement).data)


# ---------------------------------------------------------------------
# Webhook FedaPay
# ---------------------------------------------------------------------
class FedaPayWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []   # pas de JWT, pas de CSRF
    throttle_classes = []         # FedaPay peut réessayer plusieurs fois

    @extend_schema(exclude=True)
    def post(self, request):
        corps = request._request.body  # octets bruts, indispensables pour la signature
        if not fedapay.verifier_signature(corps, request.META.get("HTTP_X_FEDAPAY_SIGNATURE", "")):
            return Response(status=status.HTTP_400_BAD_REQUEST)
        try:
            evenement = json.loads(corps)
            entite = evenement.get("entity") or {}
            tx_id = str(entite.get("id") or "")
        except (ValueError, AttributeError):
            return Response(status=status.HTTP_400_BAD_REQUEST)

        paiement = PaiementAbonnement.objects.filter(reference_passerelle=tx_id).first() if tx_id else None
        if paiement:
            try:
                synchroniser_paiement(paiement)  # relit chez FedaPay : le contenu du webhook n'est pas cru
            except fedapay.FedaPayError:
                return Response(status=status.HTTP_503_SERVICE_UNAVAILABLE)  # FedaPay réessaiera
        return Response({"ok": True})
