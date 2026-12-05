import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { forkJoin } from 'rxjs';
import { SuperAdminService } from '../../../core/services/super-admin/super-admin.service';
import { EntrepriseAdmin, PlanAdmin } from '../../../core/models/super-admin.model';

@Component({
  selector: 'app-super-admin-abonnements',
  imports: [DatePipe],
  templateUrl: './super-admin-abonnements.html',
  styleUrl: '../super-admin-shared.css',
})
export class SuperAdminAbonnementsPage implements OnInit {
  private api = inject(SuperAdminService);

  plans = signal<PlanAdmin[]>([]);
  entreprises = signal<EntrepriseAdmin[]>([]);
  chargement = signal(true);

  /** Comptes dont l'essai ou l'abonnement se termine dans les 7 prochains jours (ou déjà dépassé). */
  aSurveiller = computed(() => {
    const limite = Date.now() + 7 * 86_400_000;
    return this.entreprises()
      .map((e) => ({ e, fin: e.statut === 'essai' ? e.date_fin_essai : e.date_fin_abonnement }))
      .filter((x) => (x.e.statut === 'essai' || x.e.statut === 'actif') && x.fin && new Date(x.fin).getTime() <= limite)
      .sort((a, b) => new Date(a.fin!).getTime() - new Date(b.fin!).getTime());
  });

  ngOnInit() {
    forkJoin({ plans: this.api.plans(), ent: this.api.entreprises({ page: 1 }) }).subscribe({
      next: ({ plans, ent }) => {
        this.plans.set(plans);
        this.entreprises.set(ent.results);
        this.chargement.set(false);
      },
      error: () => this.chargement.set(false),
    });
  }

  formatFcfa(n: number) {
    return new Intl.NumberFormat('fr-FR').format(n) + ' FCFA';
  }
}