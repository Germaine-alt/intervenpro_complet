import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../models/mission_model.dart';
import '../providers/mission_provider.dart';
import '../widgets/mission_card.dart';
import 'mission_detail_screen.dart';

class MissionListScreen extends ConsumerStatefulWidget {
  final int initialTabIndex;

  const MissionListScreen({super.key, this.initialTabIndex = 0});

  @override
  ConsumerState<MissionListScreen> createState() => _MissionListScreenState();
}

class _MissionListScreenState extends ConsumerState<MissionListScreen>
    with SingleTickerProviderStateMixin {
  late TabController _tabController;
  final _searchController = TextEditingController();
  String _searchQuery = '';
  String _selectedStatusFilter =
      'tous'; // tous, urgent, planifiee, en_route, en_cours

  @override
  void initState() {
    super.initState();
    _tabController = TabController(
      length: 3,
      vsync: this,
      initialIndex: widget.initialTabIndex,
    );
  }

  @override
  void dispose() {
    _tabController.dispose();
    _searchController.dispose();
    super.dispose();
  }

  List<MissionModel> _applyFilters(List<MissionModel> source) {
    return source.where((m) {
      // Filtre par statut / priorité
      if (_selectedStatusFilter == 'urgent' && !m.isUrgent) return false;
      if (_selectedStatusFilter != 'tous' &&
          _selectedStatusFilter != 'urgent' &&
          m.status.toLowerCase() != _selectedStatusFilter) {
        return false;
      }

      // Filtre par recherche texte
      if (_searchQuery.trim().isNotEmpty) {
        final q = _searchQuery.toLowerCase();
        return m.title.toLowerCase().contains(q) ||
            m.client.name.toLowerCase().contains(q) ||
            m.client.address.toLowerCase().contains(q) ||
            m.reference.toLowerCase().contains(q);
      }
      return true;
    }).toList();
  }

  void _openStatusFilterSheet() {
    showModalBottomSheet(
      context: context,
      backgroundColor: AppColors.cardWhite,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        final options = <Map<String, String>>[
          {'key': 'tous', 'label': 'Tous les statuts'},
          {'key': 'urgent', 'label': 'Urgentes uniquement'},
          {'key': 'planifiee', 'label': 'Planifiée'},
          {'key': 'en_route', 'label': 'En route'},
          {'key': 'en_cours', 'label': 'En cours'},
        ];

        return Padding(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: AppColors.borderLight,
                    borderRadius: BorderRadius.circular(4),
                  ),
                ),
              ),
              const SizedBox(height: 16),
              const Text(
                'Filtrer par statut',
                style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w800,
                  color: AppColors.textPrimary,
                ),
              ),
              const SizedBox(height: 12),
              ...options.map((opt) {
                final isSelected = _selectedStatusFilter == opt['key'];
                return ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(
                    opt['label']!,
                    style: TextStyle(
                      fontWeight: isSelected
                          ? FontWeight.w700
                          : FontWeight.w500,
                      color: isSelected
                          ? AppColors.primaryBlue
                          : AppColors.textPrimary,
                    ),
                  ),
                  trailing: isSelected
                      ? const Icon(
                          Icons.check_rounded,
                          color: AppColors.primaryBlue,
                        )
                      : null,
                  onTap: () {
                    setState(() => _selectedStatusFilter = opt['key']!);
                    Navigator.pop(ctx);
                  },
                );
              }),
            ],
          ),
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(missionsProvider);

    final todayList = _applyFilters(state.todayMissions);
    final upcomingList = _applyFilters(state.upcomingMissions);
    final completedList = _applyFilters(state.completedMissions);

    return Scaffold(
      backgroundColor: AppColors.scaffoldBg,
      appBar: AppBar(
        title: const Text('Mes missions'),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: InkWell(
              onTap: _openStatusFilterSheet,
              borderRadius: BorderRadius.circular(12),
              child: Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(
                  color: _selectedStatusFilter != 'tous'
                      ? AppColors.lightBlueBg
                      : AppColors.cardWhite,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: _selectedStatusFilter != 'tous'
                        ? AppColors.primaryBlue
                        : AppColors.borderLight,
                    width: 1.2,
                  ),
                ),
                child: Icon(
                  Icons.filter_list_rounded,
                  size: 20,
                  color: _selectedStatusFilter != 'tous'
                      ? AppColors.primaryBlue
                      : AppColors.textPrimary,
                ),
              ),
            ),
          ),
        ],
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(112),
          child: Container(
            color: AppColors.cardWhite,
            padding: const EdgeInsets.fromLTRB(20, 6, 20, 0),
            child: Column(
              children: [
                // Champ de recherche (Maquette)
                TextField(
                  controller: _searchController,
                  onChanged: (val) => setState(() => _searchQuery = val),
                  decoration: InputDecoration(
                    hintText: 'Rechercher un client, une adresse...',
                    prefixIcon: const Icon(
                      Icons.search,
                      color: AppColors.textMuted,
                    ),
                    suffixIcon: _searchQuery.isNotEmpty
                        ? IconButton(
                            icon: const Icon(Icons.close, size: 18),
                            onPressed: () {
                              _searchController.clear();
                              setState(() => _searchQuery = '');
                            },
                          )
                        : null,
                    contentPadding: const EdgeInsets.symmetric(vertical: 12),
                  ),
                ),
                const SizedBox(height: 8),

                // 3 Onglets (Aujourd'hui / À venir / Terminées)
                TabBar(
                  controller: _tabController,
                  labelColor: AppColors.primaryBlue,
                  unselectedLabelColor: AppColors.textMuted,
                  indicatorColor: AppColors.primaryBlue,
                  indicatorWeight: 2.5,
                  dividerColor: AppColors.borderLight,
                  labelStyle: const TextStyle(
                    fontWeight: FontWeight.w700,
                    fontSize: 14,
                  ),
                  unselectedLabelStyle: const TextStyle(
                    fontWeight: FontWeight.w500,
                    fontSize: 14,
                  ),
                  tabs: const [
                    Tab(text: "Aujourd'hui"),
                    Tab(text: 'À venir'),
                    Tab(text: 'Terminées'),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
      body: state.isLoading
          ? const Center(child: CircularProgressIndicator())
          : TabBarView(
              controller: _tabController,
              children: [
                _buildTabContent(
                  items: todayList,
                  countLabel:
                      "${todayList.length} mission${todayList.length > 1 ? 's' : ''} aujourd'hui",
                  emptyText: "Aucune mission prévue aujourd'hui",
                ),
                _buildTabContent(
                  items: upcomingList,
                  countLabel:
                      "${upcomingList.length} mission${upcomingList.length > 1 ? 's' : ''} à venir",
                  emptyText: 'Aucune mission à venir',
                ),
                _buildTabContent(
                  items: completedList,
                  countLabel:
                      "${completedList.length} mission${completedList.length > 1 ? 's' : ''} terminée${completedList.length > 1 ? 's' : ''}",
                  emptyText: 'Aucune mission terminée',
                ),
              ],
            ),
    );
  }

  Widget _buildTabContent({
    required List<MissionModel> items,
    required String countLabel,
    required String emptyText,
  }) {
    return RefreshIndicator(
      onRefresh: () => ref.read(missionsProvider.notifier).loadMissions(),
      child: ListView(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
        children: [
          // Ligne compteur à gauche + bouton filtre "Statut" à droite (Maquette)
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                countLabel,
                style: const TextStyle(
                  fontSize: 13,
                  color: AppColors.textSecondary,
                  fontWeight: FontWeight.w500,
                ),
              ),
              InkWell(
                onTap: _openStatusFilterSheet,
                borderRadius: BorderRadius.circular(8),
                child: Padding(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 6,
                    vertical: 4,
                  ),
                  child: Row(
                    children: [
                      const Icon(
                        Icons.filter_list_rounded,
                        size: 16,
                        color: AppColors.primaryBlue,
                      ),
                      const SizedBox(width: 4),
                      Text(
                        _selectedStatusFilter == 'tous' ? 'Statut' : 'Statut •',
                        style: const TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: AppColors.primaryBlue,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (items.isEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 64),
              child: Column(
                children: [
                  const Icon(
                    Icons.assignment_outlined,
                    size: 48,
                    color: AppColors.textMuted,
                  ),
                  const SizedBox(height: 12),
                  Text(
                    emptyText,
                    style: const TextStyle(
                      color: AppColors.textSecondary,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
            )
          else
            ...items.map(
              (mission) => Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: MissionCard(
                  mission: mission,
                  onTap: () {
                    Navigator.of(context).push(
                      MaterialPageRoute(
                        builder: (_) =>
                            MissionDetailScreen(missionId: mission.id),
                      ),
                    );
                  },
                ),
              ),
            ),
        ],
      ),
    );
  }
}
