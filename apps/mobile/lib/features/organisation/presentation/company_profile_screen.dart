import '../../../core/widgets/stitch_widgets.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/api_error.dart';
import '../../../core/auth/permissions.dart';
import '../../../core/forms/spec_form_screen.dart';
import '../../../core/providers.dart';
import '../../auth/state/auth_controller.dart';
import '../domain/company_profile_form.dart';
import '../../../core/widgets/ui.dart';

typedef Rec = Map<String, dynamic>;

/// Mirrors `apps/web/src/app/app/company/page.tsx` — the whole company profile (basic info,
/// contact, address, localisation, working days, business hours, branding, metadata), viewable by
/// everyone and editable with `SETTINGS.COMPANY.MANAGE`. The patch carries the profile `version`
/// as `If-Match`.
class CompanyProfileScreen extends ConsumerStatefulWidget {
  const CompanyProfileScreen({super.key});

  @override
  ConsumerState<CompanyProfileScreen> createState() => _CompanyProfileScreenState();
}

class _CompanyProfileScreenState extends ConsumerState<CompanyProfileScreen> {
  bool _loading = true;
  Rec? _profile;
  ApiError? _error;

  ApiClient get _client => ref.read(apiClientProvider);

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final p = await _client.get<Rec>('/companies/current', parse: (d) => d as Rec);
      if (mounted) setState(() => _profile = p);
    } catch (e) {
      if (mounted) setState(() => _error = e is ApiError ? e : ApiError(status: 0, code: 'UNKNOWN_ERROR', message: 'Something went wrong.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _edit() async {
    final profile = _profile!;
    final form = profileToForm(profile);
    final logo = form['logo_url'];
    final saved = await openSpecForm(
      context,
      title: 'Edit company profile',
      spec: companyProfileSpec(currencyLocked: profile['status'] != 'TRIAL', logoUploaded: isUploadedLogo(logo)),
      initial: form,
      onSubmit: (payload, changed) async {
        final patch = buildProfilePatch(isUploadedLogo(logo) ? {...payload, 'logo_url': logo} : payload, changed);
        if (patch.isEmpty) return;
        await _client.patch<Object?>('/companies/current', body: patch, ifMatch: '${profile['version']}', parse: (_) => null);
      },
    );
    if (saved && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Company profile saved.')));
      _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    final canEdit = (ref.watch(authControllerProvider).user?.permissions ?? const <String>[]).contains(orgCompanyManage);
    return Scaffold(
      appBar: AppBar(title: const Text('Company'), actions: [
        if (canEdit && !_loading && _error == null) IconButton(tooltip: 'Edit', icon: const Icon(Icons.edit_outlined), onPressed: _edit),
      ]),
      body: _loading
          ? const ListSkeleton()
          : _error != null
              ? StateMessage(icon: Icons.error_outline_rounded, tone: Tone.danger, title: "Couldn't load the company profile", message: _error!.status == 403 ? 'You do not have permission to view the company profile.' : describeApiError(_error!), actionLabel: 'Try again', onAction: _load)
              : RefreshIndicator(onRefresh: _load, child: _view(_profile!)),
    );
  }

  /// The company's sign-in code, shown only to a caller who may manage the company (the API
  /// refuses everyone else, so this is a second guard, not the boundary). Null or blank: no card.
  String? _code(Rec p) {
    final canView = (ref.read(authControllerProvider).user?.permissions ?? const <String>[]).contains(orgCompanyManage);
    final raw = p['login_code'];
    if (!canView || raw is! String || raw.trim().isEmpty) return null;
    return raw.trim();
  }

  Widget _view(Rec p) {
    final f = profileToForm(p);
    String? s(String key) => (f[key] == null || '${f[key]}'.isEmpty) ? null : '${f[key]}';
    final days = [for (final d in weekDays) if (f['wd_$d'] == true) weekDayLabels[d]!].join(', ');
    final hours = s('bh_start') != null && s('bh_end') != null ? '${s('bh_start')} – ${s('bh_end')}' : null;
    final month = f['fiscal_start_month'] is int ? monthNames[(f['fiscal_start_month'] as int) - 1] : null;
    final name = s('name') ?? 'Company';
    return ListView(padding: const EdgeInsets.all(16), children: [
      Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: Sp.border)),
        child: Row(children: [
          InitialsAvatar(name: name, size: 56),
          const SizedBox(width: 14),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(name, style: const TextStyle(color: Sp.ink, fontWeight: FontWeight.w700, fontSize: 16)),
              if (s('legal_name') != null) Text(s('legal_name')!, style: const TextStyle(color: Sp.slate500, fontSize: 12.5)),
              if (p['status'] != null) Padding(padding: const EdgeInsets.only(top: 8), child: StatusChip.status('${p['status']}')),
            ]),
          ),
        ]),
      ),
      if (_code(p) case final code?) _CompanyCodeCard(code: code),
      _Section('Basic information', [
        _Field('Company name', s('name')),
        _Field('Legal name', s('legal_name')),
        _Field('Registration number', s('registration_number')),
        _Field('Industry', s('industry_code')),
        _Field('Company size', s('company_size')),
        _Field('Country', s('country_code')),
        _Field('Currency', s('currency')),
        _Field('Timezone', s('timezone')),
      ]),
      _Section('Contact information', [_Field('Email', s('contact_email')), _Field('Phone', s('contact_phone')), _Field('Website', s('contact_website'))]),
      _Section('Address', [
        _Field('Line 1', s('address_line1')),
        _Field('Line 2', s('address_line2')),
        _Field('City', s('address_city')),
        _Field('State', s('address_state')),
        _Field('Postal code', s('address_postal_code')),
        _Field('Country code', s('address_country_code')),
      ]),
      _Section('Localization', [_Field('Language', s('locale_language_code')), _Field('Date format', s('locale_date_format')), _Field('Fiscal year start', month)]),
      _Section('Working schedule', [_Field('Working days', days.isEmpty ? null : days)]),
      _Section('Business hours', [_Field('Hours', hours)]),
      _Section('Branding', [isUploadedLogo(f['logo_url']) ? const _Field('Logo', 'Uploaded') : _Field('Logo URL', s('logo_url')), _Field('Primary color', s('primary_color'))]),
      _Section('Company metadata', [
        _Field('Status', p['status'] as String?),
        _Field('Version', '${p['version']}'),
        _Field('Subdomain', p['subdomain'] as String?),
        _Field('Onboarded at', p['onboarded_at'] as String?),
        _Field('Trial ends at', p['trial_ends_at'] as String?),
      ]),
    ]);
  }
}

/// The code employees type with their employee ID to sign in (web `CompanyCodeCard`). It is an
/// identifier, not a secret, so it is shown in full. Read-only: it is never part of a profile patch.
class _CompanyCodeCard extends StatelessWidget {
  const _CompanyCodeCard({required this.code});
  final String code;

  Future<void> _copy(BuildContext context) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await Clipboard.setData(ClipboardData(text: code));
      messenger.showSnackBar(const SnackBar(content: Text('Company code copied')));
    } catch (_) {
      messenger.showSnackBar(const SnackBar(content: Text('Could not copy. Select the code and copy it by hand.')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      key: const ValueKey('company_code_card'),
      margin: const EdgeInsets.only(top: 12, bottom: 4),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: scheme.primaryContainer.withValues(alpha: 0.45), borderRadius: BorderRadius.circular(14), border: Border.all(color: scheme.primary.withValues(alpha: 0.3))),
      child: Row(children: [
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('Company code', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: scheme.onSurfaceVariant)),
            const SizedBox(height: 2),
            SelectableText(code, key: const ValueKey('company_code_value'), style: const TextStyle(fontFamily: 'monospace', fontSize: 20, fontWeight: FontWeight.w700)),
            const SizedBox(height: 4),
            Text('Employees who sign in with their employee ID type this code the first time. People who sign in with an email do not need it.', style: TextStyle(fontSize: 12, color: scheme.onSurfaceVariant)),
          ]),
        ),
        const SizedBox(width: 8),
        IconButton(key: const ValueKey('company_code_copy'), tooltip: 'Copy company code', icon: const Icon(Icons.copy_rounded), onPressed: () => _copy(context)),
      ]),
    );
  }
}

class _Field {
  const _Field(this.label, this.value);
  final String label;
  final String? value;
}

class _Section extends StatelessWidget {
  const _Section(this.title, this.fields);
  final String title;
  final List<_Field> fields;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 16),
      child: Container(
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(8), border: Border.all(color: Sp.border)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: const BoxDecoration(color: Color(0xB3F8FAFC), border: Border(bottom: BorderSide(color: Sp.border))),
            child: Text(title.toUpperCase(), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, letterSpacing: 0.6, color: Color(0xFF334155))),
          ),
          for (var i = 0; i < fields.length; i++) ...[
            if (i > 0) const Divider(height: 1, color: Sp.divider),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Expanded(flex: 2, child: Text(fields[i].label, style: const TextStyle(fontSize: 14, color: Sp.slate500))),
                const SizedBox(width: 16),
                Expanded(flex: 3, child: Text(fields[i].value ?? 'Not configured', textAlign: TextAlign.right, style: TextStyle(fontSize: 14, fontWeight: FontWeight.w500, color: fields[i].value == null ? Sp.slate400 : Sp.ink))),
              ]),
            ),
          ],
        ]),
      ),
    );
  }
}
