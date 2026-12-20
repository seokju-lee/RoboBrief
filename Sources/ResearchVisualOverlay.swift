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
    @State private var seekingSource = false
    @State private var wantsRunning = false
    @State private var loadedURL: URL?
    // Only reviewed, finite, time-bounded source inserts are played. No looping.
    private var cut: ResearchCut? {
        let cuts = paper.analysis?.researchTimeline ?? []
        return cuts.first { c in
            c.start.isFinite && c.end.isFinite && c.sourceStart.isFinite && c.sourceStart >= 0 &&
            c.start >= 0 && c.end > c.start && c.end-c.start <= 5.01 &&
            elapsed >= c.start && elapsed < c.end && FeedAddress.https(c.url) != nil
        }
    }
    private var preparedCut: ResearchCut? {
        if let cut { return cut }
        return (paper.analysis?.researchTimeline ?? []).first { c in
            c.start > elapsed && c.start-elapsed <= 3 && c.end > c.start &&
            c.sourceStart.isFinite && c.sourceStart >= 0 && FeedAddress.https(c.url) != nil
        }
    }
    private var originalURL: URL? { FeedAddress.https(preparedCut?.url) }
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
    private var newMovie: Bool {
        ["-v7.mp4", "-v8.mp4", "-v9.mp4", "-v10.mp4", "-v11.mp4"].contains { paper.analysis?.videoPath?.hasSuffix($0) == true }
    }
    private var researchCut: Bool { !newMovie || scene?.visualPreference == "research" }
    private var showOriginal: Bool {
        guard let cut, let p=source, sourceReady, !seekingSource, loadedURL == FeedAddress.https(cut.url) else { return false }
        return abs(p.currentTime().seconds-(cut.sourceStart+max(0,elapsed-cut.start))) < 0.8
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
        let hasSource = showOriginal && source != nil && sourceHasTime
        let f = figure
        ZStack {
            if hasSource || f != nil {
                VStack(spacing: 5 * scale) {
                    ZStack {
                        Color(red: 0.039, green: 0.039, blue: 0.047)
                        if hasSource, let source {
                            MovieSurface(player: source)
                        } else if let f, let image = crops[f.label] {
                            Image(uiImage: image).resizable().scaledToFit()
                                .padding(5 * scale).background(.white, in: RoundedRectangle(cornerRadius: 4 * scale))
                        }
                    }
                    .frame(width: 500 * scale, height: 425 * scale)
                    .clipped()
                    Text(hasSource ? "프로젝트 원본 영상 · 출처: 연구 프로젝트" : "논문 원본 참고 \(f?.label ?? "Figure") · arXiv:\(paper.id)")
                        .font(.system(size: max(9, 16 * scale), weight: .medium))
                        .foregroundStyle(.white.opacity(0.82)).lineLimit(2).multilineTextAlignment(.center)
                        .frame(width: 500 * scale, height: 45 * scale)
                }
                .frame(width: 540 * scale, height: 500 * scale)
                .background(Color(red: 0.039, green: 0.039, blue: 0.047))
                .position(x: availableSize.width / 2, y: (availableSize.height - 960 * scale) / 2 + 510 * scale)
            }
        }
        .frame(width: availableSize.width, height: availableSize.height)
        .allowsHitTesting(false)
        .task(id: paper.pdfURL) { await loadFigures() }
        .onAppear { loadSource() }
        .onChange(of: originalURL) { _, _ in loadSource() }
        .onChange(of: cut) { _, _ in sync() }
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
        source = p; loadedURL = originalURL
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
        loadedURL=nil; seekingSource = false; wantsRunning=false
    }
    private var sourceHasTime: Bool {
        guard let cut, let p = source, let d = p.currentItem?.duration.seconds, d.isFinite, d > 0 else { return false }
        return cut.sourceStart + max(0,elapsed-cut.start) < d-0.08
    }
    private func sync(force: Bool = false) {
        guard sourceReady, let p = source else { return }
        guard let target=preparedCut, loadedURL == FeedAddress.https(target.url), length > 0,
              let d=p.currentItem?.duration.seconds, d.isFinite else { wantsRunning=false; p.pause(); return }
        let wanted = target.sourceStart + max(0,elapsed-target.start)
        guard wanted < d-0.08 else { wantsRunning=false; p.pause(); return }
        wantsRunning = running && cut != nil
        if !wantsRunning { p.pause() }
        guard !seekingSource else { return }
        let actual = p.currentTime().seconds
        if force || !actual.isFinite || abs(actual-wanted) > 0.55 {
            seekingSource = true
            p.pause()
            p.seek(to: CMTime(seconds: wanted, preferredTimescale: 600),
                   toleranceBefore: CMTime(seconds: 0.08, preferredTimescale: 600),
                   toleranceAfter: CMTime(seconds: 0.08, preferredTimescale: 600)) { _ in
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
