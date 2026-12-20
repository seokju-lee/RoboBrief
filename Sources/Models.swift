import Foundation

struct Feed: Codable {
    let schemaVersion: Int
    let updatedAt: String?
    let papers: [Paper]
}
struct Paper: Codable, Identifiable, Hashable {
    let id: String
    let version: String
    let title: String
    let abstract: String
    let authors: String
    let announced: String
    let categories: [String]
    let announceType: String
    let arxivURL: String
    let pdfURL: String
    let projectURL: String?
    let media: PaperMedia?
    let mediaClips: [PaperMedia]?
    let analysis: Analysis?
    let status: String
    var displayTitle: String { if let name = analysis?.titleKO, !name.isEmpty { return name }; return title }
    var ready: Bool { status == "ready" && analysis != nil }
    var tags: [String] { analysis?.tags ?? categories }
    var searchText: String {
        var parts = [title, displayTitle, authors, abstract]
        parts.append(contentsOf: tags)
        parts.append(contentsOf: categories)
        if let analysis {
            parts.append(analysis.summary)
            parts.append(analysis.limitations)
            for segment in analysis.segments { parts.append(segment.heading); parts.append(segment.narration) }
        }
        return ResearchFilter.normalize(parts.joined(separator: " "))
    }

}
struct PaperMedia: Codable, Hashable {
    let kind: String
    let url: String
    let youtubeID: String?
    let sourceURL: String?
    let label: String?
}
struct Analysis: Codable, Hashable {
    let titleKO: String
    let summary: String
    let tags: [String]
    let segments: [Segment]
    let limitations: String
    let basis: String
    let videoAnalyzed: Bool
    let shortsVersion: Int?
    let figures: [FigureReference]?
    let audioPath: String?
    let videoPath: String?
    let sceneStarts: [Double]?
    let researchTimeline: [ResearchCut]?
    let figureLicense: String?
}
struct Segment: Codable, Hashable {
    let heading: String
    let narration: String
    let evidence: String
    let videoStart: Int
    let caption: String?
    let visualSteps: [String]?
    let visualPreference: String?
}

struct ResearchCut: Codable, Hashable {
    let start: Double
    let end: Double
    let sourceStart: Double
    let url: String
    let label: String?
}

struct FigureReference: Codable, Hashable {
    let page: Int
    let x: Double
    let y: Double
    let width: Double
    let height: Double
    let label: String
}

enum FeedAddress {
    static func movie(feed: String, path: String?) -> URL? {
        guard let base = https(feed), let path,
              path.range(of: "^videos/[0-9]{4}\\.[0-9]{4,5}-v(?:[456789]|10)\\.mp4$", options: .regularExpression) != nil else { return nil }
        return base.deletingLastPathComponent().appendingPathComponent(path)
    }
    static func audio(feed: String, path: String?) -> URL? {
        guard let base = https(feed), let path,
              path.range(of: "^audio/[0-9]{4}\\.[0-9]{4,5}\\.m4a$", options: .regularExpression) != nil else { return nil }
        return base.deletingLastPathComponent().appendingPathComponent(path)
    }
    static var initial: String { Bundle.main.object(forInfoDictionaryKey: "DefaultFeedURL") as? String ?? "" }
    static func https(_ string: String?) -> URL? {
        guard let string, let u = URL(string: string), u.scheme == "https", u.host != nil, u.user == nil, u.password == nil else { return nil }
        return u
    }
    static func videoPage(feed: String, id: String, start: Int = 0) -> URL? {
        guard let feed = https(feed), id.range(of: "^[A-Za-z0-9_-]{11}$", options: .regularExpression) != nil else { return nil }
        let page = feed.deletingLastPathComponent().appendingPathComponent("player.html")
        var c = URLComponents(url: page, resolvingAgainstBaseURL: false)
        c?.queryItems = [URLQueryItem(name: "v", value: id), URLQueryItem(name: "t", value: String(max(0, start)))]
        return c?.url
    }
    static func original(_ media: PaperMedia, start: Int? = nil) -> URL? {
        guard let url = https(media.url) else { return nil }
        guard media.kind == "youtube", let start, start >= 0 else { return url }
        var c = URLComponents(url: url, resolvingAgainstBaseURL: false)
        let items = (c?.queryItems ?? []).filter { $0.name != "t" }
        c?.queryItems = items + [URLQueryItem(name: "t", value: "\(start)s")]
        return c?.url
    }
}
