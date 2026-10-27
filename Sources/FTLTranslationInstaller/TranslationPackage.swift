import Foundation

struct InstallerCopy: Codable, Sendable {
    let windowTitle, preparingTitle, installingTitle, readyTitle, failedTitle: String
    let preparingMessage, findingGameMessage, gameNotFoundMessage: String
    let chooseGameTitle, chooseGameMessage, chooseGamePrompt: String
    let installingTranslationMessage, installedMessage, launchingMessage: String
    let steamFailedMessage, installationErrorMessage: String
    let launchButton, chooseGameButton, retryButton, waitHint: String
}

struct TranslationPackage: Codable, Sendable {
    let schemaVersion: Int
    let siteLocale, runtimeCode, nativeLanguageName, uniqueID, steamAppID: String
    let languageCodes: [String]
    let gameVersion, sourceArchiveSha256, sourceExecutableSha256: String
    let copy: InstallerCopy

    static func load(from url: URL) throws -> Self {
        let value = try JSONDecoder().decode(Self.self, from: Data(contentsOf: url))
        let legacy = value.schemaVersion == 1 && value.siteLocale == "ru" && value.languageCodes == ["ru-vnrevival"] && value.nativeLanguageName == "русский VN"
        let multilingual = value.schemaVersion == 2 && value.siteLocale == "en" && value.languageCodes.count == 22 && Set(value.languageCodes).count == 22 && value.languageCodes.contains("ru-vnrevival") && value.languageCodes.allSatisfy { $0.hasSuffix("-vnrevival") }
        guard legacy || multilingual, value.runtimeCode == "ru-vnrevival",
              value.uniqueID == "VNRevival.FTL.Russian", value.steamAppID == "212680",
              value.gameVersion == "1.6.13", value.sourceArchiveSha256.count == 64, value.sourceExecutableSha256.count == 64 else {
            throw InstallerError.invalid("The FTL language configuration does not match the package.")
        }
        return value
    }
}

struct PayloadManifest: Codable {
    struct Member: Codable { let path, file, sha256: String; let bytes: Int }
    let schemaVersion: Int
    let uniqueID, sourceArchiveSha256, runtimeCode, languageName: String
    let members: [Member]
    let executablePatch: Member
    let translatedSourceUnits: Int
    var additionalMembers: [Member]? = nil
    var runtimeFiles: [Member]? = nil
    var languageCodes: [String]? = nil
    var expectedInstalledArchiveSha256: String? = nil
}

struct ExecutablePatch: Codable {
    struct Edit: Codable { let offset: Int; let beforeHex, afterHex: String }
    let sourceExecutableSha256, patchedExecutableSha256, runtimeCode, uniqueID: String
    let patches: [Edit]

    func apply(to source: Data) throws -> Data {
        guard digest(source) == sourceExecutableSha256, !patches.isEmpty else {
            throw InstallerError.invalid("Unsupported FTL executable; other native mods will not be overwritten.")
        }
        func bytes(_ hex: String) throws -> Data {
            guard hex.count % 2 == 0 else { throw InstallerError.invalid("Invalid native patch encoding.") }
            var data = Data(); var index = hex.startIndex
            while index < hex.endIndex {
                let next = hex.index(index, offsetBy: 2)
                guard let value = UInt8(hex[index..<next], radix: 16) else { throw InstallerError.invalid("Invalid native patch byte.") }
                data.append(value); index = next
            }
            return data
        }
        var output = source, previousStart = source.count
        for edit in patches.sorted(by: { $0.offset > $1.offset }) {
            let before = try bytes(edit.beforeHex), after = try bytes(edit.afterHex)
            guard edit.offset >= 0, edit.offset + before.count <= previousStart,
                  source[edit.offset..<(edit.offset + before.count)] == before else {
                throw InstallerError.invalid("Native FTL patch does not match its exact source bytes.")
            }
            output.replaceSubrange(edit.offset..<(edit.offset + before.count), with: after)
            previousStart = edit.offset
        }
        guard digest(output) == patchedExecutableSha256 else { throw InstallerError.invalid("Native FTL patch checksum failed.") }
        return output
    }
}

enum InstallerError: LocalizedError {
    case invalid(String)
    var errorDescription: String? {
        switch self { case .invalid(let text): text }
    }
}
