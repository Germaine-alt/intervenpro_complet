import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { AbonnementService } from '../../../core/services/abonnement/abonnement.service';
import { AuthService } from '../../../core/services/auth/auth.service';
import { DashboardService } from '../../../core/services/dashboard/dashboard.service';
import { PaiementAbonnement } from '../../../core/models/auth.model';

/**
 * Page de retour après la page de paiement FedaPay (/abonnement/retour?paiement=<id>).
 * On ignore le « status » de l'URL : le serveur relit le vrai statut chez FedaPay.
 */
@Component({
  selector: 'app-abonnement-retour',
  imports: [RouterLink],
  template: `
    <div style="max-width: 520px; margin: 3rem auto; text-align: center;">
      @switch (etat()) {
        @case ('verification') {
          <h2>Vérification du paiement…</h2>
          <p>Merci de patienter quelques secondes.</p>
        }
        @case ('confirme') {
          <h2>Paiement confirmé ✅</h2>
          <p>
            Votre abonnement est actif
            @if (paiement()?.periode_fin) { jusqu'au <strong>{{ paiement()?.periode_fin }}</strong> }.
          </p>
          <a routerLink="/dashboard" class="btn-dark">Retour au tableau de bord</a>
        }
        @case ('en_attente') {
          <h2>Paiement en cours…</h2>
          <p>Nous attendons la confirmation de votre opérateur Mobile Money.</p>
          <button type="button" class="btn-dark" (click)="verifier()">Vérifier à nouveau</button>
        }
        @case ('echoue') {
          <h2>Paiement non abouti</h2>
          <p>Aucun montant n'a été débité pour cette tentative.</p>
          <a routerLink="/parametres" [queryParams]="{ tab: 'abonnement' }" class="btn-dark">Réessayer</a>
        }
        @default {
          <h2>Oups</h2>
          <p>{{ message() }}</p>
          <a routerLink="/parametres" [queryParams]="{ tab: 'abonnement' }" class="btn-dark">Mon abonnement</a>
        }
      }
    </div>
  `,
  styles: `
    .btn-dark { display: inline-block; padding: 0.6rem 1.2rem; border: 0; border-radius: 10px; background: #0f1f3d; color: #fff; font-weight: 600; text-decoration: none; cursor: pointer; }
  `,
})
export class AbonnementRetour implements OnInit, OnDestroy {
  private svc = inject(AbonnementService);
  private dashboard = inject(DashboardService);
  private auth = inject(AuthService);
  private id = Number(inject(ActivatedRoute).snapshot.queryParamMap.get('paiement'));
  private minuteur: ReturnType<typeof setTimeout> | null = null;
  private essais = 0;

  etat = signal<'verification' | 'confirme' | 'en_attente' | 'echoue' | 'erreur'>('verification');
  paiement = signal<PaiementAbonnement | null>(null);
  message = signal('');

  ngOnInit() {
    this.verifier();
  }

  ngOnDestroy() {
    if (this.minuteur) clearTimeout(this.minuteur);
  }

  verifier() {
    if (!this.id) {
      this.etat.set('erreur');
      this.message.set('Paiement introuvable.');
      return;
    }
    this.svc.verifier(this.id).subscribe({
      next: (p) => {
        this.paiement.set(p);
        if (p.statut === 'confirme') {
          this.etat.set('confirme');
          this.dashboard.chargerInfosLayout(); // met à jour le statut du compte dans le layout
          this.auth.rafraichirProfil().subscribe(); // lève la lecture seule et le bandeau tout de suite
        } else if (p.statut === 'echoue') {
          this.etat.set('echoue');
        } else {
          this.etat.set('en_attente');
          // Mobile Money peut prendre un moment : on revérifie 5 fois (toutes les 4 s)
          if (++this.essais < 5) this.minuteur = setTimeout(() => this.verifier(), 4000);
        }
      },
      error: (err) => {
        this.etat.set('erreur');
        this.message.set(err.error?.detail || 'Vérification impossible.');
      },
    });
  }
}
