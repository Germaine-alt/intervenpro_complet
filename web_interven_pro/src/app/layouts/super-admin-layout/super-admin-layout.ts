import { Component, computed, inject } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService } from '../../core/services/auth/auth.service';

@Component({
  selector: 'app-super-admin-layout',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  templateUrl: './super-admin-layout.html',
  styleUrl: './super-admin-layout.css',
})
export class SuperAdminLayout {
  private authService = inject(AuthService);
  private router = inject(Router);

  user = this.authService.currentUser;

  initials = computed(() => {
    const u = this.user();
    if (!u) return 'SA';
    return ((u.prenom?.charAt(0) || '') + (u.nom?.charAt(0) || '')).toUpperCase() || 'SA';
  });

  nomAffiche = computed(() => {
    const u = this.user();
    return [u?.prenom, u?.nom].filter(Boolean).join(' ') || 'Super Admin';
  });

  recherche(valeur: string) {
    const q = valeur.trim();
    this.router.navigate(['/super-admin/entreprises'], { queryParams: q ? { q } : {} });
  }

  logout() {
    this.authService.logout();
  }
}