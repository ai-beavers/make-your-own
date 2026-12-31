import SwiftUI

struct PanelView: View {
    @ObservedObject var model: PanelModel
    @State private var hovered: Int64?

    private var size: CGFloat { model.settings.textSize }
    private var scale: CGFloat { max(1, size / 13) }
    /// People who click get buttons with words instead of key hints.
    private var clicks: Bool { model.settings.dockIcon }
    private var detailed: Bool { model.settings.layout == "detailed" }
    /// Pale colours are hard to see for the people who ask for large text.
    private var strong: Bool { clicks || size >= 16 }
    private var quiet: Color { strong ? .primary.opacity(0.78) : .secondary }

    var body: some View {
        VStack(spacing: 0) {
            if model.asking != nil { banner }        // the question above the field, everything else below it
            Group {
                if let f = model.filling { title(f.clip.name) } else { field }
            }
            .padding(.horizontal, 14).padding(.vertical, 11)
            if model.asking == nil { banner }
            Divider()
            if let f = model.filling { BlanksForm(model: model, filling: f, size: size, quiet: quiet) } else { list }
            Divider()
            footer.padding(.horizontal, 14).padding(.vertical, 7)
        }
        .background(Color(nsColor: .windowBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(.separator))
    }

    private func title(_ text: String) -> some View {
        Text(text).font(.system(size: size + 3, weight: .semibold)).lineLimit(1)
            .frame(maxWidth: .infinity, minHeight: (size + 3) * 1.4, alignment: .leading)
    }

    private var field: some View {
        HStack(spacing: 8) {
            Image(systemName: model.asking == nil ? "magnifyingglass" : "pencil").font(.system(size: size)).foregroundStyle(quiet)
            InputField(text: model.asking == nil ? $model.search : $model.answer,
                       placeholder: model.asking.map { $0.aboutSource ? Words.sourceExample : Words.nameIt } ?? Words.search, size: size + 3)
                .frame(height: (size + 3) * 1.4)
        }
    }

    @ViewBuilder private var banner: some View {
        if model.readingDenied {
            notice(Words.readingDenied) { Button(Words.openSettings) { model.openPrivacySettings() } }
        } else if let problem = model.settingsProblem {
            notice(problem) { Button(Words.editSettings) { model.openSettingsFile() } }
        } else if let q = model.asking {
            notice(q.aboutSource ? Words.sourceFor(String(preview(q.clip).prefix(60))) : Words.nameIt) {
                Button(Words.cancel) { model.asking = nil }
                Button(Words.save) { model.finishAsking() }
            }
        } else if model.offerAutoPaste {
            notice(Words.copiedPressPaste) {
                Button(Words.notNow) { model.declineAutoPaste() }
                Button(Words.allow) { model.askForPermission() }
            }
        } else if model.paused {
            notice(Words.pausedBanner) { Button(Words.resume) { model.resume() } }
        }
    }

    private func notice<B: View>(_ text: String, @ViewBuilder buttons: () -> B) -> some View {
        HStack { Text(text).fixedSize(horizontal: false, vertical: true); Spacer(); buttons() }
            .font(.system(size: size - 1))
            .padding(.horizontal, 14).padding(.vertical, 8)
            .background(Color.accentColor.opacity(0.12))
    }

    @ViewBuilder private var list: some View {
        if model.clips.isEmpty {
            Text(model.search.isEmpty ? Words.empty : Words.noMatch).font(.system(size: size)).foregroundStyle(quiet)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if model.settings.layout == "saved" {
            HStack(spacing: 0) {
                column(Words.saved) { $0.kept }.frame(width: 270 * min(1.5, scale))
                Divider()
                column(Words.recent) { !$0.kept }
            }
        } else {
            column(nil) { _ in true }
        }
    }

    private func column(_ title: String?, _ belongs: @escaping (Clip) -> Bool) -> some View {
        ScrollViewReader { scroll in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 1) {
                    if let title {
                        HStack {
                            Text(title).fontWeight(.semibold)
                            Spacer()
                            if title == Words.saved { Button(Words.edit) { model.editSaved(nil) }.buttonStyle(.link) }
                        }
                        .font(.system(size: size - 2)).foregroundStyle(quiet).padding(.horizontal, 8).padding(.bottom, 3)
                    }
                    ForEach(Array(model.clips.enumerated()).filter { belongs($0.element) }, id: \.element.id) { i, clip in
                        row(i, clip).id(clip.id)
                    }
                }
                .padding(8)
            }
            .onChange(of: model.selected) { _, i in
                if model.clips.indices.contains(i) { scroll.scrollTo(model.clips[i].id) }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private func row(_ i: Int, _ clip: Clip) -> some View {
        let isSelected = i == model.selected
        let blue = isSelected && strong
        let faint: Color = blue ? .white : quiet
        let named = !clip.name.isEmpty
        let isText = clip.kind == .text || clip.kind == .link
        let copied = !(clip.app + clip.page + clip.source).isEmpty      // not a text the user wrote into the app
        let active = hovered == clip.id || (clicks && isSelected)
        let source = Words.firstCopied(clip.app, Self.when.string(from: clip.first))
        return HStack(alignment: .center, spacing: 9) {
            picture(clip, size: (detailed ? 38 : (clip.kind == .image ? 26 : 16)) * scale).foregroundStyle(faint)
            VStack(alignment: .leading, spacing: 3) {
                if named { Text(clip.name).font(.system(size: size, weight: .medium)).lineLimit(1) }
                Text(preview(clip))
                    .font(.system(size: named ? size - 1 : size, design: model.settings.monospace && !named ? .monospaced : .default))
                    .foregroundStyle(named ? faint : (blue ? .white : .primary))
                    .lineLimit(detailed ? 2 : 1)
                if detailed {
                    Group {
                        if !clip.source.isEmpty { Text(clip.source).fontWeight(.medium) }
                        if let page = URL(string: clip.page), !clip.page.isEmpty {
                            Button { model.close(); NSWorkspace.shared.open(page) } label: { Text(clip.page).underline().truncationMode(.middle) }
                                .buttonStyle(.plain).foregroundStyle(blue ? .white : Self.link).help(Words.openPage)
                        }
                        if copied {
                            ViewThatFits(in: .horizontal) {
                                HStack(spacing: 10) { Text(source); sourceButtons(clip) }
                                VStack(alignment: .leading, spacing: 3) { Text(source); sourceButtons(clip) }
                            }
                        }
                    }
                    .font(.system(size: size - 2)).foregroundStyle(faint).lineLimit(1)
                }
            }
            Spacer(minLength: 6)
            if clicks {         // the place stays reserved, so nothing jumps under the pointer
                VStack(spacing: 4) {
                    word(clip.kept ? Words.unkeep : Words.keep) { model.toggleKept(clip) }
                    word(Words.delete) { model.delete(clip) }
                }
                .opacity(active ? 1 : 0).allowsHitTesting(active)
            } else if active {
                symbol(clip.kept ? "pin.slash" : "pin", clip.kept ? Words.unkeep : Words.keep) { model.toggleKept(clip) }
                symbol("trash", Words.delete) { model.delete(clip) }
            } else {
                if clip.kept, model.settings.layout != "saved" { Image(systemName: "pin.fill").font(.system(size: size - 3)).foregroundStyle(faint) }
                if i < 9 { Text("⌘\(i + 1)").font(.system(size: size - 3).monospacedDigit()).foregroundStyle(faint) }
            }
        }
        .padding(.horizontal, 8).padding(.vertical, detailed ? 7 : 5)
        .background(RoundedRectangle(cornerRadius: 6).fill(blue ? Self.blue : isSelected ? Color.accentColor.opacity(0.22) : .clear))
        .contentShape(Rectangle())
        .onTapGesture { model.choose(i) }
        .help([clip.source, clip.page, source].filter { !$0.isEmpty }.joined(separator: "\n"))
        .onHover { hovered = $0 ? clip.id : (hovered == clip.id ? nil : hovered) }
        .contextMenu {
            if isText {
                Button(Words.copyWithSource) { model.chooseWithSource(clip) }
                Button(clip.source.isEmpty ? Words.writeSource : Words.changeSource) { model.ask(clip, aboutSource: true) }
            }
            if let page = URL(string: clip.page), !clip.page.isEmpty { Button(Words.openPage) { model.close(); NSWorkspace.shared.open(page) } }
            Button(clip.kept ? Words.unkeep : Words.keep) { model.toggleKept(clip) }
            Button(Words.rename) { model.ask(clip, aboutSource: false) }
            Button(clip.kept ? Words.edit : Words.keepAndEdit) { model.editSaved(clip) }
            Button(Words.delete) { model.delete(clip) }
            if !clip.appID.isEmpty { Button(Words.neverFrom(clip.app)) { model.neverSaveFrom(clip) } }
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(isSelected ? [.isButton, .isSelected] : .isButton)
    }

    @ViewBuilder private func sourceButtons(_ clip: Clip) -> some View {
        if clip.kind == .text || clip.kind == .link {
            HStack(spacing: 6) {
                word(Words.copyWithSource) { model.chooseWithSource(clip) }
                word(clip.source.isEmpty ? Words.writeSource : Words.changeSource) { model.ask(clip, aboutSource: true) }
            }
        }
    }

    // White on this blue has a contrast above 7 to 1. The accent colour can be yellow.
    static let blue = Color(red: 0, green: 0.32, blue: 0.72)
    private static let link = Color(nsColor: .linkColor)

    private func word(_ text: String, _ action: @escaping () -> Void) -> some View {
        Button(text, action: action).buttonStyle(WordButton(size: size - 2, strong: strong))
    }

    private func symbol(_ name: String, _ help: String, _ action: @escaping () -> Void) -> some View {
        Button(action: action) { Image(systemName: name).font(.system(size: size)) }.buttonStyle(.borderless).help(help)
    }

    @ViewBuilder private func picture(_ clip: Clip, size: CGFloat) -> some View {
        if clip.kind == .image, let image = NSImage(contentsOf: model.store.thumbnailURL(clip.image)) {
            Image(nsImage: image).resizable().scaledToFill().frame(width: size * 1.5, height: size)
                .clipShape(RoundedRectangle(cornerRadius: 3))
        } else {
            Image(systemName: ["link": "link", "file": "doc", "image": "photo"][clip.kind.rawValue] ?? "text.alignleft")
                .font(.system(size: self.size)).frame(width: 16 * scale)
        }
    }

    /// One readable line. The stored text itself stays exactly as it was copied.
    private func preview(_ clip: Clip) -> String {
        clip.text.prefix(300).split(whereSeparator: \.isNewline).map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }.joined(separator: " ↵ ")
    }

    @ViewBuilder private var footer: some View {
        if model.filling != nil {
            HStack {
                Text(Words.hintBlanks).font(.system(size: size - 2)).foregroundStyle(quiet).lineLimit(2)
                Spacer()
                word(Words.back) { _ = model.press(.escape) }
                Button(Words.copyText) { model.finishFilling() }.buttonStyle(WordButton(size: size - 2, strong: strong, filled: true))
            }
        } else if clicks {
            HStack {
                Text(Words.hintClick).font(.system(size: size - 1)).foregroundStyle(quiet).lineLimit(2)
                Spacer()
                word(Words.smaller) { model.resize(-1) }.help(Words.smallerText)
                word(Words.bigger) { model.resize(1) }.help(Words.biggerText)
                if !model.paused { word(Words.pause) { model.togglePause() } }
                word(Words.more) { model.showMenu() }
            }
        } else {
            HStack {
                Text(model.settings.enter == "paste" && model.isTrusted() ? Words.hintPaste : Words.hintCopy)
                Spacer()
                Text(detailed ? Words.hintKeysSource : Words.hintKeys)
            }
            .font(.system(size: size - 3)).foregroundStyle(quiet).lineLimit(1)
        }
    }

    /// The day and time, not "2 hours ago": for a quote or an order the exact moment is what helps later.
    private static let when: DateFormatter = {
        let f = DateFormatter()
        f.dateStyle = .medium
        f.timeStyle = .short
        f.doesRelativeDateFormatting = true
        return f
    }()
}

/// A button with a word on it and a clear edge, also on a blue row.
struct WordButton: ButtonStyle {
    var size: CGFloat, strong = false, filled = false
    func makeBody(configuration c: Configuration) -> some View {
        c.label.font(.system(size: size, weight: strong ? .medium : .regular)).lineLimit(1).fixedSize()
            .foregroundStyle(filled ? Color.white : .primary)
            .padding(.horizontal, size * 0.6).padding(.vertical, size * 0.22)
            .background(RoundedRectangle(cornerRadius: 6).fill(filled ? PanelView.blue : Color(nsColor: .controlBackgroundColor)))
            .overlay(RoundedRectangle(cornerRadius: 6).strokeBorder(.primary.opacity(strong ? 0.6 : 0.25)))
            .opacity(c.isPressed ? 0.6 : 1)
    }
}

/// Every blank at once on the left, the finished text on the right.
struct BlanksForm: View {
    @ObservedObject var model: PanelModel
    let filling: Filling
    let size: CGFloat
    let quiet: Color

    var body: some View {
        HStack(spacing: 0) {
            ScrollView {
                VStack(alignment: .leading, spacing: 11) { ForEach(filling.blanks.indices, id: \.self) { blank($0) } }.padding(14)
            }
            Divider()
            ScrollView { Text(preview).font(.system(size: size)).lineSpacing(3).frame(maxWidth: .infinity, alignment: .leading).padding(14) }
        }
        .frame(maxHeight: .infinity)
    }

    private func blank(_ i: Int) -> some View {
        let name = filling.blanks[i], active = filling.at == i
        return VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(name.capitalized).fontWeight(.medium)
                Spacer()
                if let copy = filling.offer(name) { Text(age(copy)).foregroundStyle(quiet) }
            }
            .font(.system(size: size - 1))
            InputField(text: Binding(get: { model.filling?.values[name] ?? "" }, set: { model.filling?.values[name] = $0 }),
                       placeholder: "", size: size, active: active, entered: { model.filling?.at = i })
                .frame(height: size * 1.4).padding(.horizontal, 7).padding(.vertical, 4)
                .background(RoundedRectangle(cornerRadius: 6).fill(Color(nsColor: .textBackgroundColor)))
                .overlay(RoundedRectangle(cornerRadius: 6).strokeBorder(active ? PanelView.blue : .primary.opacity(0.3), lineWidth: active ? 2 : 1))
            if active {
                ForEach(filling.offers[name] ?? []) { copy in
                    Button { model.filling?.values[name] = copy.text } label: {
                        HStack(spacing: 5) {
                            Image(systemName: filling.value(name) == copy.text ? "checkmark" : "arrow.turn.left.up").frame(width: size)
                            Text(copy.text).truncationMode(.middle)
                            Text(age(copy)).foregroundStyle(quiet).fixedSize()
                        }
                        .font(.system(size: size - 2)).lineLimit(1).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    private func age(_ copy: Clip) -> String { Words.copiedAgo(Int(model.store.now().timeIntervalSince(copy.used) / 60)) }

    private var preview: AttributedString {
        filling.pieces.reduce(into: AttributedString()) { whole, piece in
            var part = AttributedString(piece.text)
            if let blank = piece.blank {
                part.font = .system(size: size, weight: .semibold)
                if filling.value(blank).isEmpty { part.backgroundColor = .yellow.opacity(0.45) }
            }
            whole += part
        }
    }
}

final class EntryField: NSTextField {
    var active = true
    var entered: () -> Void = {}
    override func becomeFirstResponder() -> Bool {
        let ok = super.becomeFirstResponder()
        if ok, !active { DispatchQueue.main.async(execute: entered) }       // the user clicked into this one
        return ok
    }
    override func viewDidMoveToWindow() { super.viewDidMoveToWindow(); takeCursor() }
    func takeCursor() { if active, let window, currentEditor() == nil { window.makeFirstResponder(self) } }
}

/// A plain AppKit field, because the window has to put the cursor in it reliably on every opening.
/// The active one takes the cursor, so a form can have several.
struct InputField: NSViewRepresentable {
    @Binding var text: String
    var placeholder: String
    var size: CGFloat
    var active = true
    var entered: () -> Void = {}

    func makeNSView(context: Context) -> EntryField {
        let f = EntryField()
        f.isBordered = false
        f.drawsBackground = false
        f.focusRingType = .none
        f.cell?.isScrollable = true
        f.delegate = context.coordinator
        return f
    }

    func updateNSView(_ f: EntryField, context: Context) {
        context.coordinator.text = $text
        if f.stringValue != text { f.stringValue = text }
        f.placeholderString = placeholder
        if f.font?.pointSize != size { f.font = .systemFont(ofSize: size) }
        let turnedActive = active && !f.active
        f.active = active
        f.entered = entered
        if turnedActive { DispatchQueue.main.async { f.takeCursor() } }
    }

    func makeCoordinator() -> Coordinator { Coordinator(text: $text) }

    final class Coordinator: NSObject, NSTextFieldDelegate {
        var text: Binding<String>
        init(text: Binding<String>) { self.text = text }
        func controlTextDidChange(_ note: Notification) {
            if let f = note.object as? NSTextField { text.wrappedValue = f.stringValue }
        }
    }
}
