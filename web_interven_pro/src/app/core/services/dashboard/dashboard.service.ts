import { Injectable, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { forkJoin, tap } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { Entreprise } from '../../models/auth.model';
import { Intervention } from '../../models/intervention.model';

export interface TableauDeBordKpis {
  interventions_du_jour: number;
  interventions_semaine: number;
  interventions_en_retard: number;
  interventions_terminees_mois: number;
  ca_facture_mois: number;
  ca_encaisse_mois: number;
  total_impayes: number;
}

export interface JourActivite {
  dateIso: string;
  label: string;
  nouvelles: number;
  terminees: number;
}

@Injectable({
  providedIn: 'root',
})
export class DashboardService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  // Données dynamiques partagées avec MainLayout
  entrepriseDetail = signal<Entreprise | null>(null);
  interventionsEnRetardCount = signal<number>(0);
  notificationsNonLuesCount = signal<number>(0);

  // Données dynamiques du Dashboard
  kpis = signal<TableauDeBordKpis>({
    interventions_du_jour: 0,
    interventions_semaine: 0,
    interventions_en_retard: 0,
    interventions_terminees_mois: 0,
    ca_facture_mois: 0,
    ca_encaisse_mois: 0,
    total_impayes: 0,
  });

  urgentesEnRetardCount = signal<number>(0);
  tauxValidation = signal<number>(0);
  facturesImpayeesCount = signal<number>(0);
  activite7Jours = signal<JourActivite[]>([]);
  prochainesInterventions = signal<Intervention[]>([]);
  interventionsRecentes = signal<Intervention[]>([]);
  totalInterventionsRecentes = signal<number>(0);

  /** Charge les infos de la barre latérale et du header */
  chargerInfosLayout() {
    this.http
      .get<Entreprise>(`${this.apiUrl}/entreprise/profil/`)
      .subscribe((ent) => this.entrepriseDetail.set(ent));

    this.http
      .get<TableauDeBordKpis>(`${this.apiUrl}/tableau-de-bord/`)
      .subscribe((data) => {
        this.kpis.set(data);
        this.interventionsEnRetardCount.set(data.interventions_en_retard || 0);
      });

    this.http
      .get<{ nombre: number }>(`${this.apiUrl}/notifications/non-lues/`)
      .subscribe((res) => this.notificationsNonLuesCount.set(res.nombre || 0));
  }

  /** Charge toutes les données réelles du tableau de bord */
  chargerDashboard() {
    const aujourdhui = new Date().toISOString().split('T')[0];

    return forkJoin({
      kpis: this.http.get<TableauDeBordKpis>(`${this.apiUrl}/tableau-de-bord/`),
      recentes: this.http.get<{ count: number; results: Intervention[] }>(
        `${this.apiUrl}/interventions/?ordering=-created_at`
      ),
      duJour: this.http.get<{ results: Intervention[] }>(
        `${this.apiUrl}/interventions/?date_prevue=${aujourdhui}&ordering=date_prevue`
      ),
      impayes: this.http.get<{ nombre: number; total_impaye: number }>(
        `${this.apiUrl}/factures/impayes/`
      ),
    }).pipe(
      tap(({ kpis, recentes, duJour, impayes }) => {
        this.kpis.set(kpis);
        this.interventionsEnRetardCount.set(kpis.interventions_en_retard || 0);
        this.facturesImpayeesCount.set(impayes.nombre || 0);

        const listeRecentes = recentes.results || [];
        this.totalInterventionsRecentes.set(recentes.count || listeRecentes.length);
        this.interventionsRecentes.set(listeRecentes.slice(0, 6));

        // Calcul dynamique des sous-indicateurs
        const maintenant = new Date();
        const urgentesRetard = listeRecentes.filter(
          (i) =>
            i.priorite === 'urgente' &&
            (i.statut === 'planifiee' || i.statut === 'en_cours') &&
            i.date_prevue &&
            new Date(i.date_prevue) < maintenant
        ).length;
        this.urgentesEnRetardCount.set(urgentesRetard);

        const termineesOuValidees = listeRecentes.filter(
          (i) => i.statut === 'terminee' || i.statut === 'validee'
        );
        const validees = listeRecentes.filter((i) => i.statut === 'validee');
        this.tauxValidation.set(
          termineesOuValidees.length > 0
            ? Math.round((validees.length / termineesOuValidees.length) * 100)
            : 0
        );

        // Prochaines interventions du jour non clôturées
        const prochaines = (duJour.results || []).filter(
          (i) => i.statut !== 'annulee' && i.statut !== 'validee'
        );
        this.prochainesInterventions.set(prochaines.slice(0, 3));

        // Graphique réel des 7 derniers jours
        this.activite7Jours.set(this.calculerActivite7Jours(listeRecentes));
      })
    );
  }

  private calculerActivite7Jours(interventions: Intervention[]): JourActivite[] {
    const jours: JourActivite[] = [];
    const fmt = new Intl.DateTimeFormat('fr-FR', { weekday: 'short', day: 'numeric' });

    for (let i = 5; i >= 0; i--) {
      const d = new Date();
      d.setDate(d.getDate() - i);
      const iso = d.toISOString().split('T')[0];
      const raw = fmt.format(d).replace('.', '');
      const label = raw.charAt(0).toUpperCase() + raw.slice(1);

      const nouvelles = interventions.filter(
        (inv) => inv.created_at && inv.created_at.startsWith(iso)
      ).length;

      const terminees = interventions.filter(
        (inv) =>
          (inv.statut === 'terminee' || inv.statut === 'validee') &&
          inv.fin_le &&
          inv.fin_le.startsWith(iso)
      ).length;

      jours.push({ dateIso: iso, label, nouvelles, terminees });
    }
    return jours;
  }
}
