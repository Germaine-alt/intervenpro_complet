import { Routes } from '@angular/router';
import { authGuard } from './core/guards/auth/auth-guard';
import { roleGuard } from './core/guards/role/role-guard';
import { MainLayout } from './layouts/main-layout/main-layout';

export const routes: Routes = [
  // Routes publiques
  {
    path: 'login',
    loadComponent: () => import('./features/auth/login/login').then((m) => m.Login),
  },
  {
    path: 'inscription',
    loadComponent: () =>
      import('./features/auth/inscription/inscription').then((m) => m.Inscription),
  },
  {
    path: 'mot-de-passe-oublie',
    loadComponent: () =>
      import('./features/auth/mot-de-passe-oublie/mot-de-passe-oublie').then(
        (m) => m.MotDePasseOublie
      ),
  },

  // Routes protégées entourées par le MainLayout
  {
    path: '',
    component: MainLayout,
    canActivate: [authGuard],
    children: [
      {
        path: 'dashboard',
        loadComponent: () =>
          import('./features/dashboard/dashboard').then((m) => m.Dashboard),
      },
      {
        path: 'clients',
        loadComponent: () =>
          import('./features/clients/client-list/client-list').then((m) => m.ClientList),
      },
      {
        path: 'equipements',
        loadComponent: () =>
          import('./features/equipements/equipement-list/equipement-list').then(
            (m) => m.EquipementList
          ),
      },
      {
        path: 'techniciens',
        loadComponent: () =>
          import('./features/techniciens/technicien-list/technicien-list').then(
            (m) => m.TechnicienList
          ),
      },
      {
        path: 'services',
        loadComponent: () =>
          import('./features/services/service-list/service-list').then(
            (m) => m.ServiceList
          ),
      },
      
      {
        path: 'planning',
        loadComponent: () =>
          import('./features/interventions/planning/planning').then((m) => m.Planning),
      },
      {
        path: 'devis',
        loadComponent: () =>
          import('./features/devis/devis-list/devis-list').then((m) => m.DevisList),
      },
      {
        path: 'factures',
        loadComponent: () =>
          import('./features/devis/facturation-list/facturation-list').then((m) => m.FacturationList),
      },
      {
        path: 'paiements',
        loadComponent: () =>
          import('./features/paiements/paiement-list/paiement-list').then(
            (m) => m.PaiementList
          ),
      },
      {
        path: 'profil',
        loadComponent: () =>
          import('./features/profil/profil/profil').then((m) => m.Profil),
      },
      {
        path: 'notifications',
        loadComponent: () =>
          import('./features/notifications/notification-list/notification-list').then(
            (m) => m.NotificationList
          ),
      },
      {
        path: 'interventions',
        loadComponent: () =>
          import('./features/interventions/intervention-list/intervention-list').then(
            (m) => m.InterventionList
          ),
      },
      {
        path: 'interventions/nouvelle',
        loadComponent: () =>
          import('./features/interventions/intervention-form/intervention-form').then(
            (m) => m.InterventionForm
          ),
      },
      {
        path: 'interventions/:id',
        loadComponent: () =>
          import('./features/interventions/intervention-detail/intervention-detail').then(
            (m) => m.InterventionDetail
          ),
      },



      {
        path: 'parametres',
        canActivate: [roleGuard],
        data: { roles: ['gerant'] },
        loadComponent: () =>
          import('./features/settings/settings').then((m) => m.Settings),
      },
      { path: '', redirectTo: 'dashboard', pathMatch: 'full' },
    ],
  },

  { path: '**', redirectTo: 'login' },
];
