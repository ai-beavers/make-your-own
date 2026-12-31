import AppKit
import ServiceManagement

final class App: NSObject, NSApplicationDelegate, NSMenuDelegate, NSWindowDelegate {
    private let demo: Bool              // invented entries, private clipboard, nothing saved
    private let demoLayout: String?
    private let startCheck: Bool        // start everything, show nothing, quit again
    private var folder: URL
    private var settings = Settings()
    private var settingsRead = false    // false until a settings file without mistakes was read
    private var userPaused = false      // the user's choice, remembered for the next start
    private var store: Store!
    private var watcher: Watcher!
    private var model: PanelModel!
    private var panel: Panel!
    private var item: NSStatusItem!
    private var savedTexts: SavedTexts!
    private var editor: NSWindow?
    private var hotKey: HotKey?
    private var skippedToday: [String: Int] = [:]
    private var skippedDay = Date.distantPast
    private var cleaner: Timer?
    private var askedThisRun = false
    private let memory = UserDefaults.standard

    init(demo: Bool, layout: String?, startCheck: Bool = false) {
        self.demo = demo
        self.startCheck = startCheck
        demoLayout = layout
        folder = demo ? Demo.folder() : Place.dataFolder
    }

    private var settingsFile: URL { folder.appendingPathComponent("settings.json") }

    func applicationDidFinishLaunching(_ note: Notification) {
        if !demo { closeOlderCopies() }
        do { store = try Store(folder: folder) } catch {
            let alert = NSAlert()
            alert.messageText = Words.storeBroken
            alert.informativeText = folder.path
            alert.runModal()
            return NSApp.terminate(nil)
        }
        let board = demo ? NSPasteboard(name: .init("\(Place.bundleID).demo.\(UUID().uuidString)")) : NSPasteboard.general
        watcher = Watcher(board: board, store: store, settings: settings)
        model = PanelModel(store: store, watcher: watcher, settings: settings)
        panel = Panel(model: model)
        savedTexts = SavedTexts(store: store)
        connect()
        if demo { Demo.fill(store) }
        makeIcon()
        makeEditMenu()
        applySettings()
        watcher.start()
        let t = Timer(timeInterval: 3600, repeats: true) { [weak self] _ in
            self?.newDay()
        }
        RunLoop.main.add(t, forMode: .common)
        cleaner = t
        // "Only today" must also hold when the Mac was asleep at midnight.
        NotificationCenter.default.addObserver(self, selector: #selector(newDay), name: .NSCalendarDayChanged, object: nil)
        NSWorkspace.shared.notificationCenter.addObserver(self, selector: #selector(newDay), name: NSWorkspace.didWakeNotification, object: nil)
        if startCheck {
            panel.staysHidden = true
            panel.show()
            DispatchQueue.main.asyncAfter(deadline: .now() + 1) {
                print("Start check: \(self.model.clips.count) entries, menu bar icon \(self.item.button?.image == nil ? "missing" : "made"), \(self.applicationDockMenu(NSApp)?.items.count ?? 0) menu lines")
                NSApp.terminate(nil)
            }
        } else if demo || !startedByLogin { panel.show() }     // a double click that shows nothing looks broken
    }

    private var startedByLogin: Bool {
        NSAppleEventManager.shared().currentAppleEvent?.paramDescriptor(forKeyword: keyAEPropData)?.enumCodeValue == keyAELaunchedAsLogInItem
    }

    @objc private func newDay() {
        DispatchQueue.main.async { [weak self] in
            guard let self, self.settingsRead else { return }
            try? self.store.cleanUp(self.settings)
            if self.panel.isVisible { self.model.reload() }
        }
    }

    /// A click on the Dock icon, or opening the app again from Finder, shows the window.
    /// Also the way in when the menu bar icon is hidden by a notch.
    func applicationShouldHandleReopen(_ app: NSApplication, hasVisibleWindows: Bool) -> Bool { panel?.show(); return false }

    private func connect() {
        watcher.changed = { [weak self] in
            guard let self, self.panel.isVisible else { return }
            self.model.reload()
        }
        watcher.skipped = { [weak self] reason in self?.countSkip(reason) }
        model.askForPermission = { [weak self] in self?.askForPermission() }
        model.resume = { [weak self] in self?.setPaused(false) }
        model.openPrivacySettings = { [weak self] in
            self?.panel.hide()
            Self.openPrivacy("Privacy_Pasteboard")
        }
        model.togglePause = { [weak self] in self?.togglePause() }
        model.showMenu = { [weak self] in self?.showMenu() }
        model.resize = { [weak self] step in self?.resize(step) }
        model.neverSaveFrom = { [weak self] clip in self?.neverSave(from: clip) }
        model.editSaved = { [weak self] clip in self?.openEditor(clip) }
        savedTexts.changed = { [weak self] in self?.model.reload() }
        if !demo {      // only shapes like "AA-999", never a value
            model.blanksMemory.shapes = memory.dictionary(forKey: "blankShapes") as? [String: String] ?? [:]
            model.blanksMemory.since = Date()
            model.saveShapes = { [memory] in memory.set($0, forKey: "blankShapes") }
        }
        model.openSettingsFile = { [weak self] in self?.panel.hide(); self?.editSettings() }
        if demo { model.isTrusted = { false }; model.saidNotNow = { true }; model.setNotNow = { _ in } }
    }

    /// A menu bar app has no window, so nobody notices that yesterday's build is still running.
    private func closeOlderCopies() {
        for other in NSRunningApplication.runningApplications(withBundleIdentifier: Place.bundleID)
        where other.processIdentifier != ProcessInfo.processInfo.processIdentifier { other.terminate() }
    }

    // MARK: Settings

    private func applySettings() {
        let (new, problem) = Settings.load(from: settingsFile)
        model.settingsProblem = problem.map(settingsRead ? Words.settingsBroken : Words.settingsBrokenAtStart)
        if let new {
            settings = new
            if !settingsRead, !demo { userPaused = memory.object(forKey: "paused") as? Bool ?? new.startPaused }
            settingsRead = true
        }
        // Without readable settings we do not know what must never be saved, or what may be deleted.
        showPause()
        if let demoLayout { settings.layout = demoLayout }
        watcher.settings = settings
        model.settings = settings
        panel.fit()
        if !demo {
            NSApp.setActivationPolicy(settings.dockIcon ? .regular : .accessory)
            if settingsRead, settings.startAtLogin, !memory.bool(forKey: "loginDone") {
                memory.set(true, forKey: "loginDone")       // once, so the user can switch it off in the menu
                try? SMAppService.mainApp.register()
            }
        }
        hotKey = nil                    // let go of the old shortcut first
        if !demo, let s = Shortcut(settings.shortcut) { hotKey = HotKey(s) { [weak self] in self?.panel.toggle() } }
        if settingsRead { try? store.cleanUp(settings) }
    }

    /// Changes made in the window or the menu go into the same file. A file with a mistake is shown, not overwritten.
    private func change(_ edit: (inout Settings) -> Void) {
        guard var new = Settings.load(from: settingsFile).settings else { return editSettings() }
        edit(&new)
        new.write(to: settingsFile)
        applySettings()
        if panel.isVisible { model.reload() }
    }

    private func resize(_ step: Double) {
        change { $0.textSize = min(Settings.textSizes.upperBound, max(Settings.textSizes.lowerBound, $0.textSize + step * 2)) }
    }

    private func neverSave(from clip: Clip) {
        guard !clip.appID.isEmpty, confirm(Words.neverQuestion(clip.app), Words.neverDetail, Words.neverSave) else { return }
        try? store.delete(clip.id)
        change { if !$0.skipApps.contains(clip.appID) { $0.skipApps.append(clip.appID) } }
    }

    @objc private func changeKeepDays(_ sender: NSMenuItem) {
        let days = sender.tag, old = settings.keepDays
        let shorter = days > 0 && (old == 0 || days < old)
        if shorter, !confirm(Words.shorterQuestion, Words.shorterDetail, Words.delete) { return }
        change { $0.keepDays = days }
    }

    @objc private func toggleClean() { change { $0.cleanShortCopies.toggle() } }
    @objc private func biggerText() { resize(1) }
    @objc private func smallerText() { resize(-1) }

    @objc private func reloadSettings() { applySettings() }
    @objc private func editSettings() {
        NSWorkspace.shared.open([settingsFile], withApplicationAt: URL(fileURLWithPath: "/System/Applications/TextEdit.app"),
                                configuration: NSWorkspace.OpenConfiguration())
    }

    // MARK: Menu bar

    private func makeIcon() {
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        item.button?.target = self
        item.button?.action = #selector(iconClicked)
        item.button?.sendAction(on: [.leftMouseUp, .rightMouseUp])
        showIcon()
    }

    private func showIcon() {
        let image = NSImage(systemSymbolName: watcher.paused ? "pause.circle" : "list.clipboard", accessibilityDescription: Place.appName)
        image?.isTemplate = true
        item.button?.image = image
        item.button?.toolTip = watcher.paused ? Words.pausedBanner : Place.appName
    }

    @objc private func iconClicked() {
        if settings.iconClick == "window", NSApp.currentEvent?.type != .rightMouseUp { return panel.toggle() }
        let menu = NSMenu()
        fill(menu)
        item.menu = menu
        item.button?.performClick(nil)
        item.menu = nil
    }

    /// The same menu in every place: menu bar icon, Dock icon, app menu and the "More" button.
    func applicationDockMenu(_ sender: NSApplication) -> NSMenu? { let menu = NSMenu(); fill(menu); return menu }
    func menuNeedsUpdate(_ menu: NSMenu) { menu.removeAllItems(); fill(menu) }
    private func showMenu() {
        let menu = NSMenu()
        fill(menu)
        menu.popUp(positioning: nil, at: NSEvent.mouseLocation, in: nil)
    }

    private func fill(_ menu: NSMenu) {
        menu.autoenablesItems = false
        func add(_ title: String, _ action: Selector? = nil, on: Bool = false) {
            let i = NSMenuItem(title: title, action: action, keyEquivalent: "")
            i.target = self
            i.isEnabled = action != nil
            i.state = on ? .on : .off
            menu.addItem(i)
        }
        let label = Shortcut(settings.shortcut)?.label
        add(Words.open + (hotKey == nil ? "" : "   \(label ?? "")"), #selector(openPanel))
        add(Words.editSaved, #selector(editSavedTexts))
        add(Words.pause, #selector(togglePause), on: userPaused)
        add(Words.clear, #selector(clearHistory))
        menu.addItem(.separator())
        if hotKey == nil, !demo { add(Words.shortcutFailed, #selector(editSettings)) }
        if let problem = model.settingsProblem { add(problem, #selector(editSettings)) }
        if watcher.readingDenied { add(Words.readingDenied, #selector(openPasteboardPrivacy)) }
        if settings.enter == "paste" {
            model.isTrusted() ? add(Words.autoPasteOn) : add(Words.autoPasteOff, #selector(askForPermission))
        }
        if Calendar.current.isDateInToday(skippedDay), !skippedToday.isEmpty {
            add(Words.skipped(skippedToday.values.reduce(0, +)))
            for (reason, n) in skippedToday.sorted(by: { $0.key < $1.key }) { add("    \(n) \(reason)") }
        }
        let keep = NSMenuItem(title: Words.keepFor, action: nil, keyEquivalent: "")
        keep.submenu = NSMenu()
        keep.submenu?.autoenablesItems = false
        for days in Set([1, 7, 30, 365, 0, settings.keepDays]).sorted(by: { ($0 == 0 ? Int.max : $0) < ($1 == 0 ? Int.max : $1) }) {
            let i = NSMenuItem(title: Words.days(days), action: #selector(changeKeepDays), keyEquivalent: "")
            i.target = self
            i.tag = days
            i.state = settings.keepDays == days ? .on : .off
            keep.submenu?.addItem(i)
        }
        menu.addItem(keep)
        add(Words.cleanShort, #selector(toggleClean), on: settings.cleanShortCopies)
        add(Words.biggerText, #selector(biggerText))
        add(Words.smallerText, #selector(smallerText))
        if !demo { add(Words.startAtLogin, #selector(toggleLogin), on: SMAppService.mainApp.status == .enabled) }
        add(Words.editSettings, #selector(editSettings))
        add(Words.reloadSettings, #selector(reloadSettings))
        menu.addItem(.separator())
        add(Words.build(Place.buildTime))
        add(Words.quit, #selector(quit))
    }

    /// A menu bar app shows no menu, but without one Cmd+V, Cmd+A and Cmd+Z do nothing in the search field.
    private func makeEditMenu() {
        let edit = NSMenu(title: "Edit")
        for (title, action, key) in [("Undo", "undo:", "z"), ("Cut", "cut:", "x"), ("Copy", "copy:", "c"),
                                     ("Paste", "paste:", "v"), ("Select All", "selectAll:", "a"), ("Close", "performClose:", "w")] {
            edit.addItem(NSMenuItem(title: title, action: NSSelectorFromString(action), keyEquivalent: key))
        }
        let holder = NSMenuItem()
        holder.submenu = edit
        NSApp.mainMenu = NSMenu()
        let first = NSMenuItem()                // the first place belongs to the app menu, seen only with a Dock icon
        first.submenu = NSMenu(title: Place.appName)
        first.submenu?.delegate = self
        NSApp.mainMenu?.addItem(first)
        NSApp.mainMenu?.addItem(holder)
    }

    // MARK: The window for saved texts

    @objc private func editSavedTexts() { openEditor(nil) }
    private func openEditor(_ clip: Clip?) {
        panel.hide()
        if let clip, !clip.kept { try? store.setKept(clip.id, true) }
        savedTexts.open(clip?.id, textSize: settings.textSize)
        if editor == nil {
            editor = SavedTexts.window(savedTexts)
            editor?.delegate = self
        }
        NSApp.activate(ignoringOtherApps: true)
        editor?.makeKeyAndOrderFront(nil)
    }
    func windowDidResignKey(_ note: Notification) { savedTexts.save() }
    func windowWillClose(_ note: Notification) { savedTexts.save(); panel.giveBack() }

    @objc private func openPanel() { panel.show() }
    @objc private func togglePause() { setPaused(!userPaused) }
    @objc private func quit() { NSApp.terminate(nil) }

    private func setPaused(_ paused: Bool) {
        userPaused = paused
        if !demo { memory.set(paused, forKey: "paused") }
        showPause()
    }

    private func showPause() {
        watcher.paused = userPaused || !settingsRead
        model.paused = watcher.paused
        showIcon()
    }

    private func confirm(_ question: String, _ detail: String, _ button: String) -> Bool {
        let alert = NSAlert()
        alert.messageText = question
        alert.informativeText = detail
        alert.addButton(withTitle: button).hasDestructiveAction = true
        alert.addButton(withTitle: Words.cancel)
        NSApp.activate(ignoringOtherApps: true)
        return alert.runModal() == .alertFirstButtonReturn
    }

    @objc private func clearHistory() {
        guard confirm(Words.clearQuestion, Words.clearDetail, Words.delete) else { return }
        watcher.forgetPending()
        try? store.clearHistory()
        model.filling = nil     // a half filled text can hold a deleted copy
    }

    @objc private func toggleLogin() {
        do {
            if SMAppService.mainApp.status == .enabled { try SMAppService.mainApp.unregister() } else { try SMAppService.mainApp.register() }
        } catch { SMAppService.openSystemSettingsLoginItems() }
    }

    private func countSkip(_ reason: String) {
        if !Calendar.current.isDateInToday(skippedDay) { skippedToday = [:]; skippedDay = Date() }
        skippedToday[reason, default: 0] += 1
    }

    // MARK: Permission. Only ever after a click by the user.

    @objc private func askForPermission() {
        panel.hide()
        if askedThisRun { return Self.openPrivacy("Privacy_Accessibility") }
        askedThisRun = true
        // This call also puts the app into the list, so the user only has to flip the switch.
        _ = AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary)
    }

    @objc private func openPasteboardPrivacy() { Self.openPrivacy("Privacy_Pasteboard") }

    static func openPrivacy(_ page: String) {
        NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security?\(page)")!)
    }

    func applicationWillTerminate(_ note: Notification) {
        savedTexts?.save()
        if demo { watcher?.board.releaseGlobally(); try? FileManager.default.removeItem(at: folder) }
    }
}
