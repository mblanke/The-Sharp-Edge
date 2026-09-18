import Combine
import Foundation
import UIKit
import UserNotifications

/// One cook timer, keyed by recipe step. Wall-clock based: `endAt` is a date, so a
/// timer that ran while the app was suspended is exactly as far along as the oven.
struct CookTimer: Codable, Equatable, Identifiable {
    var slug: String
    var title: String
    /// 0-based step index.
    var step: Int
    /// How many steps the recipe has, for "step 3 of 7" on the lock screen. 0 when the
    /// caller did not know — an ad-hoc timer, or one saved by an older build.
    var stepCount: Int = 0
    var total: TimeInterval
    /// Set while running; nil while paused or idle.
    var endAt: Date?
    /// Seconds left while paused (== total while idle).
    var left: TimeInterval
    /// Completion has been announced — never announce twice.
    var fired = false
    /// Seconds added with "+1 min" since the last start or reset. Kept apart from
    /// `total`, which stays the step's own duration so `ensure` still recognises the
    /// timer, and so a paused timer extended past `total` is not taken for one that
    /// never ran.
    var extended: TimeInterval = 0

    enum CodingKeys: String, CodingKey {
        case slug, title, step, stepCount, total, endAt, left, fired, extended
    }

    var id: String { CookTimer.id(slug: slug, step: step) }
    static func id(slug: String, step: Int) -> String { "\(slug)#\(step)" }

    var label: String { "\(title) · step \(step + 1)" }
    var isRunning: Bool { endAt != nil }
    /// The length the ring drains against: the step's duration plus what was added.
    var span: TimeInterval { total + extended }

    func remaining(at now: Date) -> TimeInterval {
        guard let endAt else { return left }
        return max(0, endAt.timeIntervalSince(now))
    }
    func isDone(at now: Date) -> Bool { remaining(at: now) <= 0 }
    /// Never started or reset: not worth a tray row.
    func isIdle(at now: Date) -> Bool {
        endAt == nil && extended == 0 && left >= total && !isDone(at: now)
    }
}

extension CookTimer {
    /// Lenient on the fields added after the first build shipped, so a timer that was
    /// running through an update is still running after it.
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        slug = try c.decode(String.self, forKey: .slug)
        title = try c.decode(String.self, forKey: .title)
        step = try c.decode(Int.self, forKey: .step)
        stepCount = try c.decodeIfPresent(Int.self, forKey: .stepCount) ?? 0
        total = try c.decode(TimeInterval.self, forKey: .total)
        endAt = try c.decodeIfPresent(Date.self, forKey: .endAt)
        left = try c.decode(TimeInterval.self, forKey: .left)
        fired = try c.decodeIfPresent(Bool.self, forKey: .fired) ?? false
        extended = try c.decodeIfPresent(TimeInterval.self, forKey: .extended) ?? 0
    }
}

/// Seam for the system notification centre so tests never touch it.
protocol TimerNotifier {
    func requestAuthorization()
    func schedule(_ timer: CookTimer, at fireDate: Date)
    func cancel(id: String)
}

/// Seam for the Live Activity, beside the notifier. `start` puts a timer on the lock
/// screen, `update` follows every change to it, `end` takes it off — lingering when
/// it fired so the cook sees "done", at once when it was dismissed or reset.
///
/// Main-actor, like the store that drives it: ActivityKit's own objects are, and a
/// banner must never be updated from a different moment than the list it mirrors.
@MainActor
protocol TimerActivityBridge {
    func start(_ timer: CookTimer)
    func update(_ timer: CookTimer)
    func end(_ timer: CookTimer, fired: Bool)
}

/// The default: no lock screen. Tests and previews run on this.
@MainActor
struct NoActivityBridge: TimerActivityBridge {
    func start(_ timer: CookTimer) {}
    func update(_ timer: CookTimer) {}
    func end(_ timer: CookTimer, fired: Bool) {}
}

/// App-level timer store. Injected once at the root; cook mode and the tray both read
/// it, so a 40-minute braise keeps counting after the cook moves on to the salad.
///
/// Persists to the App Group suite so the widgets can read the same list; every save
/// also publishes a `WidgetSnapshot`, and every change is mirrored to the Live
/// Activity through the bridge.
@MainActor
final class TimerCenter: ObservableObject {
    @Published private(set) var timers: [CookTimer] = []
    /// Views render remaining time against this; the ticker advances it once a second.
    @Published private(set) var now: Date

    static let storageKey = "sharpedge.timers"

    /// The one instance the app runs on. Every window (Stage Manager) and every screen
    /// reads the same list, so a timer started in one window is visible in the other.
    #if canImport(ActivityKit)
    static let shared = TimerCenter(activity: LiveActivityBridge())
    #else
    static let shared = TimerCenter()
    #endif

    #if DEBUG
    /// A scratch store for tests, so a Siri phrase under test never starts a real
    /// timer on the simulator the app is also running on. Nothing else sets this.
    static var forTesting: TimerCenter?
    #endif

    /// The store an intent acts on: the app's own, or a test's scratch one.
    static var active: TimerCenter {
        #if DEBUG
        if let forTesting { return forTesting }
        #endif
        return shared
    }

    /// Point the Live Activity's buttons at this store. Called once at launch; in the
    /// widget process nothing installs these and `perform` does nothing, which is
    /// correct — the system runs a `LiveActivityIntent` in the app.
    static func installIntentActions() {
        TimerActions.toggle = { id in TimerCenter.active.toggle(id: id) }
        TimerActions.extend = { id, seconds in TimerCenter.active.extend(id: id, by: seconds) }
    }

    private let clock: () -> Date
    private let defaults: UserDefaults
    private let notifier: TimerNotifier
    private let activity: TimerActivityBridge
    private let snapshotURL: URL?
    private var ticker: Timer?
    private var lifecycle: AnyCancellable?

    /// - Parameters:
    ///   - defaults: where the list lives — the App Group suite, so widgets can read it.
    ///   - legacy: where it lived before the App Group existed; migrated from once.
    ///   - activity: the Live Activity; nil is the no-op, which keeps tests and
    ///     previews off the lock screen. A default argument cannot build one — a
    ///     default expression is evaluated outside this class's main-actor isolation.
    ///   - snapshotURL: the widget snapshot to publish into; nil publishes nothing.
    init(clock: @escaping () -> Date = Date.init,
         defaults: UserDefaults = AppGroup.defaults,
         legacy: UserDefaults = .standard,
         notifier: TimerNotifier? = nil,
         activity: TimerActivityBridge? = nil,
         snapshotURL: URL? = WidgetBridge.snapshotURL,
         ticking: Bool = true) {
        self.clock = clock
        self.defaults = defaults
        self.notifier = notifier ?? UserNotificationTimerNotifier()
        self.activity = activity ?? NoActivityBridge()
        self.snapshotURL = snapshotURL
        self.now = clock()
        Self.migrate(from: legacy, to: defaults)
        self.timers = Self.load(from: defaults)
        guard ticking else { return }
        ticker = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.tick() }
        }
        // Coming back from the background: settle up immediately, not next second.
        lifecycle = NotificationCenter.default
            .publisher(for: UIApplication.willEnterForegroundNotification)
            .sink { [weak self] _ in self?.tick() }
    }

    // MARK: reads

    func timer(slug: String, step: Int) -> CookTimer? {
        timers.first { $0.id == CookTimer.id(slug: slug, step: step) }
    }

    func timer(id: String) -> CookTimer? { timers.first { $0.id == id } }

    /// Running, paused mid-way, or finished and not yet dismissed.
    func active(at now: Date? = nil) -> [CookTimer] {
        let at = now ?? self.now
        return timers.filter { !$0.isIdle(at: at) }
    }

    // MARK: writes

    /// Find or create the timer for a step. Creating does not start it. A step whose
    /// duration changed (new recipe version) gets a fresh timer.
    @discardableResult
    func ensure(slug: String, title: String, step: Int, stepCount: Int = 0, total: TimeInterval) -> CookTimer {
        if let i = index(of: CookTimer.id(slug: slug, step: step)), timers[i].total == total {
            // An older timer may not know how long the recipe is; teach it, quietly.
            if timers[i].stepCount == 0 && stepCount > 0 {
                timers[i].stepCount = stepCount
                save()
            }
            return timers[i]
        }
        let fresh = CookTimer(slug: slug, title: title, step: step, stepCount: stepCount,
                              total: total, endAt: nil, left: total)
        if let stale = timer(id: fresh.id) {
            activity.end(stale, fired: false)
            notifier.cancel(id: stale.id)
        }
        timers.removeAll { $0.id == fresh.id }
        timers.append(fresh)
        save()
        return fresh
    }

    func start(id: String) {
        let now = clock()
        guard let i = index(of: id), timers[i].endAt == nil, timers[i].left > 0 else { return }
        // Resuming a paused timer continues its banner; a first start (or one after a
        // reset) puts a new one up.
        let resuming = !timers[i].isIdle(at: now)
        notifier.requestAuthorization()
        let fireDate = now.addingTimeInterval(timers[i].left)
        timers[i].endAt = fireDate
        timers[i].fired = false
        notifier.schedule(timers[i], at: fireDate)
        save()
        resuming ? activity.update(timers[i]) : activity.start(timers[i])
    }

    func pause(id: String) {
        let now = clock()
        guard let i = index(of: id), let endAt = timers[i].endAt else { return }
        timers[i].left = max(0, endAt.timeIntervalSince(now))
        timers[i].endAt = nil
        notifier.cancel(id: id)
        save()
        activity.update(timers[i])
    }

    /// Pause a running timer, resume a paused one — what the tray's button and the
    /// Live Activity's button both mean.
    func toggle(id: String) {
        guard let t = timer(id: id) else { return }
        t.isRunning ? pause(id: id) : start(id: id)
    }

    /// Give a timer more time: a running one ends later, a paused one holds more. A
    /// timer that had already finished runs again from now, and fires again.
    func extend(id: String, by seconds: TimeInterval) {
        guard seconds > 0, let i = index(of: id) else { return }
        let now = clock()
        let wasFired = timers[i].fired
        timers[i].extended += seconds
        if let endAt = timers[i].endAt {
            let newEnd = max(endAt, now).addingTimeInterval(seconds)
            timers[i].endAt = newEnd
            timers[i].fired = false
            notifier.cancel(id: id)
            notifier.schedule(timers[i], at: newEnd)
        } else {
            timers[i].left += seconds
            timers[i].fired = false
        }
        save()
        // A finished timer's banner has already ended; more time means a new one.
        wasFired ? activity.start(timers[i]) : activity.update(timers[i])
    }

    func reset(id: String) {
        guard let i = index(of: id) else { return }
        timers[i].endAt = nil
        timers[i].left = timers[i].total
        timers[i].fired = false
        timers[i].extended = 0
        notifier.cancel(id: id)
        save()
        // Idle timers have no tray row, so they have no banner either.
        activity.end(timers[i], fired: false)
    }

    func remove(id: String) {
        let gone = timer(id: id)
        timers.removeAll { $0.id == id }
        notifier.cancel(id: id)
        save()
        if let gone { activity.end(gone, fired: false) }
    }

    /// Timers handed over from another device (`HandoffPayload`).
    ///
    /// The rule is **the timer that ends later wins**, where a paused timer ends
    /// never: picking the goulash up on a phone must not shorten the braise the iPad
    /// has been counting, and must not stop it because the phone's copy was paused.
    /// Between two paused timers the arriving one wins — that is the hand-over.
    ///
    /// A line arrives without a title — the URL cannot carry one — and `title` fills it.
    /// It does carry a length now (`step:endAt:total`); a link from an older build does
    /// not, and then the remaining time stands in for it, which only changes how full
    /// the ring looks.
    func adopt(_ lines: [TimerLine], title fallbackTitle: String? = nil) {
        let now = clock()
        var changed = false
        for line in lines {
            let id = line.id.isEmpty ? CookTimer.id(slug: line.slug, step: line.step) : line.id
            let arriving = line.endAt ?? .distantPast
            if let i = index(of: id) {
                let standing = timers[i].endAt ?? .distantPast
                // A running timer already ending later than the arriving one stays.
                if standing > arriving { continue }
                timers[i].endAt = line.endAt
                if line.endAt == nil { timers[i].left = max(0, line.left) }
                timers[i].fired = false
                // A timer extended on the other device is still that length here.
                if let total = line.total, total > timers[i].total {
                    timers[i].extended = total - timers[i].total
                }
                notifier.cancel(id: id)
                if let endAt = line.endAt, endAt > now {
                    notifier.requestAuthorization()
                    notifier.schedule(timers[i], at: endAt)
                }
                activity.update(timers[i])
            } else {
                let remaining = line.endAt.map { max(0, $0.timeIntervalSince(now)) } ?? max(0, line.left)
                // `left` is what a paused timer holds, so it must be the remaining
                // time — a timer arriving paused mid-way has to read as paused
                // mid-way, not as one that was never started.
                let fresh = CookTimer(slug: line.slug,
                                      title: line.title.isEmpty ? (fallbackTitle ?? line.slug) : line.title,
                                      step: line.step, total: line.total ?? max(remaining, 1),
                                      endAt: line.endAt, left: remaining)
                timers.append(fresh)
                if let endAt = line.endAt, endAt > now {
                    notifier.requestAuthorization()
                    notifier.schedule(fresh, at: endAt)
                    activity.start(fresh)
                }
            }
            changed = true
        }
        if changed { save() }
    }

    /// The timers worth handing to another device with this recipe: the ones that are
    /// actually on, not every step that has ever been opened.
    func handoffLines(slug: String) -> [TimerLine] {
        let now = clock()
        return timers
            .filter { $0.slug == slug && !$0.isIdle(at: now) && !$0.isDone(at: now) }
            .map { TimerLine(id: $0.id, slug: $0.slug, title: $0.title, step: $0.step,
                             endAt: $0.endAt, left: $0.remaining(at: now), total: $0.span) }
    }

    /// Advance the clock; announce each completion exactly once.
    @discardableResult
    func tick() -> [CookTimer] {
        let now = clock()
        self.now = now
        var finished: [CookTimer] = []
        for i in timers.indices where !timers[i].fired && timers[i].isRunning && timers[i].isDone(at: now) {
            timers[i].fired = true
            finished.append(timers[i])
        }
        if !finished.isEmpty {
            save()
            announce()
            finished.forEach { activity.end($0, fired: true) }
        }
        return finished
    }

    // MARK: private

    private func index(of id: String) -> Int? { timers.firstIndex { $0.id == id } }

    private func save() {
        if let data = try? JSONEncoder().encode(timers) {
            defaults.set(data, forKey: Self.storageKey)
        }
        WidgetBridge.publish(timers: timers, at: clock(), to: snapshotURL)
    }

    private static func load(from defaults: UserDefaults) -> [CookTimer] {
        guard let data = defaults.data(forKey: storageKey),
              let list = try? JSONDecoder().decode([CookTimer].self, from: data) else { return [] }
        return list
    }

    /// One-time move of the list from `.standard` into the App Group suite, so a timer
    /// started before the widgets existed survives the update. Only when the suite has
    /// nothing and the old key exists; the old key is removed so it cannot win twice.
    private static func migrate(from legacy: UserDefaults, to defaults: UserDefaults) {
        guard legacy !== defaults,
              defaults.data(forKey: storageKey) == nil,
              let old = legacy.data(forKey: storageKey) else { return }
        defaults.set(old, forKey: storageKey)
        legacy.removeObject(forKey: storageKey)
    }

    /// In the foreground the scheduled notification still presents (see the delegate),
    /// which is the sound; this is the buzz.
    private func announce() {
        Haptics.done()
    }
}

// MARK: - System notifications

/// A timer that ends while the iPad is locked has to be heard. Local notifications
/// are the only thing that fires from a suspended app, so every start schedules one
/// and every pause/reset/dismiss cancels it.
final class UserNotificationTimerNotifier: NSObject, TimerNotifier, UNUserNotificationCenterDelegate {
    private let center = UNUserNotificationCenter.current()
    private var asked = false

    override init() {
        super.init()
        center.delegate = self
    }

    func requestAuthorization() {
        guard !asked else { return }
        asked = true
        center.requestAuthorization(options: [.alert, .sound]) { _, _ in }
    }

    func schedule(_ timer: CookTimer, at fireDate: Date) {
        let content = UNMutableNotificationContent()
        content.title = timer.label
        content.body = "Timer done."
        content.sound = .default
        content.interruptionLevel = .timeSensitive
        let seconds = max(1, fireDate.timeIntervalSinceNow)
        let trigger = UNTimeIntervalNotificationTrigger(timeInterval: seconds, repeats: false)
        center.add(UNNotificationRequest(identifier: timer.id, content: content, trigger: trigger))
    }

    func cancel(id: String) {
        center.removePendingNotificationRequests(withIdentifiers: [id])
        center.removeDeliveredNotifications(withIdentifiers: [id])
    }

    /// Present while the app is open too — the cook is looking at a different step,
    /// not at the timer.
    func userNotificationCenter(_ center: UNUserNotificationCenter,
                                willPresent notification: UNNotification,
                                withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        completionHandler([.banner, .sound, .list])
    }
}
