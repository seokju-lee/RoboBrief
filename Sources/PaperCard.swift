import SwiftUI
import AVKit
import AVFoundation
import Combine
import UIKit

final class MovieView: UIView {
    override class var layerClass: AnyClass { AVPlayerLayer.self }
    var movieLayer: AVPlayerLayer { layer as! AVPlayerLayer }
}
struct MovieSurface: UIViewRepresentable {
    let player: AVPlayer
    func makeUIView(context: Context) -> MovieView {
        let view = MovieView(); view.backgroundColor = .black
        view.movieLayer.videoGravity = .resizeAspect
        view.movieLayer.player = player
        return view
    }
    func updateUIView(_ view: MovieView, context: Context) { view.movieLayer.player = player }
    static func dismantleUIView(_ view: MovieView, coordinator: ()) { view.movieLayer.player = nil }
}

struct PaperCard: View {
    let paper: Paper
    let active: Bool
    let feedAddress: String
    @ObservedObject var store: FeedStore
    @AppStorage("autoNarration") private var autoplay = true
    @Environment(\.scenePhase) private var scenePhase
    @State private var player: AVPlayer?
    @State private var paused = false
    @State private var playbackRunning = false
    @State private var playbackObservation: NSKeyValueObservation?
    @State private var showDetails = false
    @State private var failed = false
    @State private var itemObservation: NSKeyValueObservation?
    @State private var muted = false
    @State private var observer: Any?
    @State private var elapsed: Double = 0
    @State private var length: Double = 0
    @State private var dragging = false
    @State private var seeking = false
    @State private var resumeAfterDrag = false
    private var address: URL? { FeedAddress.movie(feed: feedAddress, path: paper.analysis?.videoPath) }
    var body: some View {
        GeometryReader { geo in
            VStack(spacing: 0) {
            ZStack {
                Color.black
                if let player, active {
                    MovieSurface(player: player)
                        .contentShape(Rectangle())
                        .onTapGesture { toggle() }
                    ResearchVisualOverlay(paper:paper, elapsed:elapsed, length:length,
                        running:playbackRunning && !paused && !dragging && !seeking && !showDetails,
                        availableSize:CGSize(width:geo.size.width,height:max(0,geo.size.height-48)))
                    if paused {
                        Button { toggle() } label: {
                            Image(systemName: "play.fill").font(.system(size: 31, weight: .semibold)).foregroundStyle(.white)
                                .frame(width: 76,height: 76).background(.black.opacity(0.48),in: Circle())
                        }.buttonStyle(.plain).accessibilityLabel("영상 재생")
                    }
                } else if failed || address == nil {
                    VStack(spacing: 12) {
                        Image(systemName: "film").font(.system(size: 38,weight:.light))
                        Text(address == nil ? "영상 제작 대기" : "영상 연결 실패")
                        if failed { Button("다시 연결") { activate() }.buttonStyle(.borderedProminent) }
                    }.foregroundStyle(.white)
                } else { ProgressView().tint(.white) }
                VStack {
                    HStack {
                        Spacer()
                        Button { muted.toggle(); player?.isMuted = muted } label: {
                            Image(systemName: muted ? "speaker.slash.fill" : "speaker.wave.2.fill")
                                .font(.system(size: 15,weight:.semibold)).frame(width:40,height:40)
                                .background(.black.opacity(0.55),in:Circle())
                        }.buttonStyle(.plain).accessibilityLabel(muted ? "음소거 해제" : "음소거")
                    }
                    Spacer()
                    HStack(alignment: .bottom) {
                        Spacer()
                        VStack(spacing: 15) {
                            Button { store.toggle(paper) } label: {
                                Image(systemName: store.saved.contains(paper.id) ? "bookmark.fill" : "bookmark")
                                    .font(.system(size:19,weight:.semibold)).frame(width:42,height:42)
                                    .background(.black.opacity(0.55),in:Circle())
                            }.buttonStyle(.plain).sensoryFeedback(.selection,trigger:store.saved.contains(paper.id))
                             .accessibilityLabel("논문 저장")
                            Button { player?.pause(); paused = true; showDetails = true } label: {
                                Image(systemName: "ellipsis").font(.system(size:19,weight:.semibold)).frame(width:42,height:42)
                                    .background(.black.opacity(0.55),in:Circle())
                            }.buttonStyle(.plain).accessibilityLabel("논문 정보 및 원본 영상")
                        }.padding(.bottom,max(86,geo.size.height*0.12))
                    }
                }.padding(10).foregroundStyle(.white)
            }
            .frame(width:geo.size.width,height:max(0,geo.size.height-48))
            .clipped()
            timeline
                .frame(height:48)
                .background(.black)
            }
            .frame(width:geo.size.width,height:geo.size.height)
            .background(.black)
        }
        .onAppear { if active { activate() } }
        .onChange(of:active) { _,value in if value { activate() } else { deactivate() } }
        .onChange(of:address) { _,_ in if active { activate() } }
        .onChange(of:scenePhase) { _,phase in if phase == .active && active && !showDetails { activate() } else { deactivate() } }
        .onReceive(NotificationCenter.default.publisher(for:.AVPlayerItemDidPlayToEndTime)) { note in
            guard active, let player, let item=note.object as? AVPlayerItem, item === player.currentItem, !showDetails else { return }
            guard !dragging && !seeking else { return }
            elapsed=0; player.seek(to:.zero); if !paused { player.play() }
        }
        .onReceive(NotificationCenter.default.publisher(for:.AVPlayerItemFailedToPlayToEndTime)) { note in
            guard let item=note.object as? AVPlayerItem, item === player?.currentItem else { return }
            deactivate(); failed=true
        }
        .onDisappear { deactivate() }
        .sheet(isPresented:$showDetails,onDismiss:{ if active && scenePhase == .active { paused=false; player?.play() } }) {
            NavigationStack { PaperDetails(paper:paper,store:store) }.presentationDetents([.large]).presentationDragIndicator(.visible)
        }
    }
    private func activate() {
        guard active, scenePhase == .active, !showDetails, let address else { return }
        deactivate(); failed=false
        let p=AVPlayer(url:address);p.isMuted=muted;player=p;paused = !autoplay
        itemObservation = p.currentItem?.observe(\.status, options: [.initial,.new]) { item,_ in
            if item.status == .failed { Task { @MainActor in
                guard self.player?.currentItem === item else { return }
                self.deactivate(); self.failed=true
            } }
        }
        playbackObservation = p.observe(\.timeControlStatus, options: [.initial,.new]) { player,_ in
            Task { @MainActor in
                guard self.player === player else { return }
                self.playbackRunning = player.timeControlStatus == .playing
            }
        }
        observer = p.addPeriodicTimeObserver(forInterval: CMTime(seconds: 0.15, preferredTimescale: 600), queue: .main) { time in
            Task { @MainActor in
                guard self.player === p else { return }
                let d = p.currentItem?.duration.seconds ?? 0
                if d.isFinite && d > 0 { self.length = d }
                let e = time.seconds
                if !self.dragging && !self.seeking && e.isFinite { self.elapsed = min(max(0,e),self.length) }
            }
        }
        try? AVAudioSession.sharedInstance().setCategory(.playback,mode:.moviePlayback)
        try? AVAudioSession.sharedInstance().setActive(true)
        if autoplay { p.play() }
    }
    private func deactivate() {
        if let observer, let player { player.removeTimeObserver(observer) }
        playbackObservation?.invalidate(); playbackObservation=nil; playbackRunning=false
        observer=nil; itemObservation?.invalidate(); itemObservation=nil
        player?.pause(); player=nil; paused=true
        dragging=false; seeking=false; elapsed=0; length=0; resumeAfterDrag=false
    }
    private var timeline: some View {
        HStack(spacing: 9) {
            Text(clock(elapsed)).font(.caption2.monospacedDigit())
            Slider(value: Binding(get: { min(max(0,elapsed),max(length,0.01)) }, set: { elapsed=$0 }),
                   in: 0...max(length,0.01), onEditingChanged: scrub)
                .tint(.white)
                .disabled(length <= 0 || player == nil || seeking)
                .accessibilityLabel("재생 위치")
                .accessibilityValue("\(clock(elapsed)) / \(clock(length))")
            Text(clock(length)).font(.caption2.monospacedDigit())
        }
        .foregroundStyle(.white.opacity(0.9))
        .padding(.horizontal,16)
    }
    private func clock(_ seconds: Double) -> String {
        let n = Int(max(0,seconds.isFinite ? seconds : 0))
        return String(format:"%d:%02d",n/60,n%60)
    }
    private func scrub(_ editing: Bool) {
        guard let p=player, length > 0 else { return }
        if editing {
            resumeAfterDrag = !paused
            dragging=true; p.pause()
        } else {
            let resume = resumeAfterDrag
            dragging=false; seeking=true
            let target = CMTime(seconds: min(max(0,elapsed),max(0,length-0.05)), preferredTimescale:600)
            p.seek(to:target,toleranceBefore:.zero,toleranceAfter:.zero) { finished in
                Task { @MainActor in
                    guard self.player === p else { return }
                    self.seeking=false
                    if finished && resume && self.active && self.scenePhase == .active && !self.showDetails { p.play(); self.paused=false }
                    else { p.pause(); self.paused=true }
                }
            }
        }
    }
    private func toggle() {
        guard let player, !dragging, !seeking else { return }
        if paused { player.play();paused=false } else { player.pause();paused=true }
    }
}
