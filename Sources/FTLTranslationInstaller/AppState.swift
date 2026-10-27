import AppKit
import Foundation

enum InstallerPhase: Equatable { case preparing, installing, ready, failed }

enum InstallerResources {
    static func urls() throws -> (config: URL, payload: URL) {
        let bundle: Bundle
        if Bundle.main.bundleURL.pathExtension == "app" {
            guard let resources = Bundle.main.resourceURL,
                  let packaged = Bundle(url: resources.appendingPathComponent("FTLTranslationInstaller_FTLTranslationInstaller.bundle")) else {
                throw InstallerError.invalid("The translation resource bundle is missing.")
            }
            bundle = packaged
        } else { bundle = Bundle.module }
        guard let resources = bundle.resourceURL,
              let config = bundle.url(forResource: "PackageConfig", withExtension: "json") else {
            throw InstallerError.invalid("The translation package is missing.")
        }
        return (config, resources.appendingPathComponent("ModPayload"))
    }
}

@MainActor
final class AppState: ObservableObject {
    @Published private(set) var phase: InstallerPhase = .preparing
    @Published private(set) var message: String
    @Published private(set) var copy: InstallerCopy
    @Published private(set) var languages: [GameLanguage] = []
    @Published var selectedLanguage = ""
    @Published private(set) var launchError: String?
    @Published private(set) var isLaunching = false
    private var installation: GameInstallation?
    private var hasStarted = false
    private var package: TranslationPackage?
    private var packageLoadError: Error?
    private let core = InstallerCore()

    init() {
        copy = .fallback
        message = InstallerCopy.fallback.preparingMessage
        do {
            let config = try InstallerResources.urls().config
            let loaded = try TranslationPackage.load(from: config)
            package = loaded
            copy = loaded.copy
            message = copy.preparingMessage
        } catch { packageLoadError = error }
    }

    var phaseTitle: String {
        switch phase { case .preparing: copy.preparingTitle; case .installing: copy.installingTitle
        case .ready: copy.readyTitle; case .failed: copy.failedTitle }
    }

    func start() async {
        guard !hasStarted else { return }
        hasStarted = true
        phase = .preparing
        message = copy.findingGameMessage
        guard let package else { return fail(packageLoadError?.localizedDescription ?? copy.installationErrorMessage) }
        if installation == nil { installation = core.detectInstallation() }
        guard let installation else { return fail(copy.gameNotFoundMessage) }
        phase = .installing
        message = copy.installingTranslationMessage
        do {
            let resources = try InstallerResources.urls()
            let selected = package
            languages = try await Task.detached {
                _ = try InstallerCore().install(payload: resources.payload, package: selected, into: installation)
                return try GameLanguage.installed(in: installation, package: selected)
            }.value
            selectedLanguage = package.runtimeCode
            do {
                if let current = try GameLanguageSettings().selectedLanguage(), languages.contains(where: { $0.id == current }) {
                    selectedLanguage = current
                }
            } catch { launchError = error.localizedDescription }
            phase = .ready
            message = copy.installedMessage
        } catch { fail(error.localizedDescription) }
    }

    func retry() async { hasStarted = false; await start() }

    func chooseGameFolder() async {
        let panel = NSOpenPanel()
        panel.title = copy.chooseGameTitle
        panel.message = copy.chooseGameMessage
        panel.prompt = copy.chooseGamePrompt
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.treatsFilePackagesAsDirectories = true
        panel.allowsMultipleSelection = false
        guard panel.runModal() == .OK, let url = panel.url else { return }
        guard let found = core.resolveInstallation(url) else { return fail(copy.gameNotFoundMessage) }
        installation = found
        await retry()
    }

    func launchGame() {
        guard phase == .ready, !isLaunching, let package, let installation,
              let url = URL(string: "steam://rungameid/\(package.steamAppID)") else { return }
        launchError = nil
        do {
            try GameLanguageLauncher.launch(language: selectedLanguage, available: languages, settings: GameLanguageSettings(),
                ensureGameClosed: { try core.refuseRunningGame(installation, action: "changing the game language") },
                openSteam: { NSWorkspace.shared.open(url) })
            isLaunching = true
            message = copy.launchingMessage
            DispatchQueue.main.asyncAfter(deadline: .now() + 1) { NSApplication.shared.terminate(nil) }
        } catch { launchError = error.localizedDescription }
    }

    private func fail(_ text: String) { phase = .failed; message = text }
}

enum InstallerCLI {
    static func runIfRequested() {
        let args = CommandLine.arguments
        guard args.contains("--install") || args.contains("--check-package") else { return }
        do {
            let resources = try InstallerResources.urls()
            let package = try TranslationPackage.load(from: resources.config)
            if args.contains("--check-package") {
                let manifest = try JSONDecoder().decode(PayloadManifest.self, from: Data(contentsOf: resources.payload.appendingPathComponent("manifest.json")))
                guard manifest.uniqueID == package.uniqueID, manifest.languageName == package.nativeLanguageName else {
                    throw InstallerError.invalid("The bundled translation does not match its configuration.")
                }
                guard manifest.schemaVersion == package.schemaVersion,
                      manifest.schemaVersion == 1 || manifest.languageCodes == package.languageCodes else { throw InstallerError.invalid("Incomplete packaged locale configuration.") }
                for member in manifest.members + (manifest.additionalMembers ?? []) + (manifest.runtimeFiles ?? []) + [manifest.executablePatch] {
                    guard !member.file.contains("/"), !member.file.contains("\\"), !member.file.hasPrefix(".") else {
                        throw InstallerError.invalid("Unsafe bundled payload path.")
                    }
                    let data = try Data(contentsOf: resources.payload.appendingPathComponent(member.file))
                    guard data.count == member.bytes, digest(data) == member.sha256 else {
                        throw InstallerError.invalid("The bundled translation checksum failed.")
                    }
                }
                _ = try NativeRuntimePayload(payload: resources.payload, members: manifest.runtimeFiles ?? [], languageCodes: package.languageCodes, core: InstallerCore())
                let info = ["status": "verified", "language": package.nativeLanguageName, "config": resources.config.path,
                            "payload": resources.payload.path, "members": String(manifest.members.count)]
                print(String(decoding: try JSONSerialization.data(withJSONObject: info, options: [.sortedKeys]), as: UTF8.self))
                exit(0)
            }
            let core = InstallerCore()
            let installation: GameInstallation?
            if let index = args.firstIndex(of: "--game"), index + 1 < args.count {
                installation = core.resolveInstallation(URL(fileURLWithPath: args[index + 1]))
            } else { installation = core.detectInstallation() }
            guard let installation else { throw InstallerError.invalid("FTL was not found.") }
            let hash = try core.install(payload: resources.payload, package: package, into: installation)
            print("{\"status\":\"installed\",\"archiveSha256\":\"\(hash)\",\"language\":\"\(package.nativeLanguageName)\",\"languageCount\":\(package.languageCodes.count)}")
            exit(0)
        } catch {
            FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
            exit(1)
        }
    }
}

private extension InstallerCopy {
    static let fallback = InstallerCopy(
        windowTitle: "FTL — русский VN",
        preparingTitle: "FTL — русский VN",
        installingTitle: "Installing translations",
        readyTitle: "Ready",
        failedTitle: "Installation failed",
        preparingMessage: "Preparing installation…",
        findingGameMessage: "Finding FTL…",
        gameNotFoundMessage: "FTL was not found. Choose the game folder.",
        chooseGameTitle: "Choose FTL",
        chooseGameMessage: "Choose FTL.app or the FTL Faster Than Light folder.",
        chooseGamePrompt: "Choose",
        installingTranslationMessage: "Installing русский VN…",
        installedMessage: "русский VN installed",
        launchingMessage: "Launching FTL…",
        steamFailedMessage: "Steam could not be opened. Launch FTL from your Steam library.",
        installationErrorMessage: "Installation did not finish. The original game is preserved. Try again.",
        launchButton: "Launch game",
        chooseGameButton: "Choose game…",
        retryButton: "Retry",
        waitHint: "This may take a few minutes"
    )
}
