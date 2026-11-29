import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:universe_lab/aura_renderer.dart';
import 'package:universe_lab/aura_ui.dart';
import 'package:universe_lab/cosmic_theme.dart';
import 'package:universe_lab/engine.dart';
import 'package:universe_lab/ios_session.dart';
import 'package:universe_lab/presentation_profile.dart';
import 'package:universe_lab/session_clock_scope.dart';
import 'package:universe_lab/session_core.dart';
import 'package:universe_lab/session_page.dart';

import 'aura_test_support.dart';
import 'session_page_test.dart' show TestBackend, TestRandom;
import 'voice_page_test.dart' show PageVoiceBackend;

void main() {
  final binding = TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() async {
    await warmUpAuraShaders();
    for (final entry in {
      'Cormorant Garamond': 'CormorantGaramond-Regular',
      'Manrope': 'Manrope-Regular',
      'Literata': 'Literata-Regular',
    }.entries) {
      final font = FontLoader(entry.key)
        ..addFont(rootBundle.load('assets/fonts/${entry.value}.ttf'));
      await font.load();
    }
  });
  setUp(() {
    binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    binding.platformDispatcher.accessibilityFeaturesTestValue =
        const FakeAccessibilityFeatures(disableAnimations: true);
  });
  tearDown(binding.platformDispatcher.clearAccessibilityFeaturesTestValue);

  Future<void> show(
    WidgetTester tester,
    TestBackend backend,
    TestRandom random, {
    Size size = const Size(390, 844),
    double scale = 1,
  }) async {
    tester.view.physicalSize = size;
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    addTearDown(tester.view.resetViewInsets);
    await tester.pumpWidget(
      SessionClockScope(
        child: MaterialApp(
          theme: cosmicTheme,
          builder: (context, child) => RepaintBoundary(
            key: const ValueKey('session-visual-capture'),
            child: MediaQuery(
              data: MediaQuery.of(context)
                  .copyWith(textScaler: TextScaler.linear(scale)),
              child: child!,
            ),
          ),
          home: SessionPage(
            aura: true,
            personalAccess: true,
            nickname: 'Дмитрий',
            appearance: const PresentationProfile.defaults(),
            backend: backend,
            random: random,
            voiceBackend: PageVoiceBackend(),
            inspector: (_, __) async =>
                const Reading(Outcome.held, 'personal_form_v1'),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    await settleAuraRaster(tester);
  }

  Future<void> tap(WidgetTester tester, Finder finder) async {
    await tester.ensureVisible(finder);
    await tester.pumpAndSettle();
    await tester.tap(finder);
    await tester.pumpAndSettle();
  }

  Future<void> enter(WidgetTester tester, String question) async {
    await tap(tester, find.byKey(const ValueKey('main-form-bounds')));
    await tester.enterText(
      find.byKey(const ValueKey('question-input')),
      question,
    );
    await tester.pumpAndSettle();
  }

  for (final language in ['ru', 'en']) {
    testWidgets(
      'question journey $language remains reachable at 320px and 200%',
      (tester) async {
        final backend = TestBackend()..language = language;
        final random = TestRandom();
        await show(
          tester,
          backend,
          random,
          size: const Size(320, 568),
          scale: 2,
        );
        expect(
          find.byKey(const ValueKey('compact-universe-scroll')),
          findsOneWidget,
        );
        final question = language == 'ru'
            ? 'Стоит ли мне сегодня почитать роман у окна?'
            : 'Should I read a novel by the window today?';
        await enter(tester, question);
        await tap(
          tester,
          find.text(language == 'ru' ? 'Продолжить' : 'Continue'),
        );
        expect(find.text(question), findsOneWidget);
        expect(random.calls, 0);
        expect(backend.writes, 0);
        await tap(tester, find.byKey(const ValueKey('confirm-question')));
        final feedback = find.byKey(const ValueKey('outcome'));
        await tester.ensureVisible(feedback);
        await tester.pumpAndSettle();
        expect(feedback, findsOneWidget);
        expect(
          find.ancestor(of: feedback, matching: find.byType(AuraNotice)),
          findsOneWidget,
        );
        expect(random.calls, 0);
        expect(backend.writes, 0);
        expect(tester.takeException(), isNull);
        await tester.pumpWidget(const SizedBox());
      },
    );
  }

  testWidgets(
    'keyboard keeps the living form bounds and dismissal stays tap-only',
    (tester) async {
      await show(tester, TestBackend(), TestRandom());
      await enter(tester, 'Стоит ли мне почитать роман?');
      final form = find.byKey(const ValueKey('main-form-bounds'));
      final before = tester.getRect(form);
      tester.view.viewInsets = const FakeViewPadding(bottom: 300);
      await tester.pumpAndSettle();
      expect(tester.getRect(form), before);
      final panel = tester.getRect(
        find.byKey(const ValueKey('question-panel')),
      );
      expect(panel.bottom, lessThanOrEqualTo(544));
      expect(find.text('Скрыть клавиатуру'), findsNothing);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox());
    },
  );

  testWidgets(
    'load failure keeps recovery reachable with large text and hides private errors',
    (tester) async {
      final backend = TestBackend()..preferencesFail = true;
      await show(
        tester,
        backend,
        TestRandom(),
        size: const Size(320, 568),
        scale: 2,
      );
      final retry = find.text('Повторить загрузку');
      await tester.ensureVisible(retry);
      await tester.pumpAndSettle();
      expect(retry, findsOneWidget);
      expect(find.textContaining('Private error'), findsNothing);
      backend.preferencesFail = false;
      await tap(tester, retry);
      expect(find.byKey(const ValueKey('main-greeting')), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox());
    },
  );

  testWidgets(
    'pause confirmation scrolls at 200 percent and cancel preserves the deadline',
    (tester) async {
      final backend = TestBackend(), random = TestRandom();
      final session = QuestionSession(
        store: backend,
        clock: BackendClock(backend),
        random: random,
        validateQuestion: (_, __) async => Admission.allowed,
      );
      await session.initialize();
      session.edit('Стоит ли мне почитать роман?');
      await session.confirm(session.review()!);
      await session.acknowledgeShown();
      final stored = backend.value, draws = random.calls;
      await show(tester, backend, random, size: const Size(320, 568), scale: 2);
      await tap(tester, find.byKey(const ValueKey('reset-personal-limit')));
      expect(find.byType(AlertDialog), findsOneWidget);
      await tap(tester, find.text('Отмена'));
      expect(backend.value, stored);
      expect(random.calls, draws);
      expect(find.byType(AlertDialog), findsNothing);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox());
    },
  );

  if (const bool.fromEnvironment('CAPTURE_SESSION_120')) {
    testWidgets('capture the actual question journey', (tester) async {
      Future<void> capture(String name) async {
        await settleAuraRaster(tester);
        final boundary = tester.renderObject<RenderRepaintBoundary>(
          find.byKey(const ValueKey('session-visual-capture')),
        );
        await tester.runAsync(() async {
          final image = await boundary
              .toImage(pixelRatio: 2)
              .timeout(const Duration(seconds: 15));
          try {
            final png = await image
                .toByteData(format: ui.ImageByteFormat.png)
                .timeout(const Duration(seconds: 15));
            final file = File('build/visual-120/$name.png');
            await file.parent.create(recursive: true);
            await file.writeAsBytes(png!.buffer.asUint8List());
          } finally {
            image.dispose();
          }
        });
      }

      await show(tester, TestBackend(), TestRandom());
      await capture('home');
      await enter(tester, 'Стоит ли мне почитать роман у окна?');
      await capture('question');
      tester.view.viewInsets = const FakeViewPadding(bottom: 300);
      await tester.pumpAndSettle();
      await capture('question-keyboard');
      tester.view.resetViewInsets();
      await tester.pumpAndSettle();
      await tap(tester, find.text('Продолжить'));
      await capture('confirmation');
      await tap(tester, find.byKey(const ValueKey('confirm-question')));
      await tester.ensureVisible(find.byKey(const ValueKey('outcome')));
      await tester.pumpAndSettle();
      await capture('question-feedback');
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox());
    });
  }
}
