import Foundation

/// Saved texts can have blanks: "Hi [NAME], your order [ORDER] left today." When such a text is picked, the window
/// shows one form with every blank and the finished text next to it. A blank is only filled in ahead with a fresh copy
/// that fits, with its age beside it, because a wrong customer's number in a finished text is worse than an empty blank.
struct Filling {
    let clip: Clip
    let blanks: [String]
    var values: [String: String] = [:]
    var offers: [String: [Clip]] = [:]      // recent copies to choose from, newest first
    var at = 0                              // the blank with the cursor
    let started: Date

    var current: String { blanks[at] }
    var nextEmpty: Int? { blanks.indices.first { $0 > at && value(blanks[$0]).isEmpty } }
    func value(_ blank: String) -> String { (values[blank] ?? "").trimmingCharacters(in: .whitespacesAndNewlines) }
    func offer(_ blank: String) -> Clip? { offers[blank]?.first { $0.text == value(blank) } }

    var result: Clip {
        var filled = clip
        filled.text = pieces.map(\.text).joined()
        return filled
    }

    /// Nil when there is nothing to ask. Only texts with a name, so copied code with [KEY] in it is left alone.
    init?(_ clip: Clip, now: Date) {
        guard clip.kept, !clip.name.isEmpty, clip.kind == .text else { return nil }
        self.clip = clip
        started = now
        blanks = Self.blanks(in: clip.text)
        if blanks.isEmpty { return nil }
    }

    /// The text in parts, so the window can mark the blanks. An empty one keeps its brackets.
    var pieces: [(text: String, blank: String?)] {
        var parts: [(String, String?)] = [], end = 0
        let whole = clip.text as NSString
        for m in Self.pattern.matches(in: clip.text, range: NSRange(location: 0, length: whole.length)) {
            let blank = whole.substring(with: m.range(at: 1)), value = value(blank)
            parts.append((whole.substring(with: NSRange(location: end, length: m.range.location - end)), nil))
            parts.append((value.isEmpty ? whole.substring(with: m.range) : value, blank))
            end = m.range.location + m.range.length
        }
        return parts + [(whole.substring(from: end), nil)]
    }

    // Capitals in square brackets. Each one is asked for once, also when it appears twice.
    private static let pattern = try! NSRegularExpression(pattern: "\\[(\\p{Lu}[\\p{Lu}\\d _]{1,30})\\]")

    static func blanks(in text: String) -> [String] {
        var found: [String] = []
        for m in pattern.matches(in: text, range: NSRange(text.startIndex..., in: text)) {
            let name = (text as NSString).substring(with: m.range(at: 1))
            if !found.contains(name) { found.append(name) }
        }
        return found
    }

    /// What the blanks learned: the shape of the last number in each, never the number itself, and when a value was last used.
    /// The second is forgotten when the app quits, so copies from before "since", the start of the app, are not filled in.
    struct Memory { var shapes: [String: String] = [:]; var used: [String: Date] = [:]; var since = Date.distantPast }

    /// Offers recent copies for every blank. Fills in ahead only a copy from the last half hour that fits
    /// and did not already go into a text: that one probably belongs to the last customer. A copy that fits two blanks
    /// is only offered, nobody knows which one it is for.
    mutating func offerCopies(_ recent: [Clip], _ memory: Memory, now: Date) {
        let short = recent.filter { ($0.kind == .text || $0.kind == .link) && $0.text.count <= 200 }.map { clip in
            var c = clip
            c.text = c.text.trimmingCharacters(in: .whitespacesAndNewlines)
            return c
        }.filter { !$0.text.contains(where: \.isNewline) }
        func takes(_ blank: String, _ copy: Clip) -> Bool {
            let kind = Self.kind(blank)
            return kind == Self.kind(of: copy) && (kind != .number || memory.shapes[blank] == nil || memory.shapes[blank] == Self.shape(copy.text))
        }
        for blank in blanks {
            let kind = Self.kind(blank)
            let fitting = short.filter { kind == .any ? $0.kind == .text && $0.text.count <= 60 : Self.kind(of: $0) == kind }
            offers[blank] = Array(fitting.prefix(3))
            guard kind != .any, value(blank).isEmpty else { continue }
            values[blank] = fitting.first { copy in
                now.timeIntervalSince(copy.used) < 1800 && copy.used > memory.used[copy.text] ?? memory.since
                    && blanks.filter { takes($0, copy) } == [blank]
            }?.text
        }
    }

    func remember(in memory: inout Memory, now: Date) {
        for blank in blanks where !value(blank).isEmpty {
            memory.used[value(blank)] = now
            if Self.kind(blank) == .number { memory.shapes[blank] = Self.shape(value(blank)) }
        }
    }

    private enum Kind { case link, mail, number, any }

    private static func kind(_ blank: String) -> Kind {
        func has(_ words: [String]) -> Bool { words.contains { blank.contains($0) } }
        return has(Words.linkBlanks) ? .link : has(Words.mailBlanks) ? .mail : has(Words.numberBlanks) ? .number : .any
    }

    private static func kind(of clip: Clip) -> Kind {
        if clip.kind == .link { return .link }
        if clip.text.range(of: "^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$", options: .regularExpression) != nil { return .mail }
        return clip.text.count <= 40 && !clip.text.contains(where: \.isWhitespace) && clip.text.filter(\.isNumber).count >= 3 ? .number : .any
    }

    /// "AB-12-34567" becomes "AA-99-99999", so a postcode is not offered where order numbers go.
    static func shape(_ s: String) -> String { String(s.map { $0.isNumber ? "9" : $0.isLetter ? "A" : $0 }) }
}
