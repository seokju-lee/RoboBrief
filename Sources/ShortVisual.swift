import SwiftUI
import PDFKit
import UIKit

struct ShortVisual: View {
    let paper: Paper
    let segment: Segment?
    let index: Int
    let playing: Bool
    let active: Bool
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var document: PDFDocument?
    @State private var image: UIImage?
    @State private var label = ""
    @State private var zoom = false
    private var refs: [FigureReference] { paper.analysis?.figures ?? [] }
    private var selected: FigureReference? {
        if let evidence = segment?.evidence {
            if let match = refs.first(where: { evidence.localizedCaseInsensitiveContains($0.label) || evidence.localizedCaseInsensitiveContains($0.label.replacingOccurrences(of: "Figure", with: "Fig.")) }) { return match }
        }
        return refs.isEmpty ? nil : refs[index % refs.count]
    }
    var body: some View {
        ZStack {
            LinearGradient(colors:[Color(red:0.035,green:0.07,blue:0.15),Color(red:0.12,green:0.23,blue:0.39)],startPoint:.topLeading,endPoint:.bottomTrailing)
            if let image {
                VStack(spacing: 7) {
                    HStack {
                        Label(label, systemImage:"doc.viewfinder").font(.caption2.weight(.semibold))
                        Spacer()
                        Text("arXiv 원문").font(.caption2)
                    }.foregroundStyle(.white.opacity(0.8))
                    Image(uiImage:image).resizable().scaledToFit()
                        .padding(5).background(.white,in:RoundedRectangle(cornerRadius:12))
                        .scaleEffect(zoom && !reduceMotion ? 1.035 : 1)
                        .frame(maxHeight:.infinity)
                }.padding(14).transition(.opacity)
            } else {
                concept
            }
        }
        .clipped()
        .task(id: "\(paper.id)-\(index)-\(active)") {
            guard active else { return }
            if document == nil, let url = FeedAddress.https(paper.pdfURL) {
                do {
                    let request = URLRequest(url:url,cachePolicy:.returnCacheDataElseLoad,timeoutInterval:20)
                    let (data,response) = try await URLSession.shared.data(for:request)
                    guard !Task.isCancelled, let h = response as? HTTPURLResponse,h.statusCode == 200,data.count <= 30_000_000 else { return }
                    document = PDFDocument(data:data)
                } catch { return }
            }
            guard !Task.isCancelled else { return }
            render()
        }
        .onChange(of: playing, initial:true) { _, on in
            zoom = false
            if on && !reduceMotion { withAnimation(.easeInOut(duration:6).repeatForever(autoreverses:true)) { zoom = true } }
        }
    }
    private func render() {
        guard let document, document.pageCount > 0 else { return }
        let ref = selected
        let pageIndex = min(max(0,ref?.page ?? min(index,3)),document.pageCount-1)
        guard let page = document.page(at:pageIndex) else { return }
        let bounds = page.bounds(for:.cropBox)
        guard bounds.width>0,bounds.height>0 else { return }
        let full = page.thumbnail(of:CGSize(width:1000,height:1000*bounds.height/bounds.width),for:.cropBox)
        var output = full
        if let ref, let cg = full.cgImage {
            let w=CGFloat(cg.width),h=CGFloat(cg.height)
            let rect=CGRect(x:CGFloat(ref.x)*w,y:CGFloat(ref.y)*h,width:CGFloat(ref.width)*w,height:CGFloat(ref.height)*h).integral.intersection(CGRect(x:0,y:0,width:w,height:h))
            if rect.width>10,rect.height>10,let cropped=cg.cropping(to:rect) { output=UIImage(cgImage:cropped) }
        }
        label = ref.map { "\($0.label) 주변 · p.\(pageIndex+1)" } ?? "논문 원문 · p.\(pageIndex+1)"
        withAnimation(reduceMotion ? nil : .easeInOut(duration:0.25)) { image = output }
    }
    private var concept: some View {
        let steps = Array((segment?.visualSteps ?? []).filter{ !$0.isEmpty }.prefix(3))
        return TimelineView(.animation(minimumInterval:1.0/20,paused:!playing || reduceMotion)) { context in
            let time=context.date.timeIntervalSinceReferenceDate
            VStack(spacing:12) {
                HStack { Label("개념 시각화",systemImage:"sparkles"); Spacer(); Text("실험 영상 아님") }.font(.caption2.weight(.medium)).foregroundStyle(.white.opacity(0.7))
                Spacer(minLength:0)
                if steps.count >= 2 {
                    HStack(spacing:5) {
                        ForEach(steps.indices,id:\.self) { i in
                            if i>0 { Image(systemName:"arrow.right").font(.caption.bold()).foregroundStyle(.cyan) }
                            VStack(spacing:8) {
                                Image(systemName:["sensor.tag.radiowaves.forward","cpu","gearshape.2"][i]).font(.system(size:25,weight:.medium))
                                Text(steps[i]).font(.caption.weight(.semibold)).lineLimit(3).multilineTextAlignment(.center)
                            }.frame(maxWidth:.infinity).padding(.vertical,14).padding(.horizontal,4)
                            .background(.white.opacity(0.10+0.08*(sin(time*2-Double(i))+1)),in:RoundedRectangle(cornerRadius:12)).foregroundStyle(.white)
                        }
                    }
                } else {
                    Image(systemName:"point.3.connected.trianglepath.dotted").font(.system(size:58,weight:.light)).foregroundStyle(.cyan).rotationEffect(.degrees(reduceMotion ? 0 : sin(time)*8))
                }
                Text(segment?.caption ?? segment?.heading ?? "핵심 연구").font(.title3.bold()).multilineTextAlignment(.center).foregroundStyle(.white).lineLimit(2)
                Spacer(minLength:0)
            }.padding(16)
        }
    }
}
