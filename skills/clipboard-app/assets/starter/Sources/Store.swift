import CryptoKit
import Foundation
import SQLite3

struct Clip: Identifiable, Equatable {
    enum Kind: String { case text, link, image, file }
    var id: Int64
    var kind: Kind
    var text: String        // the text, the file paths (one per line), or a description of an image
    var name: String        // set by the user, for saved texts
    var app: String         // the app in front when it was copied
    var appID = ""          // its bundle ID, for "Never save from"
    var page = ""           // web address, if the browser put it on the clipboard
    var used: Date          // last copied, decides the place in the list
    var first = Date()      // first copied, never changes
    var source = ""         // written by the user: who or what it is from
    var kept: Bool
    var image: String       // file name inside the images folder, empty for text
}

/// One line of saved-texts.json and of the file that "import" reads.
struct SavedText: Codable, Equatable { var name: String; var text: String; var source: String? }

/// The history: one SQLite file plus one folder for images. No network, no log of contents.
/// Saved texts are also written to saved-texts.json, the only part of the content that goes into a backup.
final class Store {
    private var db: OpaquePointer?
    private let savedFile: URL
    let images: URL
    var now: () -> Date = Date.init

    init(folder: URL) throws {
        try Place.prepare(folder)
        images = folder.appendingPathComponent("images", isDirectory: true)
        try Place.prepare(images)
        savedFile = folder.appendingPathComponent("saved-texts.json")
        let file = folder.appendingPathComponent("history.sqlite")
        guard sqlite3_open(file.path, &db) == SQLITE_OK else { throw Failure(message: lastError) }
        sqlite3_busy_timeout(db, 2000)
        try? FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: file.path)
        Place.backUp(folder, true)
        for url in [file, images] { Place.backUp(url, false) }
        // secure_delete overwrites deleted text in this file. Backups and disk snapshots are out of its reach.
        try run("PRAGMA secure_delete = ON")
        try run("""
            CREATE TABLE IF NOT EXISTS clips (
              id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, text TEXT NOT NULL,
              folded TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', app TEXT NOT NULL DEFAULT '',
              used REAL NOT NULL, kept INTEGER NOT NULL DEFAULT 0,
              image TEXT NOT NULL DEFAULT '', bytes INTEGER NOT NULL DEFAULT 0)
            """)
        try run("CREATE INDEX IF NOT EXISTS clips_used ON clips (kept, used)")
        try addColumns()
        // After a restore from a backup only the saved texts are there. Read them before anything overwrites the file.
        // An empty history, not a missing file: a start that broke off halfway is made up for at the next one.
        if try query("SELECT * FROM clips LIMIT 1", []).isEmpty, let data = try? Data(contentsOf: savedFile), let texts = try? JSONDecoder().decode([SavedText].self, from: data) { try take(texts) }
    }

    /// The table outlives every update, so new columns are added to it, once.
    private func addColumns() throws {
        try run("BEGIN IMMEDIATE")
        let statement = try prepare("PRAGMA user_version", [])
        let version = sqlite3_step(statement) == SQLITE_ROW ? sqlite3_column_int(statement, 0) : 0
        sqlite3_finalize(statement)
        if version < 1 {
            try run("ALTER TABLE clips ADD COLUMN app_id TEXT NOT NULL DEFAULT ''")
            try run("ALTER TABLE clips ADD COLUMN page TEXT NOT NULL DEFAULT ''")
            try run("PRAGMA user_version = 1")
        }
        if version < 2 {
            try run("ALTER TABLE clips ADD COLUMN first REAL NOT NULL DEFAULT 0")
            try run("ALTER TABLE clips ADD COLUMN source TEXT NOT NULL DEFAULT ''")
            try run("ALTER TABLE clips ADD COLUMN place INTEGER NOT NULL DEFAULT 0")     // order of the kept entries
            try run("UPDATE clips SET first = used")
            try run("PRAGMA user_version = 2")
        }
        try run("COMMIT")
    }

    deinit { sqlite3_close(db) }

    struct Failure: Error { let message: String }
    private var lastError: String { db.map { String(cString: sqlite3_errmsg($0)) } ?? "no database" }

    // MARK: Writing

    /// The same content again moves to the top. It never makes a second row.
    @discardableResult
    func add(kind: Clip.Kind, text: String, app: String = "", appID: String = "", page: String = "",
             kept: Bool = false, name: String = "") throws -> Int64 {
        let id = try upsert(key: Self.key(kind, text), kind: kind, text: text, app: app, appID: appID, page: page, kept: kept, name: name, image: "", bytes: 0)
        if kept { try writeSaved() }
        return id
    }

    private static func key(_ kind: Clip.Kind, _ text: String) -> String { (kind == .file ? "file:" : "text:") + hash(Data(text.utf8)) }

    @discardableResult
    func addImage(_ image: PreparedImage, app: String = "", appID: String = "", page: String = "") throws -> Int64 {
        let file = image.hash + ".png", key = "image:" + image.hash
        let isNew = try query("SELECT * FROM clips WHERE key = ?", [key]).isEmpty
        do {
            try Place.write(image.png, to: images.appendingPathComponent(file))
            try Place.write(image.thumbnail, to: thumbnailURL(file))
            return try upsert(key: key, kind: .image, text: image.title, app: app, appID: appID, page: page, kept: false,
                              name: "", image: file, bytes: image.png.count + image.thumbnail.count)
        } catch {
            if isNew { removeFiles(file) }      // a picture without a row could never be deleted again
            throw error
        }
    }

    private func upsert(key: String, kind: Clip.Kind, text: String, app: String, appID: String, page: String, kept: Bool, name: String,
                        image: String, bytes: Int) throws -> Int64 {
        let time = now().timeIntervalSince1970
        // Where and when it was copied first stays. A later copy only fills in what was not known.
        try run("""
            INSERT INTO clips (key, kind, text, folded, name, app, app_id, page, used, first, kept, place, image, bytes)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,\(Self.lastPlace),?,?)
            ON CONFLICT(key) DO UPDATE SET used = excluded.used,
              app = CASE WHEN app = '' THEN excluded.app ELSE app END,
              app_id = CASE WHEN app = '' THEN excluded.app_id ELSE app_id END,
              page = CASE WHEN page = '' THEN excluded.page ELSE page END,
              place = CASE WHEN kept = 1 THEN place ELSE excluded.place END,
              kept = max(kept, excluded.kept),
              name = CASE WHEN excluded.name = '' THEN name ELSE excluded.name END
            """, [key, kind.rawValue, text, Self.fold(text), name, app, appID, page, time, time,
                  kept ? 1 : 0, image, bytes])
        return try query("SELECT * FROM clips WHERE key = ?", [key]).first?.id ?? 0
    }

    // MARK: Kept entries

    /// New ones go to the end, so Cmd+1 to 9 stay where the fingers know them.
    private static let lastPlace = "(SELECT coalesce(max(place), 0) + 1 FROM clips)"

    func setKept(_ id: Int64, _ kept: Bool) throws {
        try run("UPDATE clips SET place = CASE WHEN kept = 1 THEN place ELSE \(Self.lastPlace) END, kept = ? WHERE id = ?", [kept ? 1 : 0, id])
        try writeSaved()
    }

    /// Naming an entry also keeps it.
    func setName(_ id: Int64, _ name: String) throws {
        try run("UPDATE clips SET name = ? WHERE id = ?", [name, id])
        try setKept(id, true)
    }

    func setSource(_ id: Int64, _ source: String) throws {
        try run("UPDATE clips SET source = ? WHERE id = ?", [source, id])
        try writeSaved()
    }

    /// A changed text keeps its row, its place and its first date. If the new text is in the list already, the two become one.
    func change(_ id: Int64, name: String, text: String) throws {
        let kind: Clip.Kind = Watcher.isLink(text) ? .link : .text, key = Self.key(kind, text)
        try delete(where: "key = ? AND id != ?", [key, id])
        try run("UPDATE clips SET key = ?, kind = ?, text = ?, folded = ? WHERE id = ?", [key, kind.rawValue, text, Self.fold(text), id])
        try setName(id, name)
    }

    /// Doing it twice changes nothing. A text under a known name replaces the old one, unless the list has that name twice.
    /// All or none, and the file is written once at the end: during a restore it is the only place with the later texts.
    func take(_ texts: [SavedText]) throws {
        try run("BEGIN IMMEDIATE")
        do {
            for t in texts where !t.text.isEmpty {
                let one = !t.name.isEmpty && texts.filter { $0.name == t.name }.count == 1
                var id = one ? try kept().first { $0.name == t.name }?.id : nil
                if let id { try change(id, name: t.name, text: t.text) }
                else { id = try add(kind: Watcher.isLink(t.text) ? .link : .text, text: t.text, kept: true, name: t.name) }
                if let id, let source = t.source { try setSource(id, source) }
            }
            try run("COMMIT")
        } catch {
            try? run("ROLLBACK")
            throw error
        }
        try writeSaved()
    }

    func order(_ ids: [Int64]) throws {
        for (i, id) in ids.enumerated() { try run("UPDATE clips SET place = ? WHERE id = ?", [i + 1, id]) }
        try writeSaved()
    }

    func kept() throws -> [Clip] { try find("", where: "kept = 1", 10_000) }

    private func writeSaved() throws {
        guard sqlite3_get_autocommit(db) != 0 else { return }       // inside take, which writes at the end
        let texts = try kept().filter { $0.kind == .text || $0.kind == .link }
            .map { SavedText(name: $0.name, text: $0.text, source: $0.source.isEmpty ? nil : $0.source) }
        let e = JSONEncoder()
        e.outputFormatting = [.prettyPrinted, .withoutEscapingSlashes]
        try Place.write(e.encode(texts), to: savedFile)
    }

    func delete(_ id: Int64) throws { try delete(where: "id = ?", [id]) }
    func clearHistory() throws { try delete(where: "kept = 0", []) }

    /// Age, number of entries and image folder size. Kept entries survive all three.
    func cleanUp(_ s: Settings) throws {
        // Calendar days, not hours: with "only today", this afternoon's copies must be gone tomorrow morning.
        let today = Calendar.current.startOfDay(for: now())
        if s.keepDays > 0, let oldest = Calendar.current.date(byAdding: .day, value: 1 - s.keepDays, to: today) {
            try delete(where: "kept = 0 AND used < ?", [oldest.timeIntervalSince1970])
        }
        if s.keepImageDays > 0, let oldest = Calendar.current.date(byAdding: .day, value: 1 - s.keepImageDays, to: today) {
            try delete(where: "kept = 0 AND image != '' AND used < ?", [oldest.timeIntervalSince1970])
        }
        if s.maxEntries > 0 {
            try delete(where: "kept = 0 AND id NOT IN (SELECT id FROM clips WHERE kept = 0 ORDER BY used DESC, id DESC LIMIT ?)",
                       [s.maxEntries])
        }
        try delete(where: """
            kept = 0 AND image != '' AND id IN (SELECT id FROM (
              SELECT id, sum(bytes) OVER (ORDER BY used DESC, id DESC) AS total FROM clips WHERE image != '' AND kept = 0)
              WHERE total > ?)
            """, [s.maxImagesTotalMB * 1_000_000])
    }

    /// Removes the row and our own image files. A file in the user's folder is only a path to us and stays.
    private func delete(where condition: String, _ values: [Any]) throws {
        let gone = try query("SELECT * FROM clips WHERE \(condition)", values)
        guard !gone.isEmpty else { return }
        try run("DELETE FROM clips WHERE \(condition)", values)
        for clip in gone where !clip.image.isEmpty { removeFiles(clip.image) }
        if gone.contains(where: \.kept) { try writeSaved() }
    }

    private func removeFiles(_ image: String) {
        try? FileManager.default.removeItem(at: images.appendingPathComponent(image))
        try? FileManager.default.removeItem(at: thumbnailURL(image))
    }

    // MARK: Reading

    /// Kept entries first, then recent ones. Each has its own limit, so many saved texts cannot hide new copies.
    func find(_ search: String = "", limit: Int = 200) throws -> [Clip] {
        try find(search, where: "kept = 1", limit) + find(search, where: "kept = 0", limit)
    }

    /// Every word of the search must appear somewhere, in the text, the name, the source, the app or the web address.
    func find(_ search: String, where condition: String, _ limit: Int) throws -> [Clip] {
        let words = Self.fold(search).split(whereSeparator: \.isWhitespace).map(String.init)
        var sql = "SELECT * FROM clips WHERE \(condition)"
        var values: [Any] = []
        if !words.isEmpty {
            sql += words.map { _ in " AND (instr(folded, ?) OR instr(fold(name), ?) OR instr(fold(source), ?) OR instr(fold(app), ?) OR instr(fold(page), ?))" }.joined()
            values = words.flatMap { [$0, $0, $0, $0, $0] }
            registerFold()
        }
        sql += " ORDER BY kept * place, used DESC, id DESC LIMIT ?"
        return try query(sql, values + [limit])
    }

    func get(_ id: Int64) throws -> Clip? { try query("SELECT * FROM clips WHERE id = ?", [id]).first }

    func thumbnailURL(_ file: String) -> URL { images.appendingPathComponent("small-" + file) }

    // MARK: Helpers

    /// SQLite only ignores case for A to Z. Folding here makes "GRÜSSE", "grüße" and "gruße" findable too.
    static func fold(_ s: String) -> String {
        s.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil)
    }

    static func hash(_ d: Data) -> String { SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined() }

    private var foldReady = false
    private func registerFold() {
        guard !foldReady else { return }
        foldReady = true
        sqlite3_create_function(db, "fold", 1, SQLITE_UTF8, nil, { context, _, args in
            let text = args?[0].flatMap { sqlite3_value_text($0) }.map { String(cString: $0) } ?? ""
            sqlite3_result_text(context, Store.fold(text), -1, Store.copyText)
        }, nil, nil)
    }

    private static let copyText = unsafeBitCast(-1, to: sqlite3_destructor_type.self)

    private func prepare(_ sql: String, _ values: [Any]) throws -> OpaquePointer? {
        var statement: OpaquePointer?
        guard sqlite3_prepare_v2(db, sql, -1, &statement, nil) == SQLITE_OK else { throw Failure(message: lastError) }
        for (i, value) in values.enumerated() {
            let n = Int32(i + 1)
            switch value {
            case let v as String: sqlite3_bind_text(statement, n, v, Int32(v.utf8.count), Self.copyText)
            case let v as Double: sqlite3_bind_double(statement, n, v)
            case let v as Int64: sqlite3_bind_int64(statement, n, v)
            case let v as Int: sqlite3_bind_int64(statement, n, Int64(v))
            default: preconditionFailure("unsupported value")
            }
        }
        return statement
    }

    private func run(_ sql: String, _ values: [Any] = []) throws {
        let statement = try prepare(sql, values)
        defer { sqlite3_finalize(statement) }
        let result = sqlite3_step(statement)
        guard result == SQLITE_DONE || result == SQLITE_ROW else { throw Failure(message: lastError) }
    }

    private func query(_ sql: String, _ values: [Any]) throws -> [Clip] {
        let statement = try prepare(sql, values)
        defer { sqlite3_finalize(statement) }
        var column: [String: Int32] = [:]
        for i in 0..<sqlite3_column_count(statement) { column[String(cString: sqlite3_column_name(statement, i))] = i }
        func text(_ name: String) -> String {
            let i = column[name]!
            guard let bytes = sqlite3_column_blob(statement, i) else { return "" }
            return String(decoding: Data(bytes: bytes, count: Int(sqlite3_column_bytes(statement, i))), as: UTF8.self)
        }
        var clips: [Clip] = []
        while sqlite3_step(statement) == SQLITE_ROW {
            clips.append(Clip(id: sqlite3_column_int64(statement, column["id"]!), kind: .init(rawValue: text("kind")) ?? .text,
                              text: text("text"), name: text("name"), app: text("app"),
                              appID: text("app_id"), page: text("page"),
                              used: Date(timeIntervalSince1970: sqlite3_column_double(statement, column["used"]!)),
                              first: Date(timeIntervalSince1970: sqlite3_column_double(statement, column["first"]!)), source: text("source"),
                              kept: sqlite3_column_int(statement, column["kept"]!) == 1, image: text("image")))
        }
        return clips
    }
}
