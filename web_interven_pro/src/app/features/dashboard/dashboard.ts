import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth/auth.service';
import { DashboardService } from '../../core/services/dashboard/dashboard.service';

@Component({
  selector: 'app-dashboard',
  imports: [RouterLink],
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.css',
})
export class Dashboard implements OnInit {
  authService = inject(AuthService);
  dashboardService = inject(DashboardService);

  user = this.authService.currentUser;
  isLoading = signal(true);

  kpis = this.dashboardService.kpis;
  urgentesEnRetard = this.dashboardService.urgentesEnRetardCount;
  tauxValidation = this.dashboardService.tauxValidation;
  facturesImpayeesCount = this.dashboardService.facturesImpayeesCount;
  activite7Jours = this.dashboardService.activite7Jours;
  prochainesInterventions = this.dashboardService.prochainesInterventions;
  interventionsRecentes = this.dashboardService.interventionsRecentes;
  totalRecentes = this.dashboardService.totalInterventionsRecentes;

  moisCourantLabel = computed(() => {
    const label = new Intl.DateTimeFormat('fr-FR', { month: 'long', year: 'numeric' }).format(
      new Date()
    );
    return label.charAt(0).toUpperCase() + label.slice(1);
  });

  moisSeulUpper = computed(() => {
    return new Intl.DateTimeFormat('fr-FR', { month: 'long' })
      .format(new Date())
      .toUpperCase();
  });

  maxBarValue = computed(() => {
    const vals = this.activite7Jours().flatMap((j) => [j.nouvelles, j.terminees]);
    return Math.max(1, ...vals);
  });

  ngOnInit() {
    this.dashboardService.chargerDashboard().subscribe({
      next: () => this.isLoading.set(false),
      error: () => this.isLoading.set(false),
    });
  }

  barHeight(val: number): number {
    return val === 0 ? 4 : Math.round((val / this.maxBarValue()) * 100);
  }

  formatFcfa(montant: number): string {
    return new Intl.NumberFormat('fr-FR').format(montant || 0) + ' F';
  }

  formatHeure(dateIso: string | null): string {
    if (!dateIso) return '--:--';
    return new Date(dateIso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  }

  formatDateCourte(dateIso: string | null): string {
    if (!dateIso) return 'Non planifiée';
    return new Date(dateIso).toLocaleDateString('fr-FR', {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
    });
  }

  statutLabel(statut: string): string {
    const labels: Record<string, string> = {
      nouvelle: 'Nouvelle',
      planifiee: 'Planifiée',
      en_cours: 'En cours',
      terminee: 'Terminée',
      validee: 'Validée',
      annulee: 'Annulée',
    };
    return labels[statut] || statut;
  }
}
