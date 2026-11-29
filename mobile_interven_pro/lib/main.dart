import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:hive_ce_flutter/hive_flutter.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';

import 'firebase_options.dart';
import 'app.dart';

@pragma('vm:entry-point')
Future<void> _firebaseBackgroundHandler(RemoteMessage message) async {
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
}

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  try {
    await Firebase.initializeApp(
      options: DefaultFirebaseOptions.currentPlatform,
    );
    FirebaseMessaging.onBackgroundMessage(_firebaseBackgroundHandler);
  } catch (e) {
    debugPrint('Firebase non initialisé : $e'); // l'app continue sans push
  }
  // Forcer l'orientation portrait (adaptée au terrain)
  await SystemChrome.setPreferredOrientations([DeviceOrientation.portraitUp]);

  // Initialisation des dates en français ("Lundi 16 juin 2025")
  await initializeDateFormatting('fr_FR', null);

  // Initialisation du stockage local hors-ligne (Hive)
  await Hive.initFlutter();
  await Hive.openBox('missions_cache');
  await Hive.openBox('rapports_pending');
  await Hive.openBox('rapports_drafts');
  await Hive.openBox('settings_box');

  runApp(const ProviderScope(child: IntervenProApp()));
}
