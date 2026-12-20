import SwiftUI
import AVKit

struct PaperCard: View {
    let paper: Paper
    let active: Bool
    let feedAddress: String
    @ObservedObject var store: FeedStore
    @AppStorage("autoNarration") private var autoNarration = true
    @AppStorage("speechRate") private var speechRate = 0.49
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @StateObject private var narrator = Narration()
    @State private var player: AVPlayer?
    @State private var showYouTube = true
    @State private var originalStart = 0
    @State private var showDetails = false
    private var analysis: Analysis? { paper.analysis }
    private var segments: [Segment] { analysis?.segments ?? [] }
    private var segment: Segment? { segments.indices.contains(narrator.index) ? segments[narrator.index] : nil }
    private var youtube: Bool { paper.media?.kind == "youtube" }
    private var direct: Bool { paper.media?.kind == "direct" }

    var body: some View {
        GeometryReader { geo in
            VStack(alignment: .leading, spacing: 12) {
                metadata
                mediaArea(height: max(160, min(geo.size.height * 0.38, 315)))
                if !segments.isEmpty { segmentsBar }
                VStack(alignment: .leading, spacing: 5) {
                    Text(paper.displayTitle).font(.title3.weight(.bold)).lineLimit(2)
                    if paper.analysis != nil { Text(paper.title).font(.caption).foregroundStyle(.secondary).lineLimit(1) }
                }
                explanation
                Spacer(minLength: 0)
                actions
            }
            .padding(.horizontal, 16).padding(.vertical, 10)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }
        .onAppear { if active { activate() } }
        .onChange(of: active) { _, value in if value { activate() } else { deactivate() } }
        .onChange(of: scenePhase) { _, phase in
            if phase != .active { deactivate() }
            else if active { activate(automatic: false) }
        }
        .onChange(of: narrator.index) { _, _ in seekToSegment() }
        .onChange(of: narrator.playing) { _, playing in
            player?.isMuted = playing
            if playing && direct { player?.play() }
            if !playing && direct { player?.pause() }
        }
        .onDisappear { deactivate() }
        .sheet(isPresented: $showDetails, onDismiss: { if active { activate(automatic: false) } }) {
            NavigationStack { PaperDetails(paper: paper, store: store) }
                .presentationDetents([.large]).presentationDragIndicator(.visible)
        }
    }
    private var metadata: some View {
        HStack(spacing: 6) {
            Image(systemName: "doc.text.magnifyingglass").foregroundStyle(.blue)
            Text(paper.id).font(.caption.monospacedDigit().weight(.medium)).foregroundStyle(.secondary)
            Spacer(minLength: 3)
            if let a = analysis {
                Text(a.basis == "PDF" ? "원문 분석" : "초록 분석").font(.caption2.weight(.semibold)).foregroundStyle(.secondary)
            } else { Text("분석 대기").font(.caption2).foregroundStyle(.secondary) }
            if paper.media != nil { Image(systemName: "play.rectangle.fill").foregroundStyle(.blue).font(.caption) }
        }.accessibilityElement(children: .combine)
    }
    @ViewBuilder private func mediaArea(height: CGFloat) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            Group {
                if active && direct, let player {
                    VideoPlayer(player: player)
                        .background(.black)
                        .accessibilityLabel("프로젝트 원본 실험 영상")
                } else if active && youtube && showYouTube,
                          let id = paper.media?.youtubeID,
                          let url = FeedAddress.videoPage(feed: feedAddress, id: id, start: originalStart) {
                    YouTubeOriginal(address: url).id(url)
                } else {
                    MotionPanel(heading: segment?.heading ?? (paper.ready ? "연구 브리핑" : "분석 대기"), index: narrator.index, total: segments.count, isPlaying: narrator.playing)
                }
            }
            .frame(height: height).frame(maxWidth: .infinity)
            .clipShape(RoundedRectangle(cornerRadius: 24))
            HStack(spacing: 6) {
                if let m = paper.media {
                    if let url = FeedAddress.original(m, start: analysis?.videoAnalyzed == true ? segment?.videoStart : nil) {
                        Link(destination: url) {
                            Label(m.kind == "youtube" ? "YouTube 원본" : "Project 원본", systemImage: "arrow.up.right.square").font(.caption2)
                        }
                    }
                    Spacer(minLength: 0)
                    if analysis?.videoAnalyzed == true { Text("AI 영상 분석").font(.caption2).foregroundStyle(.secondary) }
                    else { Text("영상 미분석").font(.caption2).foregroundStyle(.secondary) }
                    if youtube && !showYouTube {
                        Button("영상 보기") { narrator.stop(); originalStart = max(0, segment?.videoStart ?? 0); showYouTube = true }.font(.caption.weight(.medium))
                    }
                } else {
                    Text("공개 영상 미확인 · 논문 기반 브리핑").font(.caption2).foregroundStyle(.secondary)
                    Spacer()
                }
            }.lineLimit(1)
        }
    }
    private var segmentsBar: some View {
        HStack(spacing: 4) {
            ForEach(segments.indices, id: \.self) { i in
                Button {
                    if youtube { showYouTube = false }
                    narrator.start(at: i); seekToSegment()
                } label: {
                    Capsule().fill(i <= narrator.index ? Color.accentColor : Color.secondary.opacity(0.18)).frame(height: 4)
                        .frame(height: 18).contentShape(Rectangle())
                }.buttonStyle(.plain).accessibilityLabel(segments[i].heading)
            }
        }.sensoryFeedback(.selection, trigger: narrator.index)
    }
    private var explanation: some View {
        VStack(alignment: .leading, spacing: 7) {
            if let segment {
                HStack {
                    Text(segment.heading).font(.subheadline.weight(.semibold)).foregroundStyle(Color.accentColor)
                    Spacer()
                    if analysis?.videoAnalyzed == true && segment.videoStart >= 0 {
                        let t = segment.videoStart
                        Button {
                            if youtube { narrator.stop(); originalStart = t; showYouTube = true }
                            else { player?.seek(to: CMTime(seconds: Double(t), preferredTimescale: 600)); player?.play() }
                        } label: {
                            Label(String(format: "%d:%02d", t/60,t%60), systemImage: "clock").font(.caption.monospacedDigit())
                        }.buttonStyle(.plain).foregroundStyle(.secondary)
                    }
                }
                Text(segment.narration).font(.body).lineLimit(4).frame(maxWidth: .infinity, alignment: .leading)
                    .contentTransition(.opacity).id(narrator.index)
                Text(segment.evidence).font(.caption2).foregroundStyle(.secondary).lineLimit(1)
                if youtube { Text("YouTube 영상과 음성 해설은 별도로 재생됩니다.").font(.caption2).foregroundStyle(.secondary).lineLimit(1) }
            } else {
                Text(paper.abstract).font(.subheadline).foregroundStyle(.secondary).lineLimit(5)
            }
        }.animation(reduceMotion ? nil : .smooth(duration: 0.25), value: narrator.index)
        .frame(maxWidth: .infinity, alignment: .leading)
    }
    private var actions: some View {
        GlassEffectContainer(spacing: 10) {
            HStack(spacing: 9) {
                Button {
                    if youtube && showYouTube { showYouTube = false; narrator.start(at: narrator.completed ? 0 : narrator.index) }
                    else { narrator.toggle() }
                    if narrator.playing { seekToSegment() }
                } label: {
                    Label(narrator.playing ? "일시 정지" : "해설 듣기", systemImage: narrator.playing ? "pause.fill" : "play.fill")
                        .font(.subheadline.weight(.semibold)).frame(maxWidth: .infinity).padding(.vertical, 13)
                }.buttonStyle(.plain).foregroundStyle(.primary)
                    .glassEffect(.regular.tint(.blue.opacity(0.23)).interactive(), in: .capsule)
                    .disabled(segments.isEmpty || !active)
                Button { store.toggle(paper) } label: {
                    Image(systemName: store.saved.contains(paper.id) ? "bookmark.fill" : "bookmark")
                        .font(.system(size: 18, weight: .medium)).frame(width: 46,height: 46)
                        .contentTransition(.symbolEffect(.replace))
                }.buttonStyle(.plain).glassEffect(.regular.interactive(), in: .circle)
                    .sensoryFeedback(.selection, trigger: store.saved.contains(paper.id)).accessibilityLabel("논문 저장")
                Button { deactivate(); showDetails = true } label: {
                    Image(systemName: "ellipsis").font(.system(size: 18, weight: .medium)).frame(width: 46,height: 46)
                }.buttonStyle(.plain).glassEffect(.regular.interactive(), in: .circle).accessibilityLabel("논문 상세")
            }
        }
    }
    private func activate(automatic: Bool = true) {
        guard active, scenePhase == .active, !showDetails else { return }
        narrator.configure(segments, rate: Float(speechRate))
        showYouTube = true; originalStart = 0
        if direct, let u = FeedAddress.https(paper.media?.url) {
            player = AVPlayer(url: u); player?.isMuted = false
        }
        if automatic && autoNarration && !youtube && !segments.isEmpty {
            narrator.start(); seekToSegment()
        }
    }
    private func deactivate() { narrator.stop(); player?.pause(); player = nil; showYouTube = false }
    private func seekToSegment() {
        guard direct, analysis?.videoAnalyzed == true, let t = segment?.videoStart, t >= 0, let player else { return }
        player.seek(to: CMTime(seconds: Double(t), preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: CMTime(seconds: 0.5, preferredTimescale: 600))
    }
}
