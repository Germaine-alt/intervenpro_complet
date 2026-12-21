"""
IntervenPro — logique d'abonnement : rapprocher un paiement FedaPay et prolonger le compte.

confirmer_paiement() est idempotente : le webhook et le retour navigateur peuvent arriver en même
temps (ou deux fois), l'abonnement n'est prolongé qu'une seule fois.
"""
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from backend_interven_pro.models import Entreprise, JournalAudit, PaiementAbonnement

from . import fedapay

logger = logging.getLogger(__name__)

DUREE_ABONNEMENT_JOURS = 30


@transaction.atomic
def confirmer_paiement(paiement_id):
    """Marque le paiement « confirmé » et prolonge l'abonnement de 30 jours (une seule fois)."""
    paiement = PaiementAbonnement.objects.select_for_update().get(pk=paiement_id)
    if paiement.statut == PaiementAbonnement.Statut.CONFIRME:
        return paiement  # déjà traité (webhook + retour navigateur)

    ent = Entreprise.objects.select_for_update().get(pk=paiement.entreprise_id)
    aujourdhui = timezone.localdate()

    # Abonnement encore actif : on prolonge à la suite ; sinon on repart d'aujourd'hui.
    base = aujourdhui
    if ent.statut == Entreprise.Statut.ACTIF and ent.date_fin_abonnement and ent.date_fin_abonnement > aujourdhui:
        base = ent.date_fin_abonnement
    fin = base + timedelta(days=DUREE_ABONNEMENT_JOURS)

    paiement.statut = PaiementAbonnement.Statut.CONFIRME
    paiement.date_paiement = timezone.now()
    paiement.periode_debut = base
    paiement.periode_fin = fin
    paiement.save(update_fields=["statut", "date_paiement", "periode_debut", "periode_fin"])

    # Un compte suspendu par le super admin le reste : le paiement est enregistré mais ne le réactive pas.
    if ent.statut != Entreprise.Statut.SUSPENDU:
        ent.statut = Entreprise.Statut.ACTIF
    ent.date_fin_abonnement = fin
    ent.save(update_fields=["statut", "date_fin_abonnement", "updated_at"])

    JournalAudit.objects.create(
        entreprise=ent, action="paiement_abonnement", type_objet="paiement_abonnement", objet_id=paiement.pk,
        details={"plan": paiement.plan.nom if paiement.plan else None, "montant": paiement.montant,
                 "fin": str(fin), "reference": paiement.reference_passerelle})
    return paiement


def synchroniser_paiement(paiement):
    """Relit le statut chez FedaPay et met le paiement à jour. Retourne le paiement rafraîchi."""
    if paiement.statut == PaiementAbonnement.Statut.CONFIRME or not paiement.reference_passerelle:
        return paiement

    tx = fedapay.lire_transaction(paiement.reference_passerelle)
    statut = str(tx.get("status", "")).lower()

    if statut in fedapay.STATUTS_SUCCES:
        # Garde-fou : le montant payé doit être exactement celui du plan.
        try:
            montant_ok = int(float(tx.get("amount", 0))) == paiement.montant
        except (TypeError, ValueError):
            montant_ok = False
        if not montant_ok:
            logger.error("Paiement %s : montant FedaPay %s != attendu %s", paiement.pk,
                         tx.get("amount"), paiement.montant)
            return paiement
        confirmer_paiement(paiement.pk)
    elif statut in fedapay.STATUTS_ECHEC:
        PaiementAbonnement.objects.filter(pk=paiement.pk, statut=PaiementAbonnement.Statut.EN_ATTENTE) \
            .update(statut=PaiementAbonnement.Statut.ECHOUE)

    paiement.refresh_from_db()
    return paiement
