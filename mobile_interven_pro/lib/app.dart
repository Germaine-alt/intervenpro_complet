import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/network/session.dart';
import 'core/sync/sync_manager.dart';
import 'shared/theme/app_theme.dart';
import 'features/auth/screens/splash_screen.dart';
import 'core/push/push_service.dart';
import 'features/auth/providers/auth_provider.dart';
import 'features/missions/providers/mission_provider.dart';
import 'features/notification/providers/notification_provider.dart';

class IntervenProApp extends ConsumerStatefulWidget {
  const IntervenProApp({super.key});

  @override
  ConsumerState<IntervenProApp> createState() => _IntervenProAppState();
}

class _IntervenProAppState extends ConsumerState<IntervenProApp>
    with WidgetsBindingObserver {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);

    // Active l'écoute réseau pour synchroniser automatiquement les rapports hors ligne
    ref.read(syncManagerProvider).startListening();
    ref.read(pushServiceProvider).ecouter();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed &&
        ref.read(authProvider).isAuthenticated) {
      ref.read(missionsProvider.notifier).refreshChanges();
      ref.read(notificationsProvider.notifier).loadNotifications();
    }
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      navigatorKey: navigatorKey,
      title: 'IntervenPro',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme,
      locale: const Locale('fr', 'FR'),
      supportedLocales: const [Locale('fr', 'FR')],
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      home: const SplashScreen(),
    );
  }
}
