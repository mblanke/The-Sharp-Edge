import Foundation

/// What travels with a recipe when you pick it up on another device: the scale you
/// are cooking at, the step you are on, and the timers that are running.
///
/// The contract is a URL query, because it has to work in four directions —
/// iPad → phone through Handoff, web → web by pasting a link, web → the native app
/// through `sharpedge://` (the tailnet is plain HTTP, so there is no AASA and no
/// browser Handoff), and the native app → a browser. `web/src/lib/handoff.ts` is the
/// other half and this is byte-for-byte the same shape:
///
///     /r/<slug>?yield=6
///     /r/<slug>/cook?yield=6&step=3&t=3:1726600000,5:p540
///
/// `yield` is the target the stepper is on; `step` is the number a cook reads on
/// screen (1-based, like `Route`'s); `t` lists timers as `stepIndex:endAt:total` in
/// epoch seconds while running, or `stepIndex:p<left>:total` in seconds while paused.
/// `total` is the step's own length: without it the receiving side has to infer one
/// from what is left, which for a paused timer makes them equal, and "paused with
/// everything left" is how both clients spell *idle* — so the timer arrived and was
/// then hidden. It is optional when reading, because it joined the shape later — and those
/// step indexes are 0-based, because that is what a timer's id is built from.
///
/// Everything here is pure. The only judgement is in `TimerCenter.adopt`.
struct HandoffPayload: Codable, Equatable {
    var slug: String
    /// The target yield on the stepper. Never below 1.
    var yield: Int
    /// 1-based, as a cook reads it; nil when cook mode is not open.
    var step: Int?
    /// Reuses the widget's timer line, so one shape describes a timer leaving this
    /// process whichever way it leaves.
    var timers: [TimerLine] = []

    /// Where the JSON rides in an `NSUserActivity`. `slug` is kept beside it for
    /// builds that predate this, which read that key and nothing else.
    static let payloadKey = "payload"
    static let slugKey = "slug"

    var opensCookMode: Bool { step != nil }

    // MARK: - Building

    /// `yield=6&step=3&t=3%3A1726600000%2C5%3Ap540`, escaped exactly as the web's
    /// `URLSearchParams` escapes it, so the two sides produce identical links.
    var query: String {
        var parts = ["yield=\(max(1, yield))"]
        if let step { parts.append("step=\(step)") }
        if !timers.isEmpty {
            let list = timers.map { line -> String in
                let span = line.total.map { ":\(Int($0.rounded()))" } ?? ""
                if let endAt = line.endAt {
                    return "\(line.step):\(Int(endAt.timeIntervalSince1970.rounded()))\(span)"
                }
                return "\(line.step):p\(Int(line.left.rounded()))\(span)"
            }.joined(separator: ",")
            parts.append("t=" + Self.escape(list))
        }
        return parts.joined(separator: "&")
    }

    /// The path the web app serves.
    var webPath: String { opensCookMode ? "/r/\(slug)/cook" : "/r/\(slug)" }

    /// The web page, for a Mac picking this up in a browser. Nil when there is no
    /// web app to point at.
    func webURL(base: URL?) -> URL? {
        guard let base else { return nil }
        return URL(string: base.absoluteString.trimmingTrailingSlash() + webPath + "?" + query)
    }

    /// The native-app link. The same query on `Route`'s own grammar, which ignores
    /// the parts it does not know.
    var appURL: URL {
        let host = opensCookMode ? "cook" : "r"
        return URL(string: "\(Route.scheme)://\(host)/\(slug)?\(query)")
            ?? Route.recipeURL(slug)
    }

    /// The `userInfo` an `NSUserActivity` carries: the JSON, plus the bare slug an
    /// older build knows how to read.
    var userInfo: [String: Any] {
        var info: [String: Any] = [Self.slugKey: slug]
        if let data = try? Self.encoder.encode(self),
           let json = String(data: data, encoding: .utf8) {
            info[Self.payloadKey] = json
        }
        return info
    }

    // MARK: - Parsing

    /// A `sharpedge://` link or a web URL. Nil when it is neither a recipe nor a cook
    /// link — a junk query is not: a link that half-parses still opens the recipe,
    /// which is the part that matters.
    static func parse(url: URL) -> HandoffPayload? {
        guard let parts = URLComponents(url: url, resolvingAgainstBaseURL: false) else { return nil }
        let items = parts.queryItems ?? []

        let slug: String
        let cook: Bool
        if parts.scheme?.lowercased() == Route.scheme {
            guard let host = parts.host?.lowercased(),
                  let first = parts.path.split(separator: "/").first else { return nil }
            switch host {
            case "r": cook = false
            case "cook": cook = true
            default: return nil
            }
            slug = String(first)
        } else {
            // A web URL: /r/<slug> or /r/<slug>/cook, wherever the app is mounted.
            let segments = parts.path.split(separator: "/").map(String.init)
            guard let r = segments.firstIndex(of: "r"), segments.count > r + 1 else { return nil }
            slug = segments[r + 1]
            cook = segments.count > r + 2 && segments[r + 2] == "cook"
        }
        guard !slug.isEmpty else { return nil }

        func value(_ name: String) -> String? {
            items.first { $0.name == name }?.value
        }

        let yield = value("yield").flatMap(Int.init).map { max(1, $0) } ?? 1
        // A step below 1 is not a step a cook reads; the web drops it too.
        let step = cook ? value("step").flatMap(Int.init).flatMap({ $0 >= 1 ? $0 : nil }) : nil
        return HandoffPayload(slug: slug, yield: yield, step: step,
                              timers: parseTimers(value("t"), slug: slug))
    }

    /// The JSON if this build wrote it, else the slug an older one did, else the URL.
    static func parse(activity: NSUserActivity) -> HandoffPayload? {
        if let json = activity.userInfo?[payloadKey] as? String,
           let data = json.data(using: .utf8),
           let payload = try? decoder.decode(HandoffPayload.self, from: data) {
            return payload
        }
        if let slug = activity.userInfo?[slugKey] as? String, !slug.isEmpty {
            return HandoffPayload(slug: slug, yield: 1)
        }
        return activity.webpageURL.flatMap(parse(url:))
    }

    /// `3:1726600000,5:p540`. Every entry that does not make sense is dropped rather
    /// than failing the whole hand-over — a timer that fails to travel is a timer you
    /// restart, not a recipe you cannot open.
    static func parseTimers(_ raw: String?, slug: String) -> [TimerLine] {
        guard let raw, !raw.isEmpty else { return [] }
        return raw.split(separator: ",").compactMap { entry -> TimerLine? in
            let parts = entry.split(separator: ":", maxSplits: 2, omittingEmptySubsequences: false)
            guard parts.count >= 2, let step = Int(parts[0]), step >= 0 else { return nil }
            let value = String(parts[1])
            let id = CookTimer.id(slug: slug, step: step)
            // Absent on a link built before `total` joined the shape; a bad one is
            // dropped on its own rather than costing the timer.
            var total: TimeInterval?
            if parts.count == 3, let parsed = Double(parts[2]), parsed > 0 { total = parsed }
            if value.hasPrefix("p") {
                guard let left = Double(value.dropFirst()), left >= 0 else { return nil }
                return TimerLine(id: id, slug: slug, title: "", step: step, endAt: nil,
                                 left: left, total: total)
            }
            guard let epoch = Double(value), epoch > 0 else { return nil }
            let endAt = Date(timeIntervalSince1970: epoch)
            return TimerLine(id: id, slug: slug, title: "", step: step, endAt: endAt,
                             left: max(0, endAt.timeIntervalSinceNow), total: total)
        }
    }

    // MARK: - private

    /// `URLSearchParams` percent-encodes `:` and `,`; `URLComponents` leaves them be.
    /// Both decode the same, but matching the web's bytes keeps the two sides'
    /// fixtures comparable.
    private static func escape(_ value: String) -> String {
        value.replacingOccurrences(of: ":", with: "%3A")
             .replacingOccurrences(of: ",", with: "%2C")
    }

    static let encoder: JSONEncoder = {
        let e = JSONEncoder()
        e.dateEncodingStrategy = .iso8601
        e.outputFormatting = [.sortedKeys]
        return e
    }()

    static let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.dateDecodingStrategy = .iso8601
        return d
    }()
}

private extension String {
    func trimmingTrailingSlash() -> String {
        hasSuffix("/") ? String(dropLast()) : self
    }
}

/// Where the web app is, given where the API is.
///
/// The app is configured with the API's URL, and the two services are published on
/// fixed host ports by this deployment's compose file (CLAUDE.md §2: web 3010, api
/// 8010). That mapping is the only thing that turns one into the other, so it lives
/// here, in one function, rather than being guessed at three call sites. A base on
/// any other port is returned unchanged — a guess in that case would be worse than
/// the honest answer, and the only thing lost is a browser fallback.
enum HandoffWeb {
    static let apiPort = 8010
    static let webPort = 3010

    static func base(apiBase: URL?) -> URL? {
        guard let apiBase, var parts = URLComponents(url: apiBase, resolvingAgainstBaseURL: false)
        else { return apiBase }
        guard parts.port == apiPort else { return apiBase }
        parts.port = webPort
        return parts.url ?? apiBase
    }
}
