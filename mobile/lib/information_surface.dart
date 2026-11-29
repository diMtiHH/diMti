import 'package:material_ui/material_ui.dart';

const _ink = Color(0xffeef3f5);
const _muted = Color(0xffa4b5c0);
const _accent = Color(0xff8acac0);

/// Static companion to the settings constellation: no ticker, blur or shader.
class InformationSurface extends StatelessWidget {
  final String title, subtitle, language;
  final List<Widget> children;
  const InformationSurface({
    super.key,
    required this.title,
    required this.subtitle,
    required this.language,
    required this.children,
  });

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: const BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [Color(0xff071219), Color(0xff050c13), Color(0xff071410)],
      ),
    ),
    child: Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        automaticallyImplyLeading: false,
        toolbarHeight: 52,
        leading: Navigator.canPop(context)
            ? IconButton(
                key: const ValueKey('information-back'),
                tooltip: language == 'ru' ? 'Назад' : 'Back',
                onPressed: () => Navigator.maybePop(context),
                icon: const SizedBox.square(
                  dimension: 18,
                  child: CustomPaint(painter: _InformationChevron(back: true)),
                ),
              )
            : null,
        title: Text(
          language == 'ru' ? 'ВСЕЛЕННАЯ' : 'UNIVERSE',
          style: const TextStyle(
            fontFamily: 'Manrope',
            fontSize: 11,
            letterSpacing: 2,
            color: _muted,
          ),
        ),
      ),
      body: SafeArea(
        top: false,
        child: Align(
          alignment: Alignment.topCenter,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 680),
            child: ListView(
              key: const ValueKey('information-scroll'),
              padding: const EdgeInsets.fromLTRB(28, 12, 28, 40),
              children: [
                const Align(
                  alignment: Alignment.centerLeft,
                  child: ExcludeSemantics(
                    child: RepaintBoundary(
                      child: SizedBox(
                        width: 180,
                        height: 56,
                        child: CustomPaint(
                          painter: _InformationConstellation(),
                        ),
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                // The full title belongs to the scrollable body, so large text
                // never competes with the back button in a fixed toolbar.
                Semantics(
                  header: true,
                  child: Text(
                    title,
                    key: const ValueKey('information-title'),
                    style: Theme.of(context).textTheme.headlineLarge?.copyWith(
                      fontFamily: 'Cormorant Garamond',
                      fontSize: 34,
                      height: 1.15,
                      fontWeight: FontWeight.w400,
                      color: _ink,
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                Text(
                  subtitle,
                  style: Theme.of(context).textTheme.bodySmall
                      ?.copyWith(color: _muted, height: 1.6),
                ),
                const SizedBox(height: 30),
                ...children,
              ],
            ),
          ),
        ),
      ),
    ),
  );
}

class InformationParagraph extends StatelessWidget {
  final String text;
  final bool first;
  const InformationParagraph(this.text, {super.key, this.first = false});
  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 26),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (!first) ...[
          Container(
            width: 42,
            height: 1,
            color: _accent.withValues(alpha: .24),
          ),
          const SizedBox(height: 22),
        ],
        SelectableText(
          text,
          style: Theme.of(context).textTheme.bodyLarge
              ?.copyWith(height: 1.65, color: _ink),
        ),
      ],
    ),
  );
}

class InformationLink extends StatelessWidget {
  final String label;
  final VoidCallback onPressed;
  const InformationLink({
    super.key,
    required this.label,
    required this.onPressed,
  });
  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      border: Border(
        bottom: BorderSide(width: .6, color: _accent.withValues(alpha: .18)),
      ),
    ),
    child: TextButton(
      onPressed: onPressed,
      style: TextButton.styleFrom(
        padding: const EdgeInsets.symmetric(vertical: 20, horizontal: 2),
        shape: const RoundedRectangleBorder(),
        splashFactory: NoSplash.splashFactory,
        overlayColor: _accent.withValues(alpha: .08),
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(
              label,
              style: Theme.of(context).textTheme.titleLarge
                  ?.copyWith(color: _ink),
            ),
          ),
          const SizedBox(width: 16),
          const ExcludeSemantics(
            child: SizedBox.square(
              dimension: 20,
              child: CustomPaint(painter: _InformationChevron()),
            ),
          ),
        ],
      ),
    ),
  );
}

class InformationToggle extends StatelessWidget {
  final String title, subtitle;
  final bool value;
  final ValueChanged<bool>? onChanged;
  const InformationToggle({
    super.key,
    required this.title,
    required this.subtitle,
    required this.value,
    required this.onChanged,
  });
  @override
  Widget build(BuildContext context) => Semantics(
    label: '$title. $subtitle',
    toggled: value,
    enabled: onChanged != null,
    onTap: onChanged == null ? null : () => onChanged!(!value),
    child: ExcludeSemantics(
      child: TextButton(
        onPressed: onChanged == null ? null : () => onChanged!(!value),
        style: TextButton.styleFrom(
          padding: const EdgeInsets.symmetric(vertical: 18),
          shape: const RoundedRectangleBorder(),
          splashFactory: NoSplash.splashFactory,
          overlayColor: _accent.withValues(alpha: .08),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    title,
                    style: Theme.of(context).textTheme.titleLarge
                        ?.copyWith(color: onChanged == null ? _muted : _ink),
                  ),
                ),
                const SizedBox(width: 18),
                Container(
                  width: 42,
                  height: 24,
                  padding: const EdgeInsets.all(5),
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(12),
                    color: value
                        ? _accent.withValues(alpha: .20)
                        : Colors.transparent,
                    border: Border.all(
                      color: _accent.withValues(alpha: value ? .7 : .3),
                    ),
                  ),
                  child: Align(
                    alignment: value
                        ? Alignment.centerRight
                        : Alignment.centerLeft,
                    child: Container(
                      width: 12,
                      height: 12,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: value ? _accent : _muted,
                      ),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Text(
              subtitle,
              style: Theme.of(context).textTheme.bodySmall
                  ?.copyWith(color: _muted, height: 1.6),
            ),
          ],
        ),
      ),
    ),
  );
}

class _InformationChevron extends CustomPainter {
  final bool back;
  const _InformationChevron({this.back = false});
  @override
  void paint(Canvas canvas, Size size) {
    final edge = back ? .64 : .36;
    final middle = back ? .32 : .68;
    canvas.drawPath(
      Path()
        ..moveTo(size.width * edge, size.height * .18)
        ..lineTo(size.width * middle, size.height * .5)
        ..lineTo(size.width * edge, size.height * .82),
      Paint()
        ..color = back ? _ink : _accent
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.2
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
  }

  @override
  bool shouldRepaint(covariant _InformationChevron oldDelegate) =>
      oldDelegate.back != back;
}

class _InformationConstellation extends CustomPainter {
  const _InformationConstellation();
  @override
  void paint(Canvas canvas, Size size) {
    final points = [
      Offset(size.width * .03, size.height * .66),
      Offset(size.width * .28, size.height * .29),
      Offset(size.width * .57, size.height * .68),
      Offset(size.width * .82, size.height * .18),
      Offset(size.width * .97, size.height * .43),
    ];
    final line = Paint()
      ..strokeWidth = .7
      ..color = _accent.withValues(alpha: .25);
    for (var i = 1; i < points.length; i++)
      canvas.drawLine(points[i - 1], points[i], line);
    for (var i = 0; i < points.length; i++) {
      canvas.drawCircle(
        points[i],
        i == 1 ? 2.2 : 1.3,
        Paint()..color = _accent.withValues(alpha: i == 1 ? .95 : .6),
      );
    }
  }

  @override
  bool shouldRepaint(covariant _InformationConstellation oldDelegate) => false;
}
