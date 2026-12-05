import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../../environments/environment';
import { Service } from '../../models/service.model';
import { PaginatedResponse } from '../client/client.service';

@Injectable({
  providedIn: 'root',
})
export class CatalogueServiceApi {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  getServices() {
    return this.http.get<PaginatedResponse<Service>>(`${this.apiUrl}/services/`, {
      params: { page_size: '200' },
    });
  }

  createService(payload: Partial<Service>) {
    return this.http.post<Service>(`${this.apiUrl}/services/`, payload);
  }

  updateService(id: number, payload: Partial<Service>) {
    return this.http.patch<Service>(`${this.apiUrl}/services/${id}/`, payload);
  }

  deleteService(id: number) {
    return this.http.delete(`${this.apiUrl}/services/${id}/`);
  }
}
