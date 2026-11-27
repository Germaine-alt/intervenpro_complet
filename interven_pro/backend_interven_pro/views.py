"""
IntervenPro MVP — vues Django (templates)

Règles appliquées ici :
  - chaque vue est protégée par `role_requis(...)` (connexion + rôle) ;
  - toutes les requêtes passent par `.pour(entreprise)` : isolation entre entreprises ;
  - le technicien ne voit que SES missions, jamais les prix, devis ou factures ;
  - compte expiré / suspendu : toute action POST est refusée (lecture seule) ;
  - les actions importantes sont écrites dans le journal d'audit.

Gabarits attendus dans backend_interven_pro/templates/intervenpro/ (liste dans la réponse).
"""
import secrets
from datetime import timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET, require_POST

from .forms import (
    AdresseClientFormSet, AnnulationInterventionForm, ClientForm, ConnexionForm, DevisForm,
    EntrepriseProfilForm, EquipementForm, FactureForm, InscriptionEntrepriseForm,
    InterventionForm, LigneDevisFormSet, LigneFactureFormSet, PaiementForm, PhotoFormSet,
    PieceGestionFormSet, PieceTechnicienFormSet, RapportInterventionForm, ServiceForm,
    UtilisateurEntrepriseForm, enregistrer_devis, enregistrer_facture, facture_depuis_devis,
)
from .models import (
    Client, Devis, Entreprise, Equipement, Facture, HistoriqueStatutIntervention,
    Intervention, JournalAudit, LigneFacture, Notification, Paiement, RapportIntervention,
    Service, Utilisateur,
)

R = Utilisateur.Role
GESTION = (R.GERANT, R.SECRETAIRE)
TOUS = (R.GERANT, R.SECRETAIRE, R.TECHNICIEN)
S_INT = Intervention.Statut
S_FAC = Facture.Statut
S_DEV = Devis.Statut


# ---------------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------------
def _actualiser_abonnement(ent):
    """Passe l'entreprise en « expiré » quand l'essai ou l'abonnement est terminé."""
    aujourdhui = timezone.localdate()
    if ent.statut == Entreprise.Statut.ESSAI and ent.date_fin_essai and ent.date_fin_essai < aujourdhui:
        ent.statut = Entreprise.Statut.EXPIRE
        ent.save(update_fields=["statut", "updated_at"])
    elif ent.statut == Entreprise.Statut.ACTIF and ent.date_fin_abonnement and ent.date_fin_abonnement < aujourdhui:
        ent.statut = Entreprise.Statut.EXPIRE
        ent.save(update_fields=["statut", "updated_at"])


def role_requis(*roles):
    """Connexion + rôle autorisé + lecture seule si l'abonnement est expiré/suspendu."""
    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            user = request.user
            if roles and user.role not in roles:
                raise PermissionDenied
            if user.role != R.SUPER_ADMIN:
                ent = user.entreprise
                if ent is None:
                    raise PermissionDenied
                _actualiser_abonnement(ent)
                if request.method == "POST" and ent.lecture_seule:
                    messages.error(request, "Abonnement expiré ou suspendu : compte en lecture seule.")
                    return redirect("backend_interven_pro:accueil")
            return vue(request, *args, **kwargs)
        return login_required(enveloppe)
    return decorateur


def _kw(request):
    return {"entreprise": request.user.entreprise, "utilisateur": request.user}


def _obtenir(modele, request, pk):
    return get_object_or_404(modele.objects.pour(request.user.entreprise), pk=pk)


def _interventions(request):
    """Le technicien ne voit que ses propres missions."""
    qs = Intervention.objects.pour(request.user.entreprise).select_related(
        "client", "equipement", "adresse", "service", "technicien")
    if request.user.role == R.TECHNICIEN:
        qs = qs.filter(technicien=request.user)
    return qs


def _paginer(request, qs, par_page=25):
    return Paginator(qs, par_page).get_page(request.GET.get("page"))


def _journaliser(request, action, objet, **details):
    JournalAudit.objects.create(
        entreprise=request.user.entreprise, utilisateur=request.user, action=action,
        type_objet=objet.__class__.__name__.lower(), objet_id=objet.pk,
        details=details or None, adresse_ip=request.META.get("REMOTE_ADDR"))


def _notifier(entreprise, utilisateur, titre, message="", objet=None):
    Notification.objects.create(
        entreprise=entreprise, utilisateur=utilisateur, titre=titre, message=message,
        type_objet=objet.__class__.__name__.lower() if objet else "",
        objet_id=objet.pk if objet else None)


def _historique(interv, ancien, nouveau, user, commentaire=""):
    HistoriqueStatutIntervention.objects.create(
        entreprise=interv.entreprise, intervention=interv, ancien_statut=ancien,
        nouveau_statut=nouveau, utilisateur=user, commentaire=commentaire)


def _erreurs(request, exc):
    messages.error(request, " ".join(exc.messages))


# ---------------------------------------------------------------------
# Authentification et accueil
# ---------------------------------------------------------------------
class ConnexionView(LoginView):
    template_name = "intervenpro/connexion.html"
    authentication_form = ConnexionForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        user = form.get_user()
        user.derniere_connexion = timezone.now()
        user.save(update_fields=["derniere_connexion"])
        return response


def inscription(request):
    if request.user.is_authenticated:
        return redirect("backend_interven_pro:accueil")
    form = InscriptionEntrepriseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        _, gerant = form.save()
        login(request, gerant)
        messages.success(request, "Bienvenue ! Votre période d'essai gratuite a commencé.")
        return redirect("backend_interven_pro:accueil")
    return render(request, "intervenpro/inscription.html", {"form": form})


@login_required
def accueil(request):
    role = request.user.role
    if role == R.SUPER_ADMIN:
        return redirect("backend_interven_pro:admin_entreprises")
    if role == R.TECHNICIEN:
        return redirect("backend_interven_pro:mes_missions")
    return redirect("backend_interven_pro:tableau_de_bord")


# ---------------------------------------------------------------------
# Tableau de bord (5 indicateurs)
# ---------------------------------------------------------------------
@role_requis(*GESTION)
def tableau_de_bord(request):
    ent = request.user.entreprise
    maintenant = timezone.now()
    aujourdhui = timezone.localdate()
    debut_semaine = aujourdhui - timedelta(days=aujourdhui.weekday())
    fin_semaine = debut_semaine + timedelta(days=7)
    debut_mois = aujourdhui.replace(day=1)

    interventions = Intervention.objects.pour(ent)
    actives = interventions.exclude(statut=S_INT.ANNULEE)
    factures = Facture.objects.pour(ent)

    contexte = {
        "du_jour": actives.filter(date_prevue__date=aujourdhui).count(),
        "de_la_semaine": actives.filter(date_prevue__date__gte=debut_semaine,
                                        date_prevue__date__lt=fin_semaine).count(),
        "en_retard": interventions.filter(statut__in=[S_INT.PLANIFIEE, S_INT.EN_COURS],
                                          date_prevue__lt=maintenant).count(),
        "terminees_mois": interventions.filter(statut__in=[S_INT.TERMINEE, S_INT.VALIDEE],
                                               fin_le__date__gte=debut_mois).count(),
        "ca_facture_mois": factures.exclude(statut__in=[S_FAC.BROUILLON, S_FAC.ANNULEE])
                                   .filter(date_emission__gte=debut_mois)
                                   .aggregate(t=Sum("montant_total"))["t"] or 0,
        "ca_encaisse_mois": Paiement.objects.pour(ent).filter(date_paiement__gte=debut_mois)
                                    .exclude(facture__statut=S_FAC.ANNULEE)
                                    .aggregate(t=Sum("montant"))["t"] or 0,
        "impayes": factures.filter(statut__in=[S_FAC.EMISE, S_FAC.PAYEE_PARTIELLEMENT])
                           .aggregate(t=Sum(F("montant_total") - F("montant_paye")))["t"] or 0,
        "a_planifier": interventions.filter(statut=S_INT.NOUVELLE).count(),
        "a_valider": interventions.filter(statut=S_INT.TERMINEE).count(),
    }
    return render(request, "intervenpro/tableau_de_bord.html", contexte)


# ---------------------------------------------------------------------
# Clients, adresses, équipements
# ---------------------------------------------------------------------
@role_requis(*GESTION)
def client_liste(request):
    q = request.GET.get("q", "").strip()
    clients = Client.objects.pour(request.user.entreprise).order_by("nom")
    if q:
        clients = clients.filter(Q(nom__icontains=q) | Q(telephone__icontains=q))
    return render(request, "intervenpro/client_liste.html", {"page": _paginer(request, clients), "q": q})


@role_requis(*GESTION)
def client_detail(request, pk):
    client = _obtenir(Client, request, pk)
    contexte = {
        "client": client,
        "adresses": client.adresses.all(),
        "equipements": client.equipements.all(),
        "interventions": client.interventions.select_related("service", "technicien").order_by("-created_at"),
        "devis": client.devis.order_by("-created_at"),
        "factures": client.factures.order_by("-created_at"),
    }
    return render(request, "intervenpro/client_detail.html", contexte)


def _client_edition(request, client=None):
    kw = _kw(request)
    form = ClientForm(request.POST or None, instance=client, **kw)
    formset = AdresseClientFormSet(request.POST or None, instance=client or Client(),
                                   prefix="adresses", form_kwargs=kw)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        creation = client is None
        with transaction.atomic():
            client = form.save()
            formset.instance = client
            formset.save()
        _journaliser(request, "creation" if creation else "modification", client)
        messages.success(request, "Fiche client enregistrée.")
        return redirect("backend_interven_pro:client_detail", pk=client.pk)
    return render(request, "intervenpro/client_form.html", {"form": form, "formset": formset, "client": client})


@role_requis(*GESTION)
def client_creer(request):
    return _client_edition(request)


@role_requis(*GESTION)
def client_modifier(request, pk):
    return _client_edition(request, _obtenir(Client, request, pk))


def _equipement_edition(request, equipement=None):
    initial = {"client": request.GET.get("client")} if equipement is None else None
    form = EquipementForm(request.POST or None, instance=equipement, initial=initial, **_kw(request))
    if request.method == "POST" and form.is_valid():
        equipement = form.save()
        messages.success(request, "Équipement enregistré.")
        return redirect("backend_interven_pro:client_detail", pk=equipement.client_id)
    return render(request, "intervenpro/equipement_form.html", {"form": form, "equipement": equipement})


@role_requis(*GESTION)
def equipement_creer(request):
    return _equipement_edition(request)


@role_requis(*GESTION)
def equipement_modifier(request, pk):
    return _equipement_edition(request, _obtenir(Equipement, request, pk))


# ---------------------------------------------------------------------
# Catalogue de services (modifiable par le gérant)
# ---------------------------------------------------------------------
@role_requis(*GESTION)
def service_liste(request):
    services = Service.objects.pour(request.user.entreprise).order_by("nom")
    return render(request, "intervenpro/service_liste.html", {"services": services})


def _service_edition(request, service=None):
    form = ServiceForm(request.POST or None, instance=service, **_kw(request))
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Service enregistré.")
        return redirect("backend_interven_pro:service_liste")
    return render(request, "intervenpro/service_form.html", {"form": form, "service": service})


@role_requis(R.GERANT)
def service_creer(request):
    return _service_edition(request)


@role_requis(R.GERANT)
def service_modifier(request, pk):
    return _service_edition(request, _obtenir(Service, request, pk))


# ---------------------------------------------------------------------
# Interventions : liste, calendrier, création, détail
# ---------------------------------------------------------------------
@role_requis(*GESTION)
def intervention_liste(request):
    interventions = _interventions(request).order_by("-date_prevue", "-created_at")
    statut = request.GET.get("statut", "")
    technicien = request.GET.get("technicien", "")
    jour = parse_date(request.GET.get("date", "") or "")
    if statut:
        interventions = interventions.filter(statut=statut)
    if technicien.isdigit():
        interventions = interventions.filter(technicien_id=int(technicien))
    if jour:
        interventions = interventions.filter(date_prevue__date=jour)
    techniciens = Utilisateur.objects.filter(entreprise=request.user.entreprise, role=R.TECHNICIEN)
    return render(request, "intervenpro/intervention_liste.html", {
        "page": _paginer(request, interventions), "statuts": Intervention.Statut.choices,
        "techniciens": techniciens, "statut": statut, "technicien": technicien, "date": jour})


@role_requis(*GESTION)
def calendrier(request):
    vue = "jour" if request.GET.get("vue") == "jour" else "semaine"
    jour = parse_date(request.GET.get("date", "") or "") or timezone.localdate()
    if vue == "jour":
        debut, nb_jours = jour, 1
    else:
        debut, nb_jours = jour - timedelta(days=jour.weekday()), 7
    fin = debut + timedelta(days=nb_jours)

    interventions = (_interventions(request).exclude(statut=S_INT.ANNULEE)
                     .filter(date_prevue__date__gte=debut, date_prevue__date__lt=fin)
                     .order_by("date_prevue"))
    par_jour = {debut + timedelta(days=i): [] for i in range(nb_jours)}
    for interv in interventions:
        par_jour[timezone.localtime(interv.date_prevue).date()].append(interv)
    return render(request, "intervenpro/calendrier.html", {
        "vue": vue, "jour": jour, "debut": debut, "fin": fin, "par_jour": par_jour,
        "precedent": debut - timedelta(days=nb_jours), "suivant": debut + timedelta(days=nb_jours)})


def _intervention_edition(request, interv=None):
    ancien_technicien = interv.technicien_id if interv else None  # avant que le formulaire ne modifie l'instance
    initial = None
    if interv is None:
        initial = {"client": request.GET.get("client"), "equipement": request.GET.get("equipement")}
    form = InterventionForm(request.POST or None, instance=interv, initial=initial, **_kw(request))
    if request.method == "POST" and form.is_valid():
        creation = interv is None
        interv = form.save()
        for avertissement in form.avertissements:
            messages.warning(request, avertissement)
        if interv.technicien_id and interv.technicien_id != ancien_technicien:
            _notifier(interv.entreprise, interv.technicien, "Nouvelle mission",
                      f"{interv.numero} — {interv.client.nom}", interv)
        _journaliser(request, "creation" if creation else "modification", interv)
        messages.success(request, f"Intervention {interv.numero} enregistrée.")
        return redirect("backend_interven_pro:intervention_detail", pk=interv.pk)
    return render(request, "intervenpro/intervention_form.html", {"form": form, "intervention": interv})


@role_requis(*GESTION)
def intervention_creer(request):
    return _intervention_edition(request)


@role_requis(*GESTION)
def intervention_modifier(request, pk):
    return _intervention_edition(request, get_object_or_404(_interventions(request), pk=pk))


@role_requis(*TOUS)
def intervention_detail(request, pk):
    interv = get_object_or_404(_interventions(request), pk=pk)
    rapport = getattr(interv, "rapport", None)
    gestion = request.user.role in GESTION
    contexte = {
        "intervention": interv,
        "historique": interv.historique.select_related("utilisateur"),
        "rapport": rapport,
        "pieces": rapport.pieces.all() if rapport else [],
        "photos": rapport.photos.all() if rapport else [],
        "peut_voir_prix": gestion,                       # le technicien ne voit jamais les prix
        "peut_valider": gestion and interv.statut == S_INT.TERMINEE and bool(rapport and rapport.soumis_le),
        "peut_annuler": gestion and interv.statut not in (S_INT.VALIDEE, S_INT.ANNULEE),
        "form_annulation": AnnulationInterventionForm(intervention=interv) if gestion else None,
    }
    if gestion:
        contexte["devis"] = interv.devis.all()
        contexte["factures"] = interv.factures.all()
    return render(request, "intervenpro/intervention_detail.html", contexte)


@role_requis(*GESTION)
@require_POST
def intervention_annuler(request, pk):
    interv = get_object_or_404(_interventions(request), pk=pk)
    form = AnnulationInterventionForm(request.POST, intervention=interv)
    if form.is_valid():
        form.save(request.user)
        _journaliser(request, "annulation", interv, motif=form.cleaned_data["motif"])
        messages.success(request, "Intervention annulée.")
    else:
        for erreurs in form.errors.values():
            messages.error(request, " ".join(erreurs))
    return redirect("backend_interven_pro:intervention_detail", pk=pk)


@role_requis(*GESTION)
@require_POST
def intervention_valider(request, pk):
    interv = get_object_or_404(_interventions(request), pk=pk)
    rapport = getattr(interv, "rapport", None)
    if interv.statut != S_INT.TERMINEE or not (rapport and rapport.soumis_le):
        messages.error(request, "Une intervention ne peut être validée qu'avec un rapport soumis.")
    else:
        with transaction.atomic():
            interv.statut = S_INT.VALIDEE
            interv.valide_par = request.user
            interv.valide_le = timezone.now()
            interv.save(update_fields=["statut", "valide_par", "valide_le", "updated_at"])
            _historique(interv, S_INT.TERMINEE, S_INT.VALIDEE, request.user)
        _journaliser(request, "changement_statut", interv, nouveau=S_INT.VALIDEE)
        messages.success(request, "Intervention validée.")
    return redirect("backend_interven_pro:intervention_detail", pk=pk)


# ---------------------------------------------------------------------
# Technicien : missions, progression, rapport
# ---------------------------------------------------------------------
@role_requis(R.TECHNICIEN)
def mes_missions(request):
    aujourdhui = timezone.localdate()
    missions = (_interventions(request).filter(statut__in=[S_INT.PLANIFIEE, S_INT.EN_COURS])
                .order_by("date_prevue"))
    return render(request, "intervenpro/mes_missions.html", {
        "du_jour": missions.filter(date_prevue__date__lte=aujourdhui),   # y compris les retards
        "a_venir": missions.filter(date_prevue__date__gt=aujourdhui),
    })


@role_requis(R.TECHNICIEN)
@require_POST
def intervention_progression(request, pk, action):
    """Boutons « Je pars », « Je suis arrivé », « Commencer », « Terminer »."""
    interv = get_object_or_404(_interventions(request), pk=pk)
    if action not in ("depart", "arrivee", "commencer", "terminer"):
        raise Http404
    if interv.statut not in (S_INT.PLANIFIEE, S_INT.EN_COURS):
        messages.error(request, "Cette mission n'est plus modifiable.")
        return redirect("backend_interven_pro:intervention_detail", pk=pk)

    maintenant = timezone.now()
    champs = []
    if action == "depart":
        interv.depart_le = interv.depart_le or maintenant
        champs = ["depart_le"]
    elif action == "arrivee":
        interv.arrivee_le = interv.arrivee_le or maintenant
        champs = ["arrivee_le"]
    elif action == "commencer":
        if interv.statut != S_INT.PLANIFIEE:
            messages.error(request, "Cette mission est déjà commencée.")
            return redirect("backend_interven_pro:intervention_detail", pk=pk)
        interv.statut = S_INT.EN_COURS
        interv.debut_le = maintenant
        champs = ["statut", "debut_le"]
    else:  # terminer : le statut « terminée » est posé à la soumission du rapport
        if interv.statut != S_INT.EN_COURS:
            messages.error(request, "Commencez d'abord la mission.")
            return redirect("backend_interven_pro:intervention_detail", pk=pk)
        interv.fin_le = interv.fin_le or maintenant
        champs = ["fin_le"]

    with transaction.atomic():
        interv.save(update_fields=champs + ["updated_at"])
        if action == "commencer":
            _historique(interv, S_INT.PLANIFIEE, S_INT.EN_COURS, request.user)
    if action == "terminer":
        messages.info(request, "Rédigez maintenant votre rapport.")
        return redirect("backend_interven_pro:rapport_edition", pk=pk)
    return redirect("backend_interven_pro:intervention_detail", pk=pk)


@role_requis(*TOUS)
def rapport_edition(request, pk):
    interv = get_object_or_404(_interventions(request), pk=pk)
    rapport = getattr(interv, "rapport", None)
    kw = _kw(request)
    technicien = request.user.role == R.TECHNICIEN
    PiecesFormSet = PieceTechnicienFormSet if technicien else PieceGestionFormSet

    form = RapportInterventionForm(request.POST or None, request.FILES or None, intervention=interv, **kw)
    pieces = PiecesFormSet(request.POST or None, instance=rapport or RapportIntervention(),
                           prefix="pieces", form_kwargs=kw)
    photos = PhotoFormSet(request.POST or None, request.FILES or None,
                          instance=rapport or RapportIntervention(), prefix="photos", form_kwargs=kw)

    if request.method == "POST" and form.is_valid() and pieces.is_valid() and photos.is_valid():
        with transaction.atomic():
            rapport = form.save()
            pieces.instance = rapport
            pieces.save()
            photos.instance = rapport
            photos.save()
        if rapport.soumis_le:
            _journaliser(request, "rapport_soumis", interv)
            messages.success(request, "Rapport soumis.")
        else:
            messages.success(request, "Rapport enregistré (non soumis).")
        return redirect("backend_interven_pro:intervention_detail", pk=pk)
    return render(request, "intervenpro/rapport_form.html", {
        "intervention": interv, "form": form, "pieces": pieces, "photos": photos})


# ---------------------------------------------------------------------
# Devis
# ---------------------------------------------------------------------
@role_requis(*GESTION)
def devis_liste(request):
    devis = Devis.objects.pour(request.user.entreprise).select_related("client").order_by("-created_at")
    statut = request.GET.get("statut", "")
    if statut:
        devis = devis.filter(statut=statut)
    return render(request, "intervenpro/devis_liste.html", {
        "page": _paginer(request, devis), "statuts": Devis.Statut.choices, "statut": statut})


@role_requis(*GESTION)
def devis_detail(request, pk):
    devis = _obtenir(Devis, request, pk)
    return render(request, "intervenpro/devis_detail.html", {
        "devis": devis, "lignes": devis.lignes.all(), "factures": devis.factures.all()})


def _devis_edition(request, devis=None):
    if devis and devis.statut in (S_DEV.ACCEPTE, S_DEV.REFUSE):
        messages.error(request, "Un devis accepté ou refusé ne peut plus être modifié.")
        return redirect("backend_interven_pro:devis_detail", pk=devis.pk)
    kw = _kw(request)
    initial = None
    if devis is None:
        initial = {"client": request.GET.get("client"), "intervention": request.GET.get("intervention")}
    form = DevisForm(request.POST or None, instance=devis, initial=initial, **kw)
    formset = LigneDevisFormSet(request.POST or None, instance=devis or Devis(), prefix="lignes", form_kwargs=kw)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        creation = devis is None
        devis = enregistrer_devis(form, formset)
        _journaliser(request, "creation" if creation else "modification", devis)
        messages.success(request, f"Devis {devis.numero} enregistré.")
        return redirect("backend_interven_pro:devis_detail", pk=devis.pk)
    return render(request, "intervenpro/devis_form.html", {"form": form, "formset": formset, "devis": devis})


@role_requis(*GESTION)
def devis_creer(request):
    return _devis_edition(request)


@role_requis(*GESTION)
def devis_modifier(request, pk):
    return _devis_edition(request, _obtenir(Devis, request, pk))


TRANSITIONS_DEVIS = {
    "envoyer": ((S_DEV.BROUILLON,), S_DEV.ENVOYE),
    "accepter": ((S_DEV.BROUILLON, S_DEV.ENVOYE), S_DEV.ACCEPTE),
    "refuser": ((S_DEV.BROUILLON, S_DEV.ENVOYE), S_DEV.REFUSE),
}


@role_requis(*GESTION)
@require_POST
def devis_statut(request, pk, action):
    if action not in TRANSITIONS_DEVIS:
        raise Http404
    devis = _obtenir(Devis, request, pk)
    depart, arrivee = TRANSITIONS_DEVIS[action]
    if devis.statut not in depart:
        messages.error(request, "Ce changement de statut n'est pas possible.")
    elif action == "envoyer" and not devis.lignes.exists():
        messages.error(request, "Ajoutez au moins une ligne avant d'envoyer le devis.")
    else:
        ancien = devis.statut
        devis.statut = arrivee
        if action == "envoyer" and not devis.token_public:
            devis.token_public = secrets.token_urlsafe(32)   # lien de partage (WhatsApp / e-mail)
        devis.save(update_fields=["statut", "token_public", "updated_at"])
        _journaliser(request, "changement_statut", devis, ancien=ancien, nouveau=arrivee)
        messages.success(request, f"Devis {devis.get_statut_display().lower()}.")
    return redirect("backend_interven_pro:devis_detail", pk=pk)


@role_requis(*GESTION)
@require_POST
def devis_facturer(request, pk):
    devis = _obtenir(Devis, request, pk)
    try:
        facture = facture_depuis_devis(devis, request.user)
    except ValidationError as e:
        _erreurs(request, e)
        return redirect("backend_interven_pro:devis_detail", pk=pk)
    _journaliser(request, "creation", facture, depuis_devis=devis.numero)
    messages.success(request, "Facture brouillon créée à partir du devis. Vérifiez-la puis émettez-la.")
    return redirect("backend_interven_pro:facture_modifier", pk=facture.pk)


# ---------------------------------------------------------------------
# Factures et paiements
# ---------------------------------------------------------------------
@role_requis(*GESTION)
def facture_liste(request):
    factures = Facture.objects.pour(request.user.entreprise).select_related("client").order_by("-created_at")
    statut = request.GET.get("statut", "")
    if statut:
        factures = factures.filter(statut=statut)
    return render(request, "intervenpro/facture_liste.html", {
        "page": _paginer(request, factures), "statuts": Facture.Statut.choices, "statut": statut})


@role_requis(*GESTION)
def impayes(request):
    aujourdhui = timezone.localdate()
    factures = list(Facture.objects.pour(request.user.entreprise)
                    .filter(statut__in=[S_FAC.EMISE, S_FAC.PAYEE_PARTIELLEMENT])
                    .select_related("client").order_by("date_echeance", "date_emission"))
    for f in factures:
        reference = f.date_echeance or f.date_emission
        f.anciennete = max((aujourdhui - reference).days, 0) if reference else 0
    return render(request, "intervenpro/impayes.html", {
        "factures": factures, "total": sum(f.solde for f in factures)})


@role_requis(*GESTION)
def facture_detail(request, pk):
    facture = _obtenir(Facture, request, pk)
    return render(request, "intervenpro/facture_detail.html", {
        "facture": facture, "lignes": facture.lignes.all(),
        "paiements": facture.paiements.select_related("enregistre_par").order_by("date_paiement")})


def _facture_edition(request, facture=None):
    if facture and facture.statut != S_FAC.BROUILLON:
        messages.error(request, "Une facture émise ne peut plus être modifiée : annulez-la puis créez-en une nouvelle.")
        return redirect("backend_interven_pro:facture_detail", pk=facture.pk)
    kw = _kw(request)
    initial = None
    if facture is None:
        initial = {k: request.GET.get(k) for k in ("client", "intervention", "devis")}
    form = FactureForm(request.POST or None, instance=facture, initial=initial, **kw)
    formset = LigneFactureFormSet(request.POST or None, instance=facture or Facture(),
                                  prefix="lignes", form_kwargs=kw)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        creation = facture is None
        facture = enregistrer_facture(form, formset)
        _journaliser(request, "creation" if creation else "modification", facture)
        messages.success(request, "Facture brouillon enregistrée.")
        return redirect("backend_interven_pro:facture_detail", pk=facture.pk)
    return render(request, "intervenpro/facture_form.html", {"form": form, "formset": formset, "facture": facture})


@role_requis(*GESTION)
def facture_creer(request):
    return _facture_edition(request)


@role_requis(*GESTION)
def facture_modifier(request, pk):
    return _facture_edition(request, _obtenir(Facture, request, pk))


@role_requis(*GESTION)
@require_POST
def facture_depuis_intervention(request, pk):
    """Facture brouillon pré-remplie : service de l'intervention + pièces utilisées (avec prix)."""
    interv = get_object_or_404(_interventions(request), pk=pk)
    ent = request.user.entreprise
    with transaction.atomic():
        facture = Facture.objects.create(entreprise=ent, client=interv.client, intervention=interv,
                                         cree_par=request.user)
        ordre = 0
        if interv.service and interv.service.prix_indicatif is not None:
            LigneFacture.objects.create(entreprise=ent, facture=facture, service=interv.service,
                                        designation=interv.service.nom,
                                        prix_unitaire=interv.service.prix_indicatif, ordre=ordre)
            ordre += 1
        rapport = getattr(interv, "rapport", None)
        for piece in (rapport.pieces.all() if rapport else []):
            if piece.prix_unitaire is not None:
                ordre += 1
                LigneFacture.objects.create(entreprise=ent, facture=facture, designation=piece.designation,
                                            quantite=piece.quantite, prix_unitaire=piece.prix_unitaire,
                                            ordre=ordre)
        facture.montant_total = sum(l.total_ligne for l in facture.lignes.all())
        facture.save(update_fields=["montant_total", "updated_at"])
    _journaliser(request, "creation", facture, depuis_intervention=interv.numero)
    messages.success(request, "Facture brouillon créée : complétez les lignes puis émettez-la.")
    return redirect("backend_interven_pro:facture_modifier", pk=facture.pk)


@role_requis(*GESTION)
@require_POST
def facture_emettre(request, pk):
    facture = _obtenir(Facture, request, pk)
    if facture.statut != S_FAC.BROUILLON:
        messages.error(request, "Cette facture est déjà émise.")
    elif not facture.lignes.exists() or facture.montant_total <= 0:
        messages.error(request, "Ajoutez au moins une ligne avec un montant avant d'émettre la facture.")
    else:
        facture.emettre()
        _journaliser(request, "emission", facture, numero=facture.numero)
        messages.success(request, f"Facture {facture.numero} émise.")
    return redirect("backend_interven_pro:facture_detail", pk=pk)


@role_requis(*GESTION)
@require_POST
def facture_annuler(request, pk):
    """Une facture émise n'est jamais modifiée ni supprimée, seulement annulée (motif obligatoire)."""
    facture = _obtenir(Facture, request, pk)
    motif = request.POST.get("motif", "").strip()
    if facture.statut in (S_FAC.BROUILLON, S_FAC.ANNULEE):
        messages.error(request, "Seule une facture émise peut être annulée.")
    elif not motif:
        messages.error(request, "Le motif d'annulation est obligatoire.")
    else:
        facture.statut = S_FAC.ANNULEE
        facture.motif_annulation = motif
        facture.annulee_le = timezone.now()
        facture.save(update_fields=["statut", "motif_annulation", "annulee_le", "updated_at"])
        _journaliser(request, "annulation", facture, motif=motif)
        messages.success(request, "Facture annulée.")
    return redirect("backend_interven_pro:facture_detail", pk=pk)


@role_requis(*GESTION)
@require_POST
def facture_supprimer_brouillon(request, pk):
    facture = _obtenir(Facture, request, pk)
    if facture.statut != S_FAC.BROUILLON:
        messages.error(request, "Seul un brouillon peut être supprimé.")
        return redirect("backend_interven_pro:facture_detail", pk=pk)
    facture.delete()
    messages.success(request, "Brouillon supprimé.")
    return redirect("backend_interven_pro:facture_liste")


@role_requis(*GESTION)
def paiement_ajouter(request, pk):
    facture = _obtenir(Facture, request, pk)
    form = PaiementForm(request.POST or None, facture=facture, **_kw(request))
    if request.method == "POST" and form.is_valid():
        paiement = form.save()
        _journaliser(request, "paiement", paiement, facture=facture.numero, montant=paiement.montant)
        messages.success(request, "Paiement enregistré.")
        return redirect("backend_interven_pro:facture_detail", pk=pk)
    return render(request, "intervenpro/paiement_form.html", {"form": form, "facture": facture})


# ---------------------------------------------------------------------
# Liens publics (le client n'a pas de compte) : lecture seule
# ---------------------------------------------------------------------
@require_GET
def devis_public(request, token):
    devis = get_object_or_404(Devis.objects.select_related("entreprise", "client"),
                              token_public=token, statut__in=[S_DEV.ENVOYE, S_DEV.ACCEPTE, S_DEV.REFUSE])
    return render(request, "intervenpro/devis_public.html", {"devis": devis, "lignes": devis.lignes.all()})


@require_GET
def facture_public(request, token):
    facture = get_object_or_404(Facture.objects.select_related("entreprise", "client"), token_public=token)
    if facture.statut == S_FAC.BROUILLON:
        raise Http404
    return render(request, "intervenpro/facture_public.html", {
        "facture": facture, "lignes": facture.lignes.all(), "paiements": facture.paiements.all()})


# ---------------------------------------------------------------------
# Entreprise, utilisateurs, notifications
# ---------------------------------------------------------------------
@role_requis(R.GERANT)
def entreprise_profil(request):
    form = EntrepriseProfilForm(request.POST or None, request.FILES or None, instance=request.user.entreprise)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profil de l'entreprise mis à jour.")
        return redirect("backend_interven_pro:entreprise_profil")
    return render(request, "intervenpro/entreprise_profil.html", {
        "form": form, "entreprise": request.user.entreprise})


@role_requis(R.GERANT)
def utilisateur_liste(request):
    utilisateurs = (Utilisateur.objects.filter(entreprise=request.user.entreprise)
                    .order_by("role", "nom"))
    return render(request, "intervenpro/utilisateur_liste.html", {"utilisateurs": utilisateurs})


def _utilisateur_edition(request, utilisateur=None):
    form = UtilisateurEntrepriseForm(request.POST or None, instance=utilisateur, **_kw(request))
    if request.method == "POST" and form.is_valid():
        utilisateur = form.save()
        _journaliser(request, "modification" if form.instance.pk else "creation", utilisateur)
        messages.success(request, "Utilisateur enregistré.")
        return redirect("backend_interven_pro:utilisateur_liste")
    return render(request, "intervenpro/utilisateur_form.html", {"form": form, "utilisateur": utilisateur})


@role_requis(R.GERANT)
def utilisateur_creer(request):
    return _utilisateur_edition(request)


@role_requis(R.GERANT)
def utilisateur_modifier(request, pk):
    utilisateur = get_object_or_404(
        Utilisateur.objects.filter(entreprise=request.user.entreprise,
                                   role__in=UtilisateurEntrepriseForm.ROLES_AUTORISES), pk=pk)
    return _utilisateur_edition(request, utilisateur)


@role_requis(*TOUS)
def notifications(request):
    qs = Notification.objects.pour(request.user.entreprise).filter(utilisateur=request.user)
    if request.method == "POST":
        qs.filter(lue=False).update(lue=True)
        return redirect("backend_interven_pro:notifications")
    return render(request, "intervenpro/notifications.html", {"page": _paginer(request, qs.order_by("-created_at"))})


# ---------------------------------------------------------------------
# Administration de la plateforme (super admin = l'éditeur)
# ---------------------------------------------------------------------
@role_requis(R.SUPER_ADMIN)
def admin_entreprises(request):
    q = request.GET.get("q", "").strip()
    entreprises = Entreprise.objects.all().order_by("-created_at")
    if q:
        entreprises = entreprises.filter(Q(nom__icontains=q) | Q(email__icontains=q))
    for e in entreprises:
        _actualiser_abonnement(e)
    stats = {
        "actives": Entreprise.objects.filter(statut__in=[Entreprise.Statut.ACTIF, Entreprise.Statut.ESSAI]).count(),
        "interventions": Intervention.objects.count(),  # simple compteur : aucune donnée privée consultée
    }
    return render(request, "intervenpro/admin_entreprises.html", {
        "page": _paginer(request, entreprises), "q": q, "stats": stats})


@role_requis(R.SUPER_ADMIN)
@require_POST
def admin_entreprise_action(request, pk, action):
    """Activer, suspendre ou prolonger (+30 jours) manuellement un compte."""
    if action not in ("activer", "suspendre", "prolonger"):
        raise Http404
    ent = get_object_or_404(Entreprise, pk=pk)
    aujourdhui = timezone.localdate()
    if action == "suspendre":
        ent.statut = Entreprise.Statut.SUSPENDU
    else:
        base = max(ent.date_fin_abonnement or aujourdhui, aujourdhui)
        if action == "activer" or ent.statut != Entreprise.Statut.ACTIF:
            ent.statut = Entreprise.Statut.ACTIF
        ent.date_fin_abonnement = base + timedelta(days=30)
    ent.save()
    JournalAudit.objects.create(
        entreprise=ent, utilisateur=request.user, action=f"abonnement_{action}", type_objet="entreprise",
        objet_id=ent.pk, details={"statut": ent.statut,
                                  "fin": str(ent.date_fin_abonnement) if ent.date_fin_abonnement else None},
        adresse_ip=request.META.get("REMOTE_ADDR"))
    messages.success(request, f"{ent.nom} : {ent.get_statut_display().lower()}.")
    return redirect("backend_interven_pro:admin_entreprises")