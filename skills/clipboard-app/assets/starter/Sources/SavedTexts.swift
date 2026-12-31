import AppKit
import SwiftUI

/// The window to add, change, order and delete saved texts. What is on the right is a draft: it goes into the store with
/// "Save", when another text is chosen and when the window closes, so half a word never replaces a good text.
final class SavedTexts: ObservableObject {
    @Published private(set) var rows: [Clip] = []
    @Published private(set) var selected: Int64?
    @Published private(set) var writing = false     // something is on the right, a saved text or a new one
    @Published var name = ""
    @Published var text = ""
    @Published var size = 13.0
    var changed: () -> Void = {}
    private let store: Store

    init(store: Store) { self.store = store }

    var current: Clip? { rows.first { $0.id == selected } }
    var position: Int? { rows.firstIndex { $0.id == selected } }
    var isText: Bool { current.map { $0.kind == .text || $0.kind == .link } ?? true }
    var isChanged: Bool {
        guard writing, !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return false }
        return name != current?.name ?? "" || text != current?.text ?? ""
    }

    func open(_ id: Int64?, textSize: Double) {
        save()
        size = textSize
        reload()
        load(id ?? selected ?? rows.first?.id)
    }

    func choose(_ id: Int64?) {
        guard let id, id != selected else { return }
        save()
        load(id)
    }

    func new() { save(); load(nil); writing = true }

    func save() {
        guard isChanged else { return }
        if let current {
            if isText { try? store.change(current.id, name: name, text: text) } else { try? store.setName(current.id, name) }
        } else {
            selected = try? store.add(kind: Watcher.isLink(text) ? .link : .text, text: text, kept: true, name: name)
        }
        reload()
    }

    func delete() {
        guard let i = position else { return load(rows.first?.id) }     // a new text that was never saved
        try? store.delete(rows[i].id)
        reload()
        load(rows.isEmpty ? nil : rows[min(i, rows.count - 1)].id)
    }

    func move(_ step: Int) {
        guard let i = position, rows.indices.contains(i + step) else { return }
        rows.swapAt(i, i + step)
        order()
    }

    func move(_ from: IndexSet, to: Int) { rows.move(fromOffsets: from, toOffset: to); order() }

    private func order() { try? store.order(rows.map(\.id)); reload() }
    private func reload() { rows = (try? store.kept()) ?? []; changed() }
    private func load(_ id: Int64?) {
        selected = rows.contains { $0.id == id } ? id : nil
        name = current?.name ?? ""
        text = current?.text ?? ""
        writing = current != nil
    }

    static func window(_ texts: SavedTexts) -> NSWindow {
        let scale = min(1.5, max(1, texts.size / 13))
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 720 * scale, height: 460 * scale),
                         styleMask: [.titled, .closable, .resizable, .miniaturizable], backing: .buffered, defer: false)
        w.title = Words.saved
        w.isReleasedWhenClosed = false
        w.contentMinSize = NSSize(width: 560, height: 360)
        let view = NSHostingView(rootView: SavedTextsView(texts: texts))
        view.sizingOptions = []
        w.contentView = view
        w.center()
        return w
    }
}

struct SavedTextsView: View {
    @ObservedObject var texts: SavedTexts
    @State private var asksDelete = false

    private var font: Font { .system(size: texts.size) }

    var body: some View {
        HStack(spacing: 0) {
            VStack(spacing: 0) {
                List(selection: Binding(get: { texts.selected }, set: { texts.choose($0) })) {
                    ForEach(texts.rows) { clip in
                        Text(clip.name.isEmpty ? String(clip.text.prefix(60)) : clip.name).lineLimit(1).padding(.vertical, 2).tag(clip.id)
                    }
                    .onMove { texts.move($0, to: $1) }
                }
                Divider()
                VStack(alignment: .leading) {
                    Button(Words.newText) { texts.new() }
                    HStack {
                        Button(Words.moveUp) { texts.move(-1) }.disabled((texts.position ?? 0) == 0)
                        Button(Words.moveDown) { texts.move(1) }.disabled(texts.position.map { $0 + 1 >= texts.rows.count } ?? true)
                    }
                }
                .padding(10).frame(maxWidth: .infinity, alignment: .leading)
            }
            .frame(width: 230 * min(1.5, max(1, texts.size / 13)))
            Divider()
            VStack(alignment: .leading, spacing: 10) {
                if texts.writing {
                    TextField(Words.nameOfText, text: $texts.name).textFieldStyle(.roundedBorder)
                    if texts.isText {
                        TextEditor(text: $texts.text).autocorrectionDisabled().border(.separator)
                        Text(Words.blanksHelp).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    } else {
                        Text(texts.text).foregroundStyle(.secondary)
                        Spacer()
                    }
                    HStack {
                        Button(Words.delete + "…") { asksDelete = true }
                        Spacer()
                        Button(Words.save) { texts.save() }.buttonStyle(.borderedProminent).keyboardShortcut("s").disabled(!texts.isChanged)
                    }
                } else {
                    Text(Words.chooseText).foregroundStyle(.secondary).frame(maxWidth: .infinity, maxHeight: .infinity)
                }
                Divider()
                Text(Words.backupNote).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            .padding(14)
        }
        .font(font)
        .background(Color(nsColor: .windowBackgroundColor))
        .confirmationDialog(Words.deleteTextQuestion, isPresented: $asksDelete) {
            Button(Words.delete, role: .destructive) { texts.delete() }
        }
    }
}
