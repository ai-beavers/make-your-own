import AppKit
import Carbon.HIToolbox

/// Letters sit on different keys on different keyboards, so look the key up in the active layout.
enum Keys {
    static func code(for character: Character) -> UInt32? {
        let named: [Character: Int] = [" ": kVK_Space]
        if let code = named[character] { return UInt32(code) }
        guard let source = TISCopyCurrentASCIICapableKeyboardLayoutInputSource()?.takeRetainedValue(),
              let pointer = TISGetInputSourceProperty(source, kTISPropertyUnicodeKeyLayoutData) else { return nil }
        let data = Unmanaged<CFData>.fromOpaque(pointer).takeUnretainedValue() as Data
        let wanted = String(character).lowercased()
        return data.withUnsafeBytes { bytes -> UInt32? in
            guard let layout = bytes.baseAddress?.assumingMemoryBound(to: UCKeyboardLayout.self) else { return nil }
            for code in UInt16(0)..<51 {
                var dead: UInt32 = 0, length = 0
                var out = [UniChar](repeating: 0, count: 4)
                UCKeyTranslate(layout, code, UInt16(kUCKeyActionDown), 0, UInt32(LMGetKbdType()),
                               OptionBits(kUCKeyTranslateNoDeadKeysMask), &dead, 4, &length, &out)
                if length > 0, String(utf16CodeUnits: out, count: length).lowercased() == wanted { return UInt32(code) }
            }
            return nil
        }
    }

    /// Presses Cmd+V in the app in front. Needs the Accessibility permission.
    static func pressPaste() {
        let v = CGKeyCode(code(for: "v") ?? UInt32(kVK_ANSI_V))
        let source = CGEventSource(stateID: .combinedSessionState)
        for down in [true, false] {
            let event = CGEvent(keyboardEventSource: source, virtualKey: v, keyDown: down)
            event?.flags = .maskCommand
            event?.post(tap: .cghidEventTap)
        }
    }
}

/// A shortcut written like "ctrl+option+v".
struct Shortcut: Equatable {
    var key: Character
    var modifiers: UInt32
    var label: String

    init?(_ text: String) {
        var parts = text.lowercased().split(separator: "+").map { $0.trimmingCharacters(in: .whitespaces) }
        guard let last = parts.popLast(), let key = last == "space" ? " " : (last.count == 1 ? last.first : nil) else { return nil }
        var mods = 0, marks = ""
        for (names, mask, mark) in [(["ctrl", "control"], controlKey, "⌃"), (["option", "alt", "opt"], optionKey, "⌥"),
                                    (["shift"], shiftKey, "⇧"), (["cmd", "command"], cmdKey, "⌘")] {
            let before = parts.count
            parts.removeAll { names.contains($0) }
            if parts.count < before { mods |= mask; marks += mark }
        }
        // Without Ctrl, Option or Cmd the key would stop working for normal typing everywhere.
        guard parts.isEmpty, mods & (controlKey | optionKey | cmdKey) != 0 else { return nil }
        self.key = key
        modifiers = UInt32(mods)
        label = marks + (key == " " ? "Space" : String(key).uppercased())
    }
}

extension Shortcut {
    /// macOS can list its own shortcuts, but not those of other apps. Those need a try by hand.
    static func report(_ text: String) -> Bool {
        guard let wanted = Shortcut(text), let code = Keys.code(for: wanted.key) else {
            print("\(text): not a usable shortcut. Write it like ctrl+option+v.")
            return false
        }
        var list: Unmanaged<CFArray>?
        CopySymbolicHotKeys(&list)
        let mask = UInt32(controlKey | optionKey | shiftKey | cmdKey)
        let taken = (list?.takeRetainedValue() as? [[String: Any]] ?? []).contains {
            $0[kHISymbolicHotKeyEnabled as String] as? Bool == true
                && ($0[kHISymbolicHotKeyCode as String] as? Int).map(UInt32.init(truncatingIfNeeded:)) == code
                && (($0[kHISymbolicHotKeyModifiers as String] as? Int).map(UInt32.init(truncatingIfNeeded:)) ?? 0) & mask == wanted.modifiers
        }
        guard !taken, HotKey(wanted, action: {}) != nil else { print("\(wanted.label): macOS uses this already."); return false }
        print("\(wanted.label): not used by macOS. Other apps may still use it, so press it once in each app that matters.")
        return true
    }
}

/// The system-wide shortcut. The old Carbon call works without any permission, the newer monitors do not.
final class HotKey {
    private var hotKey: EventHotKeyRef?
    private var handler: EventHandlerRef?
    private let action: () -> Void

    init?(_ shortcut: Shortcut, action: @escaping () -> Void) {
        self.action = action
        guard let code = Keys.code(for: shortcut.key) else { return nil }
        var pressed = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { _, _, me in
            Unmanaged<HotKey>.fromOpaque(me!).takeUnretainedValue().action()
            return noErr
        }, 1, &pressed, Unmanaged.passUnretained(self).toOpaque(), &handler)
        let id = EventHotKeyID(signature: 0x434C_4950, id: 1)
        guard RegisterEventHotKey(code, shortcut.modifiers, id, GetApplicationEventTarget(), 0, &hotKey) == noErr else { return nil }
    }

    deinit {
        if let hotKey { UnregisterEventHotKey(hotKey) }
        if let handler { RemoveEventHandler(handler) }
    }
}
