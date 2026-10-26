// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "FTLTranslationInstaller",
    platforms: [.macOS(.v14)],
    products: [.executable(name: "FTLTranslationInstaller", targets: ["FTLTranslationInstaller"])],
    targets: [
        .executableTarget(name: "FTLTranslationInstaller", resources: [.copy("Resources/ModPayload"), .copy("Resources/PackageConfig.json")]),
        .testTarget(name: "FTLTranslationInstallerTests", dependencies: ["FTLTranslationInstaller"]),
    ]
)
