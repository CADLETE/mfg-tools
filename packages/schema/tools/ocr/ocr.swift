// Offline OCR for capability tables that a site publishes as pictures. Uses Apple's Vision framework (macOS), nothing to install.
// usage: ocr <image> [<image> ...]  ->  for each image prints "@@@ <path>" then the recognised lines in reading order
// Lines whose boxes share a row are joined with " | " so a table row stays one line, like the "ROW: a | b" text of HTML tables.
import Foundation
import Vision
import AppKit

func recognise(_ path: String) -> [String] {
    guard let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { return [] }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = true
    let handler = VNImageRequestHandler(cgImage: cg, options: [:])
    do { try handler.perform([req]) } catch { return [] }
    let obs = (req.results ?? []).compactMap { o -> (String, CGRect)? in
        guard let t = o.topCandidates(1).first else { return nil }
        return (t.string, o.boundingBox)
    }
    // group into rows by vertical centre (Vision's origin is bottom-left), then sort each row left to right
    let sorted = obs.sorted { ($0.1.midY) > ($1.1.midY) }
    var rows: [[(String, CGRect)]] = []
    for o in sorted {
        if var last = rows.last, let ref = last.first, abs(ref.1.midY - o.1.midY) < max(ref.1.height, o.1.height) * 0.6 {
            last.append(o); rows[rows.count - 1] = last
        } else { rows.append([o]) }
    }
    return rows.map { $0.sorted { $0.1.minX < $1.1.minX }.map { $0.0 }.joined(separator: " | ") }
}

for p in CommandLine.arguments.dropFirst() {
    print("@@@ \(p)")
    for line in recognise(p) { print(line) }
}
