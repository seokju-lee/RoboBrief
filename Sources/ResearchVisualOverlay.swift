import SwiftUI
import AVFoundation
import PDFKit
import UIKit

/// Render the researcher's source in the visual area only. Narration, subtitles and
/// title remain in the original MP4; no third-party footage is copied to Pages.
struct ResearchVisualOverlay: View {
    let paper: Paper
    let elapsed: Double
    let length: Double
    let running: Bool
    let availableSize: CGSize
    @State private var source: AVPlayer?
    @State private var observation: NSKeyValueObservation?
    @State private var sourceReady = false
    @State private var crops: [String: UIImage] = [:]
    @State private var lastSegment = -1
    @State private var seekingSource = false
    @State private var wantsRunning = false
    private var originalURL: URL? {
        guard paper.media?.kind == "direct" else { return nil }
        return FeedAddress.https(paper.media?.url)
    }
    private var segments: [Segment] { paper.analysis?.segments ?? [] }
    private var starts: [Double] {
        if let actual = paper.analysis?.sceneStarts, actual.count == segments.count,
           actual.allSatisfy({ $0.isFinite && $0 >= 0 }), actual == actual.sorted() {
            return actual
        }
        // Legacy MP4s have no time map. Estimate from the same narration lengths.
        let weights = segments.map { Double(max(1, $0.narration.filter { $0.isLetter || $0.isNumber }.count)) }
        let total = max(1, weights.reduce(0, +))
        var prefix = 0.0
        return weights.map { weight in
            let start = prefix / total * length
            prefix += weight
            return start
        }
    }
    private var sceneIndex: Int { starts.lastIndex(where: { $0 <= elapsed }) ?? 0 }
    private var scene: Segment? { segments.indices.contains(sceneIndex) ? segments[sceneIndex] : nil }
    private var sourceStart: Int? {
        guard paper.analysis?.videoAnalyzed == true, let t = scene?.videoStart, t >= 0 else { return nil }
        return t
    }
    private var newMovie: Bool { paper.analysis?.videoPath?.hasSuffix("-v7.mp4") == true || paper.analysis?.videoPath?.hasSuffix("-v8.mp4") == true }
    private var researchCut: Bool { !newMovie || scene?.visualPreference == "research" }
    private var showOriginal: Bool {
        guard researchCut else { return false }
        // If timestamps are unavailable, show an explicitly labelled reference
        // clip only on the first selected research cut, not over every animation.
        if !newMovie || sourceStart != nil { return true }
        if segments.contains(where: { $0.visualPreference == "research" && $0.videoStart >= 0 }) { return false }
        return sceneIndex == segments.firstIndex(where: { $0.visualPreference == "research" })
    }
    private var figure: FigureReference? {
        guard researchCut else { return nil }
        let refs = paper.analysis?.figures ?? []
        let evidence = scene?.evidence ?? ""
        if let exact = refs.first(where: { ref in
            let normalized = evidence.replacingOccurrences(of: "Fig.", with: "Figure", options: .caseInsensitive)
            let pattern = "(?i)\\b" + NSRegularExpression.escapedPattern(for: ref.label) + "\\b"
            return crops[ref.label] != nil && normalized.range(of: pattern, options: .regularExpression) != nil
        }) { return exact }
        if newMovie { return nil }
        let available = refs.filter { crops[$0.label] != nil }
        guard !available.isEmpty else { return nil }
        return available[sceneIndex % available.count]
    }
    var body: some View {
        // All v5/v6/v7 exports use a 540 x 960 canvas and a central research panel.
        let scale = min(availableSize.width / 540, availableSize.height / 960)
        let hasSource = showOriginal && sourceReady && source != nil
        let f = figure
        ZStack {
            if hasSource || f != nil {
                VStack(spacing: 5 * scale) {
                    ZStack {
                        Color(red: 0.047, green: 0.071, blue: 0.122)
                        if hasSource, let source {
                            MovieSurface(player: source)
                        } else if let f, let image = crops[f.label] {
                            Image(uiImage: image).resizable().scaledToFit()
                                .padding(5 * scale).background(.white, in: RoundedRectangle(cornerRadius: 4 * scale))
                        }
                    }
                    .frame(width: 500 * scale, height: 425 * scale)
                    .clipped()
                    Text(hasSource ? (sourceStart == nil ? "프로젝트 원본 참고 영상 · 해설과 별도 장면" : "프로젝트 원본 영상 · 해설 시간에 맞춰 재생") : "논문 원본 참고 \(f?.label ?? "Figure") · arXiv:\(paper.id)")
                        .font(.system(size: max(9, 16 * scale), weight: .medium))
                        .foregroundStyle(.white.opacity(0.82)).lineLimit(2).multilineTextAlignment(.center)
                        .frame(width: 500 * scale, height: 45 * scale)
                }
                .frame(width: 540 * scale, height: 500 * scale)
                .background(Color(red: 0.047, green: 0.071, blue: 0.122))
                .position(x: availableSize.width / 2, y: (availableSize.height - 960 * scale) / 2 + 510 * scale)
            }
        }
        .frame(width: availableSize.width, height: availableSize.height)
        .allowsHitTesting(false)
        .task(id: paper.pdfURL) { await loadFigures() }
        .onAppear { loadSource() }
        .onChange(of: originalURL) { _, _ in loadSource() }
        .onChange(of: elapsed) { _, _ in sync() }
        .onChange(of: running) { _, _ in sync() }
        .onChange(of: length) { _, _ in sync() }
        .onDisappear { stopSource() }
    }
    private func loadSource() {
        stopSource()
        guard let originalURL else { return }
        let p = AVPlayer(url: originalURL)
        p.isMuted = true; p.actionAtItemEnd = .pause
        source = p
        observation = p.currentItem?.observe(\.status, options: [.initial, .new]) { item, _ in
            Task { @MainActor in
                guard source?.currentItem === item else { return }
                sourceReady = item.status == .readyToPlay
                if sourceReady { sync(force: true) }
            }
        }
    }
    private func stopSource() {
        observation?.invalidate(); observation = nil
        source?.pause(); source = nil; sourceReady = false
        lastSegment = -1; seekingSource = false
    }
    private func sync(force: Bool = false) {
        guard sourceReady, let p = source else { return }
        wantsRunning = running && showOriginal
        if !wantsRunning { p.pause() }
        guard showOriginal else { return }
        guard !seekingSource, length > 0 else { return }
        let d = p.currentItem?.duration.seconds ?? 0
        let start = starts.indices.contains(sceneIndex) ? starts[sceneIndex] : 0
        var wanted = sourceStart.map { Double($0) + max(0,elapsed-start) } ?? elapsed
        if d.isFinite && d > 0.2 {
            wanted = wanted.truncatingRemainder(dividingBy: max(0.2,d-0.1))
        }
        let actual = p.currentTime().seconds
        if force || sceneIndex != lastSegment || !actual.isFinite || abs(actual-wanted) > 0.9 {
            lastSegment = sceneIndex; seekingSource = true
            p.seek(to: CMTime(seconds: max(0,wanted), preferredTimescale: 600),
                   toleranceBefore: CMTime(seconds: 0.15, preferredTimescale: 600),
                   toleranceAfter: CMTime(seconds: 0.15, preferredTimescale: 600)) { _ in
                Task { @MainActor in
                    guard source === p else { return }
                    seekingSource = false
                    if wantsRunning { p.play() } else { p.pause() }
                }
            }
        } else if wantsRunning && p.rate == 0 { p.play() }
    }
    @MainActor private func loadFigures() async {
        crops = [:]
        let refs = paper.analysis?.figures ?? []
        guard !refs.isEmpty, let url = FeedAddress.https(paper.pdfURL) else { return }
        do {
            var req = URLRequest(url:url,cachePolicy:.returnCacheDataElseLoad,timeoutInterval:25)
            req.setValue("application/pdf",forHTTPHeaderField:"Accept")
            let (data,response) = try await URLSession.shared.data(for:req)
            guard !Task.isCancelled, data.count <= 30_000_000,
                  let http = response as? HTTPURLResponse, http.statusCode == 200,
                  let doc = PDFDocument(data:data) else { return }
            var images: [String:UIImage] = [:]
            for ref in refs.prefix(20) {
                guard !Task.isCancelled, ref.page >= 0, ref.page < doc.pageCount,
                      ref.x >= 0, ref.y >= 0, ref.width > 0, ref.height > 0,
                      ref.width * ref.height <= 0.55, ref.x + ref.width <= 1.01, ref.y + ref.height <= 1.01,
                      let page = doc.page(at:ref.page) else { continue }
                let bounds = page.bounds(for:.cropBox)
                guard bounds.width > 0, bounds.height > 0 else { continue }
                let ratio = 1600 / max(bounds.width,bounds.height)
                let thumb = page.thumbnail(of:CGSize(width:bounds.width*ratio,height:bounds.height*ratio),for:.cropBox)
                guard let cg = thumb.cgImage else { continue }
                let w=Double(cg.width),h=Double(cg.height)
                let rect=CGRect(x:ref.x*w,y:ref.y*h,width:ref.width*w,height:ref.height*h).integral.intersection(CGRect(x:0,y:0,width:w,height:h))
                if rect.width > 15, rect.height > 15, let image=cg.cropping(to:rect) {
                    images[ref.label]=UIImage(cgImage:image)
                }
                await Task.yield()
            }
            if !Task.isCancelled { crops=images }
        } catch { /* retain embedded video as fallback */ }
    }
}
