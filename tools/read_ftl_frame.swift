// Text/coordinate evidence for guarded navigation, never visual acceptance.
import Foundation
import Vision
import ImageIO

guard (2...3).contains(CommandLine.arguments.count) else { exit(2) }
let source = URL(fileURLWithPath: CommandLine.arguments[1])
guard let imageSource = CGImageSourceCreateWithURL(source as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(imageSource, 0, nil) else { exit(3) }
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.automaticallyDetectsLanguage = CommandLine.arguments.count == 2
if CommandLine.arguments.count == 3 {
    request.recognitionLanguages = CommandLine.arguments[2].components(separatedBy: ",")
}
try VNImageRequestHandler(cgImage: image).perform([request])
let rows = (request.results ?? []).compactMap { observation -> [String: Any]? in
    guard let text = observation.topCandidates(1).first else { return nil }
    let box = observation.boundingBox
    return ["text": text.string, "confidence": text.confidence,
            "clientX": box.midX * Double(image.width),
            "clientY": (1 - box.midY) * Double(image.height),
            "windowX": box.midX * Double(image.width),
            "windowY": 28 + (1 - box.midY) * Double(image.height)]
}
print(String(decoding: try JSONSerialization.data(withJSONObject: rows, options: [.sortedKeys]), as: UTF8.self))
