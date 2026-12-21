import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../../environments/environment';
import { PaiementAbonnement, PlanAbonnement } from '../../models/auth.model';

@Injectable({ providedIn: 'root' })
export class AbonnementService {
  private http = inject(HttpClient);
  private base = environment.apiUrl;

  /** Plans actifs et leurs prix (public). */
  plans() {
    return this.http.get<PlanAbonnement[]>(`${this.base}/public/plans/`);
  }

  /** Crée le paiement FedaPay et renvoie le lien de la page de paiement. */
  payer(plan: number) {
    return this.http.post<{ paiement: number; montant: number; plan: string; url_paiement: string }>(
      `${this.base}/abonnement/payer/`,
      { plan }
    );
  }

  /** Demande au serveur de relire le vrai statut du paiement chez FedaPay. */
  verifier(paiement: number) {
    return this.http.post<PaiementAbonnement>(`${this.base}/abonnement/verifier/`, { paiement });
  }
}
