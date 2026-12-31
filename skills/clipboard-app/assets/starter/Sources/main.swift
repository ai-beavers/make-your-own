import AppKit

setvbuf(stdout, nil, _IOLBF, 0)
let arguments = Array(CommandLine.arguments.dropFirst())
let application = NSApplication.shared
application.setActivationPolicy(.accessory)     // no Dock icon

switch arguments.first {
case "--self-test":
    exit(SelfTest.run())        // 0 fine, 1 failed, 3 fine so far but no clipboard in this session
case "--icon":
    exit(arguments.count > 1 && Demo.icon(into: URL(fileURLWithPath: arguments[1])) ? 0 : 1)
case "--pictures":
    exit(arguments.count > 1 && Demo.pictures(into: URL(fileURLWithPath: arguments[1])) ? 0 : 1)
case "--import-saved":
    exit(arguments.count > 1 && importSaved(from: arguments[1], into: Place.dataFolder) ? 0 : 1)
case "--check-settings":
    let file = Place.dataFolder.appendingPathComponent("settings.json")
    let problem = FileManager.default.fileExists(atPath: file.path) ? Settings.load(from: file).problem : nil
    print(problem.map { "Mistake in \(file.path): \($0)" } ?? "Settings are fine.")
    exit(problem == nil ? 0 : 1)
case "--check-shortcut":
    exit(arguments.count > 1 && Shortcut.report(arguments[1]) ? 0 : 1)
default:
    let startCheck = arguments.first == "--start-check"
    let demo = startCheck || arguments.first == "--demo"
    // Held in a constant for the whole run. NSApplication does not keep its delegate alive.
    let app = App(demo: demo, layout: demo && arguments.count > 1 ? arguments[1] : nil, startCheck: startCheck)
    application.delegate = app
    withExtendedLifetime(app) { application.run() }
}

/// Reads [{"name": "...", "text": "..."}] into the saved texts.
func importSaved(from path: String, into folder: URL, quiet: Bool = false) -> Bool {
    guard let data = FileManager.default.contents(atPath: path),
          let entries = try? JSONDecoder().decode([SavedText].self, from: data) else {
        print("Could not read \(path). Expected a list like [{\"name\": \"Address\", \"text\": \"...\"}]")
        return false
    }
    do {
        let store = try Store(folder: folder)
        try store.take(entries)
        if quiet { return true }
        let texts = entries.map(\.text).filter { !$0.isEmpty }
        print("Saved texts ready: \(Set(texts).count)")
        if Set(texts).count < texts.count { print("The same text was in the list more than once. It is saved once, under its first name.") }
        return true
    } catch { print("Could not open the history: \(error)"); return false }
}
