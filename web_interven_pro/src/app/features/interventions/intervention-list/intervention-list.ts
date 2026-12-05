import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';
import { InterventionService } from '../../../core/services/intervention/intervention.service';
import { ClientService } from '../../../core/services/client/client.service';
import { EquipementService } from '../../../core/services/equipement/equipement.service';
import { CatalogueServiceApi } from '../../../core/services/service/service.service';
import { EntrepriseService } from '../../../core/services/entreprise/entreprise.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { DashboardService } from '../../../core/services/dashboard/dashboard.service';
import { Intervention, PrioriteIntervention } from '../../../core/models/intervention.model';
import { Client, Equipement } from '../../../core/models/client.model';
import { Service } from '../../../core/models/service.model';
import { Utilisateur } from '../../../core/models/auth.model';

@Component({
  selector: 'app-intervention-list',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './intervention-list.html',
  styleUrl: './intervention-list.css',
})
export class InterventionList implements OnInit {
  private interventionService = inject(InterventionService);
  private clientService = inject(ClientService);
  private equipementService = inject(EquipementService);
  private catalogueApi = inject(CatalogueServiceApi);
  private entrepriseService = inject(EntrepriseService);
  private dashboardService = inject(DashboardService);
  private toastService = inject(ToastService);
  private route = inject(ActivatedRoute);
  private fb = inject(FormBuilder);

  interventions = signal<Intervention[]>([]);
  totalCount = signal(0);
  currentPage = signal(1);

  // Référentiels pour les listes déroulantes et l'affichage des noms
  clients = signal<Client[]>([]);
  equipementsClient = signal<Equipement[]>([]);
  services = signal<Service[]>([]);
  techniciens = signal<Utilisateur[]>([]);

  // Filtres actifs
  searchFilter = signal('');
  dateFilter = signal('');
  technicienFilter = signal('');
  statutFilter = signal('');
  urgentesOnly = signal(false);

  isLoading = signal(true);
  isSaving = signal(false);

  // Modale Création / Modification
  showFormModal = signal(false);
  editingId = signal<number | null>(null);

  // Modale Annulation (motif obligatoire)
  cancelingIntervention = signal<Intervention | null>(null);
  motifAnnulation = signal('');

  interventionForm = this.fb.nonNullable.group({
    client: [0, [Validators.required, Validators.min(1)]],
    equipement: [0],
    service: [0],
    technicien: [0],
    priorite: ['normale' as PrioriteIntervention],
    date_prevue: [''],
    duree_prevue_min: [60],
    description_probleme: ['', [Validators.required]],
  });

  // Compteurs d'en-tête
  prevuesAujourdhuiCount = computed(() => {
    const today = new Date().toISOString().split('T')[0];
    return this.interventions().filter(
      (i) => i.date_prevue && i.date_prevue.startsWith(today) && i.statut !== 'annulee'
    ).length;
  });

  urgentesCount = computed(() => {
    return this.interventions().filter(
      (i) => i.priorite === 'urgente' && i.statut !== 'validee' && i.statut !== 'annulee'
    ).length;
  });

  ngOnInit() {
    this.chargerReferentiels();

    const qp = this.route.snapshot.queryParams;
    if (qp['client']) {
      this.ouvrirModalCreation(Number(qp['client']), 0);
    } else if (qp['technicien']) {
      this.ouvrirModalCreation(0, Number(qp['technicien']));
    }

    this.chargerInterventions();
  }

  chargerReferentiels() {
    forkJoin({
      clients: this.clientService.getClients(),
      services: this.catalogueApi.getServices(),
      techniciens: this.entrepriseService.getUtilisateurs('technicien'),
    }).subscribe({
      next: ({ clients, services, techniciens }) => {
        this.clients.set(clients.results || []);
        this.services.set(services.results || []);
        this.techniciens.set(techniciens.results || []);
      },
    });
  }

  chargerInterventions() {
    this.isLoading.set(true);
    this.interventionService
      .getInterventions({
        search: this.searchFilter(),
        date_prevue: this.dateFilter(),
        technicien: this.technicienFilter(),
        statut: this.statutFilter(),
        priorite: this.urgentesOnly() ? 'urgente' : '',
        page: this.currentPage(),
      })
      .subscribe({
        next: (res) => {
          this.isLoading.set(false);
          this.interventions.set(res.results || []);
          this.totalCount.set(res.count || 0);
        },
        error: () => {
          this.isLoading.set(false);
          this.toastService.error('Impossible de charger les interventions.');
        },
      });
  }

  toggleUrgentes() {
    this.urgentesOnly.update((v) => !v);
    this.currentPage.set(1);
    this.chargerInterventions();
  }

  resetFilters() {
    this.searchFilter.set('');
    this.dateFilter.set('');
    this.technicienFilter.set('');
    this.statutFilter.set('');
    this.urgentesOnly.set(false);
    this.currentPage.set(1);
    this.chargerInterventions();
  }

  onClientChange(clientId: number) {
    this.interventionForm.patchValue({ equipement: 0 });
    if (clientId > 0) {
      this.equipementService.getEquipements(clientId).subscribe((res) => {
        this.equipementsClient.set(res.results || []);
      });
    } else {
      this.equipementsClient.set([]);
    }
  }

  ouvrirModalCreation(defaultClientId = 0, defaultTechId = 0) {
    this.editingId.set(null);
    this.interventionForm.reset({
      client: defaultClientId,
      equipement: 0,
      service: 0,
      technicien: defaultTechId,
      priorite: 'normale',
      date_prevue: '',
      duree_prevue_min: 60,
      description_probleme: '',
    });
    if (defaultClientId > 0) {
      this.onClientChange(defaultClientId);
    } else {
      this.equipementsClient.set([]);
    }
    this.showFormModal.set(true);
  }

  ouvrirModalEdition(inv: Intervention) {
    this.editingId.set(inv.id);
    if (inv.client) {
      this.onClientChange(inv.client);
    }
    this.interventionForm.reset({
      client: inv.client,
      equipement: inv.equipement || 0,
      service: inv.service || 0,
      technicien: inv.technicien || 0,
      priorite: inv.priorite,
      date_prevue: inv.date_prevue ? inv.date_prevue.slice(0, 16) : '',
      duree_prevue_min: inv.duree_prevue_min || 60,
      description_probleme: inv.description_probleme || '',
    });
    this.showFormModal.set(true);
  }

  sauvegarderIntervention() {
    if (this.interventionForm.invalid) {
      this.interventionForm.markAllAsTouched();
      this.toastService.warning('Sélectionnez un client et décrivez le problème.');
      return;
    }

    this.isSaving.set(true);
    const val = this.interventionForm.getRawValue();
    const payload = {
      client: Number(val.client),
      equipement: Number(val.equipement) > 0 ? Number(val.equipement) : null,
      service: Number(val.service) > 0 ? Number(val.service) : null,
      technicien: Number(val.technicien) > 0 ? Number(val.technicien) : null,
      priorite: val.priorite,
      date_prevue: val.date_prevue ? new Date(val.date_prevue).toISOString() : null,
      duree_prevue_min: val.duree_prevue_min || 60,
      description_probleme: val.description_probleme,
    };

    const id = this.editingId();
    const req$ = id
      ? this.interventionService.updateIntervention(id, payload)
      : this.interventionService.createIntervention(payload);

    req$.subscribe({
      next: () => {
        this.isSaving.set(false);
        this.showFormModal.set(false);
        this.toastService.success(
          id ? 'Intervention mise à jour.' : 'Intervention enregistrée et planifiée.'
        );
        this.chargerInterventions();
        this.dashboardService.chargerInfosLayout();
      },
      error: (err) => {
        this.isSaving.set(false);
        const msg =
          err.error?.date_prevue?.[0] || err.error?.detail || 'Erreur lors de l’enregistrement.';
        this.toastService.error(msg);
      },
    });
  }

  ouvrirModaleAnnulation(inv: Intervention) {
    this.cancelingIntervention.set(inv);
    this.motifAnnulation.set('');
  }

  confirmerAnnulation() {
    const inv = this.cancelingIntervention();
    const motif = this.motifAnnulation().trim();
    if (!inv || !motif) {
      this.toastService.warning('Le motif d’annulation est obligatoire.');
      return;
    }

    this.isSaving.set(true);
    this.interventionService.annulerIntervention(inv.id, motif).subscribe({
      next: () => {
        this.isSaving.set(false);
        this.cancelingIntervention.set(null);
        this.toastService.success(`Intervention ${inv.numero} annulée.`);
        this.chargerInterventions();
        this.dashboardService.chargerInfosLayout();
      },
      error: (err) => {
        this.isSaving.set(false);
        this.toastService.error(err.error?.detail || 'Impossible d’annuler cette intervention.');
      },
    });
  }

  supprimerIntervention(inv: Intervention) {
    if (!confirm(`Supprimer l'intervention ${inv.numero} ? (réservé aux demandes jamais commencées)`)) return;
    this.interventionService.deleteIntervention(inv.id).subscribe({
      next: () => {
        this.toastService.success(`Intervention ${inv.numero} supprimée.`);
        this.chargerInterventions();
        this.dashboardService.chargerInfosLayout();
      },
      error: (err) =>
        this.toastService.error(err.error?.detail || 'Suppression impossible : annulez-la plutôt.'),
    });
  }

  // Helpers d'affichage
  getClient(id: number): Client | undefined {
    return this.clients().find((c) => c.id === id);
  }

  getServiceNom(id: number | null): string {
    if (!id) return '—';
    return this.services().find((s) => s.id === id)?.nom || `Service #${id}`;
  }

  getTechnicienNom(id: number | null): string {
    if (!id) return 'Non assigné';
    const t = this.techniciens().find((u) => u.id === id);
    return t ? `${t.prenom} ${t.nom}`.trim() : `Tech #${id}`;
  }

  estEnRetard(inv: Intervention): boolean {
    if (!inv.date_prevue) return false;
    if (inv.statut !== 'planifiee' && inv.statut !== 'en_cours') return false;
    return new Date(inv.date_prevue) < new Date();
  }

  statutLabel(inv: Intervention): string {
    if (this.estEnRetard(inv)) return 'En retard';
    const labels: Record<string, string> = {
      nouvelle: 'Nouvelle',
      planifiee: 'Planifiée',
      en_cours: 'En cours',
      terminee: 'Terminée',
      validee: 'Validée',
      annulee: 'Annulée',
    };
    return labels[inv.statut] || inv.statut;
  }

  formatDate(dateIso: string | null): string {
    if (!dateIso) return 'À planifier';
    return new Date(dateIso).toLocaleDateString('fr-FR', {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
    });
  }
}