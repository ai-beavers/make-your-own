import AppKit
import SwiftUI

/// What the window shows and what its keys do. No windows and no key presses in here, so it can be tested.
final class PanelModel: ObservableObject {
    @Published var clips: [Clip] = []
    @Published var selected = 0
    @Published var search = "" { didSet { if search != oldValue { selected = 0; reload() } } }
    @Published var asking: Question?        // set while the user writes a name or a source for an entry
    @Published var answer = ""
    @Published var filling: Filling?        // set while the blanks of a saved text are filled in
    @Published var settings: Settings
    @Published var paused = false
    @Published var settingsProblem: String?
    @Published var readingDenied = false
    @Published var offerAutoPaste = false

    struct Question { let clip: Clip; let aboutSource: Bool }

    let store: Store
    let watcher: Watcher
    var isTrusted: () -> Bool = { AXIsProcessTrusted() }
    var pressPaste: () -> Void = Keys.pressPaste
    var close: () -> Void = {}
    var askForPermission: () -> Void = {}
    var resume: () -> Void = {}
    var openPrivacySettings: () -> Void = {}
    var openSettingsFile: () -> Void = {}
    var togglePause: () -> Void = {}
    var showMenu: () -> Void = {}
    var resize: (Double) -> Void = { _ in }
    var neverSaveFrom: (Clip) -> Void = { _ in }
    var editSaved: (Clip?) -> Void = { _ in }
    var blanksMemory = Filling.Memory()
    var saveShapes: ([String: String]) -> Void = { _ in }
    /// Whether the user said "not now". Set from outside, so the self test leaves no settings behind.
    var saidNotNow: () -> Bool = { UserDefaults.standard.bool(forKey: "autoPasteDeclined") }
    var setNotNow: (Bool) -> Void = { UserDefaults.standard.set($0, forKey: "autoPasteDeclined") }
    /// Time for the other app to get its text field back after our window is gone.
    var afterClosing: (@escaping () -> Void) -> Void = { DispatchQueue.main.asyncAfter(deadline: .now() + 0.12, execute: $0) }

    init(store: Store, watcher: Watcher, settings: Settings) {
        self.store = store
        self.watcher = watcher
        self.settings = settings
    }

    func reload() {
        let id = clips.indices.contains(selected) ? clips[selected].id : nil
        clips = (try? store.find(search)) ?? []
        // A new copy must not move the selection away from the entry the user is looking at.
        if selected > 0, let i = clips.firstIndex(where: { $0.id == id }) { selected = i }
        selected = min(max(0, selected), max(0, clips.count - 1))
    }

    func willOpen() {
        asking = nil
        // Half filled and closed to look something up: go on where the user left, but not hours later.
        if let started = filling?.started, store.now().timeIntervalSince(started) > 600 { filling = nil }
        offerCopies()
        search = ""
        selected = 0
        reload()
        // Start on the newest copy, also next to saved texts: those have Cmd+1 to 9, and Enter brings back
        // what was copied last even if a saved text was used in between.
        if let i = clips.firstIndex(where: { !$0.kept }) { selected = i }
        readingDenied = watcher.readingDenied
        if isTrusted() { setNotNow(false); offerAutoPaste = false }
    }

    func move(_ step: Int) { selected = min(max(0, selected + step), max(0, clips.count - 1)) }

    /// The clipboard always gets the entry first. Pressing Cmd+V for the user is the extra on top.
    func choose(_ index: Int? = nil) {
        let i = index ?? selected
        guard clips.indices.contains(i) else { return }
        let clip = clips[i]
        finishAsking()
        filling = Filling(clip, now: store.now())
        guard filling != nil else { return hand(clip) }
        offerCopies()
        if let f = filling, f.value(f.current).isEmpty == false { filling?.at = f.nextEmpty ?? 0 }
    }

    /// The text with its source and the day it was first copied under it, for quotes.
    func chooseWithSource(_ clip: Clip) {
        finishAsking()
        guard clip.kind == .text || clip.kind == .link, var c = try? store.get(clip.id) else { return }
        let known = [c.source, c.page].filter { !$0.isEmpty }
        c.text += "\n" + Words.sourceLine((known.isEmpty ? [c.app] : known).filter { !$0.isEmpty }.joined(separator: ", "), Self.day.string(from: c.first))
        hand(c)
    }

    // MARK: Blanks

    private func offerCopies() {
        let recent = (try? store.find("", where: "kept = 0", 50)) ?? []
        filling?.offerCopies(recent, blanksMemory, now: store.now())
    }

    func finishFilling() {
        guard let done = filling else { return }
        done.remember(in: &blanksMemory, now: store.now())
        saveShapes(blanksMemory.shapes)
        filling = nil
        hand(done.result)
    }

    /// The arrow keys go through the recent copies for the blank with the cursor.
    private func nextOffer(_ step: Int) {
        guard let f = filling, let offers = f.offers[f.current], !offers.isEmpty else { return }
        let i = offers.firstIndex { $0.text == f.value(f.current) }.map { $0 + step } ?? (step > 0 ? 0 : offers.count - 1)
        filling?.values[f.current] = offers[(i + offers.count) % offers.count].text
    }

    private func hand(_ clip: Clip) {
        guard watcher.putBack(clip) else { return }
        guard settings.enter == "paste" else { return close() }
        if isTrusted() {
            close()
            // If the clipboard or the app in front changed in the meantime, the user is already doing something else.
            let count = watcher.board.changeCount, app = watcher.frontApp().id
            afterClosing { [watcher, pressPaste] in
                if watcher.board.changeCount == count, watcher.frontApp().id == app { pressPaste() }
            }
        } else if saidNotNow() || offerAutoPaste {
            close()
        } else {
            offerAutoPaste = true       // explained once, inside our own window, never as a popup
        }
    }

    func declineAutoPaste() {
        setNotNow(true)
        offerAutoPaste = false
        close()
    }

    func toggleKept(_ clip: Clip) { try? store.setKept(clip.id, !clip.kept); reload() }
    func delete(_ clip: Clip) { try? store.delete(clip.id); reload() }

    func ask(_ clip: Clip, aboutSource: Bool) {
        finishAsking()
        answer = aboutSource ? clip.source : clip.name
        asking = Question(clip: clip, aboutSource: aboutSource)
        selected = clips.firstIndex { $0.id == clip.id } ?? selected
    }

    /// Also when the window closes, so a written source is not lost by clicking elsewhere. Only Esc drops it.
    func finishAsking() {
        guard let q = asking else { return }
        asking = nil
        let text = answer.trimmingCharacters(in: .whitespacesAndNewlines)
        if q.aboutSource { try? store.setSource(q.clip.id, text) }
        else if !text.isEmpty, text != q.clip.name { try? store.setName(q.clip.id, text) }
        reload()
    }

    static let day: DateFormatter = {
        let f = DateFormatter()
        f.dateStyle = .long
        return f
    }()

    enum Key: Equatable { case up, down, enter, tab, backTab, escape, pick(Int), keep, name, withSource, source, edit, delete, bigger, smaller }

    /// Returns true when the key was used up.
    func press(_ key: Key) -> Bool {
        if asking != nil {
            switch key {
            case .enter: finishAsking()
            case .escape: asking = nil
            default: return false
            }
            return true
        }
        if key == .bigger { resize(1); return true }
        if key == .smaller { resize(-1); return true }
        if let f = filling {
            switch key {
            case .tab: filling?.at = (f.at + 1) % f.blanks.count
            case .backTab: filling?.at = (f.at + f.blanks.count - 1) % f.blanks.count
            case .down: nextOffer(1)
            case .up: nextOffer(-1)
            case .enter: if let next = f.nextEmpty { filling?.at = next } else { finishFilling() }
            case .escape: filling = nil; willOpen()
            default: break              // no entry is visible here that could be kept or deleted
            }
            return true
        }
        let current = clips.indices.contains(selected) ? clips[selected] : nil
        switch key {
        case .up: move(-1)
        case .down: move(1)
        case .enter: choose()
        case .escape: if search.isEmpty { close() } else { search = "" }
        case .pick(let n): choose(n - 1)
        case .keep: if let current { toggleKept(current) }
        case .name: if let current { ask(current, aboutSource: false) }
        case .withSource: if let current { chooseWithSource(current) }
        case .source: if let current { ask(current, aboutSource: true) }
        case .edit: editSaved(current?.kept == true ? current : nil)
        case .delete: if let current { delete(current) }
        case .tab, .backTab, .bigger, .smaller: return false
        }
        return true
    }
}
