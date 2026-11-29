import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:universe_lab/aura_renderer.dart';
import 'package:universe_lab/cosmic_theme.dart';
import 'package:universe_lab/narration.dart';
import 'package:universe_lab/onboarding_page.dart';
import 'package:universe_lab/presentation_profile.dart';
import 'package:universe_lab/universe_startup.dart';

import 'aura_test_support.dart' show settleAuraRaster;
import 'narration_test.dart' show TestNarrationBackend;
import 'presentation_profile_test.dart' show MemoryPresentationBackend;
import 'voice_page_test.dart' show resumeApp;

void main() {
  final binding = TestWidgetsFlutterBinding.ensureInitialized();
  const capture = bool.fromEnvironment('CAPTURE_ENTRY_120');
  const boundary = ValueKey('entry-visual-capture');
  setUpAll(() async {
    await warmUpAuraShaders();
    await NarrationTrack.load('ru');
    await NarrationTrack.load('en');
    for (final (family, file) in [
      ('Cormorant Garamond', 'CormorantGaramond-Regular'),
      ('Manrope', 'Manrope-Regular'),
      ('Literata', 'Literata-Regular'),
    ]) {
      await (FontLoader(
        family,
      )..addFont(rootBundle.load('assets/fonts/$file.ttf'))).load();
    }
  });
  setUp(() => resumeApp(binding));

  Future<void> show(
    WidgetTester tester,
    Widget child, {
    Size size = const Size(320, 568),
    double scale = 2,
    double keyboard = 0,
  }) async {
    tester.view.physicalSize = size;
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(
      MaterialApp(
        theme: cosmicTheme,
        builder: (context, child) => RepaintBoundary(
          key: boundary,
          child: MediaQuery(
            data: MediaQuery.of(context).copyWith(
              textScaler: TextScaler.linear(scale),
              disableAnimations: true,
              padding: const EdgeInsets.only(top: 44, bottom: 24),
              viewPadding: const EdgeInsets.only(top: 44, bottom: 24),
              viewInsets: EdgeInsets.only(bottom: keyboard),
            ),
            child: child!,
          ),
        ),
        home: child,
      ),
    );
    await tester.pump();
    await tester.runAsync(() async {
      await NarrationTrack.load('ru');
      await NarrationTrack.load('en');
    });
    await tester.pump(const Duration(milliseconds: 300));
    expect(tester.takeException(), isNull);
  }

  Future<void> reach(WidgetTester tester, Finder target) async {
    if (target.evaluate().isEmpty) {
      await tester.scrollUntilVisible(
        target,
        200,
        scrollable: find.byType(Scrollable).first,
      );
    }
    await tester.ensureVisible(target);
    await tester.pump();
  }

  Future<void> screenshot(WidgetTester tester, String name) async {
    if (!capture) return;
    await settleAuraRaster(tester);
    // Loading the narration text can enable the action on the preceding frame.
    // Capture the settled control colours, not its disabled-to-enabled fade.
    await tester.pump(const Duration(milliseconds: 250));
    final render = tester.renderObject<RenderRepaintBoundary>(
      find.byKey(boundary),
    );
    await tester.runAsync(() async {
      final image = await render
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

  for (final language in ['ru', 'en']) {
    testWidgets(
      'startup $language preserves full greeting at 200 percent and waits for readiness',
      (tester) async {
        var complete = 0;
        final name = language == 'ru'
            ? 'Александра Константинопольская'
            : 'Alexandra Montgomery Fitzgerald';
        await show(
          tester,
          UniverseStartup(
            language: language,
            name: name,
            ready: false,
            onComplete: () => complete++,
          ),
        );
        final title = find.byKey(const ValueKey('startup-title'));
        final text = tester.widget<Text>(title);
        expect(text.data, contains(name));
        expect(text.maxLines, isNull);
        expect(text.overflow, isNot(TextOverflow.ellipsis));
        final cover = tester.getRect(
          find.byKey(const ValueKey('startup-full-bleed')),
        );
        expect(cover, const Rect.fromLTWH(0, 0, 320, 568));
        await reach(tester, title);
        expect(tester.getRect(title).left, greaterThanOrEqualTo(24));
        expect(tester.getRect(title).right, lessThanOrEqualTo(296));
        await tester.pump(const Duration(seconds: 5));
        expect(complete, 0);
        expect(tester.binding.hasScheduledFrame, false);
        expect(tester.takeException(), isNull);
        await screenshot(tester, 'startup-$language-200');
        await tester.pumpWidget(const SizedBox());
      },
    );

    testWidgets(
      'all onboarding $language slides remain reachable at 200 percent without accepting terms',
      (tester) async {
        for (var step = 0; step < 3; step++) {
          final store = MemoryPresentationBackend()
            ..value = PresentationProfile(
              onboardingStep: step,
              audioEnabled: false,
            ).toJson();
          final controller = PresentationController(store);
          await controller.load();
          final narration = TestNarrationBackend();
          await show(
            tester,
            OnboardingPage(
              controller: controller,
              language: language,
              onLanguage: (_) async {},
              narrationBackend: narration,
            ),
            keyboard: step == 0 ? 210 : 0,
          );
          expect(find.text('${step + 1} / 3'), findsOneWidget);
          if (step == 0) {
            final helper = find.byKey(const ValueKey('onboarding-name-help'));
            await reach(tester, helper);
            expect(helper.hitTestable(), findsOneWidget);
            expect(tester.widget<Text>(helper).maxLines, isNull);
            final paragraph = tester.renderObject<RenderParagraph>(helper);
            expect(paragraph.didExceedMaxLines, false);
            expect(
              paragraph.text.toPlainText(),
              language == 'ru'
                  ? 'Необязательно · только на этом устройстве'
                  : 'Optional · only on this device',
            );
            final bounds = tester.getRect(helper);
            expect(bounds.width, greaterThan(0));
            expect(bounds.height, greaterThan(0));
            expect(bounds.left, greaterThanOrEqualTo(28));
            expect(bounds.right, lessThanOrEqualTo(292));
          }
          final label = step == 2
              ? (language == 'ru'
                    ? 'Я понимаю и принимаю'
                    : 'I understand and accept')
              : (language == 'ru' ? 'Продолжить' : 'Continue');
          await reach(tester, find.widgetWithText(FilledButton, label));
          await tester.pump(const Duration(milliseconds: 250));
          expect(
            find.widgetWithText(FilledButton, label).hitTestable(),
            findsOneWidget,
          );
          expect(
            tester
                .widget<FilledButton>(find.widgetWithText(FilledButton, label))
                .onPressed,
            isNotNull,
            reason: 'The visible primary action must be ready after loading.',
          );
          expect(
            tester.takeException(),
            isNull,
            reason: '$language step $step',
          );
          expect(controller.profile!.completed, false);
          expect(store.writes, isEmpty);
          expect(narration.plays, isEmpty);
          expect(
            tester.widget<AuraScene>(find.byType(AuraScene).first).active,
            false,
          );
          await screenshot(tester, 'onboarding-$language-${step + 1}-200');
          await tester.pumpWidget(const SizedBox());
          controller.dispose();
        }
      },
    );
  }

  if (capture)
    testWidgets('entry screens render at iPhone size for visual review', (
      tester,
    ) async {
      for (var step = 0; step < 3; step++) {
        final store = MemoryPresentationBackend()
          ..value = PresentationProfile(
            onboardingStep: step,
            audioEnabled: false,
          ).toJson();
        final controller = PresentationController(store);
        await controller.load();
        await show(
          tester,
          OnboardingPage(
            controller: controller,
            language: 'ru',
            onLanguage: (_) async {},
            narrationBackend: TestNarrationBackend(),
          ),
          size: const Size(390, 844),
          scale: 1,
        );
        await screenshot(tester, 'onboarding-ru-${step + 1}');
        await tester.pumpWidget(const SizedBox());
        controller.dispose();
      }
      await show(
        tester,
        UniverseStartup(
          language: 'ru',
          name: 'Дмитрий',
          ready: false,
          onComplete: () {},
        ),
        size: const Size(390, 844),
        scale: 1,
      );
      await screenshot(tester, 'startup-ru');
      await tester.pumpWidget(const SizedBox());
    });
}
