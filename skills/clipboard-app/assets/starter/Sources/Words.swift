// Every word the user sees. Translate this file to change the language of the app.
enum Words {
    static let search = "Type to search"
    static let empty = "Nothing here yet. Copy some text and it shows up."
    static let noMatch = "No match"
    static let saved = "Saved texts"
    static let recent = "Recent"
    static let nameIt = "Name for this entry, then Enter"
    static let hintCopy = "Enter copies"
    static let hintPaste = "Enter pastes"
    static let hintKeys = "⌘1-9 pick   ⌘P keep   ⌘N name   ⌘E edit   ⌘D delete   Esc close"
    static let hintKeysSource = "⌘S with source   ⌘L write source   ⌘P keep   ⌘D delete   Esc close"
    static let keep = "Keep"
    static let unkeep = "Stop keeping"
    static let rename = "Name"
    static let delete = "Delete"
    static let copyWithSource = "Copy with source"
    static func sourceLine(_ place: String, _ day: String) -> String { place.isEmpty ? "Copied \(day)" : "Source: \(place), copied \(day)" }
    static func firstCopied(_ app: String, _ time: String) -> String { app.isEmpty ? "First copied \(time)" : "\(app), first copied \(time)" }
    static let writeSource = "Write source"
    static let changeSource = "Change source"
    static func sourceFor(_ text: String) -> String { "Where is this from? “\(text)”" }
    static let sourceExample = "For example: letter from the museum, page 3"
    static let save = "Save"
    static let openPage = "Open the web page"
    static func neverFrom(_ app: String) -> String { "Never save from \(app)…" }
    static func neverQuestion(_ app: String) -> String { "Never save anything copied in \(app)?" }
    static let neverDetail = "This entry is deleted too. To undo it later, take the app out of \"skipApps\" in the settings file."
    static let neverSave = "Never save"

    // The form for texts with blanks. A blank whose name contains one of these words is filled in ahead with a fresh copy that fits.
    // Other languages: add your words to these three lists and keep the English ones, the self test uses them.
    static let linkBlanks = ["LINK", "URL", "WEBSITE"]
    static let mailBlanks = ["MAIL"]
    static let numberBlanks = ["ORDER", "NUMBER", "INVOICE", "TICKET", "CODE"]
    static let hintBlanks = "Enter: next empty blank, then copy   ↓ recent copies   Esc back"
    static let back = "Back"
    static let copyText = "Copy text"
    static func copiedAgo(_ minutes: Int) -> String {
        minutes < 1 ? "copied just now" : minutes < 60 ? "copied \(minutes) min ago" : "copied \(minutes / 60) h ago"
    }

    // The window for saved texts
    static let editSaved = "Edit saved texts…"
    static let edit = "Edit…"
    static let keepAndEdit = "Keep and edit…"
    static let newText = "New text"
    static let moveUp = "Move up"
    static let moveDown = "Move down"
    static let nameOfText = "Name"
    static let deleteTextQuestion = "Delete this saved text?"
    static let chooseText = "Choose a text on the left, or make a new one."
    static let blanksHelp = "Write what changes in capitals and square brackets, like [NAME] or [ORDER NUMBER]. The app asks for it when you pick the text."
    static let backupNote = "In a Time Machine backup, if you make one: these saved texts. Not in it: recent copies and pictures."

    static let hintClick = "Click an entry, then paste it where you want it."
    static let more = "More"
    static let smaller = "Smaller"
    static let bigger = "Bigger"
    static let copiedPressPaste = "Copied. Press ⌘V to paste. The app can press it for you if you allow it."
    static let allow = "Allow"
    static let notNow = "Not now"
    static let pausedBanner = "Paused. Nothing is being saved."
    static let resume = "Resume"
    static let readingDenied = "macOS blocks this app from reading what you copy. Allow it in System Settings, Privacy & Security, Paste from Other Apps."
    static let openSettings = "Open System Settings"

    static let open = "Open"
    static let pause = "Pause"
    static let clear = "Clear history…"
    static let clearQuestion = "Delete the whole history?"
    static let clearDetail = "Entries you chose to keep stay, images too. This cannot be undone."
    static let cancel = "Cancel"
    static let keepFor = "Keep copies"
    static func days(_ n: Int) -> String {
        switch n {
        case 0: return "Until I delete them"
        case 1: return "Only today, gone at midnight"
        case 365: return "For a year"
        default: return "For \(n) days"
        }
    }
    static let shorterQuestion = "Delete older copies now?"
    static let shorterDetail = "Everything older than the new limit goes now. Entries you chose to keep stay."
    static let biggerText = "Bigger text"
    static let smallerText = "Smaller text"
    static let cleanShort = "Clean short copies and links"
    static let autoPasteOff = "Auto-paste: off, click to enable"
    static let autoPasteOn = "Auto-paste: on"
    static let startAtLogin = "Start at login"
    static let editSettings = "Open settings file"
    static let reloadSettings = "Reload settings"
    static let quit = "Quit"
    static let shortcutFailed = "Shortcut could not be registered, pick another"
    static func settingsBroken(_ s: String) -> String { "Mistake in the settings file (\(s)). The last working settings stay in use." }
    static func settingsBrokenAtStart(_ s: String) -> String { "Mistake in the settings file (\(s)). Nothing is saved until it is fixed and reloaded." }
    static let notJSON = "not valid JSON, often a curly quote or a missing comma"
    static let storeBroken = "History could not be opened"
    static func skipped(_ n: Int) -> String { "\(n) skipped today" }
    static func build(_ s: String) -> String { "Build \(s)" }

    // Why something was skipped. Shown in the menu, never with the content.
    static let secretMarked = "marked as secret"
    static let secretApp = "from an app on the skip list"
    static let secretContent = "looked like a key, a card number or a text on your skip list"
    static let tooLarge = "too large"
    static let saveFailed = "could not be saved, is the disk full?"
}
