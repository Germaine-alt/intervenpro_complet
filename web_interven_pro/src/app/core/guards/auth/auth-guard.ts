import { CanActivateFn, Router } from '@angular/router';
import { inject } from '@angular/core';
import { AuthService } from '../../services/auth/auth.service';

export const authGuard: CanActivateFn = (route, state) => {
  const authService = inject(AuthService);
  const router = inject(Router);

  if (authService.isAuthenticated()) {
    // Le super admin n'a accès qu'à son espace : les écrans d'entreprise lui renverraient des 403
    if (authService.isSuperAdmin() && !state.url.startsWith('/super-admin')) {
      return router.createUrlTree(['/super-admin']);
    }
    return true;
  }

  // Redirige vers /login en mémorisant la page demandée
  return router.createUrlTree(['/login'], {
    queryParams: { returnUrl: state.url },
  });
};