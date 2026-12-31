import AppKit
import SQLite3

/// Runs on a private clipboard and a temporary folder. Shows no window and presses no key.
enum SelfTest {
    static func run() -> Int32 {
        var failed = 0, passed = 0
        func check(_ what: String, _ ok: Bool) {
            if ok { passed += 1 } else { failed += 1; print("FAILED  \(what)") }
        }

        let folder = Place.temporary.appendingPathComponent("clipboard-test-\(UUID().uuidString)")
        let board = NSPasteboard(name: .init("clipboard-test-\(UUID().uuidString)"))
        defer { board.releaseGlobally(); try? FileManager.default.removeItem(at: folder) }
        guard board.name != .general, let store = try? Store(folder: folder) else { print("FAILED  setup"); return 1 }

        // First everything that needs no clipboard, so it is tested in a session without one too.
        // Lookalikes
        for secret in ["4111 1111 1111 1111", "pay with 5555555555554444 please", "3782 822463 10005",
                       "ghp_" + String(repeating: "a1B2", count: 9), "key=AKIA" + "ABCDEFGHIJKLMNOP",
                       "-----BEGIN OPENSSH " + "PRIVATE KEY-----\nabc"] {
            check("looks secret: \(secret.prefix(12))…", Secrets.looksSecret(secret))
        }
        for fine in ["1767225600000", "4111 1111 1111 1112", "+49 30 1234567", "1234567890123456", "DE00 1234 5678 9012 3456 78",
                     "task-list and risk-free", "skeleton"] {
            check("not a secret: \(fine)", !Secrets.looksSecret(fine))
        }
        // Settings
        let file2 = folder.appendingPathComponent("settings.json")
        try? #"{"enter":"paste","keepDays":7}"#.write(to: file2, atomically: false, encoding: .utf8)
        let part = Settings.load(from: file2)
        check("missing settings use the defaults", part.problem == nil && part.settings?.enter == "paste" && part.settings?.keepDays == 7 && part.settings?.layout == "compact")
        for (wrong, name) in [("{ broken", Words.notJSON), ("{“keepDays”: 0}", Words.notJSON), (#"{"skipApp":["x"]}"#, "skipApp"),
                              (#"{"keepDays":0,"layout":false}"#, "layout"), (#"{"textSize":300}"#, "textSize: 300.0"),
                              (#"{"skipApps":null}"#, "skipApps"), (#"{"startPaused":null}"#, "startPaused"), (#"{"keepDays":-1}"#, "keepDays: -1"), (#"{"maxImagesTotalMB":0}"#, "maxImagesTotalMB: 0"), (#"{"skipText":["("]}"#, "skipText: ("), (#"{"layout":"compakt"}"#, "layout: compakt")] {
            try? wrong.write(to: file2, atomically: false, encoding: .utf8)
            let r = Settings.load(from: file2)
            check("a mistake in the settings is named, not replaced by defaults: \(name)", r.settings == nil && r.problem == name)
            check("the file with the mistake stays as it is", (try? String(contentsOf: file2, encoding: .utf8)) == wrong)
        }
        check("shortcuts are read", Shortcut("ctrl+option+v")?.label == "⌃⌥V" && Shortcut("cmd+shift+space") != nil)
        check("a shortcut without Ctrl, Option or Cmd is refused", Shortcut("v") == nil && Shortcut("shift+v") == nil && Shortcut("ctrl+foo+v") == nil)
        check("the V key is found on this keyboard", Keys.code(for: "v") != nil)

        for (text, blanks) in [("Hi [NAME], order [ORDER NO] and again [NAME]", ["NAME", "ORDER NO"]), ("see [1], [A-Z] and [link](x)", [])] {
            check("blanks are found: \(blanks)", Filling.blanks(in: text) == blanks)
        }
        blanks(check)

        let old = folder.appendingPathComponent("old")
        try? FileManager.default.createDirectory(at: old, withIntermediateDirectories: true)
        var raw: OpaquePointer?
        sqlite3_open(old.appendingPathComponent("history.sqlite").path, &raw)
        sqlite3_exec(raw, """
            CREATE TABLE clips (id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, text TEXT NOT NULL,
              folded TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', app TEXT NOT NULL DEFAULT '', used REAL NOT NULL,
              kept INTEGER NOT NULL DEFAULT 0, image TEXT NOT NULL DEFAULT '', bytes INTEGER NOT NULL DEFAULT 0);
            INSERT INTO clips (key, kind, text, folded, used) VALUES ('text:1', 'text', 'from an older version', 'from an older version', 1)
            """, nil, nil, nil)
        sqlite3_close(raw)
        for _ in 0..<2 { check("a history from an older version is kept", (try? Store(folder: old))?.all().map(\.text) == ["from an older version"]) }

        if let days = try? Store(folder: folder.appendingPathComponent("days")) {
            let noon = Calendar.current.date(bySettingHour: 12, minute: 0, second: 0, of: Date(timeIntervalSince1970: 1_800_000_000))!
            days.now = { noon }
            _ = try? days.add(kind: .text, text: "this afternoon")
            _ = try? days.add(kind: .text, text: "a saved reply", kept: true, name: "Reply")
            var today = Settings(); today.keepDays = 1
            days.now = { noon.addingTimeInterval(11 * 3600) }; try? days.cleanUp(today)
            let evening = days.all().count
            days.now = { noon.addingTimeInterval(13 * 3600) }; try? days.cleanUp(today)
            check("\"only today\" is gone after midnight, saved texts stay", evening == 2 && days.all().map(\.text) == ["a saved reply"])
            let list = folder.appendingPathComponent("list.json")
            for text in ["corrected", "corrected"] {
                try? "[{\"name\":\"Reply\",\"text\":\"\(text)\"},{\"name\":\"Twin\",\"text\":\"a\"},{\"name\":\"Twin\",\"text\":\"b\"}]".write(to: list, atomically: false, encoding: .utf8)
                _ = importSaved(from: list.path, into: folder.appendingPathComponent("days"), quiet: true)
            }
            check("a corrected saved text replaces the old one, two with one name both stay", ((try? days.kept()) ?? []).map(\.text) == ["corrected", "a", "b"])
        }

        savedTexts(folder, check)

        board.clearContents()
        guard board.setString("probe", forType: .string), board.string(forType: .string) == "probe" else {
            print(failed == 0 ? "\(passed) checks passed. NO CLIPBOARD in this session, so copying and pasting is NOT TESTED." : "\(failed) checks failed.")
            return failed == 0 ? 3 : 1
        }
        board.clearContents()

        // Every write gets its own later second, so the order is exact.
        var clock = Date(timeIntervalSince1970: 1_800_000_000)
        store.now = { clock += 1; return clock }
        var settings = Settings()
        settings.save = ["text", "images", "files"]
        let w = Watcher(board: board, store: store, settings: settings)
        var front: (id: String?, name: String) = ("com.example.editor", "Editor")
        var skips: [String] = []
        w.frontApp = { front }
        w.inBackground = { $0() }
        w.onMain = { $0() }
        w.skipped = { skips.append($0) }
        func all() -> [Clip] { store.all() }
        func settle() { for _ in 0..<3 { w.tick() } }
        func copy(_ text: String, marks: [String] = []) {
            board.clearContents()
            let item = NSPasteboardItem()
            item.setString(text, forType: .string)
            marks.forEach { item.setString("1", forType: .init($0)) }
            board.writeObjects([item])
            settle()
        }

        // Capturing
        copy("first"); copy("second"); copy("first")
        check("same text again moves up and stays one row", all().map(\.text) == ["first", "second"])
        check("the app in front is remembered", all().first?.app == "Editor")
        let exact = "  if x {\n\t\treturn 1  \n  }\n"
        copy(exact)
        check("spaces and line breaks are kept exactly", all().first?.text == exact)
        copy("   \n")
        check("only white space is ignored", all().count == 3)
        check("own paste goes on the clipboard", w.putBack(all()[2]) && board.string(forType: .string) == "second")
        settle()
        check("own paste does not come back as a new copy", all().map(\.text) == [exact, "first", "second"])

        board.clearContents(); w.tick(); w.tick()
        board.setString("late content", forType: .string); settle()
        check("content that arrives after the counter is not lost", all().first?.text == "late content")
        let known = all().count
        board.clearContents(); board.setString("secret, mark still missing", forType: .string); w.tick()
        let late = NSPasteboard.PasteboardType("org.nspasteboard.ConcealedType")
        board.addTypes([late], owner: nil); board.setString("1", forType: late); settle()
        check("a secret whose mark arrives late is not stored", all().count == known)
        for i in 0..<50 { copy("quick \(i)") }
        check("50 copies in a row all arrive", all().filter { $0.text.hasPrefix("quick ") }.count == 50)

        // Not storing
        skips = []
        let before = all().count
        for mark in Secrets.markers { copy("invented-password", marks: [mark]) }
        front = ("com.apple.Passwords", "Passwords"); copy("another-password")
        w.tick(); front = ("com.example.editor", "Editor"); copy("copied just before switching apps")
        w.settings.skipApps = ["com.example.bank"]; w.tick()
        front = ("com.example.bank", "Bank"); copy("balance"); front = ("com.example.editor", "Editor"); w.tick()
        check("marked secrets and skipped apps are not stored", all().count == before)
        check("skips are counted", skips.count == Secrets.markers.count + 3)
        copy("4111111111111111")
        w.settings.skipText = ["\\bCASE-[0-9]{4}\\b"]; copy("about CASE-0042 again"); w.settings.skipText = []
        check("card numbers and texts on the skip list are not stored", all().count == before)
        w.settings.allowLookalikesFrom = ["com.example.editor"]
        front = ("com.example.shop", "Shop"); w.tick(); front = ("com.example.editor", "Editor"); copy("4111111111111111")
        check("a switch to an allowed app does not let a card number in", all().count == before)
        copy("4111111111111111")
        check("an allowed app may store lookalikes", all().count == before + 1)

        w.paused = true; copy("while paused"); board.clearContents(); board.setString("paused two", forType: .string)
        w.tick(); w.paused = false; settle()
        check("nothing copied during a pause is stored, also not after resuming", all().count == before + 1)
        w.paused = true; board.clearContents(); board.setString("paused three", forType: .string); w.paused = false; settle()
        check("also when resuming comes faster than the next look", all().count == before + 1)
        copy(String(repeating: "x", count: Watcher.maxTextBytes + 1))
        check("huge text is skipped and counted", all().count == before + 1 && skips.last == Words.tooLarge)

        // Cleaning short copies
        func copyStyled(_ text: String, _ html: String, _ extra: [NSPasteboard.PasteboardType: Data] = [:]) {
            board.clearContents()
            let item = NSPasteboardItem(); item.setString(text, forType: .string); item.setString(html, forType: .html)
            extra.forEach { item.setData($1, forType: $0) }
            board.writeObjects([item]); settle()
        }
        func styled() -> Bool { board.data(forType: .html) != nil }
        copyStyled("AB-1 ", "<b>AB-1</b>")
        check("without the setting the clipboard is left alone", styled() && all().first?.text == "AB-1 ")
        w.settings.cleanShortCopies = true; w.settings.allowLookalikesFrom = []
        let rows = all().count
        copyStyled(" AB-2\n", "<b>AB-2</b>")
        check("a short copy loses its formatting on the clipboard, once", !styled() && board.string(forType: .string) == "AB-2" && all().first?.text == "AB-2" && all().count == rows + 1)
        let long = "https://example.com/" + String(repeating: "a", count: 200)
        copyStyled(long, "<a href='x'>\(long)</a>")
        check("a long link too", !styled() && all().first?.kind == .link)
        for (text, html) in [(String(repeating: "word ", count: 30), "<b>x</b>"), ("two\nlines", "<b>x</b>"), ("42", "<table><td>42</td></table>"), ("4111111111111111", "<b>x</b>")] {
            copyStyled(text, html)
            check("long texts, tables and what is not stored keep their formatting: \(text.prefix(9))", styled())
        }
        copyStyled("marked", "<b>x</b>", [.init("org.nspasteboard.ConcealedType"): Data("1".utf8)])
        check("a marked secret keeps its mark", styled() && board.types?.contains(.init("org.nspasteboard.ConcealedType")) == true)
        w.settings.cleanShortCopies = false

        // Searching
        copy("Schöne Grüße aus Köln"); copy("100% sure_thing"); copy("مرحبا بالعالم"); copy("東京タワー 🗼")
        func found(_ s: String) -> String? { let r = (try? store.find(s)) ?? []; return r.count == 1 ? r[0].text : nil }
        check("search finds the middle of a word", found("höne") == "Schöne Grüße aus Köln")
        check("search ignores case and accents", found("GRUSSE koln") == "Schöne Grüße aus Köln")
        check("search takes % and _ literally", found("0%") == "100% sure_thing" && found("e_t") == "100% sure_thing")
        check("search works in other scripts", found("بالعالم") != nil && found("タワー") != nil && found("🗼") != nil)
        check("a search with quotes breaks nothing", ((try? store.find("' OR 1=1 --")) ?? all()).isEmpty)

        // Where it came from
        func copyFrom(_ text: String, _ type: String, _ data: Data) {
            board.clearContents()
            let item = NSPasteboardItem(); item.setString(text, forType: .string); item.setData(data, forType: .init(type))
            board.writeObjects([item]); settle()
        }
        func archive(_ page: String) -> Data {
            try! PropertyListSerialization.data(fromPropertyList: ["WebMainResource": ["WebResourceURL": page, "WebResourceData": Data()]], format: .binary, options: 0)
        }
        copyFrom("quote one", "com.apple.webarchive", archive("https://archive.example.org/page?id=7"))
        check("the page is taken from a Safari copy", all().first?.page == "https://archive.example.org/page?id=7")
        copyFrom("quote two", "org.chromium.source-url", Data("https://www.example.com/a".utf8))
        check("the page is taken from a Chrome copy, and can be searched", all().first?.page == "https://www.example.com/a" && found("www.example.com") == "quote two")
        copy("quote two")
        check("copying it again elsewhere keeps the page", all().first?.page == "https://www.example.com/a")
        for bad in ["file:///Users/x/a.html", "about:blank", "https://me:pw@example.com/", "https://example.com/?t=ghp_" + String(repeating: "a1B2", count: 9)] {
            copyFrom("from \(bad.prefix(9))", "org.chromium.source-url", Data(bad.utf8))
            check("no page is kept for \(bad.prefix(16))…", all().first?.page == "")
        }

        w.settings.skipText = ["CASE-[0-9]{4}"]
        copyFrom("header", "org.chromium.source-url", Data("https://example.com/CASE-1234".utf8))
        check("a page address on the skip list is left out", all().first?.text == "header" && all().first?.page == "")
        let listed = all().count
        board.clearContents(); board.writeObjects([folder.appendingPathComponent("CASE-1234.txt") as NSURL]); settle()
        check("a file path on the skip list is not stored", all().count == listed && skips.last == Words.secretContent)
        w.settings.skipText = []

        // Images and files
        let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 900, pixelsHigh: 600, bitsPerSample: 8, samplesPerPixel: 4,
                                      hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
        func painted(_ color: NSColor) -> Data {
            NSGraphicsContext.saveGraphicsState()
            NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
            color.setFill(); NSRect(x: 0, y: 0, width: 900, height: 600).fill()
            NSGraphicsContext.restoreGraphicsState()
            return bitmap.tiffRepresentation!
        }
        let tiff = painted(.systemTeal)
        for _ in 0..<2 { board.clearContents(); board.setData(tiff, forType: .tiff); settle() }
        let picture = all().first
        let original = store.images.appendingPathComponent(picture?.image ?? "none")
        let small = store.thumbnailURL(picture?.image ?? "none")
        check("an image is stored once, as PNG with a thumbnail",
              all().filter { $0.kind == .image }.count == 1 && picture?.text == "900 × 600"
              && (try? Data(contentsOf: original))?.starts(with: [0x89, 0x50, 0x4E, 0x47]) == true
              && NSImage(contentsOf: small).map { max($0.size.width, $0.size.height) <= 320 } == true)
        check("an image can be put back", picture.map(w.putBack) == true && board.data(forType: .png) != nil)
        settle()
        board.clearContents()
        let cells = NSPasteboardItem(); cells.setString("a\tb", forType: .string); cells.setData(tiff, forType: .tiff)
        board.writeObjects([cells]); settle()
        check("spreadsheet cells are stored as text, not as a picture", all().first?.text == "a\tb")
        let linked = NSPasteboardItem(); linked.setString("https://example.com/a.png", forType: .string); linked.setData(tiff, forType: .tiff)
        board.clearContents(); board.writeObjects([linked]); settle()
        check("a picture that brings its web address is stored as a picture", all().first?.kind == .image && !all().contains { $0.text == "https://example.com/a.png" })
        w.settings.maxImageMB = 0
        board.clearContents(); board.setData(tiff + Data([0]), forType: .tiff); settle()
        check("an image over the limit is skipped", all().filter { $0.kind == .image }.count == 1 && skips.last == Words.tooLarge)
        w.settings.maxImageMB = 20

        var converting: [() -> Void] = []
        w.inBackground = { converting.append($0) }
        let second = painted(.systemRed), count = all().count
        func pngs() -> Int { ((try? FileManager.default.contentsOfDirectory(atPath: store.images.path)) ?? []).count }
        board.clearContents(); board.setData(second, forType: .tiff); settle()
        w.forgetPending(); converting.forEach { $0() }
        check("an image still being converted does not come back after clearing", converting.count == 1 && all().count == count && pngs() == 2)
        w.inBackground = { $0() }
        let prepared = PreparedImage(second, maxBytes: 20_000_000)!
        let blocked = store.thumbnailURL(prepared.hash + ".png")
        try? FileManager.default.createDirectory(at: blocked.appendingPathComponent("x"), withIntermediateDirectories: true)
        check("an image that cannot be saved leaves no file behind", (try? store.addImage(prepared)) == nil && pngs() == 2)

        let mine = folder.appendingPathComponent("holiday plan.txt")
        try? "hello".write(to: mine, atomically: false, encoding: .utf8)
        board.clearContents(); board.writeObjects([mine as NSURL]); settle()
        let file = all().first
        check("a copied file is stored as its path", file?.kind == .file && file?.text.hasSuffix("/holiday plan.txt") == true)
        check("a file goes back as file and as path", file.map(w.putBack) == true
              && board.string(forType: .fileURL)?.hasSuffix("holiday%20plan.txt") == true && board.string(forType: .string) == file?.text)
        settle()

        // Deleting and cleaning up
        if let file { try? store.delete(file.id) }
        check("deleting an entry never touches the user's file", FileManager.default.fileExists(atPath: mine.path))
        if let picture { try? store.delete(picture.id) }
        check("deleting an image removes both files", !FileManager.default.fileExists(atPath: original.path)
              && !FileManager.default.fileExists(atPath: small.path))
        let trace = "needle-\(UUID().uuidString)"
        copy(trace)
        let database = folder.appendingPathComponent("history.sqlite")
        func onDisk() -> Bool { (try? Data(contentsOf: database))?.range(of: Data(trace.utf8)) != nil }
        let wasThere = onDisk()
        if let c = all().first { try? store.delete(c.id) }
        check("deleted text is gone from the history file", wasThere && !onDisk())
        let mode = (try? FileManager.default.attributesOfItem(atPath: database.path))?[.posixPermissions] as? Int
        let folderMode = (try? FileManager.default.attributesOfItem(atPath: folder.path))?[.posixPermissions] as? Int
        check("the history is readable only by this user", mode == 0o600 && folderMode == 0o700)

        copy("keep me"); let kept = all()[0]
        try? store.setName(kept.id, "Greeting")
        check("a name is searchable and keeps the entry", found("greet") == "keep me" && all()[0].kept)
        var weekly = Settings(); weekly.keepDays = 0; weekly.keepImageDays = 7
        let teal = PreparedImage(tiff, maxBytes: 20_000_000)!, other = all().count
        _ = try? store.addImage(teal); clock += 8 * 86400; try? store.cleanUp(weekly)
        check("pictures can go earlier than texts", all().count == other && !all().contains { $0.kind == .image })
        settings.maxEntries = 5; try? store.cleanUp(settings)
        check("the limit removes the oldest, not the kept ones", all().count == 6 && all().contains { $0.id == kept.id })
        clock += 31 * 86400; copy("today"); try? store.cleanUp(settings)
        check("the age limit spares kept entries", Set(all().map(\.text)) == ["keep me", "today"])
        let again = try? Store(folder: folder)
        check("the history survives a restart", (try? again?.find().count) == 2)
        try? store.clearHistory()
        check("clearing the history spares kept entries", all().map(\.text) == ["keep me"])

        // The window, without showing it
        copy("one"); copy("two"); copy("three")
        let model = PanelModel(store: store, watcher: w, settings: settings)
        var pasted = 0, closed = 0, trusted = false, notNow = false
        model.saidNotNow = { notNow }
        model.setNotNow = { notNow = $0 }
        model.isTrusted = { trusted }
        model.pressPaste = { pasted += 1 }
        model.afterClosing = { $0() }
        let panel = Panel(model: model)
        panel.staysHidden = true
        panel.show()
        check("the cursor is in the search field right after opening", (panel.firstResponder as? NSTextView)?.delegate is EntryField)
        check("the window takes typing without activating the app", panel.canBecomeKey && panel.styleMask.contains(.nonactivatingPanel))
        model.close = { closed += 1 }
        func key(_ code: Int, _ characters: String, _ flags: NSEvent.ModifierFlags = []) -> PanelModel.Key? {
            NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: flags, timestamp: 0, windowNumber: 0, context: nil,
                             characters: characters, charactersIgnoringModifiers: characters, isARepeat: false, keyCode: UInt16(code))
                .flatMap(panel.key)
        }
        check("Enter, arrows and Esc are used", key(36, "\r") == .enter && key(125, "") == .down && key(126, "") == .up && key(53, "") == .escape)
        check("Cmd and a digit pick, also where digits need Shift", key(19, "2", .command) == .pick(2) && key(19, "é", .command) == .pick(2))
        check("normal typing goes to the search field", key(35, "p") == nil && key(19, "2") == nil && key(9, "v", .command) == nil)
        check("saved texts on top, selection on the newest copy", model.clips.map(\.text) == ["keep me", "three", "two", "one"] && model.selected == 1)
        model.settings.layout = "saved"; model.willOpen()
        check("also next to saved texts", model.selected == 1)
        model.settings.layout = "compact"
        _ = model.press(.down); _ = model.press(.enter)
        check("Enter copies and closes", board.string(forType: .string) == "two" && closed == 1 && pasted == 0)
        model.settings.enter = "paste"
        _ = model.press(.enter)
        check("without permission it still copies and explains once", model.offerAutoPaste && pasted == 0 && board.string(forType: .string) == "two")
        model.declineAutoPaste(); _ = model.press(.enter)
        check("after \"not now\" it never asks again", !model.offerAutoPaste && pasted == 0)
        trusted = true; model.willOpen(); _ = model.press(.pick(1))
        check("with permission it pastes the picked entry", pasted == 1 && board.string(forType: .string) == "keep me")
        model.afterClosing = { board.clearContents(); board.setString("something else", forType: .string); $0() }
        _ = model.press(.pick(1))
        model.afterClosing = { front = ("com.example.chat", "Chat"); $0(); front = ("com.example.editor", "Editor") }
        _ = model.press(.pick(1))
        check("it does not paste when the clipboard or the app in front changed", pasted == 1)
        settle(); model.search = "thr"
        let height = panel.frame.height
        for banner in [Words.readingDenied, Words.settingsBrokenAtStart(Words.notJSON)] {
            model.settingsProblem = banner
            RunLoop.main.run(until: Date().addingTimeInterval(0.2))
            panel.contentView?.layoutSubtreeIfNeeded()
            check("a long banner does not change the window size", panel.frame.height == height && height == 420)
        }
        model.settingsProblem = nil
        check("typing filters", model.clips.map(\.text) == ["three"])
        _ = model.press(.name); model.answer = "Number"; _ = model.press(.enter)
        check("naming works from the keyboard", model.asking == nil && model.clips.first?.name == "Number")
        _ = model.press(.delete); _ = model.press(.escape)
        check("delete removes it and Esc clears the search", model.search.isEmpty && !model.clips.contains { $0.text == "three" })
        copy("newer"); model.selected = 2; let looking = model.clips[2].id
        copy("newest"); model.reload()
        check("a new copy does not move the selection", model.clips[model.selected].id == looking)

        // Blanks in a saved text. Typing goes through the real text fields.
        func wait() { RunLoop.main.run(until: Date().addingTimeInterval(0.1)); panel.contentView?.layoutSubtreeIfNeeded(); RunLoop.main.run(until: Date().addingTimeInterval(0.1)) }
        func type(_ text: String) { wait(); (panel.firstResponder as? NSTextView)?.insertText(text, replacementRange: NSRange(location: NSNotFound, length: 0)) }
        model.afterClosing = { $0() }; model.settings.enter = "copy"; model.search = ""
        _ = try? store.add(kind: .text, text: "Hi [NAME], [ORDER], [DATE], [TRACKING LINK]", kept: true, name: "Reply")
        copy("https://example.com/track/1"); copy("ORDER-777"); copy("Kim"); closed = 0
        func openReply() { model.willOpen(); model.choose(model.clips.firstIndex { $0.name == "Reply" }) }
        openReply()
        check("a saved text with blanks opens the form, with what fits filled in", model.filling?.current == "NAME" && closed == 0 && model.filling?.value("ORDER") == "ORDER-777" && model.filling?.value("TRACKING LINK") == "https://example.com/track/1")
        _ = model.press(.down)
        check("the arrow takes a recent copy", model.filling?.value("NAME") == "Kim")
        type("Robin"); _ = model.press(.enter)
        check("typing replaces it, Enter goes to the next empty blank", model.filling?.value("NAME") == "Robin" && model.filling?.current == "DATE")
        type("3 May")
        check("the cursor went along", model.filling?.value("DATE") == "3 May")
        _ = model.press(.backTab)
        check("Tab goes back and forth", model.filling?.current == "ORDER" && model.press(.tab) && model.filling?.current == "DATE" && key(48, "\t") == .tab && key(48, "\u{19}", .shift) == .backTab)
        func fields(_ view: NSView?) -> [EntryField] { (view as? EntryField).map { [$0] } ?? (view?.subviews.flatMap(fields) ?? []) }
        wait(); if let other = fields(panel.contentView).first(where: { !$0.active }) { panel.makeFirstResponder(other) }; wait()
        check("a click into another blank moves the cursor there", fields(panel.contentView).count == 4 && model.filling?.current != "DATE")
        model.filling?.at = 2
        model.willOpen(); _ = model.press(.delete)
        check("closing in between does not lose what was filled in", model.filling?.value("NAME") == "Robin" && all().contains { $0.text == "Kim" })
        model.filling?.values["DATE"] = ""; _ = model.press(.enter)
        check("the finished text is copied, an open blank keeps its brackets", board.string(forType: .string) == "Hi Robin, ORDER-777, [DATE], https://example.com/track/1" && closed == 1 && model.filling == nil)
        settle()
        check("the saved text itself keeps its blanks", all().contains { $0.text.hasPrefix("Hi [NAME]") })
        openReply()
        check("the next reply does not start with the last customer's number", model.filling?.value("ORDER") == "" && model.filling?.offers["ORDER"]?.first?.text == "ORDER-777")
        _ = model.press(.escape)
        check("Esc goes back to the list", model.filling == nil && model.clips.contains(where: \.kept))
        wait()
        check("and the cursor back to the search field", (panel.firstResponder as? NSTextView)?.delegate is EntryField)

        // Source
        copyFrom("a new quote", "org.chromium.source-url", Data("https://www.example.com/b".utf8))
        model.willOpen(); _ = model.press(.source); type("Town paper, page 3"); _ = model.press(.withSource)
        check("other keys wait while a source is written", model.asking != nil)
        panel.hide()
        check("a source is saved when the window closes", model.asking == nil && all().first?.source == "Town paper, page 3")
        model.willOpen(); _ = model.press(.withSource)
        check("copy with source adds source, page and day", board.string(forType: .string) == "a new quote\n" + Words.sourceLine("Town paper, page 3, https://www.example.com/b", PanelModel.day.string(from: all()[0].first)))
        settle()
        for size in [13.0, 18, 30] {
            model.settings.textSize = size; panel.fit()
            check("the window grows with the text, up to one and a half times", panel.frame.width >= 600 && panel.frame.width <= 960)
        }
        panel.hide()
        for i in 0..<5 { _ = try? store.add(kind: .text, text: "saved \(i)", kept: true) }
        check("many saved texts do not hide recent ones", (try? store.find(limit: 3))?.filter(\.kept).count == 3
              && (try? store.find(limit: 3))?.contains { !$0.kept } == true)

        print(failed == 0 ? "All \(passed) checks passed." : "\(failed) of \(failed + passed) checks failed.")
        return failed == 0 ? 0 : 1
    }

    private static func blanks(_ check: (String, Bool) -> Void) {
        func form(_ text: String, _ recent: [(String, Double)], _ memory: Filling.Memory = .init()) -> Filling? {
            let now = Date(timeIntervalSince1970: 1_800_000_000)
            var f = Filling(Clip(id: 1, kind: .text, text: text, name: "Reply", app: "", used: now, kept: true, image: ""), now: now)
            f?.offerCopies(recent.map { Clip(id: 2, kind: Watcher.isLink($0) ? .link : .text, text: $0, name: "", app: "", used: now.addingTimeInterval(-$1 * 60), kept: false, image: "") }, memory, now: now)
            return f
        }
        var brackets = form("[NAME] [CITY]", [])
        brackets?.values = ["NAME": "[CITY]", "CITY": "7"]
        check("a value with brackets is not filled again", brackets?.result.text == "[CITY] 7")
        let day = [("https://example.com/t/1", 1.0), ("kim@example.com", 2), ("Kim", 3), ("10115", 4), ("AB-12-3456 ", 5), ("two\nlines 123", 6)]
        let reply = form("[NAME] [ORDER] [TRACKING LINK] [EMAIL]", day)
        check("fresh copies that fit are filled in, a name is only offered", reply?.result.text == "[NAME] 10115 https://example.com/t/1 kim@example.com" && reply?.offers["NAME"]?.map(\.text) == ["kim@example.com", "Kim", "10115"])
        let known = Filling.Memory(shapes: ["ORDER": Filling.shape("XY-25-0001")])
        check("after the first time only a number of the same shape is filled in", form("[ORDER]", day, known)?.value("ORDER") == "AB-12-3456")
        check("an old copy is offered, not filled in", form("[ORDER]", [("AB-12-3456", 45)])?.value("ORDER") == "" && form("[ORDER]", [("AB-12-3456", 45)])?.offers["ORDER"]?.count == 1)
        let usedBefore = Filling.Memory(used: ["AB-12-3456": Date(timeIntervalSince1970: 1_800_000_000 - 120)])
        check("the last customer's number is not filled in twice, unless it was copied again",
              form("[ORDER]", [("AB-12-3456", 5)], usedBefore)?.value("ORDER") == "" && form("[ORDER]", [("AB-12-3456", 1)], usedBefore)?.value("ORDER") == "AB-12-3456")
        let started = Filling.Memory(since: Date(timeIntervalSince1970: 1_800_000_000 - 120))
        check("a copy from before the app started is only offered", form("[ORDER]", [("AB-12-3456", 5)], started)?.value("ORDER") == "" && form("[ORDER]", [("AB-12-3456", 1)], started)?.value("ORDER") == "AB-12-3456")
        let two = [("AB-234", 1.0), ("2031", 2)], shapes = Filling.Memory(shapes: ["ORDER": "AA-999", "INVOICE NUMBER": "9999"])
        check("a number that fits two blanks is only offered, until their shapes are known",
              form("[ORDER] / [INVOICE NUMBER]", two)?.result.text == "[ORDER] / [INVOICE NUMBER]" && form("[ORDER] / [INVOICE NUMBER]", two, shapes)?.result.text == "AB-234 / 2031")
    }

    /// Source, first date, order and backup.
    private static func savedTexts(_ folder: URL, _ check: (String, Bool) -> Void) {
        guard let s = try? Store(folder: folder.appendingPathComponent("saved")) else { return check("saved texts: setup", false) }
        var time = Date(timeIntervalSince1970: 1_700_000_000)
        s.now = { time += 86400; return time }
        let id = (try? s.add(kind: .text, text: "a quote", app: "Safari", appID: "com.apple.Safari", page: "https://example.org/1")) ?? 0
        let first = s.all()[0].first
        _ = try? s.add(kind: .text, text: "a quote", app: "Pages", appID: "com.apple.Pages", page: "https://example.org/2")
        let again = s.all()[0]
        check("the same text again keeps the first date, app and page", again.first == first && again.used > first && again.app == "Safari" && again.appID == "com.apple.Safari" && again.page == "https://example.org/1")
        try? s.setSource(id, "Letter from the museum")
        check("a written source is kept and can be searched", (try? s.find("museum letter"))?.first?.source == "Letter from the museum")
        _ = try? s.add(kind: .text, text: "known only by hand", kept: true)
        let mail = (try? s.add(kind: .text, text: "known only by hand", app: "Mail")) ?? 0
        check("a later copy fills in what was not known", (try? s.get(mail))??.app == "Mail")
        try? s.delete(mail)

        let texts = SavedTexts(store: s)
        texts.open(nil, textSize: 13)
        for n in ["One", "Two", "Three"] { texts.new(); texts.name = n; texts.text = "text \(n)" }
        texts.save()
        func names() -> [String] { ((try? s.kept()) ?? []).map(\.name) }
        check("new saved texts go to the end, choosing the next saves the last", names() == ["One", "Two", "Three"] && !texts.isChanged)
        texts.move(-1)
        _ = try? s.add(kind: .text, text: "text One")
        check("the order can be changed, and copying a saved text does not change it", names() == ["One", "Three", "Two"])
        texts.text = "better"; texts.choose(texts.rows[0].id)
        check("a changed text keeps its place", ((try? s.kept()) ?? []).map(\.text) == ["text One", "better", "text Two"] && texts.name == "One")
        texts.text = "  "; texts.save(); texts.new(); texts.save()
        check("an empty text replaces nothing and adds nothing", ((try? s.kept()) ?? []).count == 3 && names().first == "One")
        texts.choose(texts.rows[1].id); texts.text = "a quote"; texts.save()
        check("a text that is in the list already becomes one row", s.all().filter { $0.text == "a quote" }.map(\.kept) == [true])
        texts.delete()
        let saved = folder.appendingPathComponent("saved/saved-texts.json")
        check("saved texts are in a file of their own, in the form that import reads", names() == ["One", "Two"]
              && (try? JSONDecoder().decode([SavedText].self, from: Data(contentsOf: saved))) == [.init(name: "One", text: "text One"), .init(name: "Two", text: "text Two")])
        func skipped(_ name: String) -> Bool? { try? folder.appendingPathComponent("saved/" + name).resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup }
        check("the history and images stay out of the backup, saved texts do not", skipped("history.sqlite") == true && skipped("images") == true && skipped("saved-texts.json") == false && skipped("") == false)
        let restored = folder.appendingPathComponent("restored")
        try? FileManager.default.createDirectory(at: restored, withIntermediateDirectories: true)
        try? FileManager.default.copyItem(at: saved, to: restored.appendingPathComponent("saved-texts.json"))
        check("after a restore from a backup the saved texts come back", ((try? Store(folder: restored))?.all() ?? []).map(\.name).sorted() == ["One", "Two"])
        // A folder in the place of the unfinished file makes the first write fail.
        let broken = folder.appendingPathComponent("broken"), backup = broken.appendingPathComponent("saved-texts.json")
        try? FileManager.default.createDirectory(at: broken.appendingPathComponent("saved-texts.json.part/x"), withIntermediateDirectories: true)
        try? FileManager.default.copyItem(at: saved, to: backup)
        let stopped = (try? Store(folder: broken)) == nil
        check("a restore that breaks off loses no saved text", stopped && ((try? Store(folder: broken))?.all() ?? []).map(\.name).sorted() == ["One", "Two"]
              && (try? Data(contentsOf: backup)) == (try? Data(contentsOf: saved)))
        let half = folder.appendingPathComponent("half")
        _ = try? Store(folder: half)
        try? FileManager.default.copyItem(at: saved, to: half.appendingPathComponent("saved-texts.json"))
        check("also when it stopped before the first text", ((try? Store(folder: half))?.all() ?? []).map(\.name).sorted() == ["One", "Two"])
    }
}

private extension Store {
    /// Everything, the last copied first.
    func all() -> [Clip] { ((try? find("", where: "1 = 1", 10_000)) ?? []).sorted { $0.used > $1.used } }
}
