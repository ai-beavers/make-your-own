import AppKit

/// Invented entries for trying the window. Replace them with ones that look like the user's day,
/// never with real content from their clipboard. Keep one saved text with a blank like [NAME], the pictures show its form.
enum Demo {
    static let saved: [(name: String, text: String)] = [
        ("Meeting link", "https://meet.example.com/lena-weekly"),
        ("Will check", "Hi [NAME], thanks for your message. I will check order [ORDER] and get back to you by tomorrow."),
        ("Office address", "Sample Street 12, 12345 Sampletown"),
    ]
    /// The page is what Safari, Chrome and Edge hand over with a copy. Leave it empty for other apps.
    static let recent: [(minutes: Double, app: String, page: String, text: String)] = [
        (1, "Safari", "https://museum.example.org/visit", "The museum is closed on Mondays, last entry on other days is at 17:15."),
        (2, "Mail", "", "Could you send me the updated floor plan before the call on Friday? The last version still has the old kitchen."),
        (4, "Notes", "", "48-1120"),
        (9, "Safari", "https://example.com/guides", "https://example.com/guides/how-to-choose-a-desk"),
        (15, "Terminal", "", "for f in *.png; do\n    echo \"$f\"\ndone"),
        (58, "Numbers", "", "Chairs\t2\t149\nTable\t1\t420"),
        (130, "Notes", "", "Grüße aus München, bis nächste Woche!"),
        (1500, "Preview", "", "Invoice 2031, due in 14 days"),
    ]

    /// What the user wrote as the source of the copy from Mail, which names no page.
    static let writtenSource = "Mail from Lena, 3 May"

    static func folder() -> URL {
        Place.temporary.appendingPathComponent("clipboard-demo-\(UUID().uuidString)", isDirectory: true)
    }

    static func fill(_ store: Store) {
        let real = store.now
        for (i, e) in saved.enumerated() {
            store.now = { Date().addingTimeInterval(-Double(i) * 60) }
            _ = try? store.add(kind: Watcher.isLink(e.text) ? .link : .text, text: e.text, kept: true, name: e.name)
        }
        for e in recent {
            store.now = { Date().addingTimeInterval(-e.minutes * 60) }
            let id = try? store.add(kind: Watcher.isLink(e.text) ? .link : .text, text: e.text, app: e.app, page: e.page)
            if let id, e.app == "Mail" { try? store.setSource(id, writtenSource) }
        }
        store.now = real
    }

    /// Three windows that differ in how they are opened, how large they are and what they show, not only in looks.
    /// So one choice answers three questions. "yours" shows the settings file, once there is one.
    static func choices() -> [(name: String, settings: Settings)] {
        var clicks = Settings(), saved = Settings()
        clicks.layout = "detailed"; clicks.dockIcon = true; clicks.textSize = 18
        saved.layout = "saved"
        var all = [("keys", Settings()), ("clicks", clicks), ("saved", saved)]
        let file = Place.dataFolder.appendingPathComponent("settings.json")
        if FileManager.default.fileExists(atPath: file.path), let mine = Settings.load(from: file).settings { all.append(("yours", mine)) }
        return all
    }

    static func pictures(into target: URL) -> Bool {
        let place = folder()
        defer { try? FileManager.default.removeItem(at: place) }
        guard let store = try? Store(folder: place) else { return false }
        fill(store)
        let board = NSPasteboard(name: .init("clipboard-pictures-\(UUID().uuidString)"))
        defer { board.releaseGlobally() }
        try? FileManager.default.createDirectory(at: target, withIntermediateDirectories: true)
        return choices().allSatisfy { name, s in
            let model = PanelModel(store: store, watcher: Watcher(board: board, store: store, settings: s), settings: s)
            model.isTrusted = { false }
            let panel = Panel(model: model)
            panel.staysHidden = true
            panel.show()
            defer { panel.hide() }
            guard panel.picture(to: target.appendingPathComponent(name + ".png")) else { return false }
            // Two more for people with fixed texts: the form for the blanks, and the window to change the texts.
            guard name == "saved", let i = model.clips.firstIndex(where: { Filling($0, now: Date()) != nil }) else { return true }
            model.choose(i)
            let texts = SavedTexts(store: store)
            texts.open(model.clips[i].id, textSize: s.textSize)
            return panel.picture(to: target.appendingPathComponent("saved-blanks.png"))
                && Panel.picture(of: SavedTexts.window(texts), to: target.appendingPathComponent("saved-edit.png"))
        } && together(["keys", "clicks", "saved", "saved-blanks"], in: target)
    }

    /// All choices in one numbered picture, so there is only one file to open.
    private static func together(_ names: [String], in folder: URL) -> Bool {
        let images = names.compactMap { NSImage(contentsOf: folder.appendingPathComponent($0 + ".png")) }
        guard images.count == names.count else { return false }
        let gap = 24.0, title = 44.0
        let columns = [0, 1].map { side in images.indices.filter { $0 % 2 == side } }
        let widths = columns.map { $0.map { images[$0].size.width }.max() ?? 0 }
        let height = columns.map { $0.reduce(gap) { $0 + images[$1].size.height + title + gap } }.max() ?? 0
        let sheet = NSImage(size: NSSize(width: widths[0] + widths[1] + 3 * gap, height: height), flipped: true) { area in
            NSColor(white: 0.86, alpha: 1).setFill(); area.fill()
            for (c, column) in columns.enumerated() {
                let x = c == 0 ? gap : widths[0] + 2 * gap
                var y = gap
                for i in column {
                    ("\(i + 1)  \(names[i])" as NSString).draw(at: NSPoint(x: x, y: y), withAttributes: [.font: NSFont.boldSystemFont(ofSize: 26), .foregroundColor: NSColor.black])
                    images[i].draw(in: NSRect(origin: NSPoint(x: x, y: y + title), size: images[i].size), from: .zero, operation: .sourceOver, fraction: 1, respectFlipped: true, hints: nil)
                    y += title + images[i].size.height + gap
                }
            }
            return true
        }
        guard let tiff = sheet.tiffRepresentation, let png = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:]) else { return false }
        return (try? png.write(to: folder.appendingPathComponent("windows.png"))) != nil
    }

    /// The app icon: three sheets, drawn here so there is no image file to ship. An icon file is a list of PNGs, each with
    /// a four letter type and its length. Written here, because Apple's iconutil fails in a closed session.
    static func icon(into file: URL) -> Bool {
        func number(_ n: Int) -> Data { withUnsafeBytes(of: UInt32(n).bigEndian) { Data($0) } }
        var body = Data()
        for (type, pixels) in [("ic11", 32), ("ic12", 64), ("ic07", 128), ("ic13", 256), ("ic08", 256), ("ic14", 512), ("ic09", 512), ("ic10", 1024)] {
            let unit = CGFloat(pixels) / 100
            guard let image = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pixels, pixelsHigh: pixels, bitsPerSample: 8,
                                               samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                                               bytesPerRow: 0, bitsPerPixel: 0) else { return false }
            NSGraphicsContext.saveGraphicsState()
            NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: image)
            func box(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ r: CGFloat, _ color: NSColor) {
                color.setFill()
                NSBezierPath(roundedRect: NSRect(x: x * unit, y: y * unit, width: w * unit, height: h * unit), xRadius: r * unit, yRadius: r * unit).fill()
            }
            box(9, 9, 82, 82, 19, NSColor(srgbRed: 0.10, green: 0.33, blue: 0.48, alpha: 1))
            box(34, 36, 42, 44, 5, NSColor(white: 1, alpha: 0.35))
            box(29, 29, 42, 44, 5, NSColor(white: 1, alpha: 0.6))
            box(24, 22, 42, 44, 5, .white)
            for (i, width) in [30.0, 30, 19].enumerated() {
                box(30, 53 - CGFloat(i) * 10, width, 4.5, 2, NSColor(srgbRed: 0.10, green: 0.33, blue: 0.48, alpha: 1))
            }
            NSGraphicsContext.restoreGraphicsState()
            guard let png = image.representation(using: .png, properties: [:]) else { return false }
            body += Data(type.utf8) + number(png.count + 8) + png
        }
        return (try? (Data("icns".utf8) + number(body.count + 8) + body).write(to: file)) != nil
    }
}
