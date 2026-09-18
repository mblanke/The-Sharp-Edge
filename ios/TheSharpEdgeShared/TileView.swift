import SwiftUI

/// The Faïence tile — `shared/design/tile.svg`, drawn natively.
///
/// Blue-and-white kitchen tile is the app's material, not just its palette, so a
/// recipe with no photograph wears a tile rather than a grey rectangle. The motif is
/// four-fold symmetric: one quadrant rotated about the centre, exactly as the SVG
/// builds it from `#q`. Two colours only — the blue is drawn in `currentColor`
/// (`--primary` in light, `--ink-accent` in dark) on the porcelain of `--card`.
///
/// The variant (rotation 0° or 45°, scale 1 or 1.5) comes from `Tile.variant(slug)`
/// in the app, so a recipe wears the same tile on every device; the widget, which
/// does not compile the app's `Domain`, draws the plain one.
struct TileView: View {
    /// Degrees. The motif is four-fold symmetric, so only 0 and 45 read differently.
    var rotation: Double = 0
    var scale: Double = 1
    /// The blue. The porcelain behind it is `Theme.card`.
    var ink: Color = Theme.primary
    var ground: Color = Theme.card

    var body: some View {
        ground
            .overlay {
                TileMotif()
                    .foregroundStyle(ink)
                    .rotationEffect(.degrees(rotation))
                    .scaleEffect(scale)
            }
            .clipped()
            .accessibilityHidden(true)
    }
}

/// The motif itself, on the SVG's own 120 × 120 grid and scaled to whatever it is
/// given. Filled parts and stroked parts are drawn separately because SwiftUI cannot
/// fill and stroke one `Shape` with different rules.
struct TileMotif: View {
    /// The SVG's `viewBox`.
    static let side: CGFloat = 120

    var body: some View {
        GeometryReader { geo in
            let s = min(geo.size.width, geo.size.height) / Self.side
            ZStack {
                TileFills().fill(.foreground)
                TileStrokes().stroke(.foreground, style: StrokeStyle(lineWidth: 1.5 * s, lineCap: .round))
                // The centre disc is porcelain with a blue rim: the rosette's petals
                // meet under it, and without it they read as a blot.
                Circle()
                    .fill(Theme.card)
                    .frame(width: 10 * s, height: 10 * s)
                Circle()
                    .stroke(.foreground, lineWidth: 1.5 * s)
                    .frame(width: 10 * s, height: 10 * s)
                // The tile's own edge, at half strength.
                Rectangle()
                    .inset(by: 2.5 * s)
                    .stroke(.foreground, lineWidth: 1 * s)
                    .opacity(0.5)
            }
            .frame(width: geo.size.width, height: geo.size.height)
        }
    }
}

/// The filled halves of one quadrant (`#q` in the SVG), four times about the centre:
/// the corner quarter-disc, the mid-edge bud, and the rosette's two petals.
struct TileFills: Shape {
    func path(in rect: CGRect) -> Path {
        let s = min(rect.width, rect.height) / TileMotif.side
        var path = Path()
        for quarter in 0..<4 {
            path.addPath(Self.quadrant(scale: s),
                         transform: Self.rotation(quarter: quarter, scale: s))
        }
        return path.offsetBy(dx: rect.minX, dy: rect.minY)
    }

    /// `rotate(90k 60 60)` on the SVG's grid.
    static func rotation(quarter: Int, scale s: CGFloat) -> CGAffineTransform {
        let centre = 60 * s
        return CGAffineTransform(translationX: centre, y: centre)
            .rotated(by: .pi / 2 * CGFloat(quarter))
            .translatedBy(x: -centre, y: -centre)
    }

    static func quadrant(scale s: CGFloat) -> Path {
        var p = Path()

        // Corner fleuron: M0 0 H14 A14 14 0 0 1 0 14 Z
        p.move(to: CGPoint(x: 0, y: 0))
        p.addLine(to: CGPoint(x: 14 * s, y: 0))
        p.addArc(center: CGPoint(x: 0, y: 0), radius: 14 * s,
                 startAngle: .degrees(0), endAngle: .degrees(90), clockwise: false)
        p.closeSubpath()

        // Mid-edge bud: M60 5 L64.5 12 L60 19 L55.5 12 Z
        p.move(to: CGPoint(x: 60 * s, y: 5 * s))
        p.addLine(to: CGPoint(x: 64.5 * s, y: 12 * s))
        p.addLine(to: CGPoint(x: 60 * s, y: 19 * s))
        p.addLine(to: CGPoint(x: 55.5 * s, y: 12 * s))
        p.closeSubpath()

        // Centre rosette, axis petal: M60 60 C54 52 53 40 60 30 C67 40 66 52 60 60 Z
        p.move(to: CGPoint(x: 60 * s, y: 60 * s))
        p.addCurve(to: CGPoint(x: 60 * s, y: 30 * s),
                   control1: CGPoint(x: 54 * s, y: 52 * s), control2: CGPoint(x: 53 * s, y: 40 * s))
        p.addCurve(to: CGPoint(x: 60 * s, y: 60 * s),
                   control1: CGPoint(x: 67 * s, y: 40 * s), control2: CGPoint(x: 66 * s, y: 52 * s))
        p.closeSubpath()

        // Centre rosette, diagonal petal: M60 60 C50 56 44 50 40 40 C50 44 56 50 60 60 Z
        p.move(to: CGPoint(x: 60 * s, y: 60 * s))
        p.addCurve(to: CGPoint(x: 40 * s, y: 40 * s),
                   control1: CGPoint(x: 50 * s, y: 56 * s), control2: CGPoint(x: 44 * s, y: 50 * s))
        p.addCurve(to: CGPoint(x: 60 * s, y: 60 * s),
                   control1: CGPoint(x: 50 * s, y: 44 * s), control2: CGPoint(x: 56 * s, y: 50 * s))
        p.closeSubpath()

        return p
    }
}

/// The stroked half of the quadrant: the thin arc outside the corner fleuron.
struct TileStrokes: Shape {
    func path(in rect: CGRect) -> Path {
        let s = min(rect.width, rect.height) / TileMotif.side
        var path = Path()
        for quarter in 0..<4 {
            // M0 21 A21 21 0 0 0 21 0
            var arc = Path()
            arc.addArc(center: .zero, radius: 21 * s,
                       startAngle: .degrees(90), endAngle: .degrees(0), clockwise: true)
            path.addPath(arc, transform: TileFills.rotation(quarter: quarter, scale: s))
        }
        return path.offsetBy(dx: rect.minX, dy: rect.minY)
    }
}
