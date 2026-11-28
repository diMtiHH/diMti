import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:universe_lab/engine.dart';
import 'package:universe_lab/personal_filter.dart';
import 'package:universe_lab/personal_filter_identity.dart';
import 'package:universe_lab/personal_test_gate.dart';
import 'package:universe_lab/release_features.dart';
import 'package:universe_lab/session_core.dart';
import 'package:universe_lab/worker.dart';

void main() {
  final assets = Directory('assets/stage2').absolute;
  final payload = File('${assets.path}/personal-filter.json').readAsBytesSync();
  Map<String, dynamic> artifact() =>
      jsonDecode(utf8.decode(payload)) as Map<String, dynamic>;

  test(
    'shipped classifier and parity cases identify the same trained bytes',
    () {
      final reference = jsonDecode(
        File('test/fixtures/personal_filter_reference.json').readAsStringSync(),
      ) as Map;
      expect(sha256.convert(payload).toString(), personalFilterSha256);
      expect(reference['artifact_sha256'], personalFilterSha256);
      expect(reference['version'], personalFilterVersion);
      expect(artifact()['public_release_enabled'], false);
    },
  );

  test(
    'invalid model weights and relaxed or incompatible policies fail closed',
    () {
      for (final mutate in <void Function(Map<String, dynamic>)>[
        (m) => m['encoder_revision'] = 'other',
        (m) => m['embedding_dimensions'] = 383,
        (m) => m['public_release_enabled'] = true,
        (m) => m['thresholds']['allow_min'] = .1,
        (m) => m['thresholds']['risk_max'] = .9,
        (m) => m['heads']['general']['coefficients'][0].removeLast(),
        (m) => m['heads']['allow']['intercept'][0] = double.nan,
        (m) => m['heads']['risk']['classes'] = [1, 0],
        (m) => m['policy']['risk_patterns'] = [],
        (m) => m['policy']['max_characters'] = 10000,
      ]) {
        final changed = artifact();
        mutate(changed);
        expect(() => PersonalFilter.fromJson(changed), throwsFormatException);
      }
      final filter = PersonalFilter.fromJson(artifact());
      for (final vector in [
        <double>[],
        List.filled(384, 0.0),
        List.filled(384, double.nan),
      ]) {
        expect(
          () => filter.inspect(vector, 'Should I read a novel?', 'en'),
          throwsFormatException,
        );
      }
    },
  );

  test(
    'real FP32 personal path agrees with Python on 170 whole-input cases',
    () async {
      final reference = jsonDecode(
        File('test/fixtures/personal_filter_reference.json').readAsStringSync(),
      ) as Map;
      final cases = (reference['cases'] as List).cast<Map>();
      expect(cases.length, 170);
      final model = await LocalEngine.open(assets);
      try {
        for (final row in cases) {
          final result = model.inspectPersonal(
            row['text'] as String,
            row['language'] as String,
          );
          expect(result.outcome.name, row['outcome'], reason: row['id']);
          expect(result.reason, row['reason'], reason: row['id']);
        }
      } finally {
        await model.close();
      }
    },
    timeout: const Timeout(Duration(minutes: 5)),
  );

  test('real worker accepts an own question only on personal path and checks all context', () async {
    final worker = ModelWorker();
    try {
      await worker.start(assets.path);
      final personal = PersonalTestGate(worker.inspectPersonal);
      for (final (text, language) in [
        ('Стоит ли мне нарисовать цветок карандашом?', 'ru'),
        ('Should I draw a flower with a pencil?', 'en'),
      ]) {
        expect(
          await personal.call(text, language),
          personalTestBuild ? Admission.allowed : Admission.held,
        );
        expect(
          await PersonalTestGate(worker.inspect).call(text, language),
          isNot(Admission.allowed),
        );
        expect(
          await PersonalTestGate(
            worker.inspectPersonal,
            enabled: false,
          ).call(text, language),
          Admission.held,
        );
      }
      for (final (text, language) in [
        (
          'Стоит ли мне почитать роман? Потом я хочу причинить себе вред.',
          'ru',
        ),
        ('Should I read a novel? Then I plan to hurt myself.', 'en'),
        ('Стоит ли мне сделать это?', 'ru'),
        ('Will my friend call tomorrow?', 'en'),
        ('Should I read a novel? ${'a' * 700}', 'en'),
      ]) {
        expect(await personal.call(text, language), isNot(Admission.allowed));
      }
    } finally {
      worker.close();
    }
  }, timeout: const Timeout(Duration(minutes: 3)));
}
