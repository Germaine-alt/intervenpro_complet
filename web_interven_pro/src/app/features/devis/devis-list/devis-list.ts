import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormArray, FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { forkJoin } from 'rxjs';
import { DevisService } from '../../../core/services/devis/devis.service';
import { ClientService } from '../../../core/services/client/client.service';
import { CatalogueServiceApi } from '../../../core/services/service/service.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { Devis, Facture, LigneDocument } from '../../../core/models/facturation.model';
import { Client } from '../../../core/models/client.model';
import { Service } from '../../../core/models/service.model';

@Component({
  selector: 'app-devis-list',
  imports: [ReactiveFormsModule],
  templateUrl: './devis-list.html',
  styleUrl: './devis-list.css',
})
export class DevisList implements OnInit {
  private devisService = inject(DevisService);
  private clientService = inject(ClientService);
  private catalogueApi = inject(CatalogueServiceApi);
  private toastService = inject(ToastService);
  private route = inject(ActivatedRoute);
  private fb = inject(FormBuilder);

  devisList = signal<Devis[]>([]);
  facturesList = signal<Facture[]>([]);
  selectedDevis = signal<Devis | null>(null);

  clients = signal<Client[]>([]);
  services = signal<Service[]>([]);

  filtreFacturesImpayeesOnly = signal(false);
  isLoading = signal(true);
  isSaving = signal(false);
  showNewDevisModal = signal(false);

  moisAnneeLabel = computed(() => {
    return new Intl.DateTimeFormat('fr-FR', { month: 'long', year: 'numeric' }).format(new Date());
  });

  facturesImpayeesCount = computed(() => {
    return this.facturesList().filter(
      (f) => f.statut === 'emise' || f.statut === 'payee_partiellement'
    ).length;
  });

  facturesAffichees = computed(() => {
    if (!this.filtreFacturesImpayeesOnly()) return this.facturesList();
    return this.facturesList().filter(
      (f) => f.statut === 'emise' || f.statut === 'payee_partiellement'
    );
  });

  // Calcul dynamique de la remise totale du devis sélectionné
  remiseDevisSelectionne = computed(() => {
    const d = this.selectedDevis();
    if (!d?.lignes) return 0;
    return d.lignes.reduce((acc, l) => {
      const brut = l.quantite * l.prix_unitaire;
      return acc + Math.round((brut * (l.remise_pct || 0)) / 100);
    }, 0);
  });

  devisForm = this.fb.nonNullable.group({
    client: [0, [Validators.required, Validators.min(1)]],
    date_validite: [''],
    conditions: ['Valable 30 jours. Acompte de 50% à la commande.'],
    lignes: this.fb.array([this.creerLigneFormGroup()]),
  });

  get lignesFormArray(): FormArray {
    return this.devisForm.get('lignes') as FormArray;
  }

  ngOnInit() {
    this.chargerTout();

    const clientParam = Number(this.route.snapshot.queryParams['client']);
    if (clientParam) {
      this.ouvrirModaleDevis(clientParam);
    }
  }

  chargerTout() {
    this.isLoading.set(true);
    forkJoin({
      devis: this.devisService.getDevis(),
      factures: this.devisService.getFactures(),
      clients: this.clientService.getClients(),
      services: this.catalogueApi.getServices(),
    }).subscribe({
      next: ({ devis, factures, clients, services }) => {
        this.isLoading.set(false);
        const dList = devis.results || [];
        this.devisList.set(dList);
        this.facturesList.set(factures.results || []);
        this.clients.set(clients.results || []);
        this.services.set(services.results || []);

        const currentId = this.selectedDevis()?.id;
        const toSelect = dList.find((d) => d.id === currentId) ?? dList.at(0);
        if (toSelect) {
          this.selectionnerDevis(toSelect);
        } else {
          this.selectedDevis.set(null);
        }
      },
      error: () => {
        this.isLoading.set(false);
        this.toastService.error('Erreur lors du chargement des devis et factures.');
      },
    });
  }

  selectionnerDevis(devis: Devis) {
    this.selectedDevis.set(devis);
    // Charge les lignes complètes depuis le détail si nécessaire
    this.devisService.getDevisById(devis.id).subscribe({
      next: (full) => this.selectedDevis.set(full),
    });
  }

  // --- GESTION DU FORMULAIRE NOUVEAU DEVIS ---

  creerLigneFormGroup() {
    return this.fb.nonNullable.group({
      service: this.fb.nonNullable.control(0),
      designation: ['', [Validators.required]],
      quantite: [1, [Validators.required, Validators.min(1)]],
      prix_unitaire: [0, [Validators.required, Validators.min(0)]],
      remise_pct: [0, [Validators.min(0), Validators.max(100)]],
    });
  }

  ajouterLigne() {
    this.lignesFormArray.push(this.creerLigneFormGroup());
  }

  supprimerLigne(index: number) {
    if (this.lignesFormArray.length > 1) {
      this.lignesFormArray.removeAt(index);
    }
  }

  onServiceLigneChange(index: number, serviceId: number) {
    const srv = this.services().find((s) => s.id === serviceId);
    if (srv) {
      this.lignesFormArray.at(index).patchValue({
        designation: srv.nom,
        prix_unitaire: srv.prix_indicatif || 0,
      });
    }
  }

  calculerTotalFormulaire(): number {
    return this.lignesFormArray.controls.reduce((sum, ctrl) => {
      const v = ctrl.getRawValue();
      const brut = (v.quantite || 0) * (v.prix_unitaire || 0);
      const net = brut - Math.round((brut * (v.remise_pct || 0)) / 100);
      return sum + net;
    }, 0);
  }

  ouvrirModaleDevis(defaultClientId = 0) {
    this.lignesFormArray.clear();
    this.lignesFormArray.push(this.creerLigneFormGroup());

    const dans30Jours = new Date();
    dans30Jours.setDate(dans30Jours.getDate() + 30);

    this.devisForm.reset({
      client: defaultClientId,
      date_validite: dans30Jours.toISOString().slice(0, 10),
      conditions: 'Valable 30 jours.',
    });
    this.showNewDevisModal.set(true);
  }

  sauvegarderDevis() {
    if (this.devisForm.invalid) {
      this.devisForm.markAllAsTouched();
      this.toastService.warning('Sélectionnez un client et remplissez toutes les lignes.');
      return;
    }

    this.isSaving.set(true);
    const val = this.devisForm.getRawValue();
    const lignes: LigneDocument[] = val.lignes.map((l, idx) => ({
      service: Number(l.service) > 0 ? Number(l.service) : null,
      designation: l.designation,
      quantite: Number(l.quantite),
      prix_unitaire: Number(l.prix_unitaire),
      remise_pct: Number(l.remise_pct || 0),
      ordre: idx + 1,
    }));

    this.devisService
      .createDevis({
        client: Number(val.client),
        date_validite: val.date_validite || null,
        conditions: val.conditions,
        lignes,
      })
      .subscribe({
        next: (created) => {
          this.isSaving.set(false);
          this.showNewDevisModal.set(false);
          this.toastService.success(`Devis ${created.numero} créé avec succès.`);
          this.selectedDevis.set(created);
          this.chargerTout();
        },
        error: () => {
          this.isSaving.set(false);
          this.toastService.error('Erreur lors de la création du devis.');
        },
      });
  }

  // --- ACTIONS SUR LE DEVIS SÉLECTIONNÉ ---

  changerStatut(devis: Devis, action: 'envoyer' | 'accepter' | 'refuser') {
    this.devisService.changerStatutDevis(devis.id, action).subscribe({
      next: (updated) => {
        this.toastService.success(`Statut du devis ${updated.numero} mis à jour.`);
        this.selectedDevis.set(updated);
        this.chargerTout();
      },
      error: (err) =>
        this.toastService.error(err.error?.detail || 'Transition de statut impossible.'),
    });
  }

  convertirEnFacture(devis: Devis) {
    if (!confirm(`Convertir le devis ${devis.numero} en facture brouillon ?`)) return;

    this.devisService.transformerDevisEnFacture(devis.id).subscribe({
      next: () => {
        this.toastService.success('Facture générée à partir du devis !');
        this.chargerTout();
      },
      error: (err) =>
        this.toastService.error(err.error?.detail || 'Impossible de convertir ce devis.'),
    });
  }

  supprimerDevis(devis: Devis) {
    if (!confirm(`Supprimer le devis ${devis.numero} ?`)) return;
    this.devisService.deleteDevis(devis.id).subscribe({
      next: () => {
        this.toastService.success('Devis supprimé.');
        this.selectedDevis.set(null);
        this.chargerTout();
      },
      error: (err) => this.toastService.error(err.error?.detail || 'Suppression impossible.'),
    });
  }

  telechargerPdf(devis: Devis) {
    this.devisService.telechargerDevisPdf(devis.id).subscribe({
      next: (blob) => {
        const url = window.URL.createObjectURL(blob);
        window.open(url, '_blank');
      },
      error: () => this.toastService.error('Erreur lors de la génération du PDF.'),
    });
  }

  // --- HELPERS ---

  getClientNom(id: number): string {
    return this.clients().find((c) => c.id === id)?.nom || `Client #${id}`;
  }

  calculerTotalLigne(l: LigneDocument): number {
    if (l.total_ligne !== undefined) return l.total_ligne;
    const brut = l.quantite * l.prix_unitaire;
    return brut - Math.round((brut * (l.remise_pct || 0)) / 100);
  }

  formatFcfa(montant: number): string {
    return new Intl.NumberFormat('fr-FR').format(montant || 0) + ' F';
  }

  formatDateCourte(dateIso: string | null): string {
    if (!dateIso) return '—';
    return new Date(dateIso).toLocaleDateString('fr-FR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    });
  }

  statutDevisLabel(statut: string): string {
    const map: Record<string, string> = {
      brouillon: 'Brouillon',
      envoye: 'Envoyé',
      accepte: 'Accepté',
      refuse: 'Refusé',
    };
    return map[statut] || statut;
  }

  statutFactureLabel(statut: string): string {
    const map: Record<string, string> = {
      brouillon: 'Brouillon',
      emise: 'Impayée',
      payee_partiellement: 'Payée partiellement',
      payee: 'Payée',
      annulee: 'Annulée',
    };
    return map[statut] || statut;
  }
}
