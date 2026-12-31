import AppKit
import Carbon.HIToolbox
import SwiftUI

/// Takes typing without making our app the active one. Otherwise the app the user came from
/// loses its text field and the paste goes nowhere.
final class Panel: NSPanel, NSWindowDelegate {
    private let model: PanelModel
    private var keys: Any?
    /// Used by the self test and the pictures: do everything except show the window.
    var staysHidden = false

    init(model: PanelModel) {
        self.model = model
        super.init(contentRect: NSRect(x: 0, y: 0, width: 640, height: 420),
                   styleMask: [.nonactivatingPanel, .borderless], backing: .buffered, defer: false)
        isFloatingPanel = true
        level = .floating
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
        hidesOnDeactivate = false
        isReleasedWhenClosed = false
        isOpaque = false
        backgroundColor = .clear
        hasShadow = true
        delegate = self
        let view = NSHostingView(rootView: PanelView(model: model))
        view.sizingOptions = []         // otherwise a banner with two lines makes the window taller than the screen
        contentView = view
        fit()
        model.close = { [weak self] in self?.hide(); self?.giveBack() }
        NSWorkspace.shared.notificationCenter.addObserver(self, selector: #selector(otherApp), name: NSWorkspace.didActivateApplicationNotification, object: nil)
    }

    /// Larger text needs a larger window, but never larger than the screen.
    func fit() {
        let scale = min(1.5, max(1, model.settings.textSize / 13))
        let area = NSScreen.main?.visibleFrame.size ?? NSSize(width: 1280, height: 800)
        setContentSize(NSSize(width: min(640 * scale, area.width - 40), height: min(420 * scale, area.height - 40)))
        if isVisible { place() }
    }

    /// A click on the Dock icon makes our app the active one. Closing then has to bring the user's app back,
    /// otherwise the next Cmd+V goes nowhere.
    private var userApp: NSRunningApplication?
    @objc private func otherApp(_ note: Notification) {
        let app = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication
        if app?.processIdentifier != ProcessInfo.processInfo.processIdentifier { userApp = app }
    }
    func giveBack() {
        guard NSApp.isActive, let userApp, !userApp.isTerminated else { return }
        NSApp.yieldActivation(to: userApp)
        userApp.activate()
    }

    override var canBecomeKey: Bool { true }

    func toggle() { isVisible ? hide() : show() }

    func show() {
        model.willOpen()
        contentView?.layoutSubtreeIfNeeded()
        if !staysHidden {
            place()
            makeKeyAndOrderFront(nil)
        }
        contentView?.layoutSubtreeIfNeeded()
        focusField()
        if keys == nil {
            keys = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] e in
                guard let self, e.window === self, let key = self.key(e) else { return e }
                return self.model.press(key) ? nil : e
            }
        }
    }

    func hide() {
        if let keys { NSEvent.removeMonitor(keys) }
        keys = nil
        orderOut(nil)
        model.finishAsking()
    }

    func windowDidResignKey(_ notification: Notification) { hide() }

    @discardableResult
    func focusField() -> Bool {
        func field(_ view: NSView?) -> NSTextField? {
            guard let view else { return nil }
            if let f = view as? EntryField, f.active { return f }
            return view.subviews.lazy.compactMap { field($0) }.first
        }
        guard let f = field(contentView) else { return false }
        return makeFirstResponder(f)
    }

    /// On the screen the user is working on right now, asked again at every opening.
    private func place() {
        let mouse = NSScreen.screens.first { NSMouseInRect(NSEvent.mouseLocation, $0.frame, false) }
        guard let area = (model.settings.openOn == "mouse" ? mouse : NSScreen.main ?? mouse)?.visibleFrame else { return }
        setFrameOrigin(NSPoint(x: area.midX - frame.width / 2, y: area.minY + (area.height - frame.height) * 0.62))
    }

    func key(_ e: NSEvent) -> PanelModel.Key? {
        // While someone composes Japanese, Chinese or an accent, Enter and arrows belong to the input method.
        if (firstResponder as? NSTextView)?.hasMarkedText() == true { return nil }
        let command = e.modifierFlags.intersection([.command, .option, .control, .shift]) == .command
        if command {
            // By position, because on a French keyboard the digit row types "&é..." without Shift.
            let digits = [kVK_ANSI_1, kVK_ANSI_2, kVK_ANSI_3, kVK_ANSI_4, kVK_ANSI_5, kVK_ANSI_6, kVK_ANSI_7, kVK_ANSI_8, kVK_ANSI_9]
            if let i = digits.firstIndex(of: Int(e.keyCode)) { return .pick(i + 1) }
            switch e.charactersIgnoringModifiers?.lowercased() {
            case "p": return .keep
            case "n": return .name
            case "s": return .withSource
            case "l": return .source
            case "e": return .edit
            case "d": return .delete
            case "+", "=": return .bigger
            case "-": return .smaller
            default: return nil
            }
        }
        switch Int(e.keyCode) {
        case kVK_UpArrow: return .up
        case kVK_DownArrow: return .down
        case kVK_Return, kVK_ANSI_KeypadEnter: return .enter
        case kVK_Tab: return model.filling == nil ? nil : e.modifierFlags.contains(.shift) ? .backTab : .tab
        case kVK_Escape: return .escape
        default: return nil
        }
    }

    /// Draws the window into a file without showing it. Needs no screen recording permission.
    func picture(to url: URL) -> Bool { Self.picture(of: self, to: url) }
    static func picture(of window: NSWindow, to url: URL) -> Bool {
        guard let view = window.contentView else { return false }
        view.layoutSubtreeIfNeeded()
        RunLoop.main.run(until: Date().addingTimeInterval(0.3))
        guard let image = view.bitmapImageRepForCachingDisplay(in: view.bounds) else { return false }
        view.cacheDisplay(in: view.bounds, to: image)
        guard let png = image.representation(using: .png, properties: [:]) else { return false }
        return (try? png.write(to: url)) != nil
    }
}
