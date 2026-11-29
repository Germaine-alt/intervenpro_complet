import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { forkJoin, skip } from 'rxjs';
import { FacturationService } from '../../../core/services/facturation/facturation.service';
import { ClientService } from '../../../core/services/client/client.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { DashboardService } from '../../../core/services/dashboard/dashboard.service';
import { Facture, ModePaiement, Paiement } from '../../../core/models/facturation.model';
import { Client } from '../../../core/models/client.model';

@Component({
  selector: 'app-paiement-list',
  imports: [ReactiveFormsModule],
  templateUrl: './paiement-list.html',
  styleUrl: './paiement-list.css',
})
export class PaiementList implements OnInit {
  private facturationService = inject(FacturationService);
  private clientService = inject(ClientService);
  private dashboardService = inject(DashboardService);
  private toastService = inject(ToastService);
  private route = inject(ActivatedRoute);
  private fb = inject(FormBuilder);

  paiements = signal<Paiement[]>([]);
  factures = signal<Facture[]>([]);
  clients = signal<Client[]>([]);
  selectedPaiement = signal<Paiement | null>(null);

  // Filtres
  periodeFilter = signal<'ce_mois' | 'tout'>('tout');
  clientFilter = signal<string>('');
  modeFilter = signal<string>('');
  factureFilter = signal<string>('');
  searchFilter = signal<string>('');

  isLoading = signal(true);
  isSaving = signal(false);
  showModal = signal(false);

  paiementForm = this.fb.nonNullable.group({
    facture: [0, [Validators.required, Validators.min(1)]],
    montant: [0, [Validators.required, Validators.min(1)]],
    mode: ['mobile_money' as ModePaiement, [Validators.required]],
    date_paiement: [new Date().toISOString().split('T')[0], [Validators.required]],
    reference: [''],
  });

  // Factures encore payables (émises ou payées partiellement) pour la modale
  facturesPayables = computed(() => {
    return this.factures().filter(
      (f) => f.statut === 'emise' || f.statut === 'payee_partiellement'
    );
  });

  // Liste filtrée affichée dans le tableau
  paiementsFiltres = computed(() => {
    const now = new Date();
    const moisPrefix = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
    const q = this.searchFilter().toLowerCase().trim();

    return this.paiements().filter((p) => {
      if (this.periodeFilter() === 'ce_mois' && !p.date_paiement?.startsWith(moisPrefix)) {
        return false;
      }
      if (this.modeFilter() && p.mode !== this.modeFilter()) {
        return false;
      }
      if (this.factureFilter() && String(p.facture) !== this.factureFilter()) {
        return false;
      }
      if (this.clientFilter()) {
        const fac = this.getFacture(p.facture);
        if (!fac || String(fac.client) !== this.clientFilter()) return false;
      }
      if (q) {
        const refMatch = (p.reference || '').toLowerCase().includes(q);
        const codeMatch = this.formatRefPaiement(p).toLowerCase().includes(q);
        const clientNom = this.getClientNomParFacture(p.facture).toLowerCase();
        if (!refMatch && !codeMatch && !clientNom.includes(q)) return false;
      }
      return true;
    });
  });

  // 4 KPI dynamiques de l'en-tête
  totalEncaisse = computed(() =>
    this.paiements().reduce((acc, p) => acc + (p.montant || 0), 0)
  );

  encaissementsMois = computed(() => {
    const now = new Date();
    const moisPrefix = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
    return this.paiements()
      .filter((p) => p.date_paiement?.startsWith(moisPrefix))
      .reduce((acc, p) => acc + (p.montant || 0), 0);
  });

  totalMobileMoney = computed(() =>
    this.paiements()
      .filter((p) => p.mode === 'mobile_money')
      .reduce((acc, p) => acc + (p.montant || 0), 0)
  );

  constructor() {
    // Recherche globale (barre du haut) : /paiements?q=... alors que la page est déjà ouverte
    this.route.queryParamMap.pipe(skip(1), takeUntilDestroyed()).subscribe((p) => {
      const q = p.get('q');
      if (q) this.searchFilter.set(q);
    });
  }

  ngOnInit() {
    const q = this.route.snapshot.queryParamMap.get('q');
    if (q) this.searchFilter.set(q);
    this.chargerDonnees();
  }

  chargerDonnees() {
    this.isLoading.set(true);
    forkJoin({
      paiements: this.facturationService.getPaiements(),
      factures: this.facturationService.getFactures(),
      clients: this.clientService.getClients(),
    }).subscribe({
      next: ({ paiements, factures, clients }) => {
        this.isLoading.set(false);
        const pList = paiements.results || [];
        this.paiements.set(pList);
        this.factures.set(factures.results || []);
        this.clients.set(clients.results || []);

        if (pList.length > 0 && !this.selectedPaiement()) {
          this.selectedPaiement.set(pList[0]);
        }
      },
      error: () => {
        this.isLoading.set(false);
        this.toastService.error('Impossible de charger les paiements.');
      },
    });
  }

  ouvrirModalPaiement() {
    this.paiementForm.reset({
      facture: 0,
      montant: 0,
      mode: 'mobile_money',
      date_paiement: new Date().toISOString().split('T')[0],
      reference: '',
    });
    this.showModal.set(true);
  }

  onFactureSelectChange(factureId: number) {
    const fac = this.getFacture(factureId);
    if (fac) {
      const reste = Math.max(0, fac.montant_total - fac.montant_paye);
      this.paiementForm.patchValue({ montant: reste });
    }
  }

  enregistrerPaiement() {
    if (this.paiementForm.invalid) {
      this.paiementForm.markAllAsTouched();
      this.toastService.warning('Sélectionnez une facture et saisissez un montant valide.');
      return;
    }

    const val = this.paiementForm.getRawValue();
    const fac = this.getFacture(Number(val.facture));
    const reste = fac ? fac.montant_total - fac.montant_paye : 0;

    let confirmerDepassement = false;
    if (fac && val.montant > reste) {
      const ok = confirm(
        `Le montant saisi (${this.formatFcfa(val.montant)}) dépasse le solde restant (${this.formatFcfa(reste)}). Confirmer quand même ?`
      );
      if (!ok) return;
      confirmerDepassement = true;
    }

    this.isSaving.set(true);
    this.facturationService
      .enregistrerPaiement(Number(val.facture), {
        montant: Number(val.montant),
        mode: val.mode,
        date_paiement: val.date_paiement,
        reference: val.reference,
        confirmer_depassement: confirmerDepassement,
      })
      .subscribe({
        next: (created) => {
          this.isSaving.set(false);
          this.showModal.set(false);
          this.toastService.success('Paiement enregistré avec succès !');
          this.selectedPaiement.set(created);
          this.chargerDonnees();
          this.dashboardService.chargerInfosLayout();
        },
        error: (err) => {
          this.isSaving.set(false);
          this.toastService.error(
            err.error?.detail || 'Erreur lors de l’enregistrement du paiement.'
          );
        },
      });
  }

  telechargerRecuPdf(paiement: Paiement) {
    this.facturationService.telechargerRecuPdf(paiement.id).subscribe({
      next: (blob) => {
        const url = window.URL.createObjectURL(blob);
        window.open(url, '_blank');
      },
      error: () => this.toastService.error('Erreur lors de la génération du reçu PDF.'),
    });
  }

  // --- HELPERS ---

  getFacture(id: number): Facture | undefined {
    return this.factures().find((f) => f.id === id);
  }

  getFactureNumero(id: number): string {
    return this.getFacture(id)?.numero || `FAC-#${id}`;
  }

  getClientParFacture(factureId: number): Client | undefined {
    const fac = this.getFacture(factureId);
    if (!fac) return undefined;
    return this.clients().find((c) => c.id === fac.client);
  }

  getClientNomParFacture(factureId: number): string {
    return this.getClientParFacture(factureId)?.nom || 'Client';
  }

  formatRefPaiement(p: Paiement): string {
    const d = p.date_paiement ? p.date_paiement.replace(/-/g, '').slice(0, 6) : '2026';
    return `PAY-${d}-${String(p.id).padStart(3, '0')}`;
  }

  modeLabel(mode: ModePaiement): string {
    const labels: Record<ModePaiement, string> = {
      mobile_money: 'Mobile Money',
      virement: 'Virement',
      especes: 'Espèces',
      cheque: 'Chèque',
    };
    return labels[mode] || mode;
  }

  formatFcfa(montant: number): string {
    return new Intl.NumberFormat('fr-FR').format(montant || 0) + ' FCFA';
  }

  formatNombre(montant: number): string {
    return new Intl.NumberFormat('fr-FR').format(montant || 0);
  }

  formatDate(dateIso?: string | null): string {
    if (!dateIso) return '—';
    return new Date(dateIso).toLocaleDateString('fr-FR');
  }
}
