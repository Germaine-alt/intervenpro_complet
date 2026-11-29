import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';
import { InterventionService } from '../../../core/services/intervention/intervention.service';
import { ClientService } from '../../../core/services/client/client.service';
import { CatalogueServiceApi } from '../../../core/services/service/service.service';
import { EntrepriseService } from '../../../core/services/entreprise/entreprise.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { DashboardService } from '../../../core/services/dashboard/dashboard.service';
import { Intervention, PrioriteIntervention } from '../../../core/models/intervention.model';
import { Client } from '../../../core/models/client.model';
import { Service } from '../../../core/models/service.model';
import { Utilisateur } from '../../../core/models/auth.model';

export interface ColonneJour {
  dateIso: string; // 'YYYY-MM-DD'
  label: string;   // 'Lun 23'
  isToday: boolean;
}

@Component({
  selector: 'app-planning',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './planning.html',
  styleUrl: './planning.css',
})
export class Planning implements OnInit {
  private interventionService = inject(InterventionService);
  private clientService = inject(ClientService);
  private catalogueApi = inject(CatalogueServiceApi);
  private entrepriseService = inject(EntrepriseService);
  private dashboardService = inject(DashboardService);
  private toastService = inject(ToastService);
  private fb = inject(FormBuilder);

  vue = signal<'jour' | 'semaine'>('semaine');
  referenceDate = signal<Date>(new Date());
  technicienFilter = signal<string>('');

  interventions = signal<Intervention[]>([]);
  clients = signal<Client[]>([]);
  services = signal<Service[]>([]);
  techniciens = signal<Utilisateur[]>([]);

  isLoading = signal(true);
  isSaving = signal(false);
  showPlanModal = signal(false);

  heuresGrille = ['08:00', '10:00', '12:00', '14:00', '16:00', '18:00'];

  planForm = this.fb.nonNullable.group({
    client: [0, [Validators.required, Validators.min(1)]],
    service: [0],
    technicien: [0, [Validators.required, Validators.min(1)]],
    priorite: ['normale' as PrioriteIntervention],
    date_prevue: ['', [Validators.required]],
    duree_prevue_min: [90],
    description_probleme: ['', [Validators.required]],
  });


  // Colonnes affichées (1 jour en vue Jour, Lundi->Samedi en vue Semaine)
  colonnesJours = computed<ColonneJour[]>(() => {
    const ref = new Date(this.referenceDate());
    const todayIso = this.toIsoDate(new Date());
    const fmt = new Intl.DateTimeFormat('fr-FR', { weekday: 'short', day: 'numeric' });

    if (this.vue() === 'jour') {
      const iso = this.toIsoDate(ref);
      const raw = fmt.format(ref).replace('.', '');
      return [
        {
          dateIso: iso,
          label: raw.charAt(0).toUpperCase() + raw.slice(1),
          isToday: iso === todayIso,
        },
      ];
    }

    // Lundi de la semaine courante
    const day = ref.getDay();
    const diffToMonday = day === 0 ? -6 : 1 - day;
    const monday = new Date(ref);
    monday.setDate(ref.getDate() + diffToMonday);

    const cols: ColonneJour[] = [];
    for (let i = 0; i < 6; i++) {
      const d = new Date(monday);
      d.setDate(monday.getDate() + i);
      const iso = this.toIsoDate(d);
      const raw = fmt.format(d).replace('.', '');
      cols.push({
        dateIso: iso,
        label: raw.charAt(0).toUpperCase() + raw.slice(1),
        isToday: iso === todayIso,
      });
    }
    return cols;
  });

  // Libellé de la plage affichée (ex: "23 – 28 nov. 2026")
  periodeLabel = computed(() => {
    const cols = this.colonnesJours();
    if (cols.length === 0) return '';
    const d1 = new Date(cols[0].dateIso);
    const d2 = new Date(cols[cols.length - 1].dateIso);
    const mois = new Intl.DateTimeFormat('fr-FR', { month: 'short', year: 'numeric' }).format(d2);

    if (cols.length === 1) {
      return `${d1.getDate()} ${mois}`;
    }
    return `${d1.getDate()} – ${d2.getDate()} ${mois}`;
  });

  ngOnInit() {
    forkJoin({
      clients: this.clientService.getClients(),
      services: this.catalogueApi.getServices(),
      techniciens: this.entrepriseService.getUtilisateurs('technicien'),
    }).subscribe(({ clients, services, techniciens }) => {
      this.clients.set(clients.results || []);
      this.services.set(services.results || []);
      this.techniciens.set(techniciens.results || []);
    });

    this.chargerPlanning();
  }

  chargerPlanning() {
    this.isLoading.set(true);
    const dateIso = this.toIsoDate(this.referenceDate());
    this.interventionService
      .getPlanning(this.vue(), dateIso, this.technicienFilter())
      .subscribe({
        next: (res) => {
          this.isLoading.set(false);
          // L'API renvoie { jours: [{ date, interventions: [...] }, ...] } : on met tout à plat.
          // (Les anciens formats — tableau, { interventions }, { results } — restent acceptés.)
          const list = Array.isArray(res)
            ? res
            : Array.isArray(res?.jours)
              ? res.jours.flatMap((j: { interventions?: Intervention[] }) => j.interventions ?? [])
              : res?.interventions || res?.results || [];
          this.interventions.set(list);
        },
        error: () => {
          this.isLoading.set(false);
          this.toastService.error('Impossible de charger le planning.');
        },
      });
  }

  naviguer(direction: -1 | 1) {
    const d = new Date(this.referenceDate());
    const delta = this.vue() === 'jour' ? direction : direction * 7;
    d.setDate(d.getDate() + delta);
    this.referenceDate.set(d);
    this.chargerPlanning();
  }

  allerAujourdhui() {
    this.referenceDate.set(new Date());
    this.chargerPlanning();
  }

  changerVue(v: 'jour' | 'semaine') {
    this.vue.set(v);
    this.chargerPlanning();
  }

  getInterventionsDuJour(dateIso: string): Intervention[] {
    return this.interventions().filter(
      (i) => i.date_prevue && i.date_prevue.startsWith(dateIso) && i.statut !== 'annulee'
    );
  }

  /** Position verticale (en %) entre 08:00 (0%) et 20:00 (100%) */
  getTopPercent(dateIso: string | null): number {
    if (!dateIso) return 0;
    const d = new Date(dateIso);
    const heures = d.getHours() + d.getMinutes() / 60;
    const clamped = Math.max(8, Math.min(18.5, heures));
    return ((clamped - 8) / 12) * 100;
  }

  /** Hauteur proportionnelle à la durée prévue */
  getHeightPx(dureeMin: number | null): number {
    const mins = dureeMin || 90;
    return Math.max(54, Math.min(140, Math.round((mins / 60) * 52)));
  }

  getCardTheme(inv: Intervention): string {
    if (inv.priorite === 'urgente') return 'card-urgent';
    if (
      inv.date_prevue &&
      (inv.statut === 'planifiee' || inv.statut === 'en_cours') &&
      new Date(inv.date_prevue) < new Date()
    ) {
      return 'card-urgent';
    }
    if (inv.statut === 'en_cours') return 'card-encours';
    if (inv.statut === 'terminee' || inv.statut === 'validee') return 'card-terminee';
    return 'card-planifiee';
  }

  ouvrirPlanification(dateIso?: string, heure = '09:00') {
    const defaultDate = `${dateIso || this.toIsoDate(new Date())}T${heure}`;
    this.planForm.reset({
      client: 0,
      service: 0,
      technicien: Number(this.technicienFilter()) || 0,
      priorite: 'normale',
      date_prevue: defaultDate,
      duree_prevue_min: 90,
      description_probleme: '',
    });
    this.showPlanModal.set(true);
  }

  sauvegarderPlanification() {
    if (this.planForm.invalid) {
      this.planForm.markAllAsTouched();
      this.toastService.warning('Renseignez le client, le technicien, la date et le motif.');
      return;
    }

    this.isSaving.set(true);
    const val = this.planForm.getRawValue();
    this.interventionService
      .createIntervention({
        client: Number(val.client),
        service: Number(val.service) > 0 ? Number(val.service) : null,
        technicien: Number(val.technicien),
        priorite: val.priorite,
        date_prevue: new Date(val.date_prevue).toISOString(),
        duree_prevue_min: val.duree_prevue_min || 90,
        description_probleme: val.description_probleme,
      })
      .subscribe({
        next: () => {
          this.isSaving.set(false);
          this.showPlanModal.set(false);
          this.toastService.success('Intervention planifiée au calendrier.');
          this.chargerPlanning();
          this.dashboardService.chargerInfosLayout();
        },
        error: (err) => {
          this.isSaving.set(false);
          this.toastService.error(err.error?.detail || 'Conflit ou erreur de planification.');
        },
      });
  }

  getClientNom(id: number): string {
    return this.clients().find((c) => c.id === id)?.nom || `Client #${id}`;
  }

  getServiceNom(id: number | null): string {
    if (!id) return 'Intervention';
    return this.services().find((s) => s.id === id)?.nom || 'Prestation';
  }

  getTechnicienPrenom(id: number | null): string {
    if (!id) return 'Non assigné';
    const t = this.techniciens().find((u) => u.id === id);
    return t ? t.prenom || t.nom : `Tech #${id}`;
  }

  formatHeure(dateIso: string | null): string {
    if (!dateIso) return '';
    return new Date(dateIso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  }

  private toIsoDate(d: Date): string {
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  }
}