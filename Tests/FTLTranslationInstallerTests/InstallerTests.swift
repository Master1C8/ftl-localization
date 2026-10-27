import Foundation
import Testing
@testable import FTLTranslationInstaller

private func archive(_ members: [(String, Data)]) -> Data {
    func be(_ value: Int, _ bytes: Int) -> [UInt8] {
        (0..<bytes).reversed().map { UInt8((value >> ($0 * 8)) & 255) }
    }
    let names = members.reduce(Data()) { $0 + Data($1.0.utf8) + Data([0]) }
    var result = Data([80, 75, 71, 10] + be(16, 2) + be(20, 2) + be(members.count, 4) + be(names.count, 4))
    var start = 16 + members.count * 20 + names.count, nameOffset = 0
    for (name, value) in members {
        result.append(contentsOf: be(0, 4) + be(nameOffset, 4) + be(start, 4) + be(value.count, 4) + be(value.count, 4))
        nameOffset += name.utf8.count + 1
        start += value.count
    }
    result.append(names)
    for member in members { result.append(member.1) }
    return result
}

private struct Fixture {
    let root: URL, game: GameInstallation, payload: URL, package: TranslationPackage, source: Data, sourceExecutable: Data
    init(fontPath: String? = nil, multilingual: Bool = false) throws {
        root = FileManager.default.temporaryDirectory.resolvingSymlinksInPath().appendingPathComponent("ftl-installer-test-" + UUID().uuidString)
        game = GameInstallation(root: root.appendingPathComponent("FTL.app"))
        payload = root.appendingPathComponent("payload")
        try FileManager.default.createDirectory(at: game.root.appendingPathComponent("Contents/MacOS"), withIntermediateDirectories: true)
        try FileManager.default.createDirectory(at: game.archive.deletingLastPathComponent(), withIntermediateDirectories: true)
        try FileManager.default.createDirectory(at: payload, withIntermediateDirectories: true)
        sourceExecutable = Data("native original fixture".utf8)
        try sourceExecutable.write(to: game.executable)
        let plist: [String: String] = ["CFBundleExecutable": "FTL", "CFBundleShortVersionString": "1.6.13"]
        try PropertyListSerialization.data(fromPropertyList: plist, format: .xml, options: 0).write(to: game.root.appendingPathComponent("Contents/Info.plist"))
        var sourceMembers = [("data/text-ru.xml", Data("official Russian".utf8)), ("img/unchanged.png", Data([1, 2, 3, 4])), ("data/text_misc.xml", Data("English".utf8))]
        if multilingual { sourceMembers.append(("data/names.xml", Data("original names".utf8))) }
        if let fontPath { sourceMembers.append((fontPath, Data("original font fixture".utf8))) }
        source = archive(sourceMembers)
        try source.write(to: game.archive)
        let config = try TranslationPackage.load(from: InstallerResources.urls().config)
        package = TranslationPackage(schemaVersion: multilingual ? 2 : 1, siteLocale: multilingual ? "en" : "ru", runtimeCode: "ru-vnrevival", nativeLanguageName: "русский VN",
            uniqueID: config.uniqueID, steamAppID: "212680", languageCodes: multilingual ? config.languageCodes : ["ru-vnrevival"], gameVersion: "1.6.13",
            sourceArchiveSha256: digest(source), sourceExecutableSha256: digest(sourceExecutable), copy: config.copy)
        let target = Data("our русский VN".utf8)
        try target.write(to: payload.appendingPathComponent("ru.xml"))
        let nativeTarget = Data("native target fixture".utf8)
        let native = ExecutablePatch(sourceExecutableSha256: digest(sourceExecutable), patchedExecutableSha256: digest(nativeTarget),
            runtimeCode: "ru-vnrevival", uniqueID: "VNRevival.FTL.NativeLocale",
            patches: [.init(offset: 0, beforeHex: sourceExecutable.map { String(format: "%02x", $0) }.joined(), afterHex: nativeTarget.map { String(format: "%02x", $0) }.joined())])
        let nativeBytes = try JSONEncoder().encode(native)
        try nativeBytes.write(to: payload.appendingPathComponent("native.json"))
        var members: [PayloadManifest.Member] = [.init(path: "data/text_misc.xml", file: "ru.xml", sha256: digest(target), bytes: target.count)]
        if let fontPath {
            let value = Data("added punctuation fixture".utf8)
            try value.write(to: payload.appendingPathComponent("font.bin"))
            members.append(.init(path: fontPath, file: "font.bin", sha256: digest(value), bytes: value.count))
        }
        var manifest = PayloadManifest(schemaVersion: multilingual ? 2 : 1, uniqueID: package.uniqueID, sourceArchiveSha256: package.sourceArchiveSha256,
            runtimeCode: "ru-vnrevival", languageName: "русский VN", members: members, executablePatch: .init(path: "Contents/MacOS/FTL", file: "native.json", sha256: digest(nativeBytes), bytes: nativeBytes.count), translatedSourceUnits: 5496)
        if multilingual {
            manifest.languageCodes = package.languageCodes
            var additional: [PayloadManifest.Member] = []
            var replacements: [String: Data] = [:]
            for (name, file) in [("data/text_misc.xml", "all-misc.xml"), ("data/names.xml", "all-names.xml")] {
                let bytes = Data(("complete locales " + name).utf8)
                try bytes.write(to: payload.appendingPathComponent(file))
                additional.append(.init(path: name, file: file, sha256: digest(bytes), bytes: bytes.count))
                replacements[name] = bytes
            }
            manifest.additionalMembers = additional
            manifest.runtimeFiles = try [("FTLMultilingual.dylib", "runtime.bin"), ("multilingual-native.json", "runtime.json")].map { name, file in
                let bytes: Data
                if name == "multilingual-native.json" {
                    let codes = package.languageCodes.filter { $0 != "ru-vnrevival" }
                    let locales = Dictionary(uniqueKeysWithValues: codes.map { ($0, ["runtimeCode": $0]) })
                    bytes = try JSONSerialization.data(withJSONObject: ["locales": locales], options: [.sortedKeys])
                } else { bytes = Data(("verified runtime " + name).utf8) }
                try bytes.write(to: payload.appendingPathComponent(file))
                return PayloadManifest.Member(path: name, file: file, sha256: digest(bytes), bytes: bytes.count)
            }
            let intermediate = try SILArchive(source).replacing(["data/text_misc.xml": target])
            manifest.expectedInstalledArchiveSha256 = digest(try SILArchive(intermediate).replacing(replacements, orderedPaths: additional.map(\.path)))
        }
        try JSONEncoder().encode(manifest).write(to: payload.appendingPathComponent("manifest.json"))
    }
    func clean() { try? FileManager.default.removeItem(at: root) }
}

@Test func installedLanguageCatalogReadsOfficialAndPackagedNativeXml() throws {
    let fixture = try Fixture(multilingual: true); defer { fixture.clean() }
    let resources = try InstallerResources.urls()
    let manifest = try JSONDecoder().decode(PayloadManifest.self, from: Data(contentsOf: resources.payload.appendingPathComponent("manifest.json")))
    let member = try #require(manifest.additionalMembers?.first { $0.path == "data/text_misc.xml" })
    var members = [("data/text_misc.xml", try Data(contentsOf: resources.payload.appendingPathComponent(member.file)))]
    for code in GameLanguage.officialCodes where !code.isEmpty {
        members.append(("data/text-\(code).xml", Data("<FTL><text name=\"language_name\" language=\"\(code)\">Official \(code)</text></FTL>".utf8)))
    }
    try archive(members).write(to: fixture.game.archive)
    let choices = try GameLanguage.installed(in: fixture.game, package: fixture.package)
    #expect(choices.count == 32)
    #expect(choices.first { $0.id == "ja" }?.name == "Official ja")
    #expect(choices.first { $0.id == "ar-vnrevival" }?.name == "العربية VN")
    members.removeLast()
    try archive(members).write(to: fixture.game.archive)
    #expect(throws: (any Error).self) { try GameLanguage.installed(in: fixture.game, package: fixture.package) }
}

@Test func knownFontMemberCommitsAndRollsBackWithTheArchive() throws {
    let fixture = try Fixture(fontPath: "fonts/c&c.font"); defer { fixture.clean() }
    let core = InstallerCore(verifyNativeSignature: { _ in })
    #expect(throws: (any Error).self) {
        try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game, failAfterReplacement: true)
    }
    #expect(try Data(contentsOf: fixture.game.archive) == fixture.source)
    _ = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
    let installed = try SILArchive(Data(contentsOf: fixture.game.archive))
    let font = try #require(installed.entries.first { $0.name == "fonts/c&c.font" })
    #expect(installed.bytes(font) == Data("added punctuation fixture".utf8))
    let image = try #require(installed.entries.first { $0.name == "img/unchanged.png" })
    #expect(installed.bytes(image) == Data([1, 2, 3, 4]))
}

@Test func unknownFontPathFailsBeforeAnyWrites() throws {
    let fixture = try Fixture(fontPath: "fonts/unapproved.font"); defer { fixture.clean() }
    do {
        _ = try InstallerCore(verifyNativeSignature: { _ in }).install(payload: fixture.payload, package: fixture.package, into: fixture.game)
        Issue.record("Unapproved font member accepted")
    } catch { #expect(error.localizedDescription.contains("Unsafe translation payload path")) }
    #expect(try Data(contentsOf: fixture.game.archive) == fixture.source)
    #expect(!FileManager.default.fileExists(atPath: fixture.game.backupDirectory.path))
}

@Test func archiveReadbackAndNegativeControls() throws {
    let original = archive([("data/a.xml", Data("before".utf8)), ("img/preserved.png", Data([4, 5, 6]))])
    let parsed = try SILArchive(original)
    #expect(try parsed.replacing([:]) == original)
    let changed = try SILArchive(parsed.replacing(["data/a.xml": Data("longer русский VN".utf8)]))
    #expect(changed.bytes(changed.entries[0]) == Data("longer русский VN".utf8))
    #expect(changed.bytes(changed.entries[1]) == parsed.bytes(parsed.entries[1]))
    #expect(throws: (any Error).self) { try parsed.replacing(["missing.xml": Data()]) }
    var corrupt = original
    corrupt[20] = 0x80
    #expect(throws: (any Error).self) { try SILArchive(corrupt) }
}

@Test func installPreservesOriginalAndRepeatsWithoutWriting() throws {
    let fixture = try Fixture(); defer { fixture.clean() }
    let core = InstallerCore(verifyNativeSignature: { _ in })
    let save = fixture.root.appendingPathComponent("continue.sav")
    try Data("untouched player save".utf8).write(to: save)
    let hash = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
    #expect(hash != fixture.package.sourceArchiveSha256)
    #expect(digest(try Data(contentsOf: fixture.game.archive)) == hash)
    let backup = fixture.game.backupDirectory.appendingPathComponent("original-\(fixture.package.sourceArchiveSha256).dat")
    #expect(try Data(contentsOf: backup) == fixture.source)
    #expect(try String(contentsOf: save, encoding: .utf8) == "untouched player save")
    let attributes = try FileManager.default.attributesOfItem(atPath: fixture.game.archive.path)
    let repeated = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
    #expect(repeated == hash)
    #expect(try FileManager.default.attributesOfItem(atPath: fixture.game.archive.path)[.modificationDate] as? Date == attributes[.modificationDate] as? Date)
}

@Test func replacementFailureRestoresExactPriorStateAndContinues() throws {
    let fixture = try Fixture(); defer { fixture.clean() }
    let core = InstallerCore(verifyNativeSignature: { _ in })
    #expect(throws: (any Error).self) {
        try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game, failAfterReplacement: true)
    }
    #expect(try Data(contentsOf: fixture.game.archive) == fixture.source)
    #expect(try Data(contentsOf: fixture.game.executable) == fixture.sourceExecutable)
    #expect(!FileManager.default.fileExists(atPath: fixture.game.backupDirectory.appendingPathComponent("receipt.json").path))
    let installed = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
    #expect(digest(try Data(contentsOf: fixture.game.archive)) == installed)
    // Simulate a process interruption after archive commit but before journal finalization.
    let receiptURL = fixture.game.backupDirectory.appendingPathComponent("receipt.json")
    var receipt = try JSONDecoder().decode(InstallReceipt.self, from: Data(contentsOf: receiptURL))
    receipt.state = "prepared"
    try JSONEncoder().encode(receipt).write(to: receiptURL)
    #expect(try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game) == installed)
    #expect(try JSONDecoder().decode(InstallReceipt.self, from: Data(contentsOf: receiptURL)).state == "installed")
}

@Test func foreignModAndBadPayloadAreRejectedAtTheirBoundaries() throws {
    let fixture = try Fixture(); defer { fixture.clean() }
    let core = InstallerCore(verifyNativeSignature: { _ in })
    let foreign = fixture.source + Data("another mod".utf8)
    try foreign.write(to: fixture.game.archive)
    do {
        _ = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
        Issue.record("Foreign archive accepted")
    } catch { #expect(error.localizedDescription.contains("Other mods will not be overwritten")) }
    #expect(try Data(contentsOf: fixture.game.archive) == foreign)
    try fixture.source.write(to: fixture.game.archive)
    try Data("tampered".utf8).write(to: fixture.payload.appendingPathComponent("ru.xml"))
    do {
        _ = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
        Issue.record("Corrupt payload accepted")
    } catch { #expect(error.localizedDescription.contains("Translation checksum failed")) }
    #expect(try Data(contentsOf: fixture.game.archive) == fixture.source)
}

@Test func bothFileFailureAndMixedPreparedContinuation() throws {
    let fixture = try Fixture(); defer { fixture.clean() }
    // Only platform signature verification is replaced in synthetic fixtures.
    // Byte guards, staging, both real file writes, journal and rollback remain real.
    let core = InstallerCore(verifyNativeSignature: { _ in })
    #expect(throws: (any Error).self) {
        try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game, failAfterExecutableReplacement: true)
    }
    #expect(try Data(contentsOf: fixture.game.archive) == fixture.source)
    #expect(try Data(contentsOf: fixture.game.executable) == fixture.sourceExecutable)
    let installed = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
    let receiptURL = fixture.game.backupDirectory.appendingPathComponent("receipt.json")
    var receipt = try JSONDecoder().decode(InstallReceipt.self, from: Data(contentsOf: receiptURL))
    receipt.state = "prepared"
    receipt.previousExecutableSha256 = fixture.package.sourceExecutableSha256
    try JSONEncoder().encode(receipt).write(to: receiptURL)
    // Exact partial state: new archive committed, old executable remains.
    try fixture.sourceExecutable.write(to: fixture.game.executable)
    #expect(try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game) == installed)
    #expect(digest(try Data(contentsOf: fixture.game.executable)) == receipt.installedExecutableSha256)
}

@Test func foreignNativeExecutableIsPreserved() throws {
    let fixture = try Fixture(); defer { fixture.clean() }
    let foreign = Data("another native mod".utf8)
    try foreign.write(to: fixture.game.executable)
    let core = InstallerCore(verifyNativeSignature: { _ in })
    do {
        _ = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
        Issue.record("Foreign native code was accepted")
    } catch { #expect(error.localizedDescription.contains("Other native mods will not be overwritten")) }
    #expect(try Data(contentsOf: fixture.game.executable) == foreign)
    #expect(try Data(contentsOf: fixture.game.archive) == fixture.source)
}

@Test func multilingualStagesRuntimeRollbackAndExactRepeat() throws {
    let fixture = try Fixture(multilingual: true); defer { fixture.clean() }
    let core = InstallerCore(verifyNativeSignature: { _ in }) // Only OS signature boundary replaced.
    let runtime = fixture.game.root.appendingPathComponent("Contents/Resources/VNRevival")
    #expect(throws: (any Error).self) { try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game, failAfterRuntimeComponent: 1) }
    #expect(try Data(contentsOf: fixture.game.archive) == fixture.source)
    #expect(try Data(contentsOf: fixture.game.executable) == fixture.sourceExecutable)
    #expect(!FileManager.default.fileExists(atPath: runtime.path))
    let installed = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
    let manifest = try JSONDecoder().decode(PayloadManifest.self, from: Data(contentsOf: fixture.payload.appendingPathComponent("manifest.json")))
    #expect(installed == manifest.expectedInstalledArchiveSha256)
    let parsed = try SILArchive(Data(contentsOf: fixture.game.archive))
    let official = try #require(parsed.entries.first { $0.name == "data/text-ru.xml" })
    #expect(parsed.bytes(official) == Data("official Russian".utf8))
    let files = [fixture.game.archive, fixture.game.executable, runtime.appendingPathComponent("FTLMultilingual.dylib"), runtime.appendingPathComponent("multilingual-native.json"), fixture.game.backupDirectory.appendingPathComponent("receipt.json")]
    let before = try files.map { (digest(try Data(contentsOf: $0)), try FileManager.default.attributesOfItem(atPath: $0.path)[.modificationDate] as? Date) }
    #expect(try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game) == installed)
    for (index, file) in files.enumerated() {
        #expect(digest(try Data(contentsOf: file)) == before[index].0)
        #expect(try FileManager.default.attributesOfItem(atPath: file.path)[.modificationDate] as? Date == before[index].1)
    }
}

@Test func foreignRuntimeIsPreservedAndPreparedPartialRuntimeContinues() throws {
    let fixture = try Fixture(multilingual: true); defer { fixture.clean() }
    let core = InstallerCore(verifyNativeSignature: { _ in })
    let runtime = fixture.game.root.appendingPathComponent("Contents/Resources/VNRevival")
    try FileManager.default.createDirectory(at: runtime, withIntermediateDirectories: false)
    let foreign = runtime.appendingPathComponent("FTLMultilingual.dylib")
    try Data("foreign native mod".utf8).write(to: foreign)
    do {
        _ = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
        Issue.record("Unowned runtime accepted")
    } catch { #expect(error.localizedDescription.contains("Unowned native runtime")) }
    #expect(try Data(contentsOf: foreign) == Data("foreign native mod".utf8))
    #expect(try Data(contentsOf: fixture.game.archive) == fixture.source)
    try FileManager.default.removeItem(at: foreign)
    let installed = try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game)
    let receiptURL = fixture.game.backupDirectory.appendingPathComponent("receipt.json")
    var receipt = try JSONDecoder().decode(InstallReceipt.self, from: Data(contentsOf: receiptURL))
    receipt.state = "prepared"; receipt.previousRuntimeHashes = [:]
    try JSONEncoder().encode(receipt).write(to: receiptURL)
    try FileManager.default.removeItem(at: runtime.appendingPathComponent("multilingual-native.json"))
    #expect(try core.install(payload: fixture.payload, package: fixture.package, into: fixture.game) == installed)
    #expect(try JSONDecoder().decode(InstallReceipt.self, from: Data(contentsOf: receiptURL)).state == "installed")
    #expect(digest(try Data(contentsOf: runtime.appendingPathComponent("multilingual-native.json"))) == receipt.runtimeHashes?["multilingual-native.json"])
}
