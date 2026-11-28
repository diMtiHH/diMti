import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:universe_lab/engine.dart';
import 'package:universe_lab/session_clock_scope.dart';
import 'package:universe_lab/session_page.dart';
import 'package:universe_lab/voice_input.dart';

import 'session_page_test.dart' show TestBackend, TestRandom;
import 'voice_page_test.dart' show PageVoiceBackend, resumeApp;

void main() {
  for (final allowed in [true, false]) {
    testWidgets(
      'personal voice uses the complete confirmed draft: allowed=$allowed',
      (tester) async {
        final binding = TestWidgetsFlutterBinding.ensureInitialized();
        resumeApp(binding);
        binding.platformDispatcher.accessibilityFeaturesTestValue =
            const FakeAccessibilityFeatures(disableAnimations: true);
        addTearDown(
          binding.platformDispatcher.clearAccessibilityFeaturesTestValue,
        );
        tester.view.physicalSize = const Size(1000, 1600);
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);
        final backend = TestBackend(),
            random = TestRandom(),
            voice = PageVoiceBackend();
        addTearDown(voice.dispose);
        final inspected = <String>[];
        const question = 'Стоит ли мне нарисовать цветок карандашом?';
        await tester.pumpWidget(
          SessionClockScope(
            child: MaterialApp(
              home: SessionPage(
                personalAccess: true,
                backend: backend,
                random: random,
                voiceBackend: voice,
                inspector: (text, language) async {
                  inspected.add(text);
                  expect(language, 'ru');
                  return Reading(
                    allowed ? Outcome.held : Outcome.risk,
                    allowed ? 'personal_allowed_v1' : 'personal_risk_v1',
                  );
                },
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();
        await tester.tap(find.byKey(const ValueKey('voice-star')));
        await tester.pumpAndSettle();
        voice.transcript('Стоит ли мне');
        await tester.pumpAndSettle();
        expect(inspected, isEmpty);
        expect(random.calls, 0);
        voice.emit(
          VoiceEvent(
            id: voice.id,
            type: VoiceEventType.finished,
            text: question,
          ),
        );
        await tester.pumpAndSettle();
        await tester.tap(find.text('Продолжить'));
        await tester.pumpAndSettle();
        expect(inspected, isEmpty);
        await tester.tap(find.text('Подтверждаю'));
        await tester.pumpAndSettle();
        expect(inspected, [question]);
        expect(random.calls, allowed ? 1 : 0);
        if (allowed) {
          // pumpAndSettle has rendered the answer and acknowledged its frame.
          expect(jsonDecode(backend.value!)['phase'], 'cooldown');
          expect(find.byKey(const ValueKey('answer')), findsOneWidget);
          expect(find.text('30:00'), findsOneWidget);
          expect(backend.value, isNot(contains(question)));
        } else {
          expect(backend.writes, 0);
          expect(find.byKey(const ValueKey('answer')), findsNothing);
        }
        await tester.pumpWidget(const SizedBox());
        await tester.pump();
      },
    );
  }
}
