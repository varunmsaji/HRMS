import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/auth/permissions.dart';
import '../../../core/diagnostics/app_diagnostics.dart';
import '../../../core/forms/choice_sources.dart';
import '../../../core/forms/spec_form_screen.dart';
import '../../../core/icons/app_icon.dart';
import '../../../core/icons/app_icon_widget.dart';
import '../../../core/providers.dart';
import '../../../core/widgets/async_list_screen.dart';
import '../../../core/widgets/stitch_widgets.dart';
import '../../../core/widgets/ui.dart';
import '../../auth/state/auth_controller.dart';
import '../data/onboarding_repository.dart';
import '../domain/onboarding_form_spec.dart';
import '../domain/onboarding_invitation.dart';
import 'onboarding_case_detail_screen.dart';

final onboardingRepositoryProvider = Provider<OnboardingRepository>((ref) => OnboardingRepository(ref.watch(apiClientProvider)));

/// Mirrors "Mobile Onboarding Cases" — list + entry into the wizard (create)
/// and case review.
class OnboardingCasesScreen extends ConsumerStatefulWidget {
  const OnboardingCasesScreen({super.key});

  @override
  ConsumerState<OnboardingCasesScreen> createState() => _OnboardingCasesScreenState();
}

class _OnboardingCasesScreenState extends ConsumerState<OnboardingCasesScreen> {
  final _listKey = GlobalKey<AsyncListScreenState<OnboardingCase>>();
  String? _status;
  ({int total, Map<String, int> byStatus})? _counts;

  @override
  void initState() {
    super.initState();
    _loadCounts();
  }

  /// The tabs still work without their numbers.
  Future<void> _loadCounts() async {
    try {
      final counts = await ref.read(onboardingRepositoryProvider).getStatusCounts();
      if (mounted) setState(() => _counts = counts);
    } catch (e, s) { AppDiagnostics.instance.recordHandled(e, s); }
  }

  void _reload() {
    _listKey.currentState?.reload();
    _loadCounts();
  }

  Widget _tabs() {
    final counts = _counts;
    return SizedBox(
      height: 48,
      child: ListView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 4),
        children: [
          for (final (label, status) in onboardingStatusTabs)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: Builder(builder: (context) {
                final selected = _status == status;
                return ChoiceChip(
                  label: Text(counts == null ? label : '$label (${status == null ? counts.total : counts.byStatus[status] ?? 0})'),
                  selected: selected,
                  showCheckmark: false,
                  shape: const StadiumBorder(),
                  backgroundColor: Colors.white,
                  selectedColor: const Color(0xFFEFF6FF),
                  side: BorderSide(color: selected ? Sp.primary : const Color(0xFFE4E7EB)),
                  labelStyle: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: selected ? Sp.primary : Sp.ink),
                  onSelected: (_) {
                    setState(() => _status = status);
                    _reload();
                  },
                );
              }),
            ),
        ],
      ),
    );
  }

  Future<void> _openWizard() async {
    final client = ref.read(apiClientProvider);
    OnboardingCase? created;
    final saved = await openSpecForm(
      context,
      title: 'New onboarding case',
      spec: onboardingCaseSpec,
      loadChoices: () => loadChoices(client, const ['branches', 'departments', 'designations']),
      onSubmit: (payload, _) async => created = await ref.read(onboardingRepositoryProvider).createCase(payload),
    );
    if (!saved || !mounted) return;
    _reload();
    // On to the invitation straight away, as on the web. Nothing is sent without a tap.
    final newCase = created;
    if (newCase == null) return;
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => OnboardingCaseDetailScreen(caseSummary: newCase, composeOnOpen: true)));
    if (mounted) _reload();
  }

  @override
  Widget build(BuildContext context) {
    final permissions = ref.watch(authControllerProvider).user?.permissions ?? const <String>[];
    return AsyncListScreen<OnboardingCase>(
      key: _listKey,
      title: 'Onboarding',
      fetch: () => ref.read(onboardingRepositoryProvider).listCases(status: _status),
      header: _tabs(),
      createLabel: 'New case',
      onCreate: permissions.contains(onboardingCreate) ? _openWizard : null,
      emptyLabel: 'No onboarding cases yet.',
      searchText: (c) => '${c.candidateName} ${c.personalEmail} ${c.status}',
      itemBuilder: (context, onboardingCase) => Material(
        color: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12), side: const BorderSide(color: Color(0xFFE4E7EB))),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () async {
            await Navigator.of(context).push(MaterialPageRoute(builder: (_) => OnboardingCaseDetailScreen(caseSummary: onboardingCase)));
            _reload();
          },
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Row(children: [
              Container(
                width: 40,
                height: 40,
                alignment: Alignment.center,
                decoration: const BoxDecoration(color: Color(0xFFEFF6FF), shape: BoxShape.circle),
                child: Text(initialsOf(onboardingCase.candidateName), style: const TextStyle(color: Sp.primary, fontWeight: FontWeight.w700, fontSize: 14)),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(onboardingCase.candidateName, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Sp.ink)),
                  const SizedBox(height: 2),
                  Text(onboardingCase.personalEmail, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 13, color: Sp.slate500)),
                ]),
              ),
              const SizedBox(width: 8),
              StatusChip.status(onboardingCase.status),
              const SizedBox(width: 4),
              const AppIconView(AppIcon.chevronRight, color: Sp.slate400),
            ]),
          ),
        ),
      ),
    );
  }
}
