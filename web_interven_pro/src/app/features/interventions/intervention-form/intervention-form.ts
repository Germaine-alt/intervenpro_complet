import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';
import { InterventionService } from '../../../core/services/intervention/intervention.service';
import { ClientService } from '../../../core/services/client/client.service';
import { EquipementService } from '../../../core/services/equipement/equipement.service';
import { CatalogueServiceApi } from '../../../core/services/service/service.service';
import { EntrepriseService } from '../../../core/services/entreprise/entreprise.service';
import { DashboardService } from '../../../core/services/dashboard/dashboard.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { PrioriteIntervention } from '../../../core/models/intervention.model';
import { Client, Equipement } from '../../../core/models/client.model';
import { Service } from '../../../core/models/service.model';
import { Utilisateur } from '../../../core/models/auth.model';

@Component({
  selector: 'app-intervention-form',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './intervention-form.html',
  styleUrl: './intervention-form.css',
})
export class InterventionForm implements OnInit {
  private fb = inject(FormBuilder);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  private interventionService = inject(InterventionService);
  private clientService = inject(ClientService);
  private equipementService = inject(EquipementService);
  private catalogueApi = inject(CatalogueServiceApi);
  private entrepriseService = inject(EntrepriseService);
  private dashboardService = inject(DashboardService);
  private toastService = inject(ToastService);

  clients = signal<Client[]>([]);
  equipementsClient = signal<Equipement[]>([]);
  services = signal<Service[]>([]);
  techniciens = signal<Utilisateur[]>([]);

  // Signaux réactifs pour alimenter le panneau Résumé en temps réel
  selectedClientId = signal<number>(0);
  selectedServiceId = signal<number>(0);
  selectedTechId = signal<number>(0);
  selectedPriorite = signal<PrioriteIntervention>('normale');

  isSaving = signal(false);

  // Mini-modale "+ Ajouter un nouveau client"
  showNewClientModal = signal(false);
  isSavingClient = signal(false);

  form = this.fb.nonNullable.group({
  client: [0, [Validators.required, Validators.min(1)]],
  service: [0],
  equipement: [0],
  description_probleme: ['', [Validators.required]],
  priorite: ['normale' as PrioriteIntervention],
  date_prevue: [new Date().toISOString().split('T')[0]],
  heure_prevue: ['09:00'],
  technicien: [0],
});

  quickClientForm = this.fb.nonNullable.group({
    nom: ['', [Validators.required]],
    type: ['particulier' as 'particulier' | 'entreprise'],
    telephone: ['', [Validators.required]],
    quartier: [''],
    adresse: [''],
    ville: ['Lomé'],
  });

  // Données calculées pour l'affichage auto et le Résumé à droite
  selectedClient = computed(() =>
    this.clients().find((c) => c.id === this.selectedClientId()) || null
  );

  selectedService = computed(() =>
    this.services().find((s) => s.id === this.selectedServiceId()) || null
  );

  selectedTech = computed(() =>
    this.techniciens().find((t) => t.id === this.selectedTechId()) || null
  );

  adresseClientAffichee = computed(() => {
    const cl = this.selectedClient();
    if (!cl?.adresses || cl.adresses.length === 0) return 'Aucune adresse enregistrée pour ce client';
    const adr = cl.adresses.find((a) => a.principale) || cl.adresses[0];
    return [adr.adresse, adr.quartier, adr.ville].filter(Boolean).join(', ');
  });

  ngOnInit() {
    forkJoin({
      clients: this.clientService.getClients(),
      services: this.catalogueApi.getServices(),
      techniciens: this.entrepriseService.getUtilisateurs('technicien'),
    }).subscribe(({ clients, services, techniciens }) => {
      this.clients.set(clients.results || []);
      this.services.set(services.results || []);
      this.techniciens.set((techniciens.results || []).filter((t) => t.is_active));

      const qpClient = Number(this.route.snapshot.queryParams['client']);
      if (qpClient > 0) {
        this.form.patchValue({ client: qpClient });
        this.onClientSelected(qpClient);
      }
    });
  }

  onClientSelected(clientId: number) {
    this.selectedClientId.set(clientId);
    this.form.patchValue({ equipement: 0 });

    if (clientId > 0) {
      this.equipementService.getEquipements(clientId).subscribe((res) => {
        this.equipementsClient.set(res.results || []);
      });
    } else {
      this.equipementsClient.set([]);
    }
  }

  onServiceSelected(serviceId: number) {
    this.selectedServiceId.set(serviceId);
  }

  onTechSelected(techId: number) {
    this.selectedTechId.set(techId);
  }

  setPriorite(p: PrioriteIntervention) {
    this.selectedPriorite.set(p);
    this.form.patchValue({ priorite: p });
  }

  // Création rapide d'un client sans quitter la page
  creerClientRapide() {
    if (this.quickClientForm.invalid) {
      this.quickClientForm.markAllAsTouched();
      this.toastService.warning('Le nom et le téléphone du client sont obligatoires.');
      return;
    }

    this.isSavingClient.set(true);
    const val = this.quickClientForm.getRawValue();
    this.clientService
      .createClient({
        nom: val.nom,
        type: val.type,
        telephone: val.telephone,
        whatsapp: val.telephone,
        adresses:
          val.adresse || val.quartier
            ? [
                {
                  libelle: 'Principale',
                  adresse: val.adresse,
                  quartier: val.quartier,
                  ville: val.ville || 'Lomé',
                  principale: true,
                },
              ]
            : [],
      })
      .subscribe({
        next: (created) => {
          this.isSavingClient.set(false);
          this.showNewClientModal.set(false);
          this.quickClientForm.reset({ type: 'particulier', ville: 'Lomé' });
          this.clients.update((list) => [created, ...list]);
          this.form.patchValue({ client: created.id });
          this.onClientSelected(created.id);
          this.toastService.success(`Client « ${created.nom} » créé et sélectionné.`);
        },
        error: () => {
          this.isSavingClient.set(false);
          this.toastService.error('Erreur lors de la création du client.');
        },
      });
  }

  enregistrerIntervention() {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      this.toastService.warning('Sélectionnez un client et décrivez le problème.');
      return;
    }

    this.isSaving.set(true);
    const val = this.form.getRawValue();

    let datePrevueIso: string | null = null;
    if (val.date_prevue) {
      const heure = val.heure_prevue || '09:00';
      datePrevueIso = new Date(`${val.date_prevue}T${heure}`).toISOString();
    }

    this.interventionService
      .createIntervention({
        client: Number(val.client),
        service: Number(val.service) > 0 ? Number(val.service) : null,
        equipement: Number(val.equipement) > 0 ? Number(val.equipement) : null,
        technicien: Number(val.technicien) > 0 ? Number(val.technicien) : null,
        priorite: val.priorite,
        date_prevue: datePrevueIso,
        duree_prevue_min: 90,
        description_probleme: val.description_probleme,
      })
      .subscribe({
        next: (created) => {
          this.isSaving.set(false);
          this.toastService.success(`Intervention ${created.numero} enregistrée !`);
          this.dashboardService.chargerInfosLayout();
          this.router.navigate(['/interventions', created.id]);
        },
        error: (err) => {
          this.isSaving.set(false);
          this.toastService.error(
            err.error?.detail || 'Erreur lors de l’enregistrement de l’intervention.'
          );
        },
      });
  }

  formatFcfa(montant?: number | null): string {
    if (!montant) return '—';
    return new Intl.NumberFormat('fr-FR').format(montant) + ' F';
  }
}
