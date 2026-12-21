import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, switchMap, throwError } from 'rxjs';
import { AuthService } from '../../services/auth/auth.service';

export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const authService = inject(AuthService);
  const router = inject(Router);

  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      // Si erreur 401 (token expiré) et qu'on n'est pas déjà sur /login ou /refresh
      if (
        error.status === 401 &&
        !req.url.includes('/auth/login/') &&
        !req.url.includes('/auth/refresh/')
      ) {
        const refresh = authService.getRefreshToken();

        if (refresh) {
          return authService.refreshToken().pipe(
            switchMap((res) => {
              // On rejoue la requête initiale avec le nouveau token
              const retryReq = req.clone({
                setHeaders: {
                  Authorization: `Bearer ${res.access}`,
                },
              });
              return next(retryReq);
            }),
            catchError((refreshErr) => {
              // Le refresh token est invalide ou expiré -> déconnexion
              authService.clearSession();
              router.navigate(['/login']);
              return throwError(() => refreshErr);
            })
          );
        } else {
          authService.clearSession();
          router.navigate(['/login']);
        }
      }

      // Écriture refusée parce que l'abonnement est expiré ou suspendu : le message du serveur est déjà
      // affiché par l'écran concerné ; ici on recharge seulement le profil pour que le bandeau
      // « lecture seule » apparaisse tout de suite.
      const detail = String(error.error?.detail ?? '');
      if (error.status === 403 && /expir|suspend/i.test(detail) && !req.url.includes('/auth/me/')) {
        authService.rafraichirProfil().subscribe();
      }

      return throwError(() => error);
    })
  );
};
