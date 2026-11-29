"""Recherche globale (barre « Ctrl K » du tableau de bord).

GET /api/recherche/?q=dupont&limite=5

Réponse :
{
  "q": "dupont",
  "total": 7,
  "groupes": [
    {"type": "client", "label": "Clients",
     "items": [{"id": 3, "titre": "Dupont SARL", "sous_titre": "90 12 34 56", "badge": "Entreprise"}]},
    ...
  ]
}

Règles :
- Toujours limitée à l'entreprise de l'utilisateur (isolation multi-entreprise).
- Gérant / secrétaire : clients, interventions, équipements, devis, factures, paiements, services ;
  le gérant voit en plus l'équipe (secrétaires et techniciens).
- Technicien : uniquement SES interventions (même règle que la liste des interventions).
- Plusieurs mots = tous doivent être trouvés (chacun dans au moins un des champs).
"""
from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from backend_interven_pro.models import (
    Client, Devis, Equipement, Facture, Intervention, Paiement, Service, Utilisateur,
)
from .permissions import EstMembreEntreprise

R = Utilisateur.Role

LONGUEUR_MIN = 2
LIMITE_DEFAUT = 5
LIMITE_MAX = 10


def _filtre(termes, champs):
    """ET entre les mots, OU entre les champs."""
    condition = Q()
    for terme in termes:
        sous = Q()
        for champ in champs:
            sous |= Q(**{f"{champ}__icontains": terme})
        condition &= sous
    return condition


def _fcfa(montant):
    return f"{montant:,}".replace(",", " ") + " F"


class RechercheView(APIView):
    permission_classes = [EstMembreEntreprise]  # lecture seule autorisée même si l'abonnement est expiré

    @extend_schema(
        parameters=[
            OpenApiParameter("q", str, description="Texte recherché (2 caractères minimum)"),
            OpenApiParameter("limite", int, description="Résultats par catégorie (5 par défaut, 10 maximum)"),
        ],
        responses={200: dict},
    )
    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        try:
            limite = max(1, min(int(request.query_params.get("limite", LIMITE_DEFAUT)), LIMITE_MAX))
        except (TypeError, ValueError):
            limite = LIMITE_DEFAUT

        if len(q) < LONGUEUR_MIN:
            return Response({"q": q, "total": 0, "groupes": []})

        termes = q.split()
        user = request.user
        ent = user.entreprise
        groupes = []

        def ajouter(type_, label, items):
            if items:
                groupes.append({"type": type_, "label": label, "items": items})

        # --- Interventions (tous les rôles ; le technicien ne voit que les siennes) ---
        interventions = Intervention.objects.pour(ent).select_related("client", "technicien")
        if user.role == R.TECHNICIEN:
            interventions = interventions.filter(technicien=user)
        interventions = interventions.filter(_filtre(termes, [
            "numero", "description_probleme", "client__nom", "client__telephone",
            "equipement__numero_serie", "equipement__marque", "equipement__modele",
            "service__nom", "technicien__nom", "technicien__prenom",
        ])).order_by("-date_prevue", "-created_at")[:limite]
        ajouter("intervention", "Interventions", [
            {
                "id": i.id,
                "titre": i.numero,
                "sous_titre": f"{i.client.nom}" + (f" — {i.description_probleme[:60]}" if i.description_probleme else ""),
                "badge": i.get_statut_display(),
                "terme": i.numero,
            }
            for i in interventions
        ])

        if user.role == R.TECHNICIEN:
            return self._reponse(q, groupes)

        # --- Clients ---
        clients = Client.objects.pour(ent).filter(_filtre(termes, [
            "nom", "telephone", "whatsapp", "email", "adresses__quartier", "adresses__adresse",
        ])).distinct().order_by("nom")[:limite]
        ajouter("client", "Clients", [
            {"id": c.id, "titre": c.nom, "sous_titre": c.telephone, "badge": c.get_type_display(),
             "terme": c.nom}
            for c in clients
        ])

        # --- Équipements ---
        equipements = Equipement.objects.pour(ent).select_related("client").filter(_filtre(termes, [
            "type", "marque", "modele", "numero_serie", "emplacement", "client__nom",
        ])).order_by("-created_at")[:limite]
        ajouter("equipement", "Équipements", [
            {
                "id": e.id,
                "titre": " ".join(p for p in (e.type, e.marque, e.modele) if p),
                "sous_titre": f"{e.client.nom}" + (f" — N° série {e.numero_serie}" if e.numero_serie else ""),
                "badge": "",
                "terme": e.numero_serie or e.marque or e.type,
            }
            for e in equipements
        ])

        # --- Devis ---
        devis = Devis.objects.pour(ent).select_related("client").filter(
            _filtre(termes, ["numero", "client__nom"])
        ).order_by("-created_at")[:limite]
        ajouter("devis", "Devis", [
            {"id": d.id, "titre": d.numero, "sous_titre": f"{d.client.nom} — {_fcfa(d.montant_total)}",
             "badge": d.get_statut_display(), "terme": d.numero}
            for d in devis
        ])

        # --- Factures (numéro nul tant que la facture est en brouillon) ---
        factures = Facture.objects.pour(ent).select_related("client").filter(
            _filtre(termes, ["numero", "client__nom"])
        ).order_by("-created_at")[:limite]
        ajouter("facture", "Factures", [
            {"id": f.id, "titre": f.numero or "Brouillon", "sous_titre": f"{f.client.nom} — {_fcfa(f.montant_total)}",
             "badge": f.get_statut_display(), "terme": f.numero or f.client.nom}
            for f in factures
        ])

        # --- Paiements ---
        paiements = Paiement.objects.pour(ent).select_related("facture", "facture__client").filter(
            _filtre(termes, ["reference", "facture__numero", "facture__client__nom"])
        ).order_by("-date_paiement", "-created_at")[:limite]
        ajouter("paiement", "Paiements", [
            {
                "id": p.id,
                "titre": f"{_fcfa(p.montant)} — {p.get_mode_display()}",
                "sous_titre": f"{p.facture.client.nom} — facture {p.facture.numero or ''}".strip(" —"),
                "badge": p.reference,
                "terme": p.facture.numero or p.facture.client.nom,
            }
            for p in paiements
        ])

        # --- Catalogue de services ---
        services = Service.objects.pour(ent).filter(
            _filtre(termes, ["nom", "description"])
        ).order_by("nom")[:limite]
        ajouter("service", "Catalogue de services", [
            {"id": s.id, "titre": s.nom, "sous_titre": s.description[:70],
             "badge": "" if s.actif else "Inactif", "terme": s.nom}
            for s in services
        ])

        # --- Équipe (gérant uniquement, comme la page Techniciens) ---
        if user.role == R.GERANT:
            equipe = Utilisateur.objects.filter(
                entreprise=ent, role__in=(R.SECRETAIRE, R.TECHNICIEN),
            ).filter(_filtre(termes, ["nom", "prenom", "identifiant", "telephone", "email"])
                     ).order_by("role", "nom")[:limite]
            ajouter("technicien", "Équipe", [
                {"id": u.id, "titre": str(u), "sous_titre": u.telephone or u.identifiant,
                 "badge": u.get_role_display(), "terme": str(u)}
                for u in equipe
            ])

        return self._reponse(q, groupes)

    @staticmethod
    def _reponse(q, groupes):
        return Response({
            "q": q,
            "total": sum(len(g["items"]) for g in groupes),
            "groupes": groupes,
        })
