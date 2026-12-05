import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { environment } from '../../../../environments/environment';
import { PaginatedResponse } from '../client/client.service';
import { Utilisateur } from '../../models/auth.model';
import {
  ActionEntreprise,
  EntrepriseAdmin,
  PaiementAbonnementAdmin,
  PlanAdmin,
  SuperAdminDashboard,
} from '../../models/super-admin.model';

@Injectable({ providedIn: 'root' })
export class SuperAdminService {
  private http = inject(HttpClient);
  private base = `${environment.apiUrl}/super-admin`;

  moi() {
    return this.http.get<Utilisateur>(`${this.base}/me/`);
  }

  tableauDeBord() {
    return this.http.get<SuperAdminDashboard>(`${this.base}/tableau-de-bord/`);
  }

  entreprises(filtres: { q?: string; statut?: string; page?: number } = {}) {
    let params = new HttpParams();
    if (filtres.q) params = params.set('q', filtres.q);
    if (filtres.statut) params = params.set('statut', filtres.statut);
    if (filtres.page) params = params.set('page', filtres.page);
    return this.http.get<PaginatedResponse<EntrepriseAdmin>>(`${this.base}/entreprises/`, { params });
  }

  actionEntreprise(id: number, action: ActionEntreprise) {
    return this.http.post<{ id: number; nom: string; statut: string; date_fin_abonnement: string | null }>(
      `${this.base}/entreprises/${id}/${action}/`,
      {}
    );
  }

  plans() {
    return this.http.get<PlanAdmin[]>(`${this.base}/plans/`);
  }

  paiements(filtres: { q?: string; statut?: string; page?: number } = {}) {
    let params = new HttpParams();
    if (filtres.q) params = params.set('q', filtres.q);
    if (filtres.statut) params = params.set('statut', filtres.statut);
    if (filtres.page) params = params.set('page', filtres.page);
    return this.http.get<PaginatedResponse<PaiementAbonnementAdmin>>(`${this.base}/paiements/`, { params });
  }
}