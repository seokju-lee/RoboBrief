import AVFoundation
import SwiftUI
import Combine

@MainActor
final class Narration: NSObject, ObservableObject, AVSpeechSynthesizerDelegate {
    @Published private(set) var index = 0
    @Published private(set) var playing = false
    @Published private(set) var completed = false
    @Published private(set) var fraction: Double = 0
    @Published private(set) var caption = ""
    @Published private(set) var generatedVoice = false
    private let synth = AVSpeechSynthesizer()
    private var segments: [Segment] = []
    private var currentUtterance: ObjectIdentifier?
    private var speechRate: Float = 0.52
    private var audioURL: URL?
    private var remote: AVAudioPlayer?
    private var loading: Task<Void, Never>?
    private var clock: Task<Void, Never>?
    private var generation = UUID()
    private var localOffset = 0
    override init() { super.init(); synth.delegate = self }

    func configure(_ newSegments: [Segment], rate: Float, audioURL: URL? = nil) {
        stop(); segments = newSegments; speechRate = min(max(rate, 0.35), 0.58)
        self.audioURL = audioURL; remote = nil; generatedVoice = false
        index = 0; fraction = 0; completed = false; updateCaption()
    }
    private var weights: [Double] { segments.map { Double(max(1,$0.narration.count)) + 4 } }
    private var totalWeight: Double { max(1,weights.reduce(0,+)) }
    private func startFraction(_ pos: Int) -> Double { weights.prefix(pos).reduce(0,+)/totalWeight }
    private func updateCaption() {
        guard segments.indices.contains(index) else { caption = ""; return }
        let words = segments[index].narration.split(whereSeparator: { $0.isWhitespace }).map(String.init)
        if words.isEmpty { caption = segments[index].narration; return }
        var chunks: [String] = []; var current = ""
        for word in words {
            if !current.isEmpty && (current.count + word.count > 25 || current.hasSuffix(".") || current.hasSuffix("?")) { chunks.append(current); current = "" }
            current += (current.isEmpty ? "" : " ") + word
        }
        if !current.isEmpty { chunks.append(current) }
        caption = chunks[min(chunks.count-1,Int(max(0,min(0.999,fraction))*Double(chunks.count)))]
    }
    private func activateAudio() {
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .default, options: [.duckOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
    }
    func toggle() {
        if playing { pause() }
        else if let remote, !completed { activateAudio(); playing = remote.play(); tick() }
        else if synth.isPaused { playing = synth.continueSpeaking() }
        else { start(at: completed ? 0 : index) }
    }
    func start(at position: Int = 0) {
        guard segments.indices.contains(position) else { return }
        cancelPlayback(); index = position; fraction = 0; completed = false; playing = true; updateCaption(); activateAudio()
        if let remote { playRemote(remote, position: position); return }
        if let url = audioURL {
            let token = generation
            loading = Task { @MainActor [weak self] in
                guard let self else { return }
                do {
                    var request = URLRequest(url: url, timeoutInterval: 15)
                    request.cachePolicy = .returnCacheDataElseLoad
                    let (data, response) = try await URLSession.shared.data(for: request)
                    guard let h = response as? HTTPURLResponse, h.statusCode == 200, data.count < 8_000_000 else { throw URLError(.badServerResponse) }
                    let p = try AVAudioPlayer(data: data)
                    guard !Task.isCancelled, self.generation == token else { return }
                    self.remote = p; self.playRemote(p,position: position)
                } catch {
                    guard !Task.isCancelled, self.generation == token else { return }
                    self.generatedVoice = false; self.speak()
                }
            }
        } else { generatedVoice = false; speak() }
    }
    private func playRemote(_ p: AVAudioPlayer, position: Int) {
        generatedVoice = true; p.currentTime = p.duration * startFraction(position)
        p.enableRate = true; p.rate = min(1.25,max(0.85,speechRate/0.52)); p.prepareToPlay()
        if p.play() { playing = true; tick() } else { remote = nil; generatedVoice = false; speak() }
    }
    private func tick() {
        clock?.cancel()
        clock = Task { @MainActor [weak self] in
            while !Task.isCancelled {
                guard let self, let p = self.remote, self.playing else { return }
                let t = max(0,min(1,p.currentTime/max(0.01,p.duration)))
                if !p.isPlaying { self.index = max(0,self.segments.count-1); self.fraction = 1; self.finish(); return }
                let w = self.weights; let total = self.totalWeight
                var offset: Double = 0
                for (i, weight) in w.enumerated() {
                    if t*total < offset+weight || i == w.count-1 {
                        self.index = i; self.fraction = max(0,min(1,(t*total-offset)/weight)); break
                    }
                    offset += weight
                }
                self.updateCaption()
                try? await Task.sleep(nanoseconds: 100_000_000)
            }
        }
    }
    private func speak() {
        guard segments.indices.contains(index) else { finish(); return }
        localOffset = 0; fraction = 0; updateCaption()
        let u = AVSpeechUtterance(string: segments[index].narration)
        let voices = AVSpeechSynthesisVoice.speechVoices().filter { $0.language.hasPrefix("ko") }
        u.voice = voices.sorted { $0.quality.rawValue > $1.quality.rawValue }.first ?? AVSpeechSynthesisVoice(language: "ko-KR")
        u.rate = min(0.58,speechRate + (index == 0 ? 0.02 : 0))
        u.pitchMultiplier = index == 0 ? 1.12 : (index.isMultiple(of: 2) ? 1.05 : 1.00)
        u.postUtteranceDelay = 0.12
        currentUtterance = ObjectIdentifier(u); synth.speak(u)
    }
    func pause() {
        if let remote { remote.pause(); playing = false; clock?.cancel() }
        else if synth.pauseSpeaking(at: .immediate) { playing = false }
        else { cancelPlayback(); playing = false }
    }
    private func cancelPlayback() {
        generation = UUID(); loading?.cancel(); loading = nil; clock?.cancel(); clock = nil
        remote?.pause(); currentUtterance = nil; synth.stopSpeaking(at: .immediate)
    }
    func stop() { cancelPlayback(); playing = false; try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation) }
    private func finish() { currentUtterance = nil; playing = false; completed = true; fraction = 1; try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation) }
    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, willSpeakRangeOfSpeechString characterRange: NSRange, utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance); let pos = characterRange.location; let count = (utterance.speechString as NSString).length
        Task { @MainActor [weak self] in
            guard let self, self.currentUtterance == id else { return }
            self.fraction = Double(pos)/Double(max(count,1)); self.updateCaption()
        }
    }
    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        Task { @MainActor [weak self] in
            guard let self, self.currentUtterance == id else { return }
            if self.index+1 < self.segments.count { self.index += 1; self.speak() } else { self.finish() }
        }
    }
    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        Task { @MainActor [weak self] in
            guard let self, self.currentUtterance == id else { return }; self.playing = false; self.currentUtterance = nil
        }
    }
}
