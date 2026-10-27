// Capture the verified native FTL window at its nominal 1280x720 viewport.
// ScreenCaptureKit chooses nominal resolution at capture time. No saved frame
// is resized or retouched; only the calibrated native titlebar is excluded.
import Foundation
import ScreenCaptureKit
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers
import AppKit

@main struct Capture {
    @MainActor
    static func main() async throws {
        _ = NSApplication.shared
        guard CommandLine.arguments.count == 3,
              let pid = Int32(CommandLine.arguments[1]) else { exit(2) }
        let destination = URL(fileURLWithPath: CommandLine.arguments[2])
        guard !FileManager.default.fileExists(atPath: destination.path) else { exit(3) }
        let available = try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
        let windows = available.windows.filter {
            $0.owningApplication?.processID == pid && $0.windowLayer == 0
                && $0.frame.width >= 640 && $0.frame.height >= 360
        }
        guard windows.count == 1, let window = windows.first,
              window.frame.width == 1280, window.frame.height == 748,
              window.title == "FTL: Faster Than Light" else { exit(4) }
        let filter = SCContentFilter(desktopIndependentWindow: window)
        let configuration = SCStreamConfiguration()
        configuration.width = 1280
        configuration.height = 748
        configuration.captureResolution = .nominal
        configuration.showsCursor = false
        configuration.ignoreShadowsSingleWindow = true
        configuration.scalesToFit = false
        let image = try await SCScreenshotManager.captureImage(contentFilter: filter, configuration: configuration)
        guard image.width == 1280, image.height == 748,
              let frame = image.cropping(to: CGRect(x: 0, y: 28, width: 1280, height: 720)),
              let output = CGImageDestinationCreateWithURL(destination as CFURL, UTType.png.identifier as CFString, 1, nil) else { exit(5) }
        CGImageDestinationAddImage(output, frame, nil)
        guard CGImageDestinationFinalize(output) else { exit(6) }
        let metadata: [String: Any] = [
            "pid": pid, "windowId": window.windowID,
            "windowLogicalWidth": window.frame.width, "windowLogicalHeight": window.frame.height,
            "captureResolution": "ScreenCaptureKit nominal", "width": frame.width, "height": frame.height,
            "clientRectInNominalWindow": [0, 28, 1280, 720], "savedFrameResized": false,
            "captureMethod": "Exact-PID independent-window screenshot; native titlebar excluded losslessly",
        ]
        let encoded = try JSONSerialization.data(withJSONObject: metadata, options: [.prettyPrinted, .sortedKeys])
        try encoded.write(to: URL(fileURLWithPath: destination.path + ".json"), options: .withoutOverwriting)
        print(String(decoding: encoded, as: UTF8.self))
    }
}
