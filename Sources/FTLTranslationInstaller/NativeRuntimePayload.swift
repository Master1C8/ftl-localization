import Foundation

// Game-specific companion files. The existing installer owns archive/executable
// recovery; this component participates in the same prepared receipt and rollback.
struct NativeRuntimePayload {
    let bytes: [String: Data]
    var hashes: [String: String] { bytes.mapValues { digest($0) } }

    init(payload: URL, members: [PayloadManifest.Member], languageCodes: [String], core: InstallerCore) throws {
        let allowed: Set<String> = ["FTLMultilingual.dylib", "multilingual-native.json"]
        guard members.isEmpty || (members.count == 2 && Set(members.map(\.path)) == allowed) else {
            throw InstallerError.invalid("Invalid native runtime components.")
        }
        var result: [String: Data] = [:]
        for member in members {
            guard !member.file.isEmpty, !member.file.contains("/"), !member.file.contains("\\"), !member.file.hasPrefix(".") else {
                throw InstallerError.invalid("Unsafe runtime payload path.")
            }
            let file = payload.appendingPathComponent(member.file)
            try core.regularFile(file)
            let value = try Data(contentsOf: file)
            guard value.count == member.bytes, digest(value) == member.sha256 else {
                throw InstallerError.invalid("Native runtime checksum failed.")
            }
            if member.path == "FTLMultilingual.dylib" { try core.verifyNativeSignature(file) }
            result[member.path] = value
        }
        if let registry = result["multilingual-native.json"] {
            guard let root = try JSONSerialization.jsonObject(with: registry) as? [String: Any],
                  let locales = root["locales"] as? [String: [String: Any]] else { throw InstallerError.invalid("Invalid native locale registry.") }
            let codes = locales.values.compactMap { $0["runtimeCode"] as? String }
            guard codes.count == 21, Set(codes).count == 21, Set(codes) == Set(languageCodes).subtracting(["ru-vnrevival"]) else { throw InstallerError.invalid("Native registry does not contain every packaged language.") }
        }
        bytes = result
    }
}

struct NativeRuntimeInstallation {
    let directory: URL, payload: NativeRuntimePayload
    let previous: [String: Data]
    var written: [String] = []
    var createdDirectory = false

    init(root: URL, payload: NativeRuntimePayload, receipt: InstallReceipt?, core: InstallerCore) throws {
        self.directory = root.appendingPathComponent("Contents/Resources/VNRevival", isDirectory: true)
        self.payload = payload
        var old: [String: Data] = [:]
        if !payload.bytes.isEmpty && core.fileManager.fileExists(atPath: directory.path) {
            let attributes = try directory.resourceValues(forKeys: [.isDirectoryKey, .isSymbolicLinkKey])
            guard attributes.isDirectory == true, attributes.isSymbolicLink != true else { throw InstallerError.invalid("Unsafe native runtime directory.") }
            for file in try core.fileManager.contentsOfDirectory(at: directory, includingPropertiesForKeys: nil) {
                let name = file.lastPathComponent
                guard payload.bytes[name] != nil else { throw InstallerError.invalid("Unrecognized native runtime file; other mods are preserved.") }
                try core.regularFile(file)
                let data = try Data(contentsOf: file), hash = digest(data)
                guard hash == payload.hashes[name] || hash == receipt?.runtimeHashes?[name] ||
                        (receipt?.state == "prepared" && hash == receipt?.previousRuntimeHashes?[name]) else {
                    throw InstallerError.invalid("Unowned native runtime modification; preserve and reconcile.")
                }
                old[name] = data
            }
        }
        previous = old
    }
    var matches: Bool { previous.mapValues { digest($0) } == payload.hashes }

    mutating func apply(core: InstallerCore, failAfter: Int?) throws {
        guard !payload.bytes.isEmpty else { return }
        if !core.fileManager.fileExists(atPath: directory.path) {
            try core.fileManager.createDirectory(at: directory, withIntermediateDirectories: false)
            createdDirectory = true
        }
        for name in payload.bytes.keys.sorted() {
            if previous[name] != payload.bytes[name] {
                let target = directory.appendingPathComponent(name)
                if let old = previous[name] {
                    try core.regularFile(target)
                    guard digest(try Data(contentsOf: target)) == digest(old) else { throw InstallerError.invalid("Native runtime changed during preparation.") }
                } else if core.fileManager.fileExists(atPath: target.path) { throw InstallerError.invalid("A new runtime file appeared; preserve it.") }
                try core.atomicReplace(payload.bytes[name]!, at: target)
                written.append(name)
                if written.count == failAfter { throw InstallerError.invalid("Injected failure between native runtime writes.") }
            }
        }
        for (name, hash) in payload.hashes {
            guard digest(try Data(contentsOf: directory.appendingPathComponent(name))) == hash else { throw InstallerError.invalid("Installed native runtime checksum failed.") }
        }
    }
    mutating func rollback(core: InstallerCore) throws {
        for name in written.reversed() {
            let target = directory.appendingPathComponent(name)
            try core.regularFile(target)
            guard digest(try Data(contentsOf: target)) == payload.hashes[name] else { throw InstallerError.invalid("Native runtime externally changed; rollback withheld.") }
            if let data = previous[name] { try core.atomicReplace(data, at: target) }
            else { try core.fileManager.removeItem(at: target) }
        }
        if createdDirectory {
            if try core.fileManager.contentsOfDirectory(atPath: directory.path).isEmpty { try core.fileManager.removeItem(at: directory) }
        }
    }
}
