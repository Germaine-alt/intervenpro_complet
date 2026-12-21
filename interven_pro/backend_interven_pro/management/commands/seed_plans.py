"""Crée ou met à jour les 3 plans d'abonnement : python manage.py seed_plans"""
from django.core.management.base import BaseCommand

from backend_interven_pro.models import PlanAbonnement

PLANS = [("Starter", 10000), ("Standard", 20000), ("Business", 30000)]


class Command(BaseCommand):
    help = "Crée ou met à jour les plans Starter (10 000), Standard (20 000) et Business (30 000 FCFA/mois)."

    def handle(self, *args, **options):
        for nom, prix in PLANS:
            plan, cree = PlanAbonnement.objects.update_or_create(
                nom=nom, defaults={"prix_mensuel": prix, "duree_essai_jours": 14, "actif": True})
            self.stdout.write(f"{'Créé' if cree else 'Mis à jour'} : {plan}")
        # Les anciens plans de test ne sont pas supprimés (paiements liés) : on les désactive.
        PlanAbonnement.objects.exclude(nom__in=[n for n, _ in PLANS]).update(actif=False)
