import Foundation
import Vision
import AppKit

// Usage: ocr <image> [lang,lang]  -> prints recognized lines top to bottom
let args = CommandLine.arguments
guard args.count >= 2, let image = NSImage(contentsOfFile: args[1]),
      let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    FileHandle.standardError.write("cannot load image\n".data(using: .utf8)!)
    exit(1)
}
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = true
if args.count >= 3 { request.recognitionLanguages = args[2].split(separator: ",").map(String.init) }
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
try handler.perform([request])
for observation in request.results ?? [] {
    if let top = observation.topCandidates(1).first { print(top.string) }
}
