import { Routes } from '@angular/router';
import { authGuard } from './core/guards/auth/auth-guard';
import { roleGuard } from './core/guards/role/role-guard';
import { MainLayout } from './layouts/main-layout/main-layout';
import { SuperAdminLayout } from './layouts/super-admin-layout/super-admin-layout';
import { PublicLayout } from './layouts/public-layout/public-layout';

export const routes: Routes = [
  // 1. Site Vitrine Public (Page d'accueil par défaut)
  {
    path: '',
    component: PublicLayout,
    children: [
      {
        path: '',
        loadComponent: () =>
          import('./features/public/landing/landing').then((m) => m.Landing),
      },
      {
        path: 'a-propos',
        loadComponent: () =>
          import('./features/public/a-propos/a-propos').then((m) => m.APropos),
      },
      {
        path: 'fonctionnalites',
        loadComponent: () =>
          import('./features/public/fonctionnalites/fonctionnalites').then((m) => m.Fonctionnalites),
      },
      {
        // 'nos-services' et non 'services' : ce chemin est déjà pris par l'app (ServiceList)
        path: 'nos-services',
        loadComponent: () =>
          import('./features/public/service/service').then((m) => m.Service),
      },
      {
        path: 'metiers',
        loadComponent: () =>
          import('./features/public/metiers/metiers').then((m) => m.Metiers),
      },
      {
        path: 'tarifs',
        loadComponent: () =>
          import('./features/public/tarif/tarif').then((m) => m.Tarif),
      },
      {
        path: 'faq',
        loadComponent: () =>
          import('./features/public/faq/faq').then((m) => m.Faq),
      },
      {
        path: 'contact',
        loadComponent: () =>
          import('./features/public/contact/contact').then((m) => m.Contact),
      },
      
      
    ],
  },

  // 2. Routes d'authentification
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

  // 3. Pages publiques : liens partagés au client (devis / facture), sans compte
  {
    path: 'd/:token',
    data: { type: 'devis' },
    loadComponent: () =>
      import('./features/public/document-public/document-public').then((m) => m.DocumentPublic),
  },
  {
    path: 'f/:token',
    data: { type: 'facture' },
    loadComponent: () =>
      import('./features/public/document-public/document-public').then((m) => m.DocumentPublic),
  },

  // 4. Espace Super Admin (éditeur de la plateforme)
  {
    path: 'super-admin',
    component: SuperAdminLayout,
    canActivate: [authGuard, roleGuard],
    data: { roles: ['super_admin'] },
    children: [
      {
        path: '',
        loadComponent: () =>
          import('./features/super-admin/super-admin-dashboard/super-admin-dashboard').then(
            (m) => m.SuperAdminDashboardPage
          ),
      },
      {
        path: 'entreprises',
        loadComponent: () =>
          import('./features/super-admin/super-admin-entreprises/super-admin-entreprises').then(
            (m) => m.SuperAdminEntreprisesPage
          ),
      },
      {
        path: 'abonnements',
        loadComponent: () =>
          import('./features/super-admin/super-admin-abonnements/super-admin-abonnements').then(
            (m) => m.SuperAdminAbonnementsPage
          ),
      },
      {
        path: 'paiements',
        loadComponent: () =>
          import('./features/super-admin/super-admin-paiements/super-admin-paiements').then(
            (m) => m.SuperAdminPaiementsPage
          ),
      },
    ],
  },

  // 5. Routes protégées entourées par le MainLayout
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
        path: 'abonnement/retour',
        canActivate: [roleGuard],
        data: { roles: ['gerant'] },
        loadComponent: () =>
          import('./features/abonnement/abonnement-retour/abonnement-retour').then(
            (m) => m.AbonnementRetour
          ),
      },
      {
        path: 'parametres',
        canActivate: [roleGuard],
        data: { roles: ['gerant'] },
        loadComponent: () =>
          import('./features/settings/settings').then((m) => m.Settings),
      },
      // Note : La redirection path: '' -> 'dashboard' a été retirée d'ici pour laisser place au site vitrine
    ],
  },

  // 6. Redirection si la page n'existe pas (vers le site vitrine)
  { path: '**', redirectTo: '' },
];
