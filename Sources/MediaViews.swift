import SwiftUI
import AVKit
import WebKit

struct YouTubeOriginal: UIViewRepresentable {
    let address: URL
    func makeUIView(context: Context) -> WKWebView {
        let c = WKWebViewConfiguration()
        c.allowsInlineMediaPlayback = true
        c.mediaTypesRequiringUserActionForPlayback = .all
        let w = WKWebView(frame: .zero, configuration: c)
        w.isOpaque = false; w.backgroundColor = .black; w.scrollView.isScrollEnabled = false
        w.load(URLRequest(url: address)); return w
    }
    func updateUIView(_ w: WKWebView, context: Context) {
        if w.url != address && !w.isLoading { w.load(URLRequest(url: address)) }
    }
    static func dismantleUIView(_ uiView: WKWebView, coordinator: ()) {
        uiView.stopLoading(); uiView.loadHTMLString("", baseURL: nil)
    }
}

struct MotionPanel: View {
    let heading: String
    let index: Int
    let total: Int
    let isPlaying: Bool
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 26).fill(Color(uiColor: .secondarySystemGroupedBackground))
            Circle().fill(.cyan.opacity(0.12)).frame(width: 150).blur(radius: 28).offset(x: 90, y: -50)
            Circle().fill(.blue.opacity(0.16)).frame(width: 180).blur(radius: 40).offset(x: -95, y: 55)
            VStack(spacing: 17) {
                Image(systemName: "waveform.path")
                    .font(.system(size: 45, weight: .light)).foregroundStyle(.blue)
                    .symbolEffect(.variableColor.iterative.reversing, options: .repeating, isActive: isPlaying && !reduceMotion)
                Text(heading).font(.title2.weight(.semibold)).multilineTextAlignment(.center).contentTransition(.opacity).id(heading)
                Text("\(min(index+1,max(total,1))) / \(max(total,1))  ·  연구 해설").font(.caption.monospacedDigit()).foregroundStyle(.secondary)
            }.padding(20)
        }
        .clipped()
    }
}
