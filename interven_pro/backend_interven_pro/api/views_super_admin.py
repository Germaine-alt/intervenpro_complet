"""
IntervenPro — API du Super Admin (l'éditeur de la plateforme).

  GET   /api/v1/super-admin/me/                              mon profil
  GET   /api/v1/super-admin/tableau-de-bord/                 KPI, courbe, répartition, dernières inscriptions, événements
  GET   /api/v1/super-admin/entreprises/?q=&statut=          liste paginée des entreprises
  POST  /api/v1/super-admin/entreprises/<id>/activer|suspendre|prolonger/
  GET   /api/v1/super-admin/plans/                           plans d'abonnement
  GET   /api/v1/super-admin/paiements/?q=&statut=            paiements d'abonnement

Confidentialité : le super admin ne voit QUE des données de plateforme (entreprises, abonnements,
compteurs). Jamais les clients, interventions, devis ou factures d'une entreprise.
"""
from datetime import timedelta

from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, serializers, status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from backend_interven_pro.models import (
    Entreprise, Intervention, JournalAudit, PaiementAbonnement, PlanAbonnement, Utilisateur,
)

from .permissions import actualiser_abonnement

R = Utilisateur.Role
S = Entreprise.Statut


class EstSuperAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role == R.SUPER_ADMIN)


# ---------------------------------------------------------------------
# Serializers (lecture seule)
# ---------------------------------------------------------------------
class EntrepriseAdminSerializer(serializers.ModelSerializer):
    responsable = serializers.SerializerMethodField()
    nb_utilisateurs = serializers.IntegerField(read_only=True)
    nb_interventions = serializers.SerializerMethodField()

    class Meta:
        model = Entreprise
        fields = ["id", "nom", "secteur", "ville", "email", "telephone", "statut", "date_fin_essai",
                  "date_fin_abonnement", "created_at", "responsable", "nb_utilisateurs", "nb_interventions"]

    def get_nb_interventions(self, obj):
        return self.context.get("compteurs_interventions", {}).get(obj.id, 0)

    def get_responsable(self, obj):
        # `gerants` est préchargé dans la vue : pas de requête supplémentaire par ligne
        gerants = getattr(obj, "gerants", None)
        if not gerants:
            return None
        g = gerants[0]
        return f"{g.prenom} {g.nom}".strip()


class PlanSerializer(serializers.ModelSerializer):
    nb_entreprises = serializers.SerializerMethodField()

    class Meta:
        model = PlanAbonnement
        fields = ["id", "nom", "prix_mensuel", "duree_essai_jours", "actif", "nb_entreprises"]

    def get_nb_entreprises(self, obj):
        return obj.paiementabonnement_set.values("entreprise").distinct().count()


class PaiementAbonnementAdminSerializer(serializers.ModelSerializer):
    entreprise_nom = serializers.CharField(source="entreprise.nom", read_only=True)
    plan_nom = serializers.CharField(source="plan.nom", read_only=True, default=None)

    class Meta:
        model = PaiementAbonnement
        fields = ["id", "entreprise", "entreprise_nom", "plan", "plan_nom", "montant", "mode",
                  "reference_passerelle", "statut", "periode_debut", "periode_fin", "date_paiement", "created_at"]


def _entreprises_qs():
    gerants = Prefetch("utilisateurs", queryset=Utilisateur.objects.filter(role=R.GERANT).order_by("id"),
                       to_attr="gerants")
    return (Entreprise.objects.prefetch_related(gerants)
            .annotate(nb_utilisateurs=Count("utilisateurs", distinct=True)))


# ---------------------------------------------------------------------
# Profil
# ---------------------------------------------------------------------
class SuperAdminMoiView(APIView):
    permission_classes = [EstSuperAdmin]

    def get(self, request):
        u = request.user
        return Response({
            "id": u.id, "identifiant": u.identifiant, "nom": u.nom, "prenom": u.prenom,
            "telephone": u.telephone, "email": u.email, "role": u.role, "entreprise": None,
            "is_active": u.is_active,
        })


# ---------------------------------------------------------------------
# Tableau de bord
# ---------------------------------------------------------------------
def _debut_mois(d, decalage=0):
    """Premier jour du mois de `d`, décalé de `decalage` mois (négatif = passé)."""
    mois = d.year * 12 + (d.month - 1) + decalage
    return d.replace(year=mois // 12, month=mois % 12 + 1, day=1)


class SuperAdminTableauDeBordView(APIView):
    permission_classes = [EstSuperAdmin]

    def get(self, request):
        # Met à jour les statuts dépassés (essai / abonnement terminé) avant de compter
        for e in Entreprise.objects.filter(statut__in=[S.ESSAI, S.ACTIF]):
            actualiser_abonnement(e)

        par_statut = dict(Entreprise.objects.values_list("statut").annotate(n=Count("id")))
        actives = par_statut.get(S.ACTIF, 0)
        essai = par_statut.get(S.ESSAI, 0)
        suspendues = par_statut.get(S.SUSPENDU, 0) + par_statut.get(S.EXPIRE, 0)
        total = actives + essai + suspendues

        # Courbe : nombre cumulé d'entreprises inscrites à la fin de chacun des 6 derniers mois
        aujourdhui = timezone.localdate()
        evolution = []
        for i in range(5, -1, -1):
            debut = _debut_mois(aujourdhui, -i)
            fin = _debut_mois(aujourdhui, -i + 1)
            evolution.append({
                "mois": debut.strftime("%Y-%m"),
                "total": Entreprise.objects.filter(created_at__date__lt=fin).count(),
            })

        dernieres = [
            {"id": e.id, "nom": e.nom, "responsable": EntrepriseAdminSerializer(e).get_responsable(e),
             "created_at": e.created_at, "statut": e.statut}
            for e in _entreprises_qs().order_by("-created_at")[:5]
        ]

        return Response({
            "kpis": {"total": total, "actives": actives, "essai": essai, "suspendues_ou_expirees": suspendues},
            "repartition": {"actives": actives, "essai": essai, "suspendues_ou_expirees": suspendues},
            "evolution_inscriptions": evolution,
            "dernieres_inscriptions": dernieres,
            "evenements_recents": self._evenements(),
        })

    @staticmethod
    def _evenements(limite=6):
        """Fusionne inscriptions, paiements d'abonnement confirmés et actions manuelles, du plus récent au plus ancien."""
        ev = []
        for e in Entreprise.objects.order_by("-created_at")[:limite]:
            ev.append({"type": "inscription", "texte": f"Nouvelle inscription : {e.nom}", "date": e.created_at})
        for p in (PaiementAbonnement.objects.filter(statut=PaiementAbonnement.Statut.CONFIRME)
                  .select_related("entreprise").order_by("-created_at")[:limite]):
            ev.append({"type": "renouvellement", "texte": f"Renouvellement de {p.entreprise.nom}",
                       "date": p.date_paiement or p.created_at})
        libelles = {"abonnement_suspendre": "Suspension de", "abonnement_activer": "Activation de",
                    "abonnement_prolonger": "Prolongation de"}
        for j in (JournalAudit.objects.filter(action__in=libelles, type_objet="entreprise")
                  .select_related("entreprise").order_by("-created_at")[:limite]):
            nom = j.entreprise.nom if j.entreprise else "—"
            ev.append({"type": j.action.replace("abonnement_", ""), "texte": f"{libelles[j.action]} {nom}",
                       "date": j.created_at})
        ev.sort(key=lambda x: x["date"], reverse=True)
        return ev[:limite]


# ---------------------------------------------------------------------
# Entreprises
# ---------------------------------------------------------------------
class SuperAdminEntrepriseListView(ListAPIView):
    permission_classes = [EstSuperAdmin]
    serializer_class = EntrepriseAdminSerializer
    filter_backends = []  # on filtre à la main ci-dessous

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        # Un seul compteur agrégé : on ne lit aucune donnée privée des entreprises
        ctx["compteurs_interventions"] = dict(
            Intervention.objects.values_list("entreprise").annotate(n=Count("id")))
        return ctx

    def get_queryset(self):
        qs = _entreprises_qs()
        q = self.request.query_params.get("q", "").strip()
        statut = self.request.query_params.get("statut", "").strip()
        if q:
            qs = qs.filter(Q(nom__icontains=q) | Q(email__icontains=q) | Q(ville__icontains=q))
        if statut in S.values:
            qs = qs.filter(statut=statut)
        return qs.order_by("-created_at")


class SuperAdminEntrepriseActionView(APIView):
    """Activer, suspendre ou prolonger (+30 jours) manuellement un compte (même logique que l'ancienne vue Django)."""
    permission_classes = [EstSuperAdmin]

    def post(self, request, pk, action):
        if action not in ("activer", "suspendre", "prolonger"):
            return Response({"detail": "Action inconnue."}, status=status.HTTP_404_NOT_FOUND)
        ent = get_object_or_404(Entreprise, pk=pk)
        aujourdhui = timezone.localdate()
        if action == "suspendre":
            ent.statut = S.SUSPENDU
        else:
            base = max(ent.date_fin_abonnement or aujourdhui, aujourdhui)
            if action == "activer" or ent.statut != S.ACTIF:
                ent.statut = S.ACTIF
            ent.date_fin_abonnement = base + timedelta(days=30)
        ent.save()
        JournalAudit.objects.create(
            entreprise=ent, utilisateur=request.user, action=f"abonnement_{action}", type_objet="entreprise",
            objet_id=ent.pk,
            details={"statut": ent.statut, "fin": str(ent.date_fin_abonnement) if ent.date_fin_abonnement else None},
            adresse_ip=request.META.get("REMOTE_ADDR"))
        return Response({"id": ent.id, "nom": ent.nom, "statut": ent.statut,
                         "date_fin_abonnement": ent.date_fin_abonnement})


# ---------------------------------------------------------------------
# Plans et paiements d'abonnement
# ---------------------------------------------------------------------
class SuperAdminPlanListView(ListAPIView):
    permission_classes = [EstSuperAdmin]
    serializer_class = PlanSerializer
    pagination_class = None
    queryset = PlanAbonnement.objects.order_by("prix_mensuel")


class SuperAdminPaiementListView(ListAPIView):
    permission_classes = [EstSuperAdmin]
    serializer_class = PaiementAbonnementAdminSerializer
    filter_backends = []

    def get_queryset(self):
        qs = PaiementAbonnement.objects.select_related("entreprise", "plan").order_by("-created_at")
        q = self.request.query_params.get("q", "").strip()
        statut = self.request.query_params.get("statut", "").strip()
        if q:
            qs = qs.filter(Q(entreprise__nom__icontains=q) | Q(reference_passerelle__icontains=q))
        if statut in PaiementAbonnement.Statut.values:
            qs = qs.filter(statut=statut)
        return qs