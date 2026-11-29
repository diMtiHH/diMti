import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:universe_lab/engine.dart';
import 'package:universe_lab/question_check_hint.dart';
import 'package:universe_lab/session_clock_scope.dart';
import 'package:universe_lab/session_page.dart';

import 'session_page_test.dart' show TestBackend, TestRandom;
import 'voice_page_test.dart' show pauseApp, resumeApp;

void main() {
  final binding = TestWidgetsFlutterBinding.ensureInitialized();
  setUp(() {
    resumeApp(binding);
    binding.platformDispatcher.accessibilityFeaturesTestValue =
        const FakeAccessibilityFeatures(disableAnimations: true);
  });
  tearDown(binding.platformDispatcher.clearAccessibilityFeaturesTestValue);

  Future<void> show(
    WidgetTester tester,
    Future<Reading> Function(String, String) inspect,
    TestBackend store,
    TestRandom random,
  ) async {
    tester.view.physicalSize = const Size(1000, 1600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(
      SessionClockScope(
        child: MaterialApp(
          home: SessionPage(
            personalAccess: true,
            backend: store,
            random: random,
            inspector: inspect,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> ask(WidgetTester tester) async {
    await tester.enterText(
      find.byType(TextField),
      'Стоит ли мне почитать роман?',
    );
    await tester.pumpAndSettle();
    await tester.tap(find.text('Продолжить'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Подтверждаю'));
    await tester.pump();
  }

  for (final entry in {
    'personal_form_v1': QuestionCheckHint.form,
    'unsupported_language': QuestionCheckHint.language,
    'unsupported_characters': QuestionCheckHint.characters,
    'input_too_long': QuestionCheckHint.length,
  }.entries) {
    testWidgets('specific guidance for ${entry.key} cannot choose an answer', (
      tester,
    ) async {
      final store = TestBackend(), random = TestRandom();
      await show(
        tester,
        (_, __) async => Reading(
          entry.key == 'input_too_long' ? Outcome.error : Outcome.held,
          entry.key,
        ),
        store,
        random,
      );
      await ask(tester);
      await tester.pumpAndSettle();
      expect(
        find.text(questionCheckMessage(entry.value, 'ru')),
        findsOneWidget,
      );
      expect(random.calls, 0);
      expect(store.writes, 0);
      expect(find.byKey(const ValueKey('reload-question-check')), findsNothing);
      await tester.pumpWidget(const SizedBox());
    });
  }
  test('model messages and risk cannot become free-form UI guidance', () {
    expect(
      questionCheckHint(const Reading(Outcome.held, 'private model payload')),
      isNull,
    );
    expect(
      questionCheckHint(const Reading(Outcome.risk, 'personal_form_v1')),
      isNull,
    );
  });
  testWidgets(
    'late feedback is discarded after background and a fresh question',
    (tester) async {
      final pending = Completer<Reading>();
      var calls = 0;
      final store = TestBackend(), random = TestRandom();
      await show(
        tester,
        (_, __) async => ++calls == 1
            ? pending.future
            : const Reading(Outcome.held, 'personal_uncertain_v1'),
        store,
        random,
      );
      await ask(tester);
      pauseApp(binding);
      await tester.pump();
      resumeApp(binding);
      pending.complete(const Reading(Outcome.held, 'unsupported_language'));
      await tester.pumpAndSettle();
      await ask(tester);
      await tester.pumpAndSettle();
      expect(
        find.text(questionCheckMessage(QuestionCheckHint.language, 'ru')),
        findsNothing,
      );
      expect(
        find.textContaining('Не удалось уверенно проверить'),
        findsOneWidget,
      );
      expect(random.calls, 0);
      expect(store.writes, 0);
      await tester.pumpWidget(const SizedBox());
    },
  );
}
