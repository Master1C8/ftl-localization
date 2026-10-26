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
    let gameVersion, sourceArchiveSha256: String
    let copy: InstallerCopy

    static func load(from url: URL) throws -> Self {
        let value = try JSONDecoder().decode(Self.self, from: Data(contentsOf: url))
        guard value.schemaVersion == 1, value.siteLocale == "ru", value.runtimeCode == "ru",
              value.languageCodes == ["ru"], value.nativeLanguageName == "русский VN",
              value.uniqueID == "VNRevival.FTL.Russian", value.steamAppID == "212680",
              value.gameVersion == "1.6.13", value.sourceArchiveSha256.count == 64 else {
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
    let translatedSourceUnits: Int
}

enum InstallerError: LocalizedError {
    case invalid(String)
    var errorDescription: String? {
        switch self { case .invalid(let text): text }
    }
}
