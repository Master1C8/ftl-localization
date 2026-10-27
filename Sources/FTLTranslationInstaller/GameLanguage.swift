import Foundation

struct GameLanguage: Identifiable, Equatable, Sendable {
    let id: String
    let name: String

    // Native FTL 1.6.13 codes, including the empty English code. Display names
    // come from the installed game, rather than a second translation catalog.
    static let officialCodes = ["", "de", "es", "fr", "it", "pl", "pt", "ru", "ja", "zh-Hans"]

    static func installed(in game: GameInstallation, package: TranslationPackage) throws -> [Self] {
        let archive = try SILArchive(Data(contentsOf: game.archive, options: .mappedIfSafe))
        let paths = ["data/text_misc.xml"] + officialCodes.filter { !$0.isEmpty }.map { "data/text-\($0).xml" }
        var names: [String: String] = [:]
        for path in paths {
            guard let entry = archive.entries.first(where: { $0.name == path }) else {
                throw InstallerError.invalid("FTL's language list is incomplete.")
            }
            for (code, name) in try languageNames(in: Data(archive.bytes(entry))) {
                guard names.updateValue(name, forKey: code) == nil else {
                    throw InstallerError.invalid("FTL contains duplicate language names.")
                }
            }
        }
        return try choices(names: names, packageCodes: package.languageCodes)
    }

    static func choices(names: [String: String], packageCodes: [String]) throws -> [Self] {
        try (officialCodes + packageCodes).map { code in
            guard let name = names[code], !name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                throw InstallerError.invalid("FTL's language name is missing for \(code).")
            }
            return Self(id: code, name: name)
        }
    }

    static func languageNames(in data: Data) throws -> [String: String] {
        let reader = LanguageNameReader()
        let parser = XMLParser(data: data)
        parser.shouldResolveExternalEntities = false
        parser.delegate = reader
        guard parser.parse(), !reader.duplicate else {
            throw InstallerError.invalid("FTL's language names could not be read.")
        }
        return reader.names
    }
}

private final class LanguageNameReader: NSObject, XMLParserDelegate {
    var names: [String: String] = [:]
    var duplicate = false
    private var code: String?
    private var text = ""

    func parser(_ parser: XMLParser, didStartElement elementName: String, namespaceURI: String?, qualifiedName: String?, attributes: [String: String]) {
        if elementName == "text", attributes["name"] == "language_name" {
            code = attributes["language"] ?? ""
            text = ""
        }
    }
    func parser(_ parser: XMLParser, foundCharacters string: String) {
        if code != nil { text += string }
    }
    func parser(_ parser: XMLParser, didEndElement elementName: String, namespaceURI: String?, qualifiedName: String?) {
        if elementName == "text", let code {
            if names.updateValue(text, forKey: code) != nil { duplicate = true }
            self.code = nil
        }
    }
}

struct GameLanguageSettings {
    let directory: URL
    var file: URL { directory.appendingPathComponent("settings.ini") }

    init(directory: URL = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/FasterThanLight", isDirectory: true)) {
        self.directory = directory
    }

    private func read() throws -> Data? {
        let manager = FileManager.default
        // Do not follow a profile/settings symlink when updating player settings.
        if let values = try? directory.resourceValues(forKeys: [.isSymbolicLinkKey, .isDirectoryKey]) {
            guard values.isSymbolicLink != true, values.isDirectory == true else {
                throw InstallerError.invalid("FTL's settings folder is not a regular directory.")
            }
        }
        // resourceValues also identifies dangling symbolic links.
        if let values = try? file.resourceValues(forKeys: [.isSymbolicLinkKey]), values.isSymbolicLink == true {
            throw InstallerError.invalid("FTL's settings file is a symbolic link.")
        }
        guard manager.fileExists(atPath: file.path) else { return nil }
        try InstallerCore().regularFile(file)
        return try Data(contentsOf: file)
    }

    private static func parse(_ data: Data) throws -> (String, NSTextCheckingResult?) {
        guard let text = String(data: data, encoding: .utf8) else {
            throw InstallerError.invalid("FTL's settings are not valid UTF-8; the file was preserved.")
        }
        let expression = try NSRegularExpression(pattern: #"(?m)^([\t ]*language[\t ]*=[\t ]*)([^\r\n]*?)([\t ]*)(?=\r?$)"#)
        let matches = expression.matches(in: text, range: NSRange(text.startIndex..., in: text))
        guard matches.count <= 1 else {
            throw InstallerError.invalid("FTL's settings contain more than one language entry; the file was preserved.")
        }
        return (text, matches.first)
    }

    func selectedLanguage() throws -> String? {
        guard let data = try read() else { return nil }
        let (text, match) = try Self.parse(data)
        guard let match, let range = Range(match.range(at: 2), in: text) else { return nil }
        return String(text[range])
    }

    func save(_ language: String, available: [GameLanguage]) throws {
        guard available.contains(where: { $0.id == language }) else {
            throw InstallerError.invalid("Choose an installed FTL language.")
        }
        let before = try read()
        var (text, match) = try Self.parse(before ?? Data())
        if let match, let range = Range(match.range(at: 2), in: text) {
            text.replaceSubrange(range, with: language)
        } else {
            let newline = text.contains("\r\n") ? "\r\n" : "\n"
            if !text.isEmpty && !text.hasSuffix("\n") { text += newline }
            text += "language=\(language)\(newline)"
        }
        let after = Data(text.utf8)
        if after == before { return }
        guard try read() == before else {
            throw InstallerError.invalid("FTL's settings changed. Choose the language again.")
        }
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try InstallerCore().atomicReplace(after, at: file)
        guard try read() == after else {
            throw InstallerError.invalid("FTL's selected language could not be verified.")
        }
    }
}

enum GameLanguageLauncher {
    static func launch(language: String, available: [GameLanguage], settings: GameLanguageSettings,
                       ensureGameClosed: () throws -> Void, openSteam: () -> Bool) throws {
        try ensureGameClosed()
        try settings.save(language, available: available)
        guard openSteam() else {
            throw InstallerError.invalid("Steam could not be opened. The language was saved; launch FTL from your Steam library.")
        }
    }
}
