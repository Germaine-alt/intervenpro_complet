import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { AuthService } from '../../services/auth/auth.service';

export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const authService = inject(AuthService);
  const token = authService.getAccessToken();

  // Ne pas envoyer le token sur les routes publiques ou de login/refresh
  const isPublicUrl =
    req.url.includes('/auth/login/') ||
    req.url.includes('/auth/inscription/') ||
    req.url.includes('/auth/refresh/') ||
    req.url.includes('/auth/mot-de-passe/oublie/') ||
    req.url.includes('/auth/mot-de-passe/reinitialiser/') ||
    req.url.includes('/public/');

  if (token && !isPublicUrl) {
    const clonedReq = req.clone({
      setHeaders: {
        Authorization: `Bearer ${token}`,
      },
    });
    return next(clonedReq);
  }

  return next(req);
};
