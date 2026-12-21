import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../../core/services/auth/auth.service';

type Ton = 'info' | 'alerte' | 'danger';

interface VueBandeau {
  ton: Ton;
  message: string;
  /** Libellé du bouton (gérant uniquement), ou null s'il n'y a rien à faire. */
  bouton: string | null;
  /** Texte affiché aux autres rôles quand seul le gérant peut agir. */
  aideAutres: string | null;
}

/**
 * Bandeau affiché en haut des pages de l'espace entreprise :
 *  - essai gratuit en cours (nombre de jours restants) ;
 *  - abonnement qui se termine dans 7 jours ou moins ;
 *  - compte en lecture seule (essai ou abonnement terminé) ;
 *  - compte suspendu.
 * Il ne s'affiche pas pour un abonnement actif sans échéance proche, ni pour le super admin.
 */
@Component({
  selector: 'app-abonnement-banner',
  imports: [RouterLink],
  template: `
    @if (vue(); as v) {
      <div class="abo-banner" [class]="'abo-banner ton-' + v.ton" role="status">
        <span class="abo-banner__texte">{{ v.message }}</span>
        @if (v.bouton) {
          @if (auth.isGerant()) {
            <a class="abo-banner__bouton" routerLink="/parametres" [queryParams]="{ tab: 'abonnement' }">
              {{ v.bouton }}
            </a>
          } @else if (v.aideAutres) {
            <span class="abo-banner__aide">{{ v.aideAutres }}</span>
          }
        }
      </div>
    }
  `,
  styles: `
    .abo-banner {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      flex-wrap: wrap;
      padding: 0.7rem 1rem;
      margin-bottom: 1rem;
      border-radius: 10px;
      border: 1px solid;
      font-size: 0.9rem;
      line-height: 1.4;
    }
    .ton-info { background: #eff6ff; border-color: #bfdbfe; color: #1e40af; }
    .ton-alerte { background: #fffbeb; border-color: #fde68a; color: #92400e; }
    .ton-danger { background: #fef2f2; border-color: #fecaca; color: #991b1b; }
    .abo-banner__texte { font-weight: 500; }
    .abo-banner__aide { font-size: 0.85rem; opacity: 0.85; }
    .abo-banner__bouton {
      padding: 0.45rem 0.9rem;
      border-radius: 8px;
      text-decoration: none;
      font-weight: 600;
      white-space: nowrap;
    }
    .abo-banner__bouton { color: #fff; }
    .ton-info .abo-banner__bouton { background: #1d4ed8; }
    .ton-alerte .abo-banner__bouton { background: #b45309; }
    .ton-danger .abo-banner__bouton { background: #b91c1c; }
  `,
})
export class AbonnementBanner {
  auth = inject(AuthService);

  vue = computed<VueBandeau | null>(() => {
    const abo = this.auth.abonnement();
    if (!abo) return null;
    const jours = abo.joursRestants;

    if (abo.statut === 'suspendu') {
      return {
        ton: 'danger',
        message: 'Votre compte est suspendu. Contactez le support IntervenPro.',
        bouton: null,
        aideAutres: null,
      };
    }

    if (abo.lectureSeule) {
      const essai = abo.statut === 'essai';
      return {
        ton: 'danger',
        message: essai
          ? 'Votre essai gratuit est terminé : votre compte est en lecture seule. Vos données sont conservées.'
          : 'Votre abonnement a expiré : votre compte est en lecture seule. Vos données sont conservées.',
        bouton: essai ? 'Choisir une offre' : 'Renouveler maintenant',
        aideAutres: 'Contactez votre gérant pour réactiver le compte.',
      };
    }

    if (jours === null) return null;

    if (abo.statut === 'essai') {
      const message =
        jours === 0
          ? "Dernier jour de votre essai gratuit."
          : jours === 1
            ? "Il reste 1 jour d'essai gratuit."
            : `Il vous reste ${jours} jours d'essai gratuit.`;
      return {
        ton: jours <= 3 ? 'alerte' : 'info',
        message,
        bouton: 'Choisir une offre',
        aideAutres: null,
      };
    }

    if (abo.statut === 'actif' && jours <= 7) {
      const quand = jours === 0 ? "aujourd'hui" : jours === 1 ? 'demain' : `dans ${jours} jours`;
      return {
        ton: 'alerte',
        message: `Votre abonnement se termine ${quand}.`,
        bouton: 'Renouveler',
        aideAutres: null,
      };
    }

    return null;
  });
}
