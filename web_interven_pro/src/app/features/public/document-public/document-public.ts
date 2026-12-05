import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { ActivatedRoute } from '@angular/router';
import { environment } from '../../../../environments/environment';

/**
 * Page publique (sans compte) ouverte depuis le lien envoyé au client :
 *   /d/<token>  -> devis      /f/<token>  -> facture
 */
@Component({
  selector: 'app-document-public',
  imports: [CommonModule],
  template: `
    <main class="page">
      @if (chargement()) {
        <p class="info">Chargement…</p>
      } @else if (erreur()) {
        <p class="info erreur">{{ erreur() }}</p>
      } @else if (doc(); as d) {
        <header class="entete">
          <div>
            <h1>{{ d.entreprise?.nom }}</h1>
            <p>{{ d.entreprise?.adresse }} {{ d.entreprise?.ville }}</p>
            <p>{{ d.entreprise?.telephone }} · {{ d.entreprise?.email }}</p>
          </div>
          <div class="ref">
            <h2>{{ type === 'devis' ? 'DEVIS' : 'FACTURE' }} {{ d.numero }}</h2>
            <p>Émis le {{ d.date_emission | date: 'dd/MM/yyyy' }}</p>
            <span class="badge">{{ d.statut }}</span>
          </div>
        </header>

        <p>Pour : <strong>{{ d.client_nom }}</strong></p>

        <div class="scroll">
          <table>
            <thead>
              <tr>
                <th>Désignation</th><th class="r">Qté</th><th class="r">Prix unit.</th>
                <th class="r">Remise</th><th class="r">Total</th>
              </tr>
            </thead>
            <tbody>
              @for (l of d.lignes; track $index) {
                <tr>
                  <td>{{ l.designation }}</td>
                  <td class="r">{{ l.quantite }}</td>
                  <td class="r">{{ fcfa(l.prix_unitaire) }}</td>
                  <td class="r">{{ l.remise_pct }}%</td>
                  <td class="r">{{ fcfa(l.total_ligne) }}</td>
                </tr>
              }
            </tbody>
          </table>
        </div>

        <div class="totaux">
          <p><span>Total</span> <strong>{{ fcfa(d.montant_total) }}</strong></p>
          @if (type === 'facture') {
            <p><span>Déjà payé</span> {{ fcfa(d.montant_paye) }}</p>
            <p><span>Reste à payer</span> <strong>{{ fcfa(d.solde) }}</strong></p>
          }
        </div>

        @if (d.conditions) { <p class="note">{{ d.conditions }}</p> }
        @if (d.mentions_facture || d.entreprise?.mentions_facture) {
          <p class="note">{{ d.entreprise?.mentions_facture }}</p>
        }

        <a class="btn" [href]="pdfUrl" target="_blank" rel="noopener">Télécharger le PDF</a>
      }
    </main>
  `,
  styles: `
    :host { display: block; background: #f8fafc; min-height: 100vh; }
    .page { max-width: 820px; margin: 0 auto; padding: 24px 16px; font-family: system-ui, sans-serif; color: #0f172a; }
    .entete { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; margin-bottom: 16px; }
    h1 { font-size: 1.3rem; margin: 0 0 4px; } h2 { font-size: 1.1rem; margin: 0 0 4px; }
    p { margin: 2px 0; }
    .ref { text-align: right; }
    .badge { background: #dbeafe; color: #1d4ed8; padding: 2px 10px; border-radius: 999px; font-size: .8rem; }
    .scroll { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; margin: 16px 0; }
    th, td { padding: 8px; border-bottom: 1px solid #e2e8f0; text-align: left; }
    th { background: #1e3a8a; color: #fff; } .r { text-align: right; }
    .totaux { margin-left: auto; max-width: 320px; }
    .totaux p { display: flex; justify-content: space-between; padding: 4px 0; }
    .note { color: #475569; font-size: .85rem; margin-top: 16px; }
    .btn { display: inline-block; margin-top: 20px; background: #1e3a8a; color: #fff; padding: 10px 18px; border-radius: 8px; text-decoration: none; }
    .info { text-align: center; margin-top: 80px; } .erreur { color: #dc2626; }
  `,
})
export class DocumentPublic implements OnInit {
  private http = inject(HttpClient);
  private route = inject(ActivatedRoute);

  type: 'devis' | 'facture' = 'devis';
  token = '';
  pdfUrl = '';
  doc = signal<any>(null);
  chargement = signal(true);
  erreur = signal('');

  ngOnInit() {
    this.type = this.route.snapshot.data['type'];
    this.token = this.route.snapshot.paramMap.get('token') || '';
    const base = `${environment.apiUrl}/public/${this.type === 'devis' ? 'devis' : 'factures'}/${this.token}/`;
    this.pdfUrl = `${base}pdf/?telecharger=1`;
    this.http.get<any>(base).subscribe({
      next: (res) => {
        this.doc.set(res);
        this.chargement.set(false);
      },
      error: () => {
        this.erreur.set('Ce lien est invalide ou n’est plus disponible.');
        this.chargement.set(false);
      },
    });
  }

  fcfa(v: number | string | null | undefined): string {
    return new Intl.NumberFormat('fr-FR').format(Number(v || 0)) + ' F CFA';
  }
}
