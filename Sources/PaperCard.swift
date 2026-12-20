import SwiftUI
import AVKit

struct PaperCard: View {
    let paper: Paper
    let active: Bool
    let feedAddress: String
    @ObservedObject var store: FeedStore
    @AppStorage("autoNarration") private var autoNarration = true
    @AppStorage("speechRate") private var speechRate = 0.52
    @AppStorage("expressiveVoice") private var expressiveVoice = true
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @StateObject private var narrator = Narration()
    @State private var player: AVPlayer?
    @State private var showYouTube = false
    @State private var originalStart = 0
    @State private var showDetails = false
    @State private var forceFigure = false
    private var analysis: Analysis? { paper.analysis }
    private var segments: [Segment] { analysis?.segments ?? [] }
    private var segment: Segment? { segments.indices.contains(narrator.index) ? segments[narrator.index] : nil }
    private var youtube: Bool { paper.media?.kind == "youtube" }
    private var direct: Bool { paper.media?.kind == "direct" }
    private var useVideo: Bool {
        direct && !forceFigure && (narrator.index == 0 || (analysis?.videoAnalyzed == true && (segment?.videoStart ?? -1) >= 0))
    }
    private var stage: String {
        if narrator.index == 0 { return "HOOK" }
        if narrator.index == segments.count-1 { return "TAKEAWAY" }
        return ["HOOK", "PROBLEM", "METHOD", "RESULT", "INSIGHT"][min(narrator.index,4)]
    }
    var body: some View {
        VStack(spacing: 10) {
            progress
            ZStack(alignment: .bottomLeading) {
                ShortVisual(paper:paper,segment:segment,index:narrator.index,playing:narrator.playing,active:active && !useVideo && !showYouTube)
                    .padding(.bottom,110)
                if active && useVideo, let player {
                    VideoPlayer(player:player).background(.black)
                } else if active && youtube && showYouTube,
                          let id=paper.media?.youtubeID,
                          let url=FeedAddress.videoPage(feed:feedAddress,id:id,start:originalStart) {
                    YouTubeOriginal(address:url).id(url)
                }
                if !showYouTube {
                    VStack(alignment:.leading,spacing:6) {
                        HStack(spacing:6) {
                            Text(stage).font(.system(.caption2,design:.monospaced).weight(.heavy)).foregroundStyle(.black).padding(.horizontal,8).padding(.vertical,5).background(.cyan,in:Capsule())
                            Text(segment?.heading ?? "연구 브리핑").font(.caption.weight(.semibold)).lineLimit(1)
                            Spacer()
                            if useVideo { Text("원본 영상").font(.caption2.weight(.medium)) }
                        }
                        Text(segment?.caption ?? segment?.heading ?? paper.displayTitle)
                            .font(.system(size:25,weight:.heavy)).lineLimit(2).minimumScaleFactor(0.7)
                            .contentTransition(.opacity).id("headline-\(narrator.index)")
                        Text(narrator.caption.isEmpty ? (segment?.narration ?? "") : narrator.caption)
                            .font(.system(size:17,weight:.semibold)).lineLimit(2).minimumScaleFactor(0.8)
                            .padding(.horizontal,10).padding(.vertical,7)
                            .background(.black.opacity(0.78),in:RoundedRectangle(cornerRadius:9))
                            .contentTransition(.opacity)
                    }
                    .foregroundStyle(.white).padding(14)
                    .frame(maxWidth:.infinity,alignment:.leading)
                    .background(LinearGradient(colors:[.clear,.black.opacity(0.85),.black.opacity(0.98)],startPoint:.top,endPoint:.bottom))
                    .allowsHitTesting(false)
                    .animation(reduceMotion ? nil : .easeInOut(duration:0.18),value:narrator.index)
                }
            }
            .frame(maxWidth:.infinity,maxHeight:.infinity)
            .background(Color(red:0.035,green:0.07,blue:0.15))
            .clipShape(RoundedRectangle(cornerRadius:24))
            .overlay(alignment:.topTrailing) {
                if !showYouTube {
                    Button { narrator.toggle() } label: {
                        Image(systemName:narrator.playing ? "pause.fill" : "play.fill")
                            .font(.system(size:17,weight:.semibold)).foregroundStyle(.white)
                            .frame(width:44,height:44).background(.black.opacity(0.55),in:Circle())
                    }.buttonStyle(.plain).padding(10).accessibilityLabel(narrator.playing ? "일시정지" : "재생")
                }
            }
            VStack(alignment:.leading,spacing:6) {
                HStack(spacing:7) {
                    Text(paper.id).font(.caption2.monospacedDigit())
                    Text("·")
                    Text(narrator.generatedVoice ? "AI 보이스" : (analysis?.audioPath != nil && expressiveVoice ? "AI 음성 준비" : "기기 음성"))
                    Spacer()
                    Text(analysis?.basis == "PDF" ? "원문 분석" : "초록 분석")
                }.font(.caption2).foregroundStyle(.secondary)
                Text(paper.displayTitle).font(.subheadline.weight(.bold)).lineLimit(2)
                if let evidence=segment?.evidence, !evidence.isEmpty {
                    Text(evidence).font(.caption2).foregroundStyle(.secondary).lineLimit(1)
                }
            }.frame(maxWidth:.infinity,alignment:.leading)
            controls
        }
        .padding(.horizontal,12).padding(.vertical,8)
        .frame(maxWidth:.infinity,maxHeight:.infinity)
        .onAppear { if active { activate() } }
        .onChange(of:active) { _,on in if on { activate() } else { deactivate() } }
        .onChange(of:scenePhase) { _,phase in if phase != .active { deactivate() } else if active { activate(automatic:false) } }
        .onChange(of:narrator.index) { _,_ in syncVideo() }
        .onChange(of:narrator.playing) { _,_ in syncVideo(seek:false) }
        .onChange(of:forceFigure) { _,_ in syncVideo() }
        .onDisappear { deactivate() }
        .sheet(isPresented:$showDetails,onDismiss:{ if active { activate(automatic:false) } }) {
            NavigationStack { PaperDetails(paper:paper,store:store) }.presentationDetents([.large]).presentationDragIndicator(.visible)
        }
    }
    private var progress: some View {
        HStack(spacing:4) {
            ForEach(segments.indices,id:\.self) { i in
                Button {
                    showYouTube=false; narrator.start(at:i); syncVideo()
                } label: {
                    GeometryReader { geo in
                        ZStack(alignment:.leading) {
                            Capsule().fill(Color.secondary.opacity(0.16))
                            Capsule().fill(Color.blue).frame(width:geo.size.width*(i<narrator.index ? 1 : (i==narrator.index ? CGFloat(narrator.fraction) : 0)))
                        }
                    }.frame(height:4).frame(height:16).contentShape(Rectangle())
                }.buttonStyle(.plain).accessibilityLabel(segments[i].heading)
            }
        }.sensoryFeedback(.selection,trigger:narrator.index)
    }
    private var controls: some View {
        GlassEffectContainer(spacing:8) {
            HStack(spacing:8) {
                Button {
                    if showYouTube { showYouTube=false; narrator.start(at:narrator.completed ? 0 : narrator.index) }
                    else { narrator.toggle() }
                } label: {
                    Label(showYouTube ? "해설" : (narrator.playing ? "정지" : (narrator.completed ? "다시 보기" : "재생")),systemImage:narrator.playing ? "pause.fill" : "play.fill")
                        .font(.subheadline.weight(.semibold)).frame(maxWidth:.infinity).padding(.vertical,12)
                }.buttonStyle(.plain).glassEffect(.regular.tint(.blue.opacity(0.2)).interactive(),in:.capsule)
                if youtube {
                    Button {
                        if showYouTube { showYouTube=false; narrator.start(at:narrator.index) }
                        else { narrator.stop(); originalStart=max(0,segment?.videoStart ?? 0); showYouTube=true }
                    } label: { Image(systemName:showYouTube ? "captions.bubble" : "play.rectangle").frame(width:43,height:43) }
                        .buttonStyle(.plain).glassEffect(.regular.interactive(),in:.circle).accessibilityLabel("YouTube 원본 전환")
                } else if direct {
                    Button { forceFigure.toggle() } label: { Image(systemName:forceFigure ? "play.rectangle" : "doc.viewfinder").frame(width:43,height:43) }
                        .buttonStyle(.plain).glassEffect(.regular.interactive(),in:.circle).accessibilityLabel("원본 영상 또는 Figure")
                }
                Button { store.toggle(paper) } label: {
                    Image(systemName:store.saved.contains(paper.id) ? "bookmark.fill" : "bookmark").frame(width:43,height:43)
                }.buttonStyle(.plain).glassEffect(.regular.interactive(),in:.circle).sensoryFeedback(.selection,trigger:store.saved.contains(paper.id)).accessibilityLabel("논문 저장")
                Button { deactivate(); showDetails=true } label: { Image(systemName:"ellipsis").frame(width:43,height:43) }
                    .buttonStyle(.plain).glassEffect(.regular.interactive(),in:.circle).accessibilityLabel("논문 상세")
            }.foregroundStyle(.primary)
        }
    }
    private func activate(automatic:Bool=true) {
        guard active,scenePhase == .active,!showDetails else { return }
        narrator.configure(segments,rate:Float(speechRate),audioURL:expressiveVoice ? FeedAddress.audio(feed:feedAddress,path:analysis?.audioPath) : nil)
        showYouTube=false; forceFigure=false; originalStart=0
        if direct,let u=FeedAddress.https(paper.media?.url) { player=AVPlayer(url:u); player?.isMuted=true }
        if automatic && autoNarration && !segments.isEmpty { narrator.start(); syncVideo() }
    }
    private func deactivate() { narrator.stop(); player?.pause(); player=nil; showYouTube=false }
    private func syncVideo(seek:Bool=true) {
        guard let player else { return }
        if !useVideo || !narrator.playing { player.pause(); return }
        player.isMuted=true
        if seek {
            let t=analysis?.videoAnalyzed == true ? max(0,segment?.videoStart ?? 0) : 0
            player.seek(to:CMTime(seconds:Double(t),preferredTimescale:600),toleranceBefore:.zero,toleranceAfter:CMTime(seconds:0.5,preferredTimescale:600))
        }
        player.play()
    }
}
