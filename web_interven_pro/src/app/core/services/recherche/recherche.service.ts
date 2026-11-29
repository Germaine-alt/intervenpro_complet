import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { environment } from '../../../../environments/environment';
import { RechercheReponse } from '../../models/recherche.model';

@Injectable({
  providedIn: 'root',
})
export class RechercheService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  rechercher(q: string, limite = 5) {
    const params = new HttpParams().set('q', q.trim()).set('limite', limite);
    return this.http.get<RechercheReponse>(`${this.apiUrl}/recherche/`, { params });
  }
}
