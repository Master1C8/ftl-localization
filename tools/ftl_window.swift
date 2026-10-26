import CoreGraphics
import Foundation

guard CommandLine.arguments.count == 2, let target = Int(CommandLine.arguments[1]),
      let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] else { exit(2) }
let matches = windows.filter {
    ($0[kCGWindowOwnerPID as String] as? Int) == target && ($0[kCGWindowLayer as String] as? Int) == 0
}.compactMap { row -> [String: Any]? in
    guard let id = row[kCGWindowNumber as String], let bounds = row[kCGWindowBounds as String] as? [String: Any],
          let width = bounds["Width"] as? Double, let height = bounds["Height"] as? Double,
          width >= 640, height >= 360 else { return nil }
    return ["windowId": id, "bounds": bounds, "pid": target, "title": row[kCGWindowName as String] ?? ""]
}
guard matches.count == 1 else { print("{\"state\":\"window-not-ready\"}"); exit(3) }
print(String(decoding: try JSONSerialization.data(withJSONObject: matches[0], options: [.sortedKeys]), as: UTF8.self))
