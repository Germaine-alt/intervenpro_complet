import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { forkJoin, of, catchError } from 'rxjs';
import { InterventionService } from '../../../core/services/intervention/intervention.service';
import { ClientService } from '../../../core/services/client/client.service';
import { EquipementService } from '../../../core/services/equipement/equipement.service';
import { CatalogueServiceApi } from '../../../core/services/service/service.service';
import { EntrepriseService } from '../../../core/services/entreprise/entreprise.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { DashboardService } from '../../../core/services/dashboard/dashboard.service';
import {
  Intervention,
  PhotoIntervention,
  PieceUtilisee,
} from '../../../core/models/intervention.model';
import { Client, Equipement } from '../../../core/models/client.model';
import { Service } from '../../../core/models/service.model';
import { Utilisateur } from '../../../core/models/auth.model';

@Component({
  selector: 'app-intervention-detail',
  imports: [RouterLink],
  templateUrl: './intervention-detail.html',
  styleUrl: './intervention-detail.css',
})
export class InterventionDetail implements OnInit {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private interventionService = inject(InterventionService);
  private clientService = inject(ClientService);
  private equipementService = inject(EquipementService);
  private catalogueApi = inject(CatalogueServiceApi);
  private entrepriseService = inject(EntrepriseService);
  private dashboardService = inject(DashboardService);
  private toastService = inject(ToastService);

  intervention = signal<Intervention | null>(null);
  client = signal<Client | null>(null);
  equipement = signal<Equipement | null>(null);
  service = signal<Service | null>(null);
  technicien = signal<Utilisateur | null>(null);

  isLoading = signal(true);
  isActionLoading = signal(false);

  // Photos filtrées avant / après
  photosAvant = computed<PhotoIntervention[]>(() => {
    return (this.intervention()?.rapport?.photos || []).filter((p) => p.type === 'avant');
  });

  photosApres = computed<PhotoIntervention[]>(() => {
    return (this.intervention()?.rapport?.photos || []).filter((p) => p.type !== 'avant');
  });

  // Vérifie si le rapport a été soumis par le technicien
  rapportEstSoumis = computed(() => {
    return Boolean(this.intervention()?.rapport?.soumis_le);
  });

  // Adresse affichée
  adresseAffichee = computed(() => {
    const adresses = this.client()?.adresses;
    const adr = adresses?.find((a) => a.principale) ?? adresses?.at(0);
    if (!adr) return 'Adresse non renseignée';
    return [adr.adresse, adr.quartier, adr.ville].filter(Boolean).join(', ');
  });

  ngOnInit() {
    const id = Number(this.route.snapshot.paramMap.get('id'));
    if (id) {
      this.chargerIntervention(id);
    }
  }

  chargerIntervention(id: number) {
    this.isLoading.set(true);
    this.interventionService.getInterventionById(id).subscribe({
      next: (inv) => {
        this.intervention.set(inv);
        this.chargerRelations(inv);
      },
      error: () => {
        this.isLoading.set(false);
        this.toastService.error('Intervention introuvable.');
        this.router.navigate(['/interventions']);
      },
    });
  }

  private chargerRelations(inv: Intervention) {
    forkJoin({
      client: this.clientService.getClientById(inv.client).pipe(catchError(() => of(null))),
      equipements: inv.equipement
        ? this.equipementService.getEquipements(inv.client).pipe(catchError(() => of(null)))
        : of(null),
      services: inv.service
        ? this.catalogueApi.getServices().pipe(catchError(() => of(null)))
        : of(null),
      techniciens: inv.technicien
        ? this.entrepriseService.getUtilisateurs('technicien').pipe(catchError(() => of(null)))
        : of(null),
    }).subscribe(({ client, equipements, services, techniciens }) => {
      this.isLoading.set(false);
      this.client.set(client);

      if (equipements?.results && inv.equipement) {
        this.equipement.set(equipements.results.find((e) => e.id === inv.equipement) || null);
      }
      if (services?.results && inv.service) {
        this.service.set(services.results.find((s) => s.id === inv.service) || null);
      }
      if (techniciens?.results && inv.technicien) {
        this.technicien.set(techniciens.results.find((t) => t.id === inv.technicien) || null);
      }
    });
  }

  validerIntervention() {
    const inv = this.intervention();
    if (!inv) return;
    if (!this.rapportEstSoumis()) {
      this.toastService.warning(
        'Le technicien doit d’abord soumettre son rapport avant la validation.'
      );
      return;
    }
    if (!confirm(`Valider définitivement l'intervention ${inv.numero} ?`)) return;

    this.isActionLoading.set(true);
    this.interventionService.validerIntervention(inv.id).subscribe({
      next: () => {
        this.isActionLoading.set(false);
        this.toastService.success(`Intervention ${inv.numero} validée avec succès !`);
        this.dashboardService.chargerInfosLayout();
        this.chargerIntervention(inv.id);
      },
      error: (err) => {
        this.isActionLoading.set(false);
        this.toastService.error(err.error?.detail || 'Impossible de valider cette intervention.');
      },
    });
  }

  genererFacture() {
    const inv = this.intervention();
    if (!inv) return;
    if (!confirm(`Générer une facture brouillon à partir de ${inv.numero} ?`)) return;

    this.isActionLoading.set(true);
    this.interventionService.genererFacture(inv.id).subscribe({
      next: () => {
        this.isActionLoading.set(false);
        this.toastService.success('Facture générée ! Retrouvez-la dans Devis & Factures.');
        this.router.navigate(['/factures']);
      },
      error: (err) => {
        this.isActionLoading.set(false);
        this.toastService.error(err.error?.detail || 'Erreur lors de la génération de facture.');
      },
    });
  }

  telechargerRapportPdf() {
    const inv = this.intervention();
    if (!inv) return;

    this.interventionService.telechargerRapportPdf(inv.id).subscribe({
      next: (blob) => {
        const url = window.URL.createObjectURL(blob);
        window.open(url, '_blank');
      },
      error: () => this.toastService.error('PDF du rapport non disponible.'),
    });
  }

  // Helpers
  getInitials(u: Utilisateur | null): string {
    if (!u) return '?';
    return ((u.prenom?.charAt(0) || '') + (u.nom?.charAt(0) || '')).toUpperCase() || 'T';
  }

  calculerTotalPiece(p: PieceUtilisee): number {
    return (p.quantite || 0) * (p.prix_unitaire || 0);
  }

  formatFcfa(montant: number | null): string {
    if (montant === null || montant === undefined) return '—';
    return new Intl.NumberFormat('fr-FR').format(montant) + ' F';
  }

  formatDateHeure(dateIso?: string | null): string {
    if (!dateIso) return 'En attente';
    return new Date(dateIso).toLocaleDateString('fr-FR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  }

  statutLabel(statut: string): string {
    const map: Record<string, string> = {
      nouvelle: 'Nouvelle',
      planifiee: 'Planifiée',
      en_cours: 'En cours',
      terminee: 'Terminée',
      validee: 'Validée',
      annulee: 'Annulée',
    };
    return map[statut] || statut;
  }
}
