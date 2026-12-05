import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { environment } from '../../../../environments/environment';
import {
  Intervention,
  InterventionCreateRequest,
} from '../../models/intervention.model';
import { PaginatedResponse } from '../client/client.service';

export interface InterventionFilters {
  search?: string;
  statut?: string;
  priorite?: string;
  technicien?: number | string;
  date_prevue?: string;
  page?: number;
}

@Injectable({
  providedIn: 'root',
})
export class InterventionService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  getInterventions(filters: InterventionFilters = {}) {
    let params = new HttpParams().set('ordering', '-created_at');

    if (filters.search?.trim()) params = params.set('search', filters.search.trim());
    if (filters.statut) params = params.set('statut', filters.statut);
    if (filters.priorite) params = params.set('priorite', filters.priorite);
    if (filters.technicien) params = params.set('technicien', String(filters.technicien));
    if (filters.date_prevue) params = params.set('date_prevue', filters.date_prevue);
    if (filters.page && filters.page > 1) params = params.set('page', String(filters.page));

    return this.http.get<PaginatedResponse<Intervention>>(`${this.apiUrl}/interventions/`, {
      params,
    });
  }

  getInterventionById(id: number) {
    return this.http.get<Intervention>(`${this.apiUrl}/interventions/${id}/`);
  }

  createIntervention(payload: InterventionCreateRequest) {
    return this.http.post<Intervention>(`${this.apiUrl}/interventions/`, payload);
  }

  updateIntervention(id: number, payload: Partial<InterventionCreateRequest>) {
    return this.http.patch<Intervention>(`${this.apiUrl}/interventions/${id}/`, payload);
  }

  deleteIntervention(id: number) {
    return this.http.delete(`${this.apiUrl}/interventions/${id}/`);
  }

  validerIntervention(id: number) {
    return this.http.post<{ detail: string }>(`${this.apiUrl}/interventions/${id}/valider/`, {});
  }

  annulerIntervention(id: number, motif: string) {
    return this.http.post<{ detail: string }>(`${this.apiUrl}/interventions/${id}/annuler/`, {
      motif,
    });
  }

  genererFacture(id: number) {
    return this.http.post<any>(`${this.apiUrl}/interventions/${id}/generer-facture/`, {});
  }

  getPlanning(vue: 'jour' | 'semaine' = 'semaine', date?: string, technicien?: number | string) {
    let params = new HttpParams().set('vue', vue);
    if (date) params = params.set('date', date);
    if (technicien) params = params.set('technicien', String(technicien));
    return this.http.get<any>(`${this.apiUrl}/interventions/planning/`, { params });
  }

  telechargerRapportPdf(id: number) {
    return this.http.get(`${this.apiUrl}/interventions/${id}/rapport/pdf/`, {
      responseType: 'blob',
    });
  }

}
