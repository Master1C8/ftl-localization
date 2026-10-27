import Foundation
import Testing
@testable import FTLTranslationInstaller

private let launchLanguages = [GameLanguage(id: "", name: "English"), GameLanguage(id: "ar-vnrevival", name: "العربية VN"),
                               GameLanguage(id: "he-vnrevival", name: "עברית VN"), GameLanguage(id: "fa-vnrevival", name: "فارسی VN")]

private func withProfile(_ body: (GameLanguageSettings) throws -> Void) throws {
    let root = FileManager.default.temporaryDirectory.resolvingSymlinksInPath().appendingPathComponent("ftl-language-test-" + UUID().uuidString)
    defer { try? FileManager.default.removeItem(at: root) }
    try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
    try body(GameLanguageSettings(directory: root.appendingPathComponent("FasterThanLight")))
}

@Test func shippedLanguageNamesCoverEveryPackagedCode() throws {
    let resources = try InstallerResources.urls()
    let package = try TranslationPackage.load(from: resources.config)
    let manifest = try JSONDecoder().decode(PayloadManifest.self, from: Data(contentsOf: resources.payload.appendingPathComponent("manifest.json")))
    let member = try #require(manifest.additionalMembers?.first { $0.path == "data/text_misc.xml" })
    let data = try Data(contentsOf: resources.payload.appendingPathComponent(member.file))
    #expect(digest(data) == member.sha256)
    var names = try GameLanguage.languageNames(in: data)
    #expect(Set(names.keys) == Set(package.languageCodes + [""]))
    // Official display names are loaded from separate native XML members at runtime.
    for code in GameLanguage.officialCodes where !code.isEmpty { names[code] = "Official \(code)" }
    let choices = try GameLanguage.choices(names: names, packageCodes: package.languageCodes)
    #expect(choices.count == 32)
    #expect(Set(choices.map(\.id)).count == 32)
    #expect(choices.first == GameLanguage(id: "", name: "English"))
    #expect(choices.first { $0.id == "ar-vnrevival" }?.name == "العربية VN")
    #expect(choices.first { $0.id == "he-vnrevival" }?.name == "עברית VN")
    #expect(choices.first { $0.id == "fa-vnrevival" }?.name == "فارسی VN")
    names.removeValue(forKey: "he-vnrevival")
    #expect(throws: (any Error).self) { try GameLanguage.choices(names: names, packageCodes: package.languageCodes) }
}

@Test func duplicateLanguageNamesAreRejected() throws {
    let data = Data(#"<FTL><text name="language_name">English</text><text name="language_name">Other</text></FTL>"#.utf8)
    #expect(throws: (any Error).self) { try GameLanguage.languageNames(in: data) }
}

@Test func selectedLanguageSurvivesReopeningWithoutChangingOtherSettingsOrSaves() throws {
    try withProfile { settings in
        try FileManager.default.createDirectory(at: settings.directory, withIntermediateDirectories: true)
        let source = "music=100\r\n# language=ignored\r\n language = he-vnrevival  \r\ncrew1=282\r\n"
        try Data(source.utf8).write(to: settings.file)
        try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: settings.file.path)
        let save = settings.directory.appendingPathComponent("ae_prof.sav")
        let saveBytes = Data([0, 255, 42, 1])
        try saveBytes.write(to: save)
        #expect(try settings.selectedLanguage() == "he-vnrevival")
        for code in ["ar-vnrevival", "fa-vnrevival", "he-vnrevival", ""] {
            try settings.save(code, available: launchLanguages)
            let reopened = GameLanguageSettings(directory: settings.directory)
            #expect(try reopened.selectedLanguage() == code)
            #expect(try String(contentsOf: settings.file, encoding: .utf8) == source.replacingOccurrences(of: "he-vnrevival", with: code))
            #expect(try Data(contentsOf: save) == saveBytes)
            #expect((try FileManager.default.attributesOfItem(atPath: settings.file.path)[.posixPermissions] as? Int) == 0o600)
        }
        let date = try settings.file.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate
        try settings.save("", available: launchLanguages)
        #expect(try settings.file.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate == date)
    }
}

@Test func firstLaunchAndMissingLanguageEntryPreserveExistingBytes() throws {
    try withProfile { settings in
        #expect(try settings.selectedLanguage() == nil)
        try settings.save("ar-vnrevival", available: launchLanguages)
        #expect(try String(contentsOf: settings.file, encoding: .utf8) == "language=ar-vnrevival\n")
        for source in ["music=25", "music=25\r\nsound=50", "music=25\n"] {
            try Data(source.utf8).write(to: settings.file)
            try settings.save("he-vnrevival", available: launchLanguages)
            let newline = source.contains("\r\n") ? "\r\n" : "\n"
            let separator = source.hasSuffix("\n") ? "" : newline
            #expect(try String(contentsOf: settings.file, encoding: .utf8) == source + separator + "language=he-vnrevival" + newline)
        }
    }
}

@Test func invalidSettingsAndUnknownSelectionsNeverLaunchOrOverwrite() throws {
    try withProfile { settings in
        try FileManager.default.createDirectory(at: settings.directory, withIntermediateDirectories: true)
        for data in [Data("language=\nlanguage=he-vnrevival\n".utf8), Data([0xff, 0xfe])] {
            try data.write(to: settings.file)
            var opened = false
            #expect(throws: (any Error).self) {
                try GameLanguageLauncher.launch(language: "ar-vnrevival", available: launchLanguages, settings: settings,
                    ensureGameClosed: {}, openSteam: { opened = true; return true })
            }
            #expect(!opened)
            #expect(try Data(contentsOf: settings.file) == data)
        }
        try Data("language=he-vnrevival\n".utf8).write(to: settings.file)
        do {
            try settings.save("unknown", available: launchLanguages)
            Issue.record("Unknown language accepted")
        } catch { #expect(error.localizedDescription == "Choose an installed FTL language.") }
        #expect(try settings.selectedLanguage() == "he-vnrevival")
    }
}

@Test func launcherChecksClosedGameThenPersistsBeforeSteam() throws {
    try withProfile { settings in
        var events: [String] = []
        try GameLanguageLauncher.launch(language: "ar-vnrevival", available: launchLanguages, settings: settings,
            ensureGameClosed: { events.append("closed") }, openSteam: {
                #expect((try? settings.selectedLanguage()) == "ar-vnrevival")
                events.append("steam")
                return true
            })
        #expect(events == ["closed", "steam"])
        do {
            try GameLanguageLauncher.launch(language: "he-vnrevival", available: launchLanguages, settings: settings,
                ensureGameClosed: { throw InstallerError.invalid("running fixture") }, openSteam: { events.append("unexpected"); return true })
            Issue.record("Running game accepted")
        } catch { #expect(error.localizedDescription == "running fixture") }
        #expect(events == ["closed", "steam"])
        #expect(try settings.selectedLanguage() == "ar-vnrevival")
        do {
            try GameLanguageLauncher.launch(language: "he-vnrevival", available: launchLanguages, settings: settings,
                ensureGameClosed: {}, openSteam: { false })
            Issue.record("Steam failure ignored")
        } catch { #expect(error.localizedDescription.contains("The language was saved")) }
        #expect(try settings.selectedLanguage() == "he-vnrevival")
    }
}

@Test func symbolicLinksNeverRedirectSettingsWrites() throws {
    try withProfile { settings in
        try FileManager.default.createDirectory(at: settings.directory, withIntermediateDirectories: true)
        let target = settings.directory.deletingLastPathComponent().appendingPathComponent("other.ini")
        let original = Data("language=he-vnrevival\n".utf8)
        try original.write(to: target)
        try FileManager.default.createSymbolicLink(at: settings.file, withDestinationURL: target)
        do {
            try settings.save("ar-vnrevival", available: launchLanguages)
            Issue.record("Settings symlink accepted")
        } catch { #expect(error.localizedDescription.contains("symbolic link")) }
        #expect(try Data(contentsOf: target) == original)
        try FileManager.default.removeItem(at: settings.file)
        try FileManager.default.removeItem(at: target)
        try FileManager.default.createSymbolicLink(at: settings.file, withDestinationURL: target)
        #expect(throws: (any Error).self) { try settings.save("ar-vnrevival", available: launchLanguages) }
        #expect(!FileManager.default.fileExists(atPath: target.path))
    }
}
