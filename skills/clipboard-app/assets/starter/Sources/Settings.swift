import AppKit

/// Everything personal lives in settings.json, outside the app. Changing it needs no rebuild,
/// so macOS keeps its permissions. A missing key means the default below.
struct Settings: Codable, Equatable {
    var shortcut = "ctrl+option+v"
    var enter = "copy"                  // "copy" or "paste"
    var layout = "compact"              // "compact", "detailed" or "saved"
    var save = ["text"]                 // any of "text", "images", "files"
    var keepDays = 30                   // calendar days: 1 = gone at midnight, 0 = until the user deletes it
    var maxEntries = 0                  // 0 = no limit
    var keepImageDays = 0               // pictures only: days until they go, 0 = as long as everything else
    var maxImageMB = 20                 // per image
    var maxImagesTotalMB = 500          // all images together
    var cleanShortCopies = false        // one short line or a link loses its formatting right when it is copied
    var skipApps: [String] = []         // added to the built-in list of password apps
    var skipText: [String] = []         // regular expressions, a copy that contains one is not stored
    var skipSecretLookalikes = true     // keys, tokens, card numbers
    var allowLookalikesFrom: [String] = []
    var iconClick = "menu"              // "menu" or "window"
    var openOn = "active"               // "active" screen or the screen with the "mouse"
    var dockIcon = false                // an icon in the Dock and buttons with words, for people who click
    var textSize = 13.0                 // 11 to 30, the window grows with it
    var monospace = false
    var startAtLogin = false            // true switches it on once, after that the menu decides
    var startPaused = false             // before the user first chose Pause or Resume

    static let textSizes = 11.0...30.0

    init() {}

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func get<T: Decodable>(_ key: CodingKeys, _ fallback: T) throws -> T {
            c.contains(key) ? try c.decode(T.self, forKey: key) : fallback      // null is a mistake, not the default
        }
        let d = Settings()
        shortcut = try get(.shortcut, d.shortcut)
        enter = try get(.enter, d.enter)
        layout = try get(.layout, d.layout)
        save = try get(.save, d.save)
        keepDays = try get(.keepDays, d.keepDays)
        maxEntries = try get(.maxEntries, d.maxEntries)
        keepImageDays = try get(.keepImageDays, d.keepImageDays)
        maxImageMB = try get(.maxImageMB, d.maxImageMB)
        maxImagesTotalMB = try get(.maxImagesTotalMB, d.maxImagesTotalMB)
        cleanShortCopies = try get(.cleanShortCopies, d.cleanShortCopies)
        skipApps = try get(.skipApps, d.skipApps)
        skipText = try get(.skipText, d.skipText)
        skipSecretLookalikes = try get(.skipSecretLookalikes, d.skipSecretLookalikes)
        allowLookalikesFrom = try get(.allowLookalikesFrom, d.allowLookalikesFrom)
        iconClick = try get(.iconClick, d.iconClick)
        openOn = try get(.openOn, d.openOn)
        dockIcon = try get(.dockIcon, d.dockIcon)
        textSize = try get(.textSize, d.textSize)
        monospace = try get(.monospace, d.monospace)
        startAtLogin = try get(.startAtLogin, d.startAtLogin)
        startPaused = try get(.startPaused, d.startPaused)
    }

    /// Values that are not allowed. A typo must not silently mean "default" or another number.
    var problems: [String] {
        var p: [String] = []
        if !["copy", "paste"].contains(enter) { p.append("enter: \(enter)") }
        if !["compact", "detailed", "saved"].contains(layout) { p.append("layout: \(layout)") }
        if !["menu", "window"].contains(iconClick) { p.append("iconClick: \(iconClick)") }
        if !["active", "mouse"].contains(openOn) { p.append("openOn: \(openOn)") }
        for s in save where !["text", "images", "files"].contains(s) { p.append("save: \(s)") }
        for s in skipText where s.isEmpty || (try? NSRegularExpression(pattern: s)) == nil { p.append("skipText: \(s)") }
        for (name, n, least) in [("keepDays", keepDays, 0), ("maxEntries", maxEntries, 0), ("keepImageDays", keepImageDays, 0),
                                 ("maxImageMB", maxImageMB, 1), ("maxImagesTotalMB", maxImagesTotalMB, 1)] where n < least { p.append("\(name): \(n)") }
        if !Self.textSizes.contains(textSize) { p.append("textSize: \(textSize)") }
        if Shortcut(shortcut) == nil { p.append("shortcut: \(shortcut)") }
        return p
    }

    /// Never overwrites a file it cannot read: the user's typo should be fixable, not erased.
    /// With any mistake there are no settings, only the problem. Falling back to the defaults would
    /// drop the skip list and delete entries the user wanted to keep.
    static func load(from url: URL) -> (settings: Settings?, problem: String?) {
        guard FileManager.default.fileExists(atPath: url.path) else {
            let fresh = Settings()
            fresh.write(to: url)
            return (fresh, nil)
        }
        guard let data = try? Data(contentsOf: url),
              let keys = (try? JSONSerialization.jsonObject(with: data) as? [String: Any])?.keys else { return (nil, Words.notJSON) }
        let known = (try? JSONSerialization.jsonObject(with: JSONEncoder().encode(Settings())) as? [String: Any])?.keys.map { $0 } ?? []
        let unknown = keys.filter { !known.contains($0) }.sorted()
        guard unknown.isEmpty else { return (nil, unknown.joined(separator: ", ")) }
        do {
            let read = try JSONDecoder().decode(Settings.self, from: data)
            return read.problems.isEmpty ? (read, nil) : (nil, read.problems.joined(separator: ", "))
        } catch DecodingError.typeMismatch(_, let c), DecodingError.valueNotFound(_, let c), DecodingError.dataCorrupted(let c) {
            return (nil, c.codingPath.first?.stringValue ?? Words.notJSON)
        } catch { return (nil, Words.notJSON) }
    }

    func write(to url: URL) {
        let e = JSONEncoder()
        e.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        if let data = try? e.encode(self) { try? Place.write(data, to: url) }
    }
}

/// Where this app keeps its data. The bundle ID gives every app its own folder.
enum Place {
    static let bundleID = Bundle.main.bundleIdentifier ?? "local.clipboard-app"
    static let appName = (Bundle.main.object(forInfoDictionaryKey: "CFBundleDisplayName") as? String) ?? "Clipboard"
    static let buildTime = (Bundle.main.object(forInfoDictionaryKey: "BuildTime") as? String) ?? "unknown"

    static var dataFolder: URL {
        // From HOME, like build.sh, so both always mean the same folder.
        URL(fileURLWithPath: ProcessInfo.processInfo.environment["HOME"] ?? NSHomeDirectory())
            .appendingPathComponent("Library/Application Support", isDirectory: true).appendingPathComponent(bundleID, isDirectory: true)
    }

    /// Private to this user.
    static func prepare(_ folder: URL) throws {
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        try FileManager.default.setAttributes([.posixPermissions: 0o700], ofItemAtPath: folder.path)
    }

    /// The history and the images stay out of Time Machine, so deleted copies do not live on in a backup.
    static func backUp(_ url: URL, _ wanted: Bool) {
        var values = URLResourceValues(), url = url
        values.isExcludedFromBackup = !wanted
        try? url.setResourceValues(values)
    }

    /// For tests and pictures. TMPDIR first, because a closed session may only write there.
    static var temporary: URL {
        ProcessInfo.processInfo.environment["TMPDIR"].map { URL(fileURLWithPath: $0, isDirectory: true) } ?? FileManager.default.temporaryDirectory
    }

    /// All or nothing: a file next to it, then a rename. Apple's atomic writing uses a folder that a closed session may not touch.
    static func write(_ data: Data, to url: URL) throws {
        let part = url.appendingPathExtension("part")
        do {
            try data.write(to: part)
            guard rename(part.path, url.path) == 0 else { throw POSIXError(.init(rawValue: errno) ?? .EIO) }
        } catch {
            try? FileManager.default.removeItem(at: part)
            throw error
        }
    }
}
