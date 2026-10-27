import Darwin
import Foundation

struct GameInstallation: Equatable, Sendable {
    let root: URL
    var archive: URL { root.appendingPathComponent("Contents/Resources/ftl.dat") }
    var executable: URL { root.appendingPathComponent("Contents/MacOS/FTL") }
    var backupDirectory: URL { root.deletingLastPathComponent().appendingPathComponent(".vnrevival-ftl-ru", isDirectory: true) }
}

struct InstallReceipt: Codable {
    let schemaVersion: Int
    let uniqueID, gameArchivePath, originalSha256, installedSha256, backupFile, payloadSha256: String
    var state: String
    var installedExecutableSha256: String? = nil
    var previousArchiveSha256: String? = nil
    var previousExecutableSha256: String? = nil
    var runtimeHashes: [String: String]? = nil
    var previousRuntimeHashes: [String: String]? = nil
}

struct InstallerCore {
    let fileManager = FileManager.default
    let verifyNativeSignature: (URL) throws -> Void

    init(verifyNativeSignature: @escaping (URL) throws -> Void = InstallerCore.verifySignature) {
        self.verifyNativeSignature = verifyNativeSignature
    }

    static func verifySignature(_ url: URL) throws {
        let process = Process(), output = Pipe()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/codesign")
        process.arguments = ["--verify", "--strict", url.path]
        process.standardError = output
        try process.run()
        let error = output.fileHandleForReading.readDataToEndOfFile()
        process.waitUntilExit()
        guard process.terminationStatus == 0 else {
            throw InstallerError.invalid("Native FTL signature verification failed: " + String(decoding: error, as: UTF8.self))
        }
    }

    // Steam discovery adapted from the Stardew installer; no mounted game copy.
    func detectInstallation() -> GameInstallation? {
        let userDirectory = fileManager.homeDirectoryForCurrentUser
        let steamRoot = userDirectory.appendingPathComponent("Library/Application Support/Steam")
        var libraries = [steamRoot]
        if let text = try? String(contentsOf: steamRoot.appendingPathComponent("steamapps/libraryfolders.vdf"), encoding: .utf8) {
            for pattern in [#"(?m)^\s*"path"\s*"([^"]+)"\s*$"#, #"(?m)^\s*"\d+"\s*"([^"]+)"\s*$"#] {
                if let regex = try? NSRegularExpression(pattern: pattern) {
                    for match in regex.matches(in: text, range: NSRange(text.startIndex..., in: text)) {
                        if let range = Range(match.range(at: 1), in: text) {
                            libraries.append(URL(fileURLWithPath: String(text[range]).replacingOccurrences(of: #"\\"#, with: #"\"#)))
                        }
                    }
                }
            }
        }
        let candidates = libraries.map { $0.appendingPathComponent("steamapps/common/FTL Faster Than Light/FTL.app") }
            + [URL(fileURLWithPath: "/Applications/FTL.app"), userDirectory.appendingPathComponent("Applications/FTL.app")]
        return candidates.compactMap(resolveInstallation).first
    }

    func resolveInstallation(_ selected: URL) -> GameInstallation? {
        for candidate in [selected, selected.appendingPathComponent("FTL.app"), selected.deletingLastPathComponent().deletingLastPathComponent()] {
            let app = candidate.standardizedFileURL.resolvingSymlinksInPath()
            guard app.pathExtension == "app", fileManager.fileExists(atPath: app.appendingPathComponent("Contents/MacOS/FTL").path),
                  let bytes = try? Data(contentsOf: app.appendingPathComponent("Contents/Info.plist")),
                  let plist = try? PropertyListSerialization.propertyList(from: bytes, format: nil) as? [String: Any],
                  plist["CFBundleExecutable"] as? String == "FTL", plist["CFBundleShortVersionString"] as? String == "1.6.13",
                  fileManager.fileExists(atPath: app.appendingPathComponent("Contents/Resources/ftl.dat").path) else { continue }
            return GameInstallation(root: app)
        }
        return nil
    }

    func refuseRunningGame(_ installation: GameInstallation, action: String = "installing the translation") throws {
        let process = Process(), output = Pipe()
        process.executableURL = URL(fileURLWithPath: "/bin/ps")
        process.arguments = ["-axo", "comm="]
        process.standardOutput = output
        try process.run()
        let data = output.fileHandleForReading.readDataToEndOfFile()
        process.waitUntilExit()
        guard process.terminationStatus == 0 else { throw InstallerError.invalid("Could not verify that FTL is closed.") }
        let executable = installation.root.appendingPathComponent("Contents/MacOS/FTL").path
        guard !String(decoding: data, as: UTF8.self).split(separator: "\n").contains(where: {
            $0.trimmingCharacters(in: .whitespaces) == executable
        }) else { throw InstallerError.invalid("Close FTL before \(action).") }
    }

    func regularFile(_ path: URL) throws {
        let values = try path.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey])
        guard values.isRegularFile == true, values.isSymbolicLink != true else {
            throw InstallerError.invalid("Refusing an unexpected file or symbolic link: \(path.lastPathComponent)")
        }
    }

    func install(payload: URL, package: TranslationPackage, into installation: GameInstallation,
                 failAfterReplacement: Bool = false, failAfterExecutableReplacement: Bool = false,
                 failAfterRuntimeComponent: Int? = nil) throws -> String {
        guard let installation = resolveInstallation(installation.root) else { throw InstallerError.invalid("Select FTL 1.6.13.") }
        try refuseRunningGame(installation)
        try regularFile(installation.archive)
        try regularFile(installation.executable)
        let manifestBytes = try Data(contentsOf: payload.appendingPathComponent("manifest.json"))
        let manifest = try JSONDecoder().decode(PayloadManifest.self, from: manifestBytes)
        guard manifest.schemaVersion == package.schemaVersion, [1, 2].contains(manifest.schemaVersion), manifest.uniqueID == package.uniqueID,
              manifest.sourceArchiveSha256 == package.sourceArchiveSha256,
              manifest.runtimeCode == package.runtimeCode, manifest.languageName == package.nativeLanguageName,
              manifest.translatedSourceUnits == 5496, !manifest.members.isEmpty,
              Set(manifest.members.map(\.path)).count == manifest.members.count else {
            throw InstallerError.invalid("The translation payload does not match this FTL package.")
        }
        var replacements: [String: Data] = [:]
        var additionalReplacements: [String: Data] = [:]
        if manifest.schemaVersion == 2 {
            guard manifest.languageCodes == package.languageCodes, manifest.additionalMembers?.count == 2,
                  manifest.expectedInstalledArchiveSha256?.count == 64, manifest.runtimeFiles?.count == 2 else {
                throw InstallerError.invalid("Incomplete multilingual payload.")
            }
        }
        let fontPaths: Set<String> = ["HL1.font", "HL2.font", "JustinFont10.font", "JustinFont11Bold.font",
                                      "JustinFont12Bold.font", "JustinFont8.font", "c&c.font", "c&cnew.font", "num_font.font"]
            .reduce(into: Set<String>()) { $0.insert("fonts/" + $1) }
        for member in manifest.members {
            guard (member.path.hasPrefix("data/") || fontPaths.contains(member.path)), !member.path.hasPrefix("data/text-"), !member.path.split(separator: "/").contains(".."),
                  !member.file.contains("/"), !member.file.contains("\\"), !member.file.hasPrefix(".") else {
                throw InstallerError.invalid("Unsafe translation payload path.")
            }
            let file = payload.appendingPathComponent(member.file)
            try regularFile(file)
            let bytes = try Data(contentsOf: file)
            guard bytes.count == member.bytes, digest(bytes) == member.sha256 else {
                throw InstallerError.invalid("Translation checksum failed: \(member.path)")
            }
            replacements[member.path] = bytes
        }
        for member in manifest.additionalMembers ?? [] {
            guard ["data/text_misc.xml", "data/names.xml"].contains(member.path), additionalReplacements[member.path] == nil,
                  !member.file.isEmpty, !member.file.contains("/"), !member.file.contains("\\"), !member.file.hasPrefix(".") else { throw InstallerError.invalid("Unsafe multilingual text member.") }
            let file = payload.appendingPathComponent(member.file)
            try regularFile(file)
            let data = try Data(contentsOf: file)
            guard data.count == member.bytes, digest(data) == member.sha256 else { throw InstallerError.invalid("Multilingual text checksum failed.") }
            additionalReplacements[member.path] = data
        }
        let runtimePayload = try NativeRuntimePayload(payload: payload, members: manifest.runtimeFiles ?? [], languageCodes: package.languageCodes, core: self)
        let nativeMember = manifest.executablePatch
        guard nativeMember.path == "Contents/MacOS/FTL", !nativeMember.file.contains("/"),
              !nativeMember.file.contains("\\"), !nativeMember.file.hasPrefix(".") else {
            throw InstallerError.invalid("Unsafe native FTL patch path.")
        }
        let nativeFile = payload.appendingPathComponent(nativeMember.file)
        try regularFile(nativeFile)
        let nativeBytes = try Data(contentsOf: nativeFile)
        guard nativeBytes.count == nativeMember.bytes, digest(nativeBytes) == nativeMember.sha256 else {
            throw InstallerError.invalid("Native FTL patch checksum failed.")
        }
        let native = try JSONDecoder().decode(ExecutablePatch.self, from: nativeBytes)
        guard native.uniqueID == "VNRevival.FTL.NativeLocale", native.runtimeCode == package.runtimeCode,
              native.sourceExecutableSha256 == package.sourceExecutableSha256 else {
            throw InstallerError.invalid("The native FTL patch does not match its language package.")
        }
        let directory = installation.backupDirectory
        if fileManager.fileExists(atPath: directory.path) {
            let attributes = try directory.resourceValues(forKeys: [.isDirectoryKey, .isSymbolicLinkKey])
            guard attributes.isDirectory == true, attributes.isSymbolicLink != true else { throw InstallerError.invalid("Unsafe FTL backup directory.") }
        }
        try fileManager.createDirectory(at: directory, withIntermediateDirectories: true)
        let lockURL = directory.appendingPathComponent("install.lock")
        let lock = open(lockURL.path, O_CREAT | O_RDWR | O_NOFOLLOW, S_IRUSR | S_IWUSR)
        guard lock >= 0 else { throw InstallerError.invalid("Could not create the FTL installation lock.") }
        defer { close(lock) }
        guard flock(lock, LOCK_EX | LOCK_NB) == 0 else { throw InstallerError.invalid("Another FTL installation is running.") }
        defer { flock(lock, LOCK_UN) }
        let receiptURL = directory.appendingPathComponent("receipt.json")
        let current = try Data(contentsOf: installation.archive)
        let currentHash = digest(current)
        let currentExecutable = try Data(contentsOf: installation.executable)
        let currentExecutableHash = digest(currentExecutable)
        var previous: InstallReceipt?
        if fileManager.fileExists(atPath: receiptURL.path) {
            try regularFile(receiptURL)
            let receipt = try JSONDecoder().decode(InstallReceipt.self, from: Data(contentsOf: receiptURL))
            guard [1, 2, 3].contains(receipt.schemaVersion), receipt.uniqueID == package.uniqueID,
                  receipt.gameArchivePath == installation.archive.path,
                  receipt.originalSha256 == package.sourceArchiveSha256,
                  receipt.backupFile == "original-\(package.sourceArchiveSha256).dat",
                  ["prepared", "installed"].contains(receipt.state) else { throw InstallerError.invalid("The existing backup is not owned by this FTL package.") }
            previous = receipt
        }
        guard currentHash == package.sourceArchiveSha256 || currentHash == previous?.installedSha256
                || currentHash == manifest.expectedInstalledArchiveSha256
                || (previous?.state == "prepared" && currentHash == previous?.previousArchiveSha256) else {
            throw InstallerError.invalid("FTL resources differ from the supported original or our recorded installation. Other mods will not be overwritten.")
        }
        guard currentExecutableHash == package.sourceExecutableSha256 || currentExecutableHash == previous?.installedExecutableSha256
                || currentExecutableHash == native.patchedExecutableSha256
                || (previous?.state == "prepared" && currentExecutableHash == previous?.previousExecutableSha256) else {
            throw InstallerError.invalid("FTL executable differs from the supported original or our recorded native patch. Other native mods will not be overwritten.")
        }
        let backup = directory.appendingPathComponent("original-\(package.sourceArchiveSha256).dat")
        let source: Data
        if fileManager.fileExists(atPath: backup.path) {
            try regularFile(backup)
            source = try Data(contentsOf: backup)
            guard digest(source) == package.sourceArchiveSha256 else { throw InstallerError.invalid("The original FTL backup checksum failed.") }
        } else {
            guard currentHash == package.sourceArchiveSha256 else { throw InstallerError.invalid("The original FTL backup is missing.") }
            source = current
            try source.write(to: backup, options: .withoutOverwriting)
            guard digest(try Data(contentsOf: backup)) == package.sourceArchiveSha256 else { throw InstallerError.invalid("FTL backup verification failed.") }
        }
        var runtime = try NativeRuntimeInstallation(root: installation.root, payload: runtimePayload, receipt: previous, core: self)
        var patched = try SILArchive(source).replacing(replacements)
        if !additionalReplacements.isEmpty { patched = try SILArchive(patched).replacing(additionalReplacements, orderedPaths: manifest.additionalMembers!.map(\.path)) }
        let installedHash = digest(patched)
        if let expected = manifest.expectedInstalledArchiveSha256, installedHash != expected { throw InstallerError.invalid("Complete multilingual archive checksum failed.") }
        let executableBackup = directory.appendingPathComponent("original-executable-\(package.sourceExecutableSha256).bin")
        let sourceExecutable: Data
        if fileManager.fileExists(atPath: executableBackup.path) {
            try regularFile(executableBackup)
            sourceExecutable = try Data(contentsOf: executableBackup)
            guard digest(sourceExecutable) == package.sourceExecutableSha256 else { throw InstallerError.invalid("The original FTL executable backup checksum failed.") }
        } else {
            guard currentExecutableHash == package.sourceExecutableSha256 else { throw InstallerError.invalid("The original FTL executable backup is missing.") }
            sourceExecutable = currentExecutable
            try sourceExecutable.write(to: executableBackup, options: .withoutOverwriting)
            guard digest(try Data(contentsOf: executableBackup)) == package.sourceExecutableSha256 else { throw InstallerError.invalid("FTL executable backup verification failed.") }
        }
        let patchedExecutable = try native.apply(to: sourceExecutable)
        let installedExecutableHash = digest(patchedExecutable)
        let nativeStaging = directory.appendingPathComponent("native-\(UUID().uuidString)")
        try fileManager.createDirectory(at: nativeStaging, withIntermediateDirectories: false)
        defer { try? fileManager.removeItem(at: nativeStaging) }
        let stagedExecutable = nativeStaging.appendingPathComponent("FTL")
        try patchedExecutable.write(to: stagedExecutable, options: .withoutOverwriting)
        try fileManager.setAttributes([.posixPermissions: 0o755], ofItemAtPath: stagedExecutable.path)
        try verifyNativeSignature(stagedExecutable)
        if currentHash == installedHash, currentExecutableHash == installedExecutableHash,
           previous?.state == "installed", previous?.payloadSha256 == digest(manifestBytes), runtime.matches {
            return installedHash // Verified backup, payload and installed bytes; no repeated writes.
        }
        let oldReceipt = try? Data(contentsOf: receiptURL)
        var receipt = InstallReceipt(schemaVersion: manifest.schemaVersion == 2 ? 3 : 2, uniqueID: package.uniqueID, gameArchivePath: installation.archive.path,
                                     originalSha256: package.sourceArchiveSha256, installedSha256: installedHash,
                                     backupFile: backup.lastPathComponent, payloadSha256: digest(manifestBytes), state: "prepared")
        receipt.installedExecutableSha256 = installedExecutableHash
        receipt.previousArchiveSha256 = currentHash
        receipt.previousExecutableSha256 = currentExecutableHash
        receipt.runtimeHashes = runtimePayload.hashes
        receipt.previousRuntimeHashes = runtime.previous.mapValues { digest($0) }
        try JSONEncoder().encode(receipt).write(to: receiptURL, options: .atomic)
        var replaced = false
        var executableReplaced = false
        do {
            try refuseRunningGame(installation)
            guard digest(try Data(contentsOf: installation.archive)) == currentHash else { throw InstallerError.invalid("FTL changed while preparing the translation.") }
            guard digest(try Data(contentsOf: installation.executable)) == currentExecutableHash else { throw InstallerError.invalid("FTL executable changed while preparing the translation.") }
            if currentHash != installedHash {
                try atomicReplace(patched, at: installation.archive)
                replaced = true
            }
            if failAfterReplacement { throw InstallerError.invalid("Injected failure after archive replacement.") }
            if currentExecutableHash != installedExecutableHash {
                try atomicReplace(patchedExecutable, at: installation.executable)
                executableReplaced = true
            }
            if failAfterExecutableReplacement { throw InstallerError.invalid("Injected failure after executable replacement.") }
            try runtime.apply(core: self, failAfter: failAfterRuntimeComponent)
            guard digest(try Data(contentsOf: installation.archive)) == installedHash else { throw InstallerError.invalid("Installed FTL checksum failed.") }
            guard digest(try Data(contentsOf: installation.executable)) == installedExecutableHash else { throw InstallerError.invalid("Installed FTL executable checksum failed.") }
            receipt.state = "installed"
            try JSONEncoder().encode(receipt).write(to: receiptURL, options: .atomic)
        } catch {
            try runtime.rollback(core: self)
            if executableReplaced {
                guard digest(try Data(contentsOf: installation.executable)) == installedExecutableHash else {
                    throw InstallerError.invalid("FTL executable was externally changed after replacement; original backups retained and automatic rollback withheld.")
                }
                try atomicReplace(currentExecutable, at: installation.executable)
            }
            if replaced {
                guard digest(try Data(contentsOf: installation.archive)) == installedHash else {
                    throw InstallerError.invalid("FTL was changed externally after installation. The verified original backup is retained; automatic rollback was withheld.")
                }
                try atomicReplace(current, at: installation.archive)
            }
            if let oldReceipt { try oldReceipt.write(to: receiptURL, options: .atomic) }
            else { try? fileManager.removeItem(at: receiptURL) }
            throw error
        }
        return installedHash
    }

    func atomicReplace(_ data: Data, at destination: URL) throws {
        let staging = destination.deletingLastPathComponent().appendingPathComponent(".vnrevival-ftl-\(UUID().uuidString).stage")
        try data.write(to: staging, options: .withoutOverwriting)
        defer { try? fileManager.removeItem(at: staging) }
        let permissions = (try? fileManager.attributesOfItem(atPath: destination.path))?[.posixPermissions]
        if let permissions { try fileManager.setAttributes([.posixPermissions: permissions], ofItemAtPath: staging.path) }
        let handle = try FileHandle(forWritingTo: staging)
        try handle.synchronize()
        try handle.close()
        guard rename(staging.path, destination.path) == 0 else { throw InstallerError.invalid("Could not atomically replace FTL resources.") }
    }
}
