import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { tap } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { NotificationApp } from '../../models/notification.model';
import { PaginatedResponse } from '../client/client.service';

@Injectable({
  providedIn: 'root',
})
export class NotificationService {
  private http = inject(HttpClient);
  private apiUrl = environment.apiUrl;

  notifications = signal<NotificationApp[]>([]);
  nonLuesCount = computed(() => this.notifications().filter((n) => !n.lue).length);

  chargerNotifications() {
    return this.http
      .get<PaginatedResponse<NotificationApp>>(`${this.apiUrl}/notifications/?ordering=-created_at`)
      .pipe(
        tap((res) => {
          this.notifications.set(res.results || []);
        })
      );
  }

  marquerCommeLue(id: number) {
    return this.http.post(`${this.apiUrl}/notifications/${id}/lire/`, {}).pipe(
      tap(() => {
        this.notifications.update((list) =>
          list.map((n) => (n.id === id ? { ...n, lue: true } : n))
        );
      })
    );
  }

  toutMarquerCommeLu() {
    return this.http.post(`${this.apiUrl}/notifications/tout-lire/`, {}).pipe(
      tap(() => {
        this.notifications.update((list) => list.map((n) => ({ ...n, lue: true })));
      })
    );
  }
}
