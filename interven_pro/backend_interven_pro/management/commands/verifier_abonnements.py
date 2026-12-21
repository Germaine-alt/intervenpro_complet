"""Tâche quotidienne : expire les comptes dont l'essai/abonnement est terminé et envoie les rappels.

    python manage.py verifier_abonnements              # exécution normale
    python manage.py verifier_abonnements --dry-run    # affiche ce qui serait fait, sans rien écrire ni envoyer

À planifier une fois par jour (ex. 06:00, heure de Lomé) : cron, Planificateur de tâches Windows, ou
« cron job » de l'hébergeur. La commande est idempotente : la relancer plusieurs fois dans la journée
ne renvoie aucun message en double.

1. Expiration : essai ou abonnement dont la date de fin est dépassée  ->  statut « expire »
   (lecture seule, aucune donnée supprimée) + notification + e-mail au gérant.
2. Rappels : à J-7, J-3 et J-1 (le dernier jour inclus), notification + e-mail au gérant.
   Si la tâche a manqué un jour, le rappel du seuil franchi part quand même au passage suivant.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from backend_interven_pro.models import Entreprise, JournalAudit, Notification, Utilisateur

logger = logging.getLogger(__name__)

SEUILS_RAPPEL = (7, 3, 1)
ACTION_RAPPEL = "rappel_abonnement"
ACTION_EXPIRATION = "expiration_abonnement"


def _adresse_email(utilisateur):
    if utilisateur.email:
        return utilisateur.email
    return utilisateur.identifiant if "@" in utilisateur.identifiant else ""


def _date_fin(ent):
    """Date limite à surveiller selon le statut (essai ou abonnement payé)."""
    if ent.statut == Entreprise.Statut.ESSAI:
        return ent.date_fin_essai
    if ent.statut == Entreprise.Statut.ACTIF:
        return ent.date_fin_abonnement
    return None


def _seuil_atteint(jours_restants):
    """Plus petit seuil (7, 3 ou 1) couvrant le nombre de jours restants, ou None si > 7 jours."""
    for seuil in sorted(SEUILS_RAPPEL):
        if jours_restants <= seuil:
            return seuil
    return None


class Command(BaseCommand):
    help = "Expire les essais/abonnements terminés et envoie les rappels J-7, J-3 et J-1."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true",
                            help="Affiche les actions prévues sans modifier la base ni envoyer de message.")

    def handle(self, *args, **options):
        self.dry_run = options["dry_run"]
        self.aujourdhui = timezone.localdate()
        self.lien = f"{settings.FRONTEND_URL}/parametres?tab=abonnement"

        nb_expirees = self._expirer()
        nb_rappels = self._rappeler()

        prefixe = "[SIMULATION] " if self.dry_run else ""
        self.stdout.write(self.style.SUCCESS(
            f"{prefixe}Terminé : {nb_expirees} compte(s) expiré(s), {nb_rappels} rappel(s) envoyé(s)."))

    # ------------------------------------------------------------------
    # 1. Expiration
    # ------------------------------------------------------------------
    def _expirer(self):
        a_expirer = [
            ent for ent in Entreprise.objects.filter(statut__in=[Entreprise.Statut.ESSAI, Entreprise.Statut.ACTIF])
            if (fin := _date_fin(ent)) and fin < self.aujourdhui
        ]
        for ent in a_expirer:
            etait_essai = ent.statut == Entreprise.Statut.ESSAI
            fin = _date_fin(ent)
            self.stdout.write(f"Expiration : {ent.nom} ({'essai' if etait_essai else 'abonnement'} fini le {fin})")
            if self.dry_run:
                continue

            with transaction.atomic():
                ent.statut = Entreprise.Statut.EXPIRE
                ent.save(update_fields=["statut", "updated_at"])
                JournalAudit.objects.create(
                    entreprise=ent, action=ACTION_EXPIRATION, type_objet="entreprise", objet_id=ent.pk,
                    details={"origine": "essai" if etait_essai else "abonnement", "fin": str(fin)})

            if etait_essai:
                titre = "Votre essai gratuit est terminé"
                corps = ("Votre période d'essai est terminée. Votre compte est maintenant en lecture seule : "
                         "vos données sont conservées. Choisissez une offre pour retrouver l'accès complet.")
            else:
                titre = "Votre abonnement a expiré"
                corps = ("Votre abonnement a expiré. Votre compte est en lecture seule : vos données sont "
                         "conservées. Renouvelez pour retrouver l'accès complet.")
            self._prevenir(ent, titre, corps)
        return len(a_expirer)

    # ------------------------------------------------------------------
    # 2. Rappels J-7 / J-3 / J-1
    # ------------------------------------------------------------------
    def _rappeler(self):
        envoyes = 0
        candidats = Entreprise.objects.filter(statut__in=[Entreprise.Statut.ESSAI, Entreprise.Statut.ACTIF])
        for ent in candidats:
            fin = _date_fin(ent)
            if not fin or fin < self.aujourdhui:
                continue  # sans date, ou déjà traité par l'expiration
            jours = (fin - self.aujourdhui).days
            seuil = _seuil_atteint(jours)
            if seuil is None:
                continue
            if JournalAudit.objects.filter(entreprise=ent, action=ACTION_RAPPEL,
                                           details__seuil=seuil, details__fin=str(fin)).exists():
                continue  # ce rappel est déjà parti pour cette échéance

            essai = ent.statut == Entreprise.Statut.ESSAI
            self.stdout.write(f"Rappel J-{seuil} : {ent.nom} ({jours} jour(s) restant(s), fin le {fin})")
            envoyes += 1
            if self.dry_run:
                continue

            quand = ("aujourd'hui" if jours == 0 else "demain" if jours == 1 else f"dans {jours} jours")
            if essai:
                titre = f"Votre essai gratuit se termine {quand}"
                corps = (f"Votre essai gratuit se termine {quand} ({fin:%d/%m/%Y}). "
                         "Choisissez une offre pour continuer sans interruption.")
            else:
                titre = f"Votre abonnement se termine {quand}"
                corps = (f"Votre abonnement se termine {quand} ({fin:%d/%m/%Y}). "
                         "Renouvelez-le pour continuer sans interruption.")
            with transaction.atomic():
                JournalAudit.objects.create(
                    entreprise=ent, action=ACTION_RAPPEL, type_objet="entreprise", objet_id=ent.pk,
                    details={"seuil": seuil, "fin": str(fin), "jours_restants": jours,
                             "origine": "essai" if essai else "abonnement"})
            self._prevenir(ent, titre, corps)
        return envoyes

    # ------------------------------------------------------------------
    # Envoi : notification dans l'application (cloche) + e-mail aux gérants
    # ------------------------------------------------------------------
    def _prevenir(self, ent, titre, corps):
        gerants = list(Utilisateur.objects.filter(entreprise=ent, role=Utilisateur.Role.GERANT, is_active=True))

        Notification.objects.bulk_create([
            Notification(entreprise=ent, utilisateur=g, titre=titre, message=corps,
                         type_objet="abonnement", objet_id=ent.pk)
            for g in gerants
        ])

        destinataires = sorted({a for g in gerants if (a := _adresse_email(g))}) or ([ent.email] if ent.email else [])
        if not destinataires:
            logger.warning("Aucune adresse e-mail pour prévenir l'entreprise #%s.", ent.pk)
            return
        try:
            send_mail(
                f"IntervenPro — {titre}",
                f"Bonjour,\n\n{corps}\n\nGérer mon abonnement : {self.lien}\n\nL'équipe IntervenPro",
                None, destinataires)
        except Exception:  # noqa: BLE001 — un e-mail en échec ne doit pas bloquer les autres entreprises
            logger.exception("Envoi de l'e-mail d'abonnement impossible (entreprise #%s)", ent.pk)
