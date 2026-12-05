import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { SuperAdminService } from '../../../core/services/super-admin/super-admin.service';
import { PaiementAbonnementAdmin } from '../../../core/models/super-admin.model';

@Component({
  selector: 'app-super-admin-paiements',
  imports: [DatePipe],
  templateUrl: './super-admin-paiements.html',
  styleUrl: '../super-admin-shared.css',
})
export class SuperAdminPaiementsPage implements OnInit {
  private api = inject(SuperAdminService);

  paiements = signal<PaiementAbonnementAdmin[]>([]);
  total = signal(0);
  page = signal(1);
  q = signal('');
  statut = signal('');
  chargement = signal(true);

  readonly TAILLE_PAGE = 25;

  ngOnInit() {
    this.charger();
  }

  charger() {
    this.chargement.set(true);
    this.api.paiements({ q: this.q(), statut: this.statut(), page: this.page() }).subscribe({
      next: (res) => {
        this.paiements.set(res.results);
        this.total.set(res.count);
        this.chargement.set(false);
      },
      error: () => this.chargement.set(false),
    });
  }

  onRecherche(v: string) {
    this.q.set(v.trim());
    this.page.set(1);
    this.charger();
  }

  onStatut(v: string) {
    this.statut.set(v);
    this.page.set(1);
    this.charger();
  }

  changerPage(delta: number) {
    this.page.update((p) => p + delta);
    this.charger();
  }

  get pagesTotal() {
    return Math.max(1, Math.ceil(this.total() / this.TAILLE_PAGE));
  }

  formatFcfa(n: number) {
    return new Intl.NumberFormat('fr-FR').format(n) + ' F';
  }

  statutLabel(s: string) {
    return ({ confirme: 'Confirmé', en_attente: 'En attente', echoue: 'Échoué', manuel: 'Manuel' } as Record<string, string>)[s] ?? s;
  }
}