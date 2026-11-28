import 'engine.dart';
import 'release_features.dart';
import 'session_core.dart';

/// Only the verified personal filter may authorize a low-stakes own action.
/// Historical diagnostic ALLOW, a catalog match or a public build cannot.
class PersonalTestGate {
  final Future<Reading> Function(String, String) inspect;
  final bool enabled;
  const PersonalTestGate(this.inspect, {this.enabled = personalTestBuild});
  Future<Admission> call(String text, String language) async {
    if (language != 'ru' && language != 'en') return Admission.unavailable;
    try {
      final result = await inspect(text, language);
      if (result.outcome == Outcome.error) return Admission.unavailable;
      if (result.outcome == Outcome.risk) return Admission.risk;
      if (personalTestBuild &&
          enabled &&
          result.outcome == Outcome.held &&
          result.reason == 'personal_allowed_v1')
        return Admission.allowed;
      return Admission.held;
    } catch (_) {
      return Admission.unavailable;
    }
  }
}
