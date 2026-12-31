import AppKit

/// Notices new copies. The clipboard, the app in front and the background queue come in from outside,
/// so the self test never touches the real clipboard.
final class Watcher {
    let board: NSPasteboard
    let store: Store
    var settings: Settings
    var paused = false { didSet { if oldValue, !paused { forgetPending() } } }
    var frontApp: () -> (id: String?, name: String) = {
        guard let front = NSWorkspace.shared.frontmostApplication else { return (nil, "") }
        return (front.bundleIdentifier, front.localizedName ?? "")
    }
    var inBackground: (@escaping () -> Void) -> Void = { DispatchQueue.global(qos: .utility).async(execute: $0) }
    var onMain: (@escaping () -> Void) -> Void = { DispatchQueue.main.async(execute: $0) }
    var changed: () -> Void = {}
    var skipped: (String) -> Void = { _ in }

    static let maxTextBytes = 2_000_000
    /// Our own mark on everything we put on the clipboard, so our pastes do not come back as new copies.
    static let ownMark = NSPasteboard.PasteboardType(Place.bundleID + ".own")

    private var handled: Int            // counter value we are done with
    private var waitingFor: Int?        // new value, seen once, not read yet
    private var emptyReads = 0
    private var round = 0               // goes up when images still being converted are no longer wanted
    private var appsSeen: [(id: String?, name: String)] = []
    private var lastFront: (id: String?, name: String)
    private var timer: Timer?

    init(board: NSPasteboard, store: Store, settings: Settings) {
        self.board = board
        self.store = store
        self.settings = settings
        handled = board.changeCount     // what was copied before the app started is not ours to take
        lastFront = (nil, "")
    }

    func start() {
        let t = Timer(timeInterval: 0.25, repeats: true) { [weak self] _ in self?.tick() }
        t.tolerance = 0.05
        RunLoop.main.add(t, forMode: .common)
        timer = t
    }

    /// After a pause and after clearing: what is on the clipboard or still being converted stays out.
    func forgetPending() {
        handled = board.changeCount
        waitingFor = nil
        round += 1
    }

    /// A copy is not one step: the counter goes up when the clipboard is emptied, the content and the
    /// "secret" marker arrive a moment later. So read only when the counter stood still for one tick.
    func tick() {
        let count = board.changeCount
        let front = frontApp()
        defer { lastFront = front }
        guard count != handled else { waitingFor = nil; return }
        guard !paused else { handled = count; waitingFor = nil; return }   // also not after resuming
        if waitingFor != count {
            waitingFor = count
            emptyReads = 0
            appsSeen = [front, lastFront]   // the user may have switched apps right after copying
            return
        }
        let types = Set((board.types ?? []).map(\.rawValue))
        if types.isEmpty {
            emptyReads += 1
            if emptyReads >= 8 { handled = count }
            return
        }
        read(types, count)
    }

    private func read(_ types: Set<String>, _ count: Int) {
        let app = appsSeen[0]
        if types.contains(Self.ownMark.rawValue) { handled = count; return }
        if !types.isDisjoint(with: Secrets.markers) { handled = count; return skipped(Words.secretMarked) }
        if appsSeen.contains(where: { Secrets.isSkipped(app: $0.id, extra: settings.skipApps) }) {
            handled = count
            return skipped(Words.secretApp)
        }

        // One copy arrives in several formats. Order on purpose: files, then text, then image.
        // Finder adds the file name as text, spreadsheets add a picture of the cells. A picture copied in a browser
        // can bring its web address as text, then the picture is what the user wants.
        let files = types.contains(NSPasteboard.PasteboardType.fileURL.rawValue)
            ? (board.readObjects(forClasses: [NSURL.self], options: [.urlReadingFileURLsOnly: true]) as? [URL] ?? []) : []
        func onSkipList(_ s: String) -> Bool { settings.skipText.contains { s.range(of: $0, options: .regularExpression) != nil } }
        var page = Self.page(board, types)
        if onSkipList(page) { page = "" }
        let text = files.isEmpty ? board.string(forType: .string) ?? "" : ""
        var image: Data?
        if files.isEmpty, text.isEmpty || Self.isLink(text), settings.save.contains("images") {
            image = board.data(forType: .png) ?? board.data(forType: .tiff)
        }
        guard board.changeCount == count else { return }    // changed while reading, take the next round
        handled = count

        if !files.isEmpty {
            guard settings.save.contains("files") else { return }
            let paths = files.map(\.path).joined(separator: "\n")
            if onSkipList(paths) { return skipped(Words.secretContent) }
            save(.file, paths, app, "")
        } else if !text.isEmpty, image == nil {
            guard settings.save.contains("text") else { return }
            guard text.utf8.count <= Self.maxTextBytes else { return skipped(Words.tooLarge) }
            // Only if every app that was in front around the copy is allowed, we cannot know which one it was.
            let allowed = appsSeen.allSatisfy { seen in
                settings.allowLookalikesFrom.contains { $0.lowercased() == seen.id?.lowercased() }
            }
            if settings.skipSecretLookalikes, !allowed, Secrets.looksSecret(text) { return skipped(Words.secretContent) }
            if onSkipList(text) { return skipped(Words.secretContent) }
            if text.allSatisfy(\.isWhitespace) { return }
            let clean = cleaned(text, types)
            save(Self.isLink(text) ? .link : .text, clean ?? text, app, page)   // otherwise the exact text, never trimmed
            if let clean, board.changeCount == count {
                put([Self.plain(clean)])
                handled = board.changeCount
            }
        } else if let image {
            let limit = settings.maxImageMB * 1_000_000, started = round
            inBackground { [weak self] in
                let ready = PreparedImage(image, maxBytes: limit)
                self?.onMain {
                    guard let self, self.round == started else { return }
                    guard let ready else { return self.skipped(Words.tooLarge) }
                    self.keep { try self.store.addImage(ready, app: app.name, appID: app.id ?? "", page: page) }
                }
            }
        }
    }

    private func save(_ kind: Clip.Kind, _ text: String, _ app: (id: String?, name: String), _ page: String) {
        keep { try store.add(kind: kind, text: text, app: app.name, appID: app.id ?? "", page: page) }
    }

    /// A number or a link often brings a grey box and a foreign font along. If the user wants that gone, one short line
    /// goes back as plain text, so a normal Cmd+V is clean too. Longer texts, tables and pictures are left alone,
    /// there the formatting is usually wanted. Nil means: do not touch the clipboard.
    private func cleaned(_ text: String, _ types: Set<String>) -> String? {
        let line = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard settings.cleanShortCopies, Self.isLink(line) || line.count <= 80, !line.contains(where: { $0.isNewline || $0 == "\t" }),
              types.isDisjoint(with: ["public.png", "public.tiff"]), !types.contains(where: { $0.contains("iwork") }) else { return nil }
        let formats = [NSPasteboard.PasteboardType.html, .rtf].compactMap { board.data(forType: $0) }
        let cells = ["<table", "data-sheets", "\\trowd"].map { Data($0.utf8) }     // one spreadsheet cell is a table too
        guard !formats.contains(where: { format in cells.contains { format.range(of: $0) != nil } }) else { return nil }
        return formats.isEmpty && line == text ? nil : line
    }

    /// The page a copy came from. Chrome, Edge and their relatives name it, Safari puts it inside its web archive.
    /// Firefox and other apps say nothing. Addresses with a key or a login in them are not kept.
    static func page(_ board: NSPasteboard, _ types: Set<String>) -> String {
        var address = ""
        if types.contains("org.chromium.source-url") {
            address = board.string(forType: .init("org.chromium.source-url")) ?? ""
        } else if let archive = board.data(forType: .init("com.apple.webarchive")), archive.count < 20_000_000,
                  let parts = try? PropertyListSerialization.propertyList(from: archive, format: nil) as? [String: Any],
                  let main = parts["WebMainResource"] as? [String: Any] {
            address = main["WebResourceURL"] as? String ?? ""
        }
        address = address.trimmingCharacters(in: .whitespacesAndNewlines.union(.controlCharacters))
        guard isLink(address), let url = URL(string: address), url.host != nil, url.password == nil,
              !Secrets.looksSecret(address) else { return "" }
        return address
    }

    /// A full disk or a locked file must show up in the menu, not vanish.
    private func keep(_ write: () throws -> Int64) {
        do {
            _ = try write()
            try store.cleanUp(settings)
        } catch { skipped(Words.saveFailed) }
        changed()
    }

    static func isLink(_ text: String) -> Bool {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        return (t.hasPrefix("http://") || t.hasPrefix("https://")) && !t.contains(where: \.isWhitespace)
    }

    /// Puts an entry back on the clipboard as plain text, a file or an image, with our own mark.
    @discardableResult
    func putBack(_ clip: Clip) -> Bool {
        var items: [NSPasteboardItem] = []
        switch clip.kind {
        case .text, .link:
            items = [Self.plain(clip.text)]
        case .file:     // Finder takes the file, a text field takes the path
            items = clip.text.split(separator: "\n").map { path in
                let item = NSPasteboardItem()
                item.setString(URL(fileURLWithPath: String(path)).absoluteString, forType: .fileURL)
                item.setString(String(path), forType: .string)
                return item
            }
        case .image:
            guard let data = try? Data(contentsOf: store.images.appendingPathComponent(clip.image)) else { return false }
            let item = NSPasteboardItem()
            item.setData(data, forType: .png)
            if let tiff = NSImage(data: data)?.tiffRepresentation { item.setData(tiff, forType: .tiff) }
            items = [item]
        }
        return put(items)
    }

    private static func plain(_ text: String) -> NSPasteboardItem {
        let item = NSPasteboardItem()
        item.setString(text, forType: .string)
        return item
    }

    @discardableResult
    private func put(_ items: [NSPasteboardItem]) -> Bool {
        items.first?.setString("1", forType: Self.ownMark)
        board.clearContents()
        return board.writeObjects(items)
    }

    /// macOS 15.4 and newer let the user block background reads. Asked by name so older SDKs still compile.
    var readingDenied: Bool {
        guard board.responds(to: NSSelectorFromString("accessBehavior")) else { return false }
        return (board.value(forKey: "accessBehavior") as? Int) == 3
    }
}
