import SwiftUI

/// Full-screen, one-step-per-screen cook mode. Keeps the screen awake, shows scaled
/// amounts for the active step, runs timers that outlive the step (see `TimerCenter`),
/// resumes where the cook left off, and takes "next" / "back" / "start timer" by voice.
///
/// On an iPad in regular width the step takes the left of the screen and the
/// ingredients the right, the ones this step names first; on a phone, or at
/// accessibility text sizes, the ingredients stay a sheet away.
struct CookModeView: View {
    let recipe: RecipeFull
    let target: Int
    /// Open on this 0-based step (a `?step=` link or the timer tray) instead of
    /// offering the saved position — the same rule as the web cook page.
    var initialStep: Int? = nil
    @Environment(\.dismiss) private var dismiss
    @Environment(\.horizontalSizeClass) private var hSize
    @Environment(\.dynamicTypeSize) private var typeSize
    @EnvironmentObject private var timers: TimerCenter
    @EnvironmentObject private var config: AppConfig

    @State private var index: Int = 0
    /// Which way the last move went: +1 forward, -1 back. The `advance` verb slides
    /// the way the cook is going.
    @State private var direction = 1
    @State private var showIngredients = false
    @State private var resumedFrom: Int? = nil

    @StateObject private var recognizer = SpeechRecognizerService()
    @State private var voiceOn = false
    @State private var voiceStream = CookVoiceStream()
    @ObservedObject private var speech = Speech.shared

    private var steps: [Step] { recipe.currentVersion.steps }
    /// The step the cook is on, or nil when there is none to be on. A recipe with no
    /// steps is rare but legal — an import can produce one, and the editor allows it —
    /// and `steps[index]` on an empty array is a trap, not an error a cook could act on.
    private var currentStep: Step? { steps.indices.contains(index) ? steps[index] : nil }
    private var scaledRows: [ScaledRow] {
        ScalingEngine.scale(recipe.currentVersion.ingredients, baseYield: recipe.baseYield, targetYield: target)
    }
    /// Hidden gluten, on the screen a cook is actually looking at while cooking (§1).
    /// Scanned once per cook rather than per row: the rules are regexes and the
    /// ingredient panel re-renders on every step.
    private var glutenRisks: [GlutenAudit.Risk] { GlutenAudit.scan(recipe.currentVersion.ingredients) }
    /// The method too. Cook mode scanned the ingredient list only, so a roux in step 3
    /// warned nowhere on the screen a cook stares at while cooking (CLAUDE.md §1).
    private var methodRisks: [GlutenAudit.MethodRisk] {
        GlutenAudit.scanSteps(recipe.currentVersion.steps)
    }
    private var riskyNames: Set<String> { Set(glutenRisks.map(\.ingredient)) }
    private var posKey: String { "sharpedge.cookpos.\(recipe.slug)" }
    private var currentTimerId: String { CookTimer.id(slug: recipe.slug, step: index) }
    private var twoPane: Bool { hSize == .regular && !typeSize.isAccessibilitySize }

    var body: some View {
        ZStack {
            Theme.paper.ignoresSafeArea()
            VStack(spacing: 0) {
                topBar
                TimerTrayView(exclude: currentTimerId) { timer in
                    go(to: min(steps.count - 1, max(0, timer.step)))
                }
                if let from = resumedFrom { resumeBanner(from) }
                if voiceOn { voiceStatus }
                TabView(selection: $index) {
                    ForEach(Array(steps.enumerated()), id: \.offset) { idx, step in
                        stepPage(idx: idx, step: step).tag(idx)
                    }
                }
                .tabViewStyle(.page(indexDisplayMode: .never))
                .overlay(alignment: .bottom) { pageDots }
            }
            keyboardShortcuts
        }
        .onAppear {
            UIApplication.shared.isIdleTimerDisabled = true
            if let initialStep, steps.indices.contains(initialStep) {
                index = initialStep
            } else {
                let saved = UserDefaults.standard.integer(forKey: posKey)
                if saved > 0 && saved < steps.count {
                    index = saved
                    resumedFrom = saved
                }
            }
        }
        .onChange(of: index) { oldValue, newValue in
            if newValue != oldValue { direction = newValue > oldValue ? 1 : -1 }
            UserDefaults.standard.set(newValue, forKey: posKey)
            resumedFrom = nil
        }
        .onChange(of: recognizer.transcript) { _, transcript in
            guard voiceOn, let command = voiceStream.commands(in: transcript) else { return }
            perform(command)
        }
        .onDisappear {
            UIApplication.shared.isIdleTimerDisabled = false
            if voiceOn { recognizer.stop() }
            speech.stop()
        }
        .sheet(isPresented: $showIngredients) { ingredientSheet }
        // The whole cook travels: the scale, the step, and the timers that are
        // running. Published while cook mode is on screen, so picking the recipe up
        // on a phone resumes the cook rather than restarting it.
        .userActivity(SpotlightIndex.activityType) { activity in
            let payload = HandoffPayload(slug: recipe.slug, yield: target, step: index + 1,
                                         timers: timers.handoffLines(slug: recipe.slug))
            let source = SpotlightIndex.activity(
                payload, title: recipe.title,
                webURL: payload.webURL(base: HandoffWeb.base(apiBase: config.mode == .server ? config.baseURL : nil)))
            activity.title = source.title
            activity.userInfo = source.userInfo
            activity.requiredUserInfoKeys = source.requiredUserInfoKeys
            activity.isEligibleForHandoff = true
            activity.isEligibleForSearch = false
            activity.webpageURL = source.webpageURL
        }
    }

    // MARK: chrome

    private var topBar: some View {
        HStack {
            Button { dismiss() } label: {
                Image(systemName: "xmark").font(Typography.symbol(18, weight: .bold))
                    .foregroundStyle(Theme.ink).frame(width: 44, height: 44)
                    .contentShape(Circle())
            }
            .hoverEffect(.highlight)
            .accessibilityLabel("Exit cook mode")
            Spacer()
            Text("\(index + 1) / \(steps.count)")
                .font(Typography.mono(15, weight: .semibold)).foregroundStyle(Theme.faint)
                .contentTransition(Motion.reduceMotion ? .identity : .numericText())
                .animation(Motion.advance.animation, value: index)
                .accessibilityLabel("Step \(index + 1) of \(steps.count)")
            Spacer()
            Button { toggleVoice() } label: {
                Image(systemName: voiceOn ? "mic.fill" : "mic")
                    .font(Typography.symbol(18, weight: .bold))
                    .foregroundStyle(voiceOn ? Theme.offWhite : Theme.ink)
                    .frame(width: 44, height: 44)
                    .background(voiceOn ? Theme.accent : Color.clear, in: Circle())
                    .contentShape(Circle())
            }
            .hoverEffect(.highlight)
            .accessibilityLabel(voiceOn ? "Stop voice control" : "Start voice control")
            if speech.isEnabled {
                Button {
                    if speech.isSpeaking { speech.stop() } else { speakStep() }
                } label: {
                    Image(systemName: speech.isSpeaking ? "speaker.wave.2.fill" : "speaker.wave.2")
                        .font(Typography.symbol(18, weight: .bold))
                        .foregroundStyle(speech.isSpeaking ? Theme.offWhite : Theme.ink)
                        .frame(width: 44, height: 44)
                        .background(speech.isSpeaking ? Theme.accent : Color.clear, in: Circle())
                        .contentShape(Circle())
                }
                .hoverEffect(.highlight)
                .accessibilityLabel(speech.isSpeaking ? "Stop reading" : "Read this step")
            }
            // In two panes the ingredients are already on screen.
            if !twoPane {
                Button { withAnimation(Motion.slide.animation) { showIngredients = true } } label: {
                    Image(systemName: "list.bullet").font(Typography.symbol(18, weight: .bold))
                        .foregroundStyle(Theme.ink).frame(width: 44, height: 44)
                        .contentShape(Circle())
                }
                .hoverEffect(.highlight)
                .accessibilityLabel("Show all ingredients")
            }
        }
        .padding(.horizontal, Theme.Space.l)
    }

    private func resumeBanner(_ from: Int) -> some View {
        HStack {
            Text("Picked up at step \(from + 1)")
                .font(Typography.mono(12)).foregroundStyle(Theme.faint)
            Spacer()
            Button("Start over") {
                go(to: 0)
            }
            .buttonStyle(GhostButtonStyle())
        }
        .padding(.horizontal, Theme.Space.l)
        .padding(.vertical, Theme.Space.s)
    }

    private var voiceStatus: some View {
        Text(voiceStatusText)
            .font(Typography.mono(11))
            .foregroundStyle(Theme.faint)
            .multilineTextAlignment(.center)
            .padding(.horizontal, Theme.Space.l)
            .padding(.bottom, Theme.Space.xs)
    }

    private var voiceStatusText: String {
        switch recognizer.status {
        case .listening:
            return "listening — say \"next\", \"back\", \"repeat\", \"start timer\""
        case let .denied(message), let .unavailable(message):
            return message
        case .idle:
            return "starting the microphone…"
        }
    }

    /// Hardware keyboards on iPad: arrows and space move, T toggles the timer, I shows
    /// the ingredients, Escape exits.
    private var keyboardShortcuts: some View {
        Group {
            Button("Next") { advance(1) }.keyboardShortcut(.rightArrow, modifiers: [])
            Button("Next") { advance(1) }.keyboardShortcut(.space, modifiers: [])
            Button("Back") { advance(-1) }.keyboardShortcut(.leftArrow, modifiers: [])
            Button("Timer") { toggleTimer() }.keyboardShortcut("t", modifiers: [])
            Button("Ingredients") { showIngredients = true }.keyboardShortcut("i", modifiers: [])
            Button("Exit") { dismiss() }.keyboardShortcut(.escape, modifiers: [])
        }
        .opacity(0)
        .frame(width: 0, height: 0)
        .accessibilityHidden(true)
    }

    // MARK: pages

    private func stepPage(idx: Int, step: Step) -> some View {
        GeometryReader { geo in
            if twoPane {
                HStack(alignment: .top, spacing: 0) {
                    stepColumn(idx: idx, step: step, minHeight: geo.size.height)
                        .frame(maxWidth: .infinity)
                    Divider()
                    stepIngredientsPane(step: step)
                        .frame(width: min(380, geo.size.width * 0.36))
                }
            } else {
                stepColumn(idx: idx, step: step, minHeight: geo.size.height)
            }
        }
    }

    /// Centred when the step fits, scrollable when it doesn't (long steps, landscape,
    /// large type) — a fixed centre used to clip the timer off the bottom.
    private func stepColumn(idx: Int, step: Step, minHeight: CGFloat) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Theme.Space.xl) {
                Text("Step \(idx + 1)")
                    .font(Typography.mono(16, weight: .semibold)).foregroundStyle(Theme.accent)
                    .id(idx)
                    .transition(Motion.advanceTransition(direction: direction))
                Text(StepText.attributed(step.text))
                    .font(Typography.display(30, weight: .regular))
                    .foregroundStyle(Theme.ink)
                    .fixedSize(horizontal: false, vertical: true)
                if let t = step.timerSeconds {
                    CookTimerView(slug: recipe.slug, title: recipe.title, step: idx,
                                  stepCount: steps.count, seconds: t)
                }
                // In one column the ingredients pane is not on screen, and the pane is
                // where the gluten banner lived — so raising the text size to an
                // accessibility size, which turns `twoPane` off, took the warning off
                // the cook screen entirely, on an iPad wide enough to show it. The only
                // other copy was inside the sheet, which a cook has to open. §1.
                if !twoPane { GlutenRiskBanner(risks: glutenRisks)
                GlutenMethodBanner(risks: methodRisks) }
                navButtons(idx: idx)
            }
            .padding(Theme.Space.xxl)
            .frame(maxWidth: 820, alignment: .leading)
            .frame(maxWidth: .infinity)
            .frame(minHeight: minHeight)
        }
    }

    /// The right pane: what this step names, then everything else, at the scale
    /// being cooked.
    private func stepIngredientsPane(step: Step) -> some View {
        let rows = scaledRows
        let mentioned = StepIngredients.mentioned(in: step.text, rows: rows)
        let mentionedIds = Set(mentioned.map(\.id))
        let rest = rows.filter { !mentionedIds.contains($0.id) }
        return ScrollView {
            VStack(alignment: .leading, spacing: Theme.Space.m) {
                GlutenRiskBanner(risks: glutenRisks)
                GlutenMethodBanner(risks: methodRisks)
                SectionHeaderLabel(text: mentioned.isEmpty ? "Ingredients" : "In this step")
                ForEach(mentioned) { row in ingredientLine(row, strong: true) }
                if !mentioned.isEmpty && !rest.isEmpty {
                    SectionHeaderLabel(text: "Everything").padding(.top, Theme.Space.s)
                }
                ForEach(rest) { row in ingredientLine(row, strong: mentioned.isEmpty) }
            }
            .padding(Theme.Space.xl)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .background(Theme.card.opacity(0.6))
        .accessibilityLabel("Ingredients for \(target) \(recipe.yieldWord)")
    }

    private func ingredientLine(_ row: ScaledRow, strong: Bool) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: Theme.Space.m) {
            Text(row.display)
                .font(Typography.mono(15, weight: .semibold))
                .foregroundStyle(strong ? Theme.inkAccent : Theme.faint)
                .frame(minWidth: 70, alignment: .leading)
            Text(row.name)
                .font(Typography.body(15))
                .foregroundStyle(strong ? Theme.ink : Theme.faint)
                .fixedSize(horizontal: false, vertical: true)
            if riskyNames.contains(row.name) { GlutenRiskMarker() }
        }
    }

    private func navButtons(idx: Int) -> some View {
        HStack(spacing: Theme.Space.l) {
            Button {
                go(to: max(0, idx - 1))
            } label: { Label("Back", systemImage: "chevron.left") }
                .buttonStyle(SecondaryButtonStyle())
                .disabled(idx == 0)
                .opacity(idx == 0 ? 0.4 : 1)

            Button {
                if idx == steps.count - 1 {
                    UserDefaults.standard.removeObject(forKey: posKey)
                    dismiss()
                } else {
                    go(to: idx + 1)
                }
            } label: { Label(idx == steps.count - 1 ? "Done" : "Next",
                             systemImage: idx == steps.count - 1 ? "checkmark" : "chevron.right") }
                .buttonStyle(PrimaryButtonStyle())
        }
    }

    private var pageDots: some View {
        HStack(spacing: 6) {
            ForEach(0..<steps.count, id: \.self) { i in
                Circle().fill(i == index ? Theme.primary : Theme.line)
                    .frame(width: 7, height: 7)
            }
        }
        .padding(.bottom, 10)
        .accessibilityHidden(true)
    }

    private var ingredientSheet: some View {
        NavigationStack {
            List {
                if !glutenRisks.isEmpty || !methodRisks.isEmpty {
                    GlutenRiskBanner(risks: glutenRisks)
                    GlutenMethodBanner(risks: methodRisks)
                        .listRowInsets(EdgeInsets())
                        .listRowBackground(Color.clear)
                }
                ForEach(Grouping.sections(scaledRows)) { section in
                    Section(section.name ?? "Ingredients") {
                        ForEach(section.rows) { row in
                            HStack {
                                Text(row.display).font(Typography.mono(15, weight: .semibold))
                                    .foregroundStyle(Theme.inkAccent).frame(minWidth: 70, alignment: .leading)
                                Text(row.name).font(Typography.body(15))
                                if riskyNames.contains(row.name) { GlutenRiskMarker() }
                            }
                        }
                    }
                    .paperRow()
                }
            }
            .paperList()
            .navigationTitle("\(target) \(recipe.yieldWord)")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { showIngredients = false } } }
        }
        .presentationDetents([.medium, .large])
    }

    // MARK: actions

    private func advance(_ delta: Int) {
        go(to: min(steps.count - 1, max(0, index + delta)))
    }

    /// Every step change goes through here, so the `advance` verb — and the direction
    /// it slides in — is decided in one place. A swipe on the TabView animates itself
    /// and sets the direction after the fact, in `onChange`.
    private func go(to step: Int) {
        guard steps.indices.contains(step), step != index else { return }
        direction = step > index ? 1 : -1
        withAnimation(Motion.advance.animation) { index = step }
    }

    private func toggleTimer() {
        guard let seconds = currentStep?.timerSeconds else { return }
        CookTimerView(slug: recipe.slug, title: recipe.title, step: index,
                      stepCount: steps.count, seconds: seconds)
            .toggle(in: timers)
    }

    private func perform(_ command: CookVoiceCommand) {
        switch command {
        case .next: advance(1)
        case .back: advance(-1)
        case .repeatStep: speakStep()
        case .timerStart:
            guard let seconds = currentStep?.timerSeconds else { return }
            let t = timers.ensure(slug: recipe.slug, title: recipe.title, step: index,
                                  stepCount: steps.count, total: TimeInterval(seconds))
            if t.isDone(at: timers.now) { timers.reset(id: t.id) }
            timers.start(id: t.id)
        case .timerPause: timers.pause(id: currentTimerId)
        case .timerReset: timers.reset(id: currentTimerId)
        }
    }

    private func toggleVoice() {
        if voiceOn {
            voiceOn = false
            recognizer.stop()
            return
        }
        voiceOn = true
        voiceStream = CookVoiceStream()
        // No category patching here any more: `KitchenAudioSession` widens to
        // `.playAndRecord` on its own the moment `Speech` also claims the session.
        Task { await recognizer.start(language: .en) }
    }

    /// Read the step you are on, in the language the household dictates in — the
    /// recipe itself does not record its language (the lens only ever translates *to*
    /// English), so the capture language is the best signal there is.
    private func speakStep() {
        guard let step = currentStep else { return }
        let text = step.text.replacingOccurrences(of: "**", with: "")
        speech.speak(text, lang: config.captureLanguage.rawValue)
    }
}

private extension CookTimerView {
    /// The view's own toggle needs its environment; from a keyboard shortcut we have the
    /// centre in hand instead.
    func toggle(in center: TimerCenter) {
        let id = CookTimer.id(slug: slug, step: step)
        if center.timer(slug: slug, step: step)?.isRunning == true {
            center.pause(id: id)
        } else {
            let t = center.ensure(slug: slug, title: title, step: step, stepCount: stepCount,
                                  total: TimeInterval(seconds))
            if t.isDone(at: center.now) { center.reset(id: id) }
            center.start(id: id)
        }
    }
}
