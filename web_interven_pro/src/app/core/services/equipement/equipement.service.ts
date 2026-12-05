import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { environment } from '../../../../environments/environment';
import { Equipement } from '../../models/client.model';
import { PaginatedResponse } from '../client/client.service';

@Injectable({
  providedIn: 'root',
})
export class EquipementService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  getEquipements(clientId?: number) {
    let params = new HttpParams().set('page_size', '200');
    if (clientId) {
      params = params.set('client', clientId);
    }
    return this.http.get<PaginatedResponse<Equipement>>(`${this.apiUrl}/equipements/`, { params });
  }

  createEquipement(payload: Partial<Equipement>) {
    return this.http.post<Equipement>(`${this.apiUrl}/equipements/`, payload);
  }

  updateEquipement(id: number, payload: Partial<Equipement>) {
    return this.http.patch<Equipement>(`${this.apiUrl}/equipements/${id}/`, payload);
  }

  deleteEquipement(id: number) {
    return this.http.delete(`${this.apiUrl}/equipements/${id}/`);
  }
}
