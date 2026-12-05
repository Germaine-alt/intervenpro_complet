import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { forkJoin } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { Client, ClientCreateRequest, Equipement } from '../../models/client.model';
import { Intervention } from '../../models/intervention.model';
import { Facture } from '../../models/facturation.model';

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

@Injectable({
  providedIn: 'root',
})
export class ClientService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  getClients(search = '') {
    let params = new HttpParams().set('page_size', '200');
    if (search.trim()) {
      params = params.set('search', search.trim());
    }
    return this.http.get<PaginatedResponse<Client>>(`${this.apiUrl}/clients/`, { params });
  }

  getClientById(id: number) {
    return this.http.get<Client>(`${this.apiUrl}/clients/${id}/`);
  }

  createClient(payload: ClientCreateRequest) {
    return this.http.post<Client>(`${this.apiUrl}/clients/`, payload);
  }

  updateClient(id: number, payload: Partial<ClientCreateRequest>) {
    return this.http.patch<Client>(`${this.apiUrl}/clients/${id}/`, payload);
  }

  deleteClient(id: number) {
    return this.http.delete(`${this.apiUrl}/clients/${id}/`);
  }

  /** Charge les détails liés pour le panneau de droite (équipements, interventions, factures) */
  getDetailsClient(clientId: number) {
    return forkJoin({
      equipements: this.http.get<PaginatedResponse<Equipement>>(
        `${this.apiUrl}/equipements/?client=${clientId}`
      ),
      interventions: this.http.get<PaginatedResponse<Intervention>>(
        `${this.apiUrl}/interventions/?client=${clientId}&ordering=-created_at`
      ),
      factures: this.http.get<PaginatedResponse<Facture>>(
        `${this.apiUrl}/factures/?client=${clientId}&ordering=-created_at`
      ),
    });
  }
}
