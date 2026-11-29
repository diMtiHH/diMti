import 'package:material_ui/material_ui.dart';

import 'aura_renderer.dart';
import 'aura_ui.dart';
import 'aura_haptics.dart';
import 'presentation_profile.dart';

String backgroundLabel(PresentationBackground value, String language) {
  final ru = language == 'ru';
  return switch (value) {
    PresentationBackground.stars => ru ? 'Звёздная пустота' : 'Starry Void',
    PresentationBackground.galaxy => ru ? 'Галактика' : 'Galaxy',
    PresentationBackground.aurora => ru ? 'Полярное сияние' : 'Aurora',
    PresentationBackground.gravity => ru ? 'Гравитация' : 'Gravity',
  };
}

String answerStyleLabel(PresentationAnswerStyle value, String language) {
  final ru = language == 'ru';
  return switch (value) {
    PresentationAnswerStyle.livingMatter =>
      ru ? 'Живая материя' : 'Living Matter',
    PresentationAnswerStyle.liquidMetal =>
      ru ? 'Жидкий металл' : 'Liquid Metal',
    PresentationAnswerStyle.infinity => ru ? 'Бесконечность' : 'Infinity',
    PresentationAnswerStyle.constellation => ru ? 'Созвездие' : 'Constellation',
  };
}

/// Visual previews have no access to the question session, model, random source,
/// notifications or cooldown clock.
class PersonalizationControls extends StatefulWidget {
  final PresentationProfile profile;
  final String language;
  final bool busy, active;
  final ValueChanged<PresentationProfile> onChanged;
  final AuraHapticsBackend? hapticsBackend;
  const PersonalizationControls({
    super.key,
    required this.profile,
    required this.language,
    required this.onChanged,
    this.busy = false,
    this.active = true,
    this.hapticsBackend,
  });
  @override
  State<PersonalizationControls> createState() =>
      _PersonalizationControlsState();
}

class _PersonalizationControlsState extends State<PersonalizationControls>
    with SingleTickerProviderStateMixin, WidgetsBindingObserver {
  late final AnimationController _preview = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 4500),
  )..addStatusListener(_status);
  late final AuraHapticsController _haptics = AuraHapticsController(
    backend: widget.hapticsBackend,
  );
  bool _foreground = true;
  bool _reducedPreview = false;
  bool get _active => widget.active && _foreground;
  String t(String ru, String en) => widget.language == 'ru' ? ru : en;
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    final state = WidgetsBinding.instance.lifecycleState;
    _foreground = state == null || state == AppLifecycleState.resumed;
    _configureHaptics();
  }

  void _configureHaptics() => _haptics.configure(
    enabled: widget.profile.hapticsEnabled,
    active: _active,
  );

  void _status(AnimationStatus status) {
    if (status == AnimationStatus.completed && !_reducedPreview) {
      _haptics.reveal();
    }
    if (mounted) setState(() {});
  }

  void _stopPreview() {
    _preview.stop();
    _preview.reset();
    _haptics.cancel();
  }

  @override
  void didUpdateWidget(PersonalizationControls oldWidget) {
    super.didUpdateWidget(oldWidget);
    _configureHaptics();
    if (!_active ||
        oldWidget.profile.background != widget.profile.background ||
        oldWidget.profile.answerStyle != widget.profile.answerStyle)
      _stopPreview();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    _foreground = state == AppLifecycleState.resumed;
    _configureHaptics();
    if (!_foreground) _stopPreview();
    if (mounted) setState(() {});
  }

  void _startPreview() {
    if (!_active || widget.busy || _preview.isAnimating) return;
    _reducedPreview =
        MediaQuery.disableAnimationsOf(context) ||
        MediaQuery.accessibleNavigationOf(context);
    _preview.duration = _reducedPreview
        ? const Duration(milliseconds: 350)
        : const Duration(milliseconds: 4500);
    _configureHaptics();
    if (_reducedPreview) {
      _haptics.tap();
    } else {
      _haptics.animationStart();
    }
    _preview.forward(from: 0);
  }

  @override
  Widget build(BuildContext context) {
    final profile = widget.profile;
    final accent = auraAccent(profile.background.name);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // A single composed sample replaces two independently animated scenes.
        // Idle settings are still; only this explicit preview owns a ticker.
        SizedBox(
          height: 224,
          child: AnimatedBuilder(
            animation: _preview,
            builder: (context, _) => _PreviewScene(
              background: profile.background.name,
              form: profile.answerStyle.name,
              active: _active && _preview.isAnimating,
              phase: _preview.isAnimating
                  ? AuraPhase.answerAnimation
                  : AuraPhase.idle,
              progress: _preview.isAnimating ? _preview.value : 0,
            ),
          ),
        ),
        Align(
          alignment: Alignment.center,
          child: OutlinedButton.icon(
            key: const ValueKey('preview-animation'),
            style: OutlinedButton.styleFrom(
              minimumSize: const Size(48, 48),
              padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(4),
              ),
              side: BorderSide(color: accent.withValues(alpha: .28), width: .7),
              backgroundColor: accent.withValues(alpha: .035),
            ),
            onPressed: !_active || widget.busy || _preview.isAnimating
                ? null
                : _startPreview,
            icon: AuraIcon(
              kind: AuraIconKind.universe,
              size: 16,
              color: accent,
            ),
            label: Text(t('Посмотреть анимацию', 'Preview animation')),
          ),
        ),
        const SizedBox(height: 10),
        Text(
          t(
            'Предпросмотр · без вопроса и ответа',
            'Preview · no question or answer',
          ),
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodySmall?.copyWith(fontSize: 12),
        ),
        const SizedBox(height: 24),
        _AppearanceSelector(
          kind: 'background',
          title: t('Пространство', 'Space'),
          language: widget.language,
          selected: profile.background.index,
          names: [
            for (final value in PresentationBackground.values) value.name,
          ],
          labels: [
            for (final value in PresentationBackground.values)
              backgroundLabel(value, widget.language),
          ],
          active: _active,
          busy: widget.busy,
          accent: accent,
          onSelected: (index) {
            _stopPreview();
            widget.onChanged(
              profile.copyWith(
                background: PresentationBackground.values[index],
              ),
            );
          },
        ),
        const SizedBox(height: 24),
        _AppearanceSelector(
          kind: 'answer-style',
          title: t('Форма ответа', 'Answer form'),
          language: widget.language,
          selected: profile.answerStyle.index,
          names: [
            for (final value in PresentationAnswerStyle.values) value.name,
          ],
          labels: [
            for (final value in PresentationAnswerStyle.values)
              answerStyleLabel(value, widget.language),
          ],
          active: _active,
          busy: widget.busy,
          accent: accent,
          onSelected: (index) {
            _stopPreview();
            widget.onChanged(
              profile.copyWith(
                answerStyle: PresentationAnswerStyle.values[index],
              ),
            );
          },
        ),
      ],
    );
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _preview.removeStatusListener(_status);
    _preview.dispose();
    _haptics.dispose();
    super.dispose();
  }
}

/// Both controls edit the confirmed profile directly. There is no optimistic
/// page index which could visually diverge from a rejected native save.
class _AppearanceSelector extends StatelessWidget {
  final String kind, title, language;
  final List<String> names, labels;
  final int selected;
  final bool active, busy;
  final Color accent;
  final ValueChanged<int> onSelected;
  const _AppearanceSelector({
    required this.kind,
    required this.title,
    required this.language,
    required this.names,
    required this.labels,
    required this.selected,
    required this.active,
    required this.busy,
    required this.accent,
    required this.onSelected,
  });
  bool get enabled => active && !busy;
  void choose(int index) {
    if (enabled && index >= 0 && index < names.length && index != selected)
      onSelected(index);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    final ru = language == 'ru';
    var dragDistance = 0.0;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Expanded(child: Text(title, style: theme.titleMedium)),
            IconButton(
              key: ValueKey('$kind-previous'),
              tooltip: ru ? 'Предыдущий вариант' : 'Previous option',
              onPressed: enabled && selected > 0
                  ? () => choose(selected - 1)
                  : null,
              icon: const AuraIcon(kind: AuraIconKind.back, size: 17),
            ),
            Text(
              '${selected + 1} / ${names.length}',
              style: theme.bodySmall?.copyWith(fontSize: 12),
            ),
            IconButton(
              key: ValueKey('$kind-next'),
              tooltip: ru ? 'Следующий вариант' : 'Next option',
              onPressed: enabled && selected < names.length - 1
                  ? () => choose(selected + 1)
                  : null,
              icon: const RotatedBox(
                quarterTurns: 2,
                child: AuraIcon(kind: AuraIconKind.back, size: 17),
              ),
            ),
          ],
        ),
        GestureDetector(
          key: ValueKey('$kind-carousel'),
          behavior: HitTestBehavior.opaque,
          onHorizontalDragStart: enabled ? (_) => dragDistance = 0 : null,
          onHorizontalDragUpdate: enabled
              ? (details) => dragDistance += details.primaryDelta ?? 0
              : null,
          onHorizontalDragEnd: enabled
              ? (details) {
                  if (dragDistance.abs() > 28)
                    choose(selected + (dragDistance < 0 ? 1 : -1));
                }
              : null,
          child: LayoutBuilder(
            builder: (context, bounds) {
              // Long translated labels and large accessibility text retain a
              // full readable row instead of being squeezed into tiny tiles.
              final twoColumns =
                  bounds.maxWidth >= 310 &&
                  MediaQuery.textScalerOf(context).scale(14) <= 19;
              final width = twoColumns
                  ? (bounds.maxWidth - 12) / 2
                  : bounds.maxWidth;
              return Wrap(
                spacing: 12,
                runSpacing: 8,
                children: [
                  for (var index = 0; index < names.length; index++)
                    SizedBox(
                      width: width,
                      child: Semantics(
                        selected: index == selected,
                        child: TextButton(
                          key: ValueKey('$kind-${names[index]}'),
                          onPressed: enabled ? () => choose(index) : null,
                          style: TextButton.styleFrom(
                            minimumSize: const Size(44, 76),
                            padding: const EdgeInsets.fromLTRB(12, 14, 12, 12),
                            alignment: Alignment.centerLeft,
                            shape: const RoundedRectangleBorder(),
                            backgroundColor: index == selected
                                ? accent.withValues(alpha: .045)
                                : Colors.transparent,
                            foregroundColor: index == selected
                                ? const Color(0xfff2f3f5)
                                : const Color(0xffa8b2c2),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Row(
                                crossAxisAlignment: CrossAxisAlignment.center,
                                children: [
                                  ExcludeSemantics(
                                    child: SizedBox.square(
                                      key: ValueKey(
                                        'appearance-glyph-${names[index]}',
                                      ),
                                      dimension: 32,
                                      child: CustomPaint(
                                        painter: _AppearanceGlyph(
                                          names[index],
                                          index == selected
                                              ? accent
                                              : const Color(0xff9daeb8),
                                        ),
                                      ),
                                    ),
                                  ),
                                  const Spacer(),
                                  if (index == selected)
                                    AuraIcon(
                                      kind: AuraIconKind.check,
                                      size: 16,
                                      color: accent,
                                    )
                                  else
                                    Text(
                                      '0${index + 1}',
                                      style: theme.bodySmall?.copyWith(
                                        fontSize: 12,
                                      ),
                                    ),
                                ],
                              ),
                              const SizedBox(height: 10),
                              Text(
                                labels[index],
                                style: theme.bodyMedium?.copyWith(
                                  fontSize: 14,
                                  height: 1.4,
                                  color: index == selected
                                      ? const Color(0xffeef3f5)
                                      : const Color(0xffa4b5c0),
                                ),
                              ),
                              const SizedBox(height: 10),
                              Container(
                                height: .7,
                                color: index == selected
                                    ? accent.withValues(alpha: .75)
                                    : const Color(0x26a8b2c2),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                ],
              );
            },
          ),
        ),
      ],
    );
  }
}

/// Small vector signatures make the eight choices recognisable without
/// starting eight previews or storing another set of raster images.
class _AppearanceGlyph extends CustomPainter {
  final String name;
  final Color color;
  const _AppearanceGlyph(this.name, this.color);

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.scale(size.width / 32, size.height / 32);
    final line = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = .9
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final faint = Paint()
      ..color = color.withValues(alpha: .4)
      ..style = PaintingStyle.stroke
      ..strokeWidth = .65;
    final dot = Paint()..color = color;
    switch (name) {
      case 'stars':
        for (final point in const [
          Offset(5, 8),
          Offset(15, 5),
          Offset(26, 10),
          Offset(8, 24),
          Offset(25, 27),
        ]) {
          canvas.drawCircle(point, .9, dot);
        }
        canvas.drawLine(const Offset(16, 10), const Offset(16, 24), line);
        canvas.drawLine(const Offset(9, 17), const Offset(23, 17), line);
      case 'galaxy':
        canvas.save();
        canvas.translate(16, 16);
        canvas.rotate(-.45);
        canvas.drawOval(const Rect.fromLTRB(-14, -7, 14, 7), faint);
        canvas.drawOval(const Rect.fromLTRB(-10, -4, 10, 4), line);
        canvas.drawCircle(Offset.zero, 2, dot);
        canvas.restore();
      case 'aurora':
        for (var i = 0; i < 3; i++) {
          final y = 8.0 + i * 7;
          canvas.drawPath(
            Path()
              ..moveTo(3, y + 3)
              ..cubicTo(10, y - 8, 20, y + 10, 29, y - 3),
            i == 1 ? line : faint,
          );
        }
      case 'gravity':
        canvas.drawCircle(const Offset(16, 16), 4, line);
        canvas.drawArc(
          const Rect.fromLTWH(5, 5, 22, 22),
          -.55,
          4.65,
          false,
          faint,
        );
        canvas.drawArc(
          const Rect.fromLTWH(1, 1, 30, 30),
          2.3,
          2.7,
          false,
          line,
        );
        canvas.drawCircle(const Offset(25.5, 10.5), 1.4, dot);
      case 'livingMatter':
        canvas.drawPath(
          Path()
            ..moveTo(18, 3)
            ..cubicTo(27, 3, 31, 14, 26, 20)
            ..cubicTo(23, 29, 12, 31, 8, 24)
            ..cubicTo(1, 20, 4, 10, 10, 8)
            ..cubicTo(12, 5, 12, 2, 18, 3)
            ..close(),
          line,
        );
        canvas.drawPath(
          Path()
            ..moveTo(10, 23)
            ..cubicTo(14, 9, 20, 25, 23, 11),
          faint,
        );
      case 'liquidMetal':
        canvas.drawPath(
          Path()
            ..moveTo(18, 3)
            ..cubicTo(11, 8, 3, 13, 7, 22)
            ..cubicTo(14, 34, 29, 25, 25, 14)
            ..cubicTo(23, 10, 19, 9, 18, 3)
            ..close(),
          line,
        );
        canvas.drawPath(
          Path()
            ..moveTo(18, 6)
            ..cubicTo(10, 18, 23, 18, 14, 27),
          faint,
        );
      case 'infinity':
        canvas.drawPath(
          Path()
            ..moveTo(16, 16)
            ..cubicTo(4, 0, -2, 28, 11, 21)
            ..cubicTo(16, 18, 19, 9, 25, 10)
            ..cubicTo(37, 13, 27, 33, 16, 16),
          line,
        );
      case 'constellation':
        const points = [
          Offset(3, 21),
          Offset(10, 7),
          Offset(19, 14),
          Offset(29, 5),
          Offset(24, 27),
        ];
        final path = Path()..moveTo(points.first.dx, points.first.dy);
        for (final point in points.skip(1)) path.lineTo(point.dx, point.dy);
        canvas.drawPath(path, faint);
        for (var i = 0; i < points.length; i++) {
          canvas.drawCircle(points[i], i == 1 ? 1.7 : 1, dot);
        }
    }
    canvas.restore();
  }

  @override
  bool shouldRepaint(_AppearanceGlyph old) =>
      old.name != name || old.color != color;
}

class _PreviewScene extends StatefulWidget {
  final String background, form;
  final bool active;
  final AuraPhase phase;
  final double progress;
  const _PreviewScene({
    required this.background,
    required this.form,
    required this.active,
    required this.phase,
    required this.progress,
  });
  @override
  State<_PreviewScene> createState() => _PreviewSceneState();
}

class _PreviewSceneState extends State<_PreviewScene> {
  final _interaction = AuraInteractionController();
  @override
  Widget build(BuildContext context) => RepaintBoundary(
    key: const ValueKey('appearance-preview'),
    child: Stack(
      fit: StackFit.expand,
      children: [
        IgnorePointer(
          child: CustomPaint(
            painter: _PreviewOrbit(auraAccent(widget.background)),
          ),
        ),
        AuraScene(
          background: widget.background,
          form: widget.form,
          interaction: _interaction,
          active: widget.active,
          showBackground: false,
          showForm: true,
          preview: true,
          phase: widget.phase,
          progress: widget.progress,
          formAlignment: Alignment.center,
          formScale: .86,
          child: const SizedBox.expand(),
        ),
      ],
    ),
  );
  @override
  void dispose() {
    _interaction.dispose();
    super.dispose();
  }
}

class _PreviewOrbit extends CustomPainter {
  final Color accent;
  const _PreviewOrbit(this.accent);
  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = size.height * .43;
    final line = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = .65
      ..color = accent.withValues(alpha: .16);
    canvas.drawCircle(center, radius, line);
    canvas.drawLine(
      Offset(0, center.dy),
      Offset(center.dx - radius - 10, center.dy),
      line,
    );
    canvas.drawLine(
      Offset(center.dx + radius + 10, center.dy),
      Offset(size.width, center.dy),
      line,
    );
    final dot = Paint()..color = accent.withValues(alpha: .7);
    canvas.drawCircle(center + Offset(0, -radius), 1.5, dot);
    canvas.drawCircle(center + Offset(0, radius), 1.5, dot);
  }

  @override
  bool shouldRepaint(_PreviewOrbit oldDelegate) => oldDelegate.accent != accent;
}
