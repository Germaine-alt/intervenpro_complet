import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService } from '../../core/services/auth/auth.service';
import { DashboardService } from '../../core/services/dashboard/dashboard.service';
import { NotificationService } from '../../core/services/notification/notification.service';
import { Entreprise } from '../../core/models/auth.model';

@Component({
  selector: 'app-main-layout',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  templateUrl: './main-layout.html',
  styleUrl: './main-layout.css',
})
export class MainLayout implements OnInit {
  authService = inject(AuthService);
  dashboardService = inject(DashboardService);
  notificationService = inject(NotificationService);

  user = this.authService.currentUser;
  showNotifDropdown = signal(false);

  ngOnInit() {
    this.dashboardService.chargerInfosLayout();
    this.notificationService.chargerNotifications().subscribe();
  }

  entrepriseNom = computed(() => {
    const detail = this.dashboardService.entrepriseDetail();
    if (detail?.nom) return detail.nom;
    const ent = this.user()?.entreprise;
    return ent && typeof ent === 'object' ? (ent as Entreprise).nom : 'Mon Entreprise';
  });

  entrepriseVille = computed(() => {
    return this.dashboardService.entrepriseDetail()?.ville || 'Lomé';
  });

  initials = computed(() => {
    const u = this.user();
    if (!u) return 'IP';
    const p = u.prenom?.charAt(0) || '';
    const n = u.nom?.charAt(0) || '';
    return (p + n).toUpperCase() || u.identifiant.slice(0, 2).toUpperCase();
  });

  roleLabel = computed(() => {
    const roles: Record<string, string> = {
      gerant: 'Gérant',
      secretaire: 'Secrétaire',
      super_admin: 'Super Admin',
      technicien: 'Technicien',
    };
    return roles[this.user()?.role || ''] || '';
  });

  todayFormatted = computed(() => {
    const formatted = new Intl.DateTimeFormat('fr-FR', {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    }).format(new Date());
    return formatted.charAt(0).toUpperCase() + formatted.slice(1);
  });

  logout() {
    this.authService.logout();
  }
}
