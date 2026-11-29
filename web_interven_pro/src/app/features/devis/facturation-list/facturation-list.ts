import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { skip } from 'rxjs';
import { FacturationService } from '../../../core/services/facturation/facturation.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { Facture } from '../../../core/models/facturation.model';

export type StatutFactureFilter =
  | 'TOUTES'
  | 'BROUILLON'
  | 'EMISE'
  | 'PARTIELLEMENT_PAYEE'
  | 'PAYEE'
  | 'ANNULEE'
  | 'IMPAYEE';


@Component({
  imports: [CommonModule, FormsModule],
  selector: 'app-facturation-list',
  styleUrl: './facturation-list.css',
  templateUrl: './facturation-list.html',
})

export class FacturationList implements OnInit {
  private facturationService = inject(FacturationService);
  private toastService = inject(ToastService);
  private route = inject(ActivatedRoute);

  // États principaux
  factures = signal<Facture[]>([]);
  loading = signal<boolean>(false);
  selectedFacture = signal<Facture | null>(null);

  // Filtres et pagination
  activeTab = signal<StatutFactureFilter>('TOUTES');
  searchQuery = signal<string>('');
  currentPage = signal<number>(1);
  pageSize = 8;

  // Modale de paiement
  showPaymentModal = signal<boolean>(false);
  submittingPayment = signal<boolean>(false);
  paymentForm = {
    montant: 0,
    mode_paiement: 'MOBILE_MONEY',
    date_paiement: new Date().toISOString().split('T')[0],
    reference_transaction: '',
  };

  // Onglets de filtrage (identiques à la maquette)
  readonly tabs: { key: StatutFactureFilter; label: string }[] = [
    { key: 'TOUTES', label: 'Toutes' },
    { key: 'BROUILLON', label: 'Brouillons' },
    { key: 'EMISE', label: 'Émises' },
    { key: 'PARTIELLEMENT_PAYEE', label: 'Part. payées' },
    { key: 'PAYEE', label: 'Payées' },
    { key: 'ANNULEE', label: 'Annulées' },
    { key: 'IMPAYEE', label: 'Impayées' },
  ];

  // Calcul des 4 KPIs
  kpis = computed(() => {
    const list = this.factures();
    const actives = list.filter((f: any) => f.statut !== 'ANNULEE');
    const totalEmises = list.length;
    const totalFacture = actives.reduce((sum: number, f: any) => sum + Number(f.montant_ttc || 0), 0);
    const totalEncaisse = actives.reduce((sum: number, f: any) => sum + Number(f.montant_paye || 0), 0);
    const totalImpaye = actives.reduce(
      (sum: number, f: any) => sum + Math.max(0, Number(f.montant_ttc || 0) - Number(f.montant_paye || 0)),
      0
    );

    return {
      totalEmises,
      totalFacture,
      totalEncaisse,
      totalImpaye,
      pourcentageEncaisse: totalFacture > 0 ? Math.round((totalEncaisse / totalFacture) * 100) : 0,
    };
  });

  // Liste filtrée
  filteredFactures = computed(() => {
    const tab = this.activeTab();
    const query = this.searchQuery().toLowerCase().trim();

    return this.factures().filter((f: any) => {
      const matchTab =
        tab === 'TOUTES' ||
        f.statut === tab ||
        (tab === 'IMPAYEE' && (f.statut === 'IMPAYEE' || f.statut === 'EN_RETARD'));

      const clientNom = (f.client_nom || f.client?.nom || '').toLowerCase();
      const numero = (f.numero || f.reference || '').toLowerCase();
      const matchSearch = !query || numero.includes(query) || clientNom.includes(query);

      return matchTab && matchSearch;
    });
  });

  // Pagination
  totalPages = computed(() => Math.max(1, Math.ceil(this.filteredFactures().length / this.pageSize)));

  paginatedFactures = computed(() => {
    const start = (this.currentPage() - 1) * this.pageSize;
    return this.filteredFactures().slice(start, start + this.pageSize);
  });

  constructor() {
    // Recherche globale (barre du haut) : /factures?q=... alors que la page est déjà ouverte
    this.route.queryParamMap.pipe(skip(1), takeUntilDestroyed()).subscribe((p) => {
      const q = p.get('q');
      if (q) {
        this.searchQuery.set(q);
        this.currentPage.set(1);
      }
    });
  }

  ngOnInit(): void {
    const q = this.route.snapshot.queryParamMap.get('q');
    if (q) this.searchQuery.set(q);
    this.loadFactures();
  }

  loadFactures(): void {
    this.loading.set(true);
    // Adaptez le nom de la méthode selon votre FacturationService (ex: getFactures())
    (this.facturationService as any).getFactures().subscribe({
      next: (res: any) => {
        const items = Array.isArray(res) ? res : res?.results || [];
        this.factures.set(items);
        if (items.length > 0 && !this.selectedFacture()) {
          this.selectFacture(items[0]);
        }
        this.loading.set(false);
      },
      error: () => {
        this.toastService.error('Erreur lors du chargement des factures');
        this.loading.set(false);
      },
    });
  }

  setTab(tab: StatutFactureFilter): void {
    this.activeTab.set(tab);
    this.currentPage.set(1);
  }

  selectFacture(facture: any): void {
    this.selectedFacture.set(facture);
    // Si le détail complet (lignes + paiements) nécessite un appel dédié :
    if ((this.facturationService as any).getFactureById && facture.id) {
      (this.facturationService as any).getFactureById(facture.id).subscribe({
        next: (detail: Facture) => this.selectedFacture.set(detail),
      });
    }
  }

  getResteAPayer(f: any): number {
    return Math.max(0, Number(f.montant_ttc || 0) - Number(f.montant_paye || 0));
  }

  formatFCFA(value: number | string | undefined): string {
    const num = Number(value || 0);
    return `${num.toLocaleString('fr-FR')} F`;
  }

  getStatutLabel(statut: string): string {
    const map: Record<string, string> = {
      BROUILLON: 'Brouillon',
      EMISE: 'Émise',
      PARTIELLEMENT_PAYEE: 'Part. payée',
      PAYEE: 'Payée',
      ANNULEE: 'Annulée',
      IMPAYEE: 'Impayée',
      EN_RETARD: 'Impayée',
    };
    return map[statut] || statut;
  }

  // Actions sur la facture sélectionnée
  emettreFacture(facture: any): void {
    if ((this.facturationService as any).emettreFacture) {
      (this.facturationService as any).emettreFacture(facture.id).subscribe({
        next: () => {
          this.toastService.success('Facture émise avec succès');
          this.loadFactures();
        },
        error: () => this.toastService.error("Impossible d'émettre la facture"),
      });
    }
  }

  annulerFacture(facture: any): void {
    if (!confirm(`Voulez-vous vraiment annuler la facture ${facture.numero || facture.reference} ?`)) {
      return;
    }
    if ((this.facturationService as any).annulerFacture) {
      (this.facturationService as any).annulerFacture(facture.id).subscribe({
        next: () => {
          this.toastService.success('Facture annulée');
          this.loadFactures();
        },
        error: () => this.toastService.error("Erreur lors de l'annulation"),
      });
    }
  }

  telechargerPdf(facture: any): void {
    if ((this.facturationService as any).downloadFacturePdf) {
      (this.facturationService as any).downloadFacturePdf(facture.id).subscribe({
        next: (blob: Blob) => {
          const url = window.URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = `${facture.numero || 'facture'}.pdf`;
          a.click();
          window.URL.revokeObjectURL(url);
        },
        error: () => this.toastService.error('Erreur lors de la génération du PDF'),
      });
    }
  }

  // Gestion de la modale de paiement
  openPaymentModal(facture: any): void {
    this.selectedFacture.set(facture);
    const reste = this.getResteAPayer(facture);
    this.paymentForm = {
      montant: reste,
      mode_paiement: 'MOBILE_MONEY',
      date_paiement: new Date().toISOString().split('T')[0],
      reference_transaction: '',
    };
    this.showPaymentModal.set(true);
  }

  closePaymentModal(): void {
    this.showPaymentModal.set(false);
  }

  submitPayment(): void {
    const facture = this.selectedFacture() as any;
    if (!facture || this.paymentForm.montant <= 0) return;

    this.submittingPayment.set(true);
    const payload = {
      facture: facture.id,
      montant: this.paymentForm.montant,
      mode_paiement: this.paymentForm.mode_paiement,
      date_paiement: this.paymentForm.date_paiement,
      reference: this.paymentForm.reference_transaction,
    };

    // Adaptez selon votre méthode d'enregistrement de paiement dans FacturationService
    const request$ = (this.facturationService as any).enregistrerPaiement
      ? (this.facturationService as any).enregistrerPaiement(facture.id, payload)
      : (this.facturationService as any).createPaiement(payload);

    request$.subscribe({
      next: () => {
        this.toastService.success('Paiement enregistré avec succès');
        this.submittingPayment.set(false);
        this.closePaymentModal();
        this.loadFactures();
      },
      error: () => {
        this.toastService.error("Erreur lors de l'enregistrement du paiement");
        this.submittingPayment.set(false);
      },
    });
  }
}
