import AVFoundation
import SwiftUI
import Combine

@MainActor
final class Narration: NSObject, ObservableObject, AVSpeechSynthesizerDelegate {
    @Published private(set) var index = 0
    @Published private(set) var playing = false
    @Published private(set) var completed = false
    private let synth = AVSpeechSynthesizer()
    private var segments: [Segment] = []
    private var currentUtterance: ObjectIdentifier?
    private var speechRate: Float = 0.49
    override init() { super.init(); synth.delegate = self }
    func configure(_ newSegments: [Segment], rate: Float) {
        stop(); segments = newSegments; speechRate = min(max(rate, 0.35), 0.58); index = 0; completed = false
    }
    func toggle() {
        if playing { pause() } else if synth.isPaused { playing = synth.continueSpeaking() } else { start(at: completed ? 0 : index) }
    }
    func start(at position: Int = 0) {
        guard segments.indices.contains(position) else { return }
        currentUtterance = nil; synth.stopSpeaking(at: .immediate)
        index = position; completed = false; playing = true
        // Default voice remains on-device; no remote TTS service or audio files.
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? AVAudioSession.sharedInstance().setActive(true)
        speak()
    }
    private func speak() {
        guard segments.indices.contains(index) else { playing = false; return }
        let u = AVSpeechUtterance(string: segments[index].narration)
        u.voice = AVSpeechSynthesisVoice(language: "ko-KR")
        u.rate = speechRate
        currentUtterance = ObjectIdentifier(u); synth.speak(u)
    }
    func pause() { if synth.pauseSpeaking(at: .immediate) { playing = false } }
    func stop() {
        currentUtterance = nil; synth.stopSpeaking(at: .immediate); playing = false
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }
    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        Task { @MainActor [weak self] in
            guard let self, self.currentUtterance == id else { return }
            if self.index+1 < self.segments.count {
                self.index += 1; self.speak()
            } else {
                self.currentUtterance = nil; self.playing = false; self.completed = true
                try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
            }
        }
    }
    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        let id = ObjectIdentifier(utterance)
        Task { @MainActor [weak self] in
            guard let self, self.currentUtterance == id else { return }; self.playing = false; self.currentUtterance = nil
        }
    }
}
