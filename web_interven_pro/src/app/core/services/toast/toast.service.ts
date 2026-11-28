import { Injectable, signal } from '@angular/core';

export type ToastType = 'success' | 'error' | 'warning' | 'info';

export interface ToastMessage {
  id: number;
  type: ToastType;
  title?: string;
  message: string;
}

@Injectable({
  providedIn: 'root',
})
export class ToastService {
  private counter = 0;
  toasts = signal<ToastMessage[]>([]);

  show(type: ToastType, message: string, title?: string, durationMs = 4500) {
    const id = ++this.counter;
    this.toasts.update((list) => [...list, { id, type, title, message }]);

    if (durationMs > 0) {
      setTimeout(() => this.remove(id), durationMs);
    }
  }

  success(message: string, title = 'Succès') {
    this.show('success', message, title);
  }

  error(message: string, title = 'Erreur') {
    this.show('error', message, title, 6000);
  }

  warning(message: string, title = 'Attention') {
    this.show('warning', message, title, 5000);
  }

  info(message: string, title = 'Information') {
    this.show('info', message, title);
  }

  remove(id: number) {
    this.toasts.update((list) => list.filter((t) => t.id !== id));
  }
}
