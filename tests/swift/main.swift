import Foundation
func sample(_ title: String, media: Bool = false) -> Paper {
    Paper(id: "2612.00000", version: "1", title: title, abstract: "reinforcement learning for humanoid robots", authors: "Sample", announced: "", categories: ["cs.RO"], announceType: "new", arxivURL: "", pdfURL: "", projectURL: nil, media: media ? PaperMedia(kind: "direct", url: "https://example.com/demo.mp4", youtubeID: nil, sourceURL: nil) : nil, analysis: nil, status: "pending")
}
let p = sample("Whole-body control")
var f = ResearchFilter()
assert(f.matches(p))
f.add("HUMANOID, Whole Body, humanoid; 로봇")
assert(f.keywords.count == 3 && f.enabled)
assert(f.matches(p))
f.mode = .all
assert(!f.matches(p))
f.keywords.removeLast()
assert(f.matches(p))
f.videoOnly = true
assert(!f.matches(p))
assert(f.matches(sample("Whole body control", media: true)))
f.enabled = false
assert(!f.matches(p))
f.videoOnly = false
assert(f.matches(p))
f.add("RL")
f.keywords = ["RL"]
assert(!f.matches(sample("world model")))
let saved = try JSONEncoder().encode(f)
let decoded = try JSONDecoder().decode(ResearchFilter.self, from: saved)
assert(decoded == f)
print("ResearchFilter: 10 assertions passed")
