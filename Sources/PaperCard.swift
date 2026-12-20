import SwiftUI
import AVKit
import AVFoundation
import Combine
import UIKit

private final class MovieView: UIView {
    override class var layerClass: AnyClass { AVPlayerLayer.self }
    var movieLayer: AVPlayerLayer { layer as! AVPlayerLayer }
}
private struct MovieSurface: UIViewRepresentable {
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
    @State private var showDetails = false
    @State private var failed = false
    @State private var itemObservation: NSKeyValueObservation?
    @State private var muted = false
    private var address: URL? { FeedAddress.movie(feed: feedAddress, path: paper.analysis?.videoPath) }
    var body: some View {
        GeometryReader { geo in
            ZStack {
                Color.black
                if let player, active {
                    MovieSurface(player: player)
                        .contentShape(Rectangle())
                        .onTapGesture { toggle() }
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
            .frame(width:geo.size.width,height:geo.size.height)
            .clipped()
        }
        .onAppear { if active { activate() } }
        .onChange(of:active) { _,value in if value { activate() } else { deactivate() } }
        .onChange(of:address) { _,_ in if active { activate() } }
        .onChange(of:scenePhase) { _,phase in if phase == .active && active && !showDetails { activate() } else { deactivate() } }
        .onReceive(NotificationCenter.default.publisher(for:.AVPlayerItemDidPlayToEndTime)) { note in
            guard active, let player, let item=note.object as? AVPlayerItem, item === player.currentItem, !showDetails else { return }
            player.seek(to:.zero); if !paused { player.play() }
        }
        .onReceive(NotificationCenter.default.publisher(for:.AVPlayerItemFailedToPlayToEndTime)) { note in
            guard let item=note.object as? AVPlayerItem, item === player?.currentItem else { return }
            player?.pause(); player=nil; failed=true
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
                self.player?.pause(); self.player=nil; self.failed=true
            } }
        }
        try? AVAudioSession.sharedInstance().setCategory(.playback,mode:.moviePlayback)
        try? AVAudioSession.sharedInstance().setActive(true)
        if autoplay { p.play() }
    }
    private func deactivate() { itemObservation?.invalidate(); itemObservation=nil;player?.pause();player=nil;paused=true }
    private func toggle() {
        guard let player else { return }
        if paused { player.play();paused=false } else { player.pause();paused=true }
    }
}
