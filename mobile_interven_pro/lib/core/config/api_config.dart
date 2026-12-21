class ApiConfig {
  /// Modifiable sans toucher au code :
  ///   flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1   (émulateur Android)
  ///   flutter run --dart-define=API_BASE_URL=http://192.168.1.64:8000/api/v1 (téléphone réel, même Wi-Fi)

  // DEV

  // static const String baseUrl = String.fromEnvironment(
  //   'API_BASE_URL',
  //   defaultValue: 'http://192.168.1.64:8000/api/v1',
  // );

  // static const Duration connectTimeout = Duration(seconds: 15);
  // static const Duration receiveTimeout = Duration(seconds: 20);

  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://intervenpro-api.onrender.com/api/v1',
  );

  static const Duration connectTimeout = Duration(seconds: 60);
  static const Duration receiveTimeout = Duration(seconds: 60);

  // ---------------------------------------------------------------------------
  // Auth (backend_interven_pro/api/urls.py)
  // ---------------------------------------------------------------------------
  static const String login = '/auth/login/'; // {identifiant, password}
  static const String refreshToken = '/auth/refresh/'; // {refresh}
  static const String logout = '/auth/logout/'; // {refresh} (blacklist)
  static const String me =
      '/auth/me/'; // GET profil, PATCH nom/prenom/telephone/email

  // Mot de passe oublié : 2 étapes
  //  1) POST {identifiant}                          -> envoie un code à 6 chiffres
  //  2) POST {identifiant, code, nouveau_password}  -> réinitialise
  static const String passwordForgot = '/auth/mot-de-passe/oublie/';
  static const String passwordResetConfirm =
      '/auth/mot-de-passe/reinitialiser/';

  // Utilisateur connecté : POST {ancien_password, nouveau_password}
  static const String changePassword = '/auth/mot-de-passe/changer/';

  // ---------------------------------------------------------------------------
  // Missions technicien (le backend ne renvoie que SES interventions)
  // ---------------------------------------------------------------------------
  static const String missions = '/interventions/';
  static String missionDetail(int id) => '/interventions/$id/';

  /// Étapes valides : depart | arrivee | commencer | terminer  (POST, sans corps)
  static String missionProgression(int id, String etape) =>
      '/interventions/$id/progression/$etape/';

  /// POST JSON : diagnostic, travaux_realises, observations, pieces, uuid_client, soumettre
  static String missionRapport(int id) => '/interventions/$id/rapport/';

  /// POST multipart : fichier, type (avant|apres), legende, uuid_client
  /// À appeler APRÈS la création du rapport.
  static String missionRapportPhotos(int id) =>
      '/interventions/$id/rapport/photos/';

  /// GET ?vue=jour|semaine&date=AAAA-MM-JJ
  static const String planning = '/interventions/planning/';

  // ---------------------------------------------------------------------------
  // Notifications
  // ---------------------------------------------------------------------------
  static const String notifications = '/notifications/';
  static const String unreadNotifications =
      '/notifications/non-lues/'; // {"nombre": n}
  static const String readAllNotifications =
      '/notifications/tout-lire/'; // POST
  static String notificationRead(int id) => '/notifications/$id/lire/'; // POST

  static const String appareils = '/auth/appareils/'; // POST/DELETE {token}
  // NB : '/tableau-de-bord/' est réservé au gérant et à la secrétaire (EstGestion).
  // Un technicien reçoit 403 : calculez les stats de l'accueil à partir de
  // la liste des missions ou de '/interventions/planning/'.
}

/// Étapes de progression acceptées par le backend.
class MissionEtape {
  static const String depart = 'depart'; // « Je pars »
  static const String arrivee = 'arrivee'; // « Je suis arrivé »
  static const String commencer = 'commencer'; // statut -> en_cours
  static const String terminer = 'terminer'; // exige l'intervention en cours
}
