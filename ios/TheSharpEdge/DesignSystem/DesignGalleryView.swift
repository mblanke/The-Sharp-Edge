#if DEBUG
import SwiftUI

/// Every token, type size, component and motion verb on one screen, in both schemes.
///
/// The counterpart of the web's `/admin/design`. It exists so a change to the design
/// system is looked at rather than guessed at: the dark column is the same views with
/// `colorScheme` forced, which is the only way to see both without flipping the iPad.
///
/// DEBUG only — this is a workbench, not a feature, and it would be a strange row in
/// a cook's Settings.
struct DesignGalleryView: View {
    @State private var section: Section = .components
    @State private var flashing = false
    @State private var step = 0
    @State private var direction = 1
    @State private var drawerOpen = false
    @State private var pressed = false
    @State private var settled = true

    enum Section: String, CaseIterable, Identifiable {
        case components = "Components"
        case type = "Type"
        case tokens = "Tokens"
        case tile = "Tile"
        case motion = "Motion"
        var id: String { rawValue }
    }

    var body: some View {
        VStack(spacing: 0) {
            Picker("Section", selection: $section) {
                ForEach(Section.allCases) { Text($0.rawValue).tag($0) }
            }
            .pickerStyle(.segmented)
            .padding(Theme.Space.m)

            ScrollView {
                switch section {
                case .components: bothSchemes { components }
                case .type: bothSchemes { typeScale }
                case .tokens: bothSchemes { tokens }
                case .tile: bothSchemes { tiles }
                case .motion: motion
                }
            }
        }
        .background(Theme.paper.ignoresSafeArea())
        .navigationTitle("Design")
        .navigationBarTitleDisplayMode(.inline)
    }

    /// The same views twice: the OS's scheme, and the other one.
    @ViewBuilder
    private func bothSchemes<Content: View>(@ViewBuilder _ content: () -> Content) -> some View {
        HStack(alignment: .top, spacing: 0) {
            VStack(alignment: .leading, spacing: Theme.Space.l) {
                SectionHeaderLabel(text: "Light")
                content()
            }
            .padding(Theme.Space.l)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.paper)
            .environment(\.colorScheme, .light)

            VStack(alignment: .leading, spacing: Theme.Space.l) {
                SectionHeaderLabel(text: "Dark")
                content()
            }
            .padding(Theme.Space.l)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Theme.paper)
            .environment(\.colorScheme, .dark)
        }
    }

    // MARK: - Components

    @ViewBuilder
    private var components: some View {
        Group {
            Eyebrow(text: "Soups & Stews")
            Text("A recipe title").font(Typography.display(28)).foregroundStyle(Theme.ink)
            HStack(spacing: 8) {
                GFBadge(gf: true)
                Chip(text: "Salads")
                Chip(text: "v2", selected: true)
            }
            Button("Cook mode") {}.buttonStyle(PrimaryButtonStyle())
            Button("Ask about this") {}.buttonStyle(SecondaryButtonStyle())
            Button("Undo") {}.buttonStyle(GhostButtonStyle())
            // The ghost and outline tokens only ever sit on a deep-blue fill.
            HStack(spacing: 8) {
                Text("ghost").font(Typography.mono(12))
                    .padding(.horizontal, 10).padding(.vertical, 6)
                    .background(Color.white.opacity(0.14), in: Capsule())
                    .foregroundStyle(Theme.offWhite)
                Text("outline").font(Typography.mono(12))
                    .padding(.horizontal, 10).padding(.vertical, 6)
                    .overlay(Capsule().stroke(Color.white.opacity(0.4), lineWidth: 1))
                    .foregroundStyle(Theme.offWhite)
            }
            .padding(Theme.Space.s)
            .frame(maxWidth: .infinity)
            .background(Theme.primaryDeep, in: RoundedRectangle(cornerRadius: Theme.Radius.md))

            CardSurface {
                VStack(alignment: .leading, spacing: Theme.Space.s) {
                    SectionHeaderLabel(text: "In this step")
                    ForEach(Array(["250 g", "1 ¾ cup", "—"].enumerated()), id: \.offset) { i, amount in
                        HStack {
                            MonoQuantity(text: amount, flashing: flashing, index: i)
                                .frame(minWidth: 74, alignment: .leading)
                            Text(["flour", "buttermilk", "salt, to taste"][i])
                                .font(Typography.body(15)).foregroundStyle(Theme.ink)
                        }
                    }
                }
            }
            HStack(spacing: Theme.Space.l) {
                ForEach([1.0, 0.6, 0.25, 0.0], id: \.self) { fraction in
                    TimerRing(remaining: 600 * fraction, total: 600,
                              done: fraction == 0, lineWidth: 3)
                        .frame(width: 44, height: 44)
                }
            }
            SkeletonRow()
        }
    }

    // MARK: - Type

    @ViewBuilder
    private var typeScale: some View {
        Group {
            row("label", Typography.mono(11, weight: .semibold), "INGREDIENTS")
            row("body", Typography.body(15), "Sweat the onions until soft and golden.")
            row("lead", Typography.body(17), "Sweat the onions until soft and golden.")
            row("title", Typography.display(22), "Goulash")
            row("display", Typography.display(32), "Goulash")
            row("cook", Typography.body(30), "Bring to a simmer")
            row("mono", Typography.mono(17, weight: .semibold), "1 ½ tbsp · 250 g · 18:30")
        }
    }

    private func row(_ name: String, _ font: Font, _ sample: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(name.uppercased())
                .font(Typography.mono(11, weight: .semibold)).tracking(1.2)
                .foregroundStyle(Theme.faint)
            Text(sample).font(font).foregroundStyle(Theme.ink)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    // MARK: - Tokens

    @ViewBuilder
    private var tokens: some View {
        ForEach(Self.tokenList, id: \.0) { name, colour in
            HStack(spacing: Theme.Space.m) {
                RoundedRectangle(cornerRadius: Theme.Radius.sm)
                    .fill(colour)
                    .frame(width: 44, height: 28)
                    .overlay(RoundedRectangle(cornerRadius: Theme.Radius.sm).stroke(Theme.line, lineWidth: 1))
                Text(name).font(Typography.mono(12)).foregroundStyle(Theme.ink)
            }
        }
    }

    static let tokenList: [(String, Color)] = [
        ("paper", Theme.paper), ("card", Theme.card), ("line", Theme.line),
        ("ink", Theme.ink), ("faint", Theme.faint), ("primary", Theme.primary),
        ("primaryDeep (fill)", Theme.primaryDeep), ("inkAccent (text)", Theme.inkAccent),
        ("accent", Theme.accent), ("accentWash", Theme.accentWash), ("offWhite", Theme.offWhite),
    ]

    // MARK: - Tile

    @ViewBuilder
    private var tiles: some View {
        ForEach(Array(Tile.variants.enumerated()), id: \.offset) { _, variant in
            VStack(alignment: .leading, spacing: 4) {
                Text("rotate \(variant.rotate)° · scale \(variant.scale, specifier: "%.1f")")
                    .font(Typography.mono(11)).foregroundStyle(Theme.faint)
                TileView(rotation: Double(variant.rotate), scale: variant.scale)
                    .frame(height: 120)
                    .clipShape(RoundedRectangle(cornerRadius: Theme.Radius.md, style: .continuous))
            }
        }
        VStack(alignment: .leading, spacing: 4) {
            Text("goulash").font(Typography.mono(11)).foregroundStyle(Theme.faint)
            TileHero(slug: "goulash")
        }
    }

    // MARK: - Motion

    @ViewBuilder
    private var motion: some View {
        VStack(alignment: .leading, spacing: Theme.Space.xl) {
            if Motion.reduceMotion {
                Text("Reduce Motion is on — every verb is showing its reduced form.")
                    .font(Typography.body(13)).foregroundStyle(Theme.accent)
            }

            verb("settle", "content arriving") {
                Button("Run") { settled = false
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.1) {
                        withAnimation(Motion.settle.animation) { settled = true }
                    }
                }
                .buttonStyle(GhostButtonStyle())
            } demo: {
                if settled {
                    CardSurface { Text("Goulash").font(Typography.display(22)) }
                        .transition(Motion.settleTransition)
                }
            }

            verb("ripple", "a quantity that was just rescaled") {
                Button("Run") {
                    flashing = true
                    DispatchQueue.main.asyncAfter(deadline: .now() + Motion.ripple.duration) { flashing = false }
                }
                .buttonStyle(GhostButtonStyle())
            } demo: {
                VStack(alignment: .leading, spacing: 4) {
                    ForEach(0..<5, id: \.self) { i in
                        MonoQuantity(text: flashing ? "500 g" : "250 g", flashing: flashing, index: i)
                    }
                }
            }

            verb("advance", "the next step in cook mode") {
                HStack {
                    Button("Back") { direction = -1; withAnimation(Motion.advance.animation) { step = max(0, step - 1) } }
                        .buttonStyle(GhostButtonStyle())
                    Button("Next") { direction = 1; withAnimation(Motion.advance.animation) { step += 1 } }
                        .buttonStyle(GhostButtonStyle())
                }
            } demo: {
                Text("Step \(step + 1)")
                    .font(Typography.display(28)).foregroundStyle(Theme.ink)
                    .id(step)
                    .transition(Motion.advanceTransition(direction: direction))
            }

            verb("ring", "a timer draining, ochre in the last minute") {
                EmptyView()
            } demo: {
                HStack(spacing: Theme.Space.l) {
                    TimerRing(remaining: 300, total: 600, done: false, lineWidth: 3)
                        .frame(width: 44, height: 44)
                    TimerRing(remaining: 30, total: 600, done: false, lineWidth: 3)
                        .frame(width: 44, height: 44)
                    TimerRing(remaining: 0, total: 600, done: true, lineWidth: 3)
                        .frame(width: 44, height: 44)
                }
            }

            verb("slide", "a drawer") {
                Button(drawerOpen ? "Close" : "Open") {
                    withAnimation(Motion.slide.animation) { drawerOpen.toggle() }
                }
                .buttonStyle(GhostButtonStyle())
            } demo: {
                if drawerOpen {
                    CardSurface { Text("Ingredients").font(Typography.body(15)) }
                        .transition(.move(edge: .bottom).combined(with: .opacity))
                }
            }

            verb("lift", "a pressable surface") {
                Button(pressed ? "Release" : "Press") { pressed.toggle() }
                    .buttonStyle(GhostButtonStyle())
            } demo: {
                CardSurface { Text("A card").font(Typography.body(15)) }
                    .lift(pressed)
            }
        }
        .padding(Theme.Space.l)
    }

    @ViewBuilder
    private func verb<Control: View, Demo: View>(
        _ name: String, _ use: String,
        @ViewBuilder control: () -> Control,
        @ViewBuilder demo: () -> Demo
    ) -> some View {
        let spec = Motion.verbs[name]
        VStack(alignment: .leading, spacing: Theme.Space.s) {
            HStack {
                Text(name.uppercased())
                    .font(Typography.mono(11, weight: .semibold)).tracking(1.2)
                    .foregroundStyle(Theme.accent)
                Spacer()
                if let spec {
                    Text("\(Int(spec.durationMS)) ms · \(spec.easing.css)")
                        .font(Typography.mono(11)).foregroundStyle(Theme.faint)
                }
            }
            Text(use).font(Typography.body(13)).foregroundStyle(Theme.faint)
            control()
            demo().frame(maxWidth: .infinity, minHeight: 64, alignment: .leading)
        }
    }
}
#endif
