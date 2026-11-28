import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { Router } from '@angular/router';
import { NotificationService } from '../../../core/services/notification/notification.service';
import { ToastService } from '../../../core/services/toast/toast.service';
import { NotificationApp } from '../../../core/models/notification.model';

@Component({
  selector: 'app-notification-list',
  imports: [],
  templateUrl: './notification-list.html',
  styleUrl: './notification-list.css',
})
export class NotificationList implements OnInit {
  notificationService = inject(NotificationService);
  private toastService = inject(ToastService);
  private router = inject(Router);

  filtre = signal<'toutes' | 'non_lues' | 'lues'>('toutes');
  isLoading = signal(true);

  notificationsFiltrees = computed(() => {
    const list = this.notificationService.notifications();
    if (this.filtre() === 'non_lues') return list.filter((n) => !n.lue);
    if (this.filtre() === 'lues') return list.filter((n) => n.lue);
    return list;
  });

  ngOnInit() {
    this.notificationService.chargerNotifications().subscribe({
      next: () => this.isLoading.set(false),
      error: () => this.isLoading.set(false),
    });
  }

  ouvrirNotification(n: NotificationApp) {
    if (!n.lue) {
      this.notificationService.marquerCommeLue(n.id).subscribe();
    }

    // Navigation contextuelle vers l'objet lié
    if (n.type_objet === 'intervention' && n.objet_id) {
      this.router.navigate(['/interventions', n.objet_id]);
    } else if (n.type_objet === 'facture') {
      this.router.navigate(['/factures']);
    } else if (n.type_objet === 'paiement') {
      this.router.navigate(['/paiements']);
    } else if (n.type_objet === 'abonnement') {
      this.router.navigate(['/parametres']);
    }
  }

  toutLire() {
    this.notificationService.toutMarquerCommeLu().subscribe({
      next: () => this.toastService.success('Toutes les notifications ont été marquées comme lues.'),
    });
  }

  getIconStyle(typeObjet: string): { icon: string; theme: string } {
    const map: Record<string, { icon: string; theme: string }> = {
      intervention: { icon: '✓', theme: 'green' },
      rapport: { icon: '📋', theme: 'blue' },
      validation: { icon: '!', theme: 'amber' },
      facture: { icon: '🧾', theme: 'red' },
      paiement: { icon: '💳', theme: 'emerald' },
      abonnement: { icon: '📅', theme: 'yellow' },
    };
    return map[typeObjet] || { icon: '🔔', theme: 'blue' };
  }

  formatDateHeure(dateIso: string): string {
    const d = new Date(dateIso);
    const date = d.toLocaleDateString('fr-FR');
    const heure = d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
    return `${date} à ${heure}`;
  }
}
