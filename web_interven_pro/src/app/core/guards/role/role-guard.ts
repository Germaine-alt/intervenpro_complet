import { CanActivateFn, Router } from '@angular/router';
import { inject } from '@angular/core';
import { AuthService } from '../../services/auth/auth.service';
import { RoleUtilisateur } from '../../models/auth.model';

export const roleGuard: CanActivateFn = (route, state) => {
  const authService = inject(AuthService);
  const router = inject(Router);

  const user = authService.currentUser();
  const allowedRoles = route.data?.['roles'] as RoleUtilisateur[] | undefined;

  if (!user) {
    return router.createUrlTree(['/login']);
  }

  // Si aucun rôle spécifique n'est exigé sur la route, on laisse passer
  if (!allowedRoles || allowedRoles.length === 0) {
    return true;
  }

  // Vérifie si le rôle de l'utilisateur fait partie des rôles autorisés
  if (allowedRoles.includes(user.role)) {
    return true;
  }

  // Accès refusé : redirection vers le tableau de bord par défaut
  return router.createUrlTree(['/dashboard']);
};
