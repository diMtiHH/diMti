import 'dart:async';
import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:universe_lab/app_shell.dart';
import 'package:universe_lab/engine.dart';
import 'package:universe_lab/ios_session.dart';
import 'package:universe_lab/presentation_profile.dart';
import 'package:universe_lab/session_clock_scope.dart';
import 'package:universe_lab/session_page.dart';
import 'package:universe_lab/voice_input.dart';

import 'aura_shell_test.dart' show ShellFixture;
import 'session_page_test.dart' show TestBackend, TestRandom;
import 'voice_page_test.dart' show PageVoiceBackend, pauseApp, resumeApp;

class PermissionBackend extends TestBackend {
  NotificationPermission permission = NotificationPermission.denied;
  Completer<SessionPreferences>? initialRead;
  int reads = 0;
  @override
  Future<SessionPreferences> preferences() async {
    ++reads;
    if (reads == 1 && initialRead != null) return initialRead!.future;
    await super.preferences();
    return SessionPreferences(
      language,
      enabled,
      englishNotifications: true,
      notificationPermission: permission,
    );
  }
}

void main() {
  final binding = TestWidgetsFlutterBinding.ensureInitialized();
  setUp(() {
    resumeApp(binding);
    binding.platformDispatcher.accessibilityFeaturesTestValue =
        const FakeAccessibilityFeatures(disableAnimations: true);
  });
  tearDown(() {
    binding.platformDispatcher.clearAccessibilityFeaturesTestValue();
    binding.defaultBinaryMessenger.setMockMethodCallHandler(
      IosSessionBackend.channel,
      null,
    );
  });

  Future<void> frames(WidgetTester tester) async {
    for (var i = 0; i < 20; i++) {
      await tester.pump(const Duration(milliseconds: 25));
    }
  }

  Future<void> show(WidgetTester tester, Widget page) async {
    tester.view.physicalSize = const Size(1000, 1600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(SessionClockScope(child: MaterialApp(home: page)));
    await frames(tester);
  }

  Future<void> click(WidgetTester tester, Finder finder) async {
    await tester.ensureVisible(finder);
    await tester.tap(finder);
    await frames(tester);
  }

  Future<void> showSettings(WidgetTester tester, TestBackend backend) async {
    final fixture = ShellFixture(backend: backend);
    final controller = PresentationController(fixture.presentation);
    await controller.load();
    addTearDown(controller.dispose);
    addTearDown(fixture.voice.dispose);
    await show(
      tester,
      PresentationSettings(
        controller: controller,
        backend: backend,
        language: 'ru',
        onLanguage: backend.setLanguage,
      ),
    );
    await click(tester, find.text('Напоминания'));
  }

  test(
    'native notification permission maps known, future and legacy values',
    () async {
      for (final raw in [
        null,
        'future',
        'denied',
        'allowed',
        'notDetermined',
      ]) {
        binding.defaultBinaryMessenger.setMockMethodCallHandler(
          IosSessionBackend.channel,
          (call) async => {
            'language': 'ru',
            'notifications': false,
            'notificationPermission': raw,
          },
        );
        final prefs = await const IosSessionBackend().preferences();
        expect(prefs.notificationPermission, switch (raw) {
          'denied' => NotificationPermission.denied,
          'allowed' => NotificationPermission.allowed,
          'notDetermined' => NotificationPermission.notDetermined,
          _ => NotificationPermission.unknown,
        });
      }
    },
  );

  test('settings shortcut sends no URL and handles OS failure', () async {
    binding.defaultBinaryMessenger.setMockMethodCallHandler(
      IosSessionBackend.channel,
      (call) async {
        expect(call.method, 'openSettings');
        expect(call.arguments, {'scope': 'real'});
        return true;
      },
    );
    expect(await openIosAppSettings(), isTrue);
    binding.defaultBinaryMessenger.setMockMethodCallHandler(
      IosSessionBackend.channel,
      (_) async => throw PlatformException(code: 'unavailable'),
    );
    expect(await openIosAppSettings(), isFalse);
  });

  for (final question in ['а' * 601, '😀' * 601, 'a' * 9000]) {
    testWidgets(
      'long input (${question.length} UTF16 units) stays whole and cannot be submitted',
      (tester) async {
        final backend = TestBackend(), random = TestRandom();
        var inspections = 0;
        await show(
          tester,
          SessionPage(
            personalAccess: true,
            backend: backend,
            random: random,
            inspector: (_, __) async {
              inspections++;
              return const Reading(Outcome.held, 'personal_allowed_v1');
            },
          ),
        );
        await tester.enterText(find.byType(TextField), question);
        await frames(tester);
        expect(
          tester.widget<TextField>(find.byType(TextField)).controller!.text,
          question,
        );
        expect(
          find.byKey(const ValueKey('question-length-warning')),
          findsOneWidget,
        );
        expect(
          tester
              .widget<FilledButton>(
                find.widgetWithText(FilledButton, 'Продолжить'),
              )
              .onPressed,
          isNull,
        );
        expect(inspections, 0);
        expect(random.calls, 0);
        expect(backend.writes, 0);
        // Exactly 600 Unicode characters can proceed to explicit confirmation.
        await tester.enterText(find.byType(TextField), 'а' * 600);
        await frames(tester);
        expect(
          find.byKey(const ValueKey('question-length-warning')),
          findsNothing,
        );
        await click(tester, find.text('Продолжить'));
        expect(find.text('Подтверждаю'), findsOneWidget);
        expect(inspections, 0);
        await tester.pumpWidget(const SizedBox());
      },
    );
  }

  testWidgets('long voice draft requires editing before any check', (
    tester,
  ) async {
    final voice = PageVoiceBackend(), random = TestRandom();
    addTearDown(voice.dispose);
    await show(
      tester,
      SessionPage(
        personalAccess: true,
        backend: TestBackend(),
        random: random,
        voiceBackend: voice,
        inspector: (_, __) async => throw StateError('Must not check a prefix'),
      ),
    );
    await click(tester, find.byKey(const ValueKey('voice-star')));
    final question = 'Should I read a novel? ${'word ' * 130}';
    voice.emit(
      VoiceEvent(id: voice.id, type: VoiceEventType.finished, text: question),
    );
    await frames(tester);
    expect(
      tester.widget<TextField>(find.byType(TextField)).controller!.text,
      question,
    );
    expect(
      find.byKey(const ValueKey('question-length-warning')),
      findsOneWidget,
    );
    expect(
      tester
          .widget<FilledButton>(find.widgetWithText(FilledButton, 'Продолжить'))
          .onPressed,
      isNull,
    );
    expect(random.calls, 0);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets(
    'failed check reloads without choosing an answer or clearing a pause',
    (tester) async {
      final backend = TestBackend(), random = TestRandom();
      var failed = true, inspections = 0;
      await show(
        tester,
        SessionPage(
          personalAccess: true,
          backend: backend,
          random: random,
          inspector: (_, __) async {
            inspections++;
            return failed
                ? const Reading(Outcome.error, 'unavailable')
                : const Reading(Outcome.held, 'personal_allowed_v1');
          },
        ),
      );
      Future<void> ask() async {
        await tester.enterText(
          find.byType(TextField),
          'Стоит ли мне почитать роман?',
        );
        await frames(tester);
        await click(tester, find.text('Продолжить'));
        await click(tester, find.text('Подтверждаю'));
      }

      await ask();
      expect(random.calls, 0);
      expect(backend.writes, 0);
      expect(
        find.byKey(const ValueKey('reload-question-check')),
        findsOneWidget,
      );
      failed = false;
      await click(tester, find.byKey(const ValueKey('reload-question-check')));
      expect(inspections, 1);
      expect(random.calls, 0);
      expect(
        tester.widget<TextField>(find.byType(TextField)).controller!.text,
        isEmpty,
      );
      await ask();
      expect(random.calls, 1);
      expect(jsonDecode(backend.value!)['phase'], 'cooldown');
      expect(find.byKey(const ValueKey('reload-question-check')), findsNothing);
      await tester.pumpWidget(const SizedBox());
    },
  );

  testWidgets(
    'microphone denial opens settings only on tap, never restarts capture on resume',
    (tester) async {
      final voice = PageVoiceBackend()
        ..startFailure = PlatformException(code: 'permissionDenied');
      addTearDown(voice.dispose);
      var opened = 0;
      binding.defaultBinaryMessenger.setMockMethodCallHandler(
        IosSessionBackend.channel,
        (_) async {
          opened++;
          return true;
        },
      );
      await show(
        tester,
        SessionPage(
          personalAccess: true,
          backend: TestBackend(),
          voiceBackend: voice,
          inspector: (_, __) async => const Reading(Outcome.held, 'fixture'),
        ),
      );
      await click(tester, find.byKey(const ValueKey('voice-star')));
      expect(opened, 0);
      await click(tester, find.byKey(const ValueKey('open-voice-settings')));
      expect(opened, 1);
      pauseApp(binding);
      await frames(tester);
      resumeApp(binding);
      await frames(tester);
      expect(voice.starts, hasLength(1));
      await tester.pumpWidget(const SizedBox());
    },
  );

  testWidgets('reminder preferences can recover from a failed read', (
    tester,
  ) async {
    final backend = TestBackend()..preferencesFail = true;
    await showSettings(tester, backend);
    expect(find.text('Загружаем настройки напоминаний…'), findsNothing);
    expect(
      find.byKey(const ValueKey('reload-reminder-settings')),
      findsOneWidget,
    );
    backend.preferencesFail = false;
    await click(tester, find.byKey(const ValueKey('reload-reminder-settings')));
    expect(
      find.byKey(const ValueKey('reload-reminder-settings')),
      findsNothing,
    );
    expect(find.text('Напомнить после паузы'), findsOneWidget);
    expect(backend.writes, 0);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets(
    'revoked reminders show system shortcut and refresh after returning',
    (tester) async {
      final backend = PermissionBackend()..denied = true;
      var opened = 0;
      binding.defaultBinaryMessenger.setMockMethodCallHandler(
        IosSessionBackend.channel,
        (_) async {
          opened++;
          return true;
        },
      );
      await showSettings(tester, backend);
      expect(
        find.byKey(const ValueKey('open-notification-settings')),
        findsOneWidget,
      );
      await click(
        tester,
        find.byKey(const ValueKey('open-notification-settings')),
      );
      expect(opened, 1);
      pauseApp(binding);
      await frames(tester);
      backend.permission = NotificationPermission.allowed;
      backend.enabled = true;
      resumeApp(binding);
      await frames(tester);
      expect(
        find.byKey(const ValueKey('open-notification-settings')),
        findsNothing,
      );
      expect(backend.reads, greaterThanOrEqualTo(2));
      expect(
        tester
            .widget<Semantics>(
              find.byWidgetPredicate(
                (w) =>
                    w is Semantics &&
                    (w.properties.label?.startsWith('Напомнить после паузы.') ??
                        false),
              ),
            )
            .properties
            .toggled,
        isTrue,
      );
      expect(backend.writes, 0);
      await tester.pumpWidget(const SizedBox());
    },
  );

  testWidgets(
    'a late preferences read cannot replace newer OS permission state',
    (tester) async {
      final backend = PermissionBackend()
        ..initialRead = Completer<SessionPreferences>();
      await showSettings(tester, backend);
      pauseApp(binding);
      await frames(tester);
      backend.permission = NotificationPermission.allowed;
      backend.enabled = true;
      resumeApp(binding);
      await frames(tester);
      backend.initialRead!.complete(
        const SessionPreferences(
          'ru',
          false,
          notificationPermission: NotificationPermission.denied,
        ),
      );
      await frames(tester);
      expect(
        find.byKey(const ValueKey('open-notification-settings')),
        findsNothing,
      );
      expect(
        tester
            .widget<Semantics>(
              find.byWidgetPredicate(
                (w) =>
                    w is Semantics &&
                    (w.properties.label?.startsWith('Напомнить после паузы.') ??
                        false),
              ),
            )
            .properties
            .toggled,
        isTrue,
      );
      await tester.pumpWidget(const SizedBox());
    },
  );
}
