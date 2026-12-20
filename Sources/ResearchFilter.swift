import Foundation

struct ResearchFilter: Codable, Equatable {
    var keywords: [String] = []
    var mode: MatchMode = .any
    var enabled = false
    var videoOnly = false
    enum MatchMode: String, Codable, CaseIterable { case any, all }
    var isActive: Bool { videoOnly || (enabled && !keywords.isEmpty) }
    static func normalize(_ text: String) -> String {
        text.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: Locale(identifier: "en_US_POSIX"))
            .replacingOccurrences(of: "[\\s\\-–—_]+", with: " ", options: .regularExpression)
            .trimmingCharacters(in: .whitespacesAndNewlines)
    }
    mutating func add(_ text: String) {
        for piece in text.components(separatedBy: CharacterSet(charactersIn: ",;\n")) {
            let item = piece.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !Self.normalize(item).isEmpty, !keywords.contains(where: { Self.normalize($0) == Self.normalize(item) }) else { continue }
            keywords.append(item)
        }
        if !keywords.isEmpty { enabled = true }
    }
    func matches(_ paper: Paper) -> Bool {
        if videoOnly && paper.media == nil { return false }
        guard enabled, !keywords.isEmpty else { return true }
        let text = paper.searchText
        func contains(_ term: String) -> Bool {
            let key = Self.normalize(term)
            guard !key.isEmpty else { return true }
            // ASCII terms match whole tokens; Korean and other scripts can match within a phrase.
            if key.unicodeScalars.allSatisfy({ $0.isASCII }) {
                let pattern = "(?<![A-Za-z0-9])" + NSRegularExpression.escapedPattern(for: key) + "(?![A-Za-z0-9])"
                return text.range(of: pattern, options: .regularExpression) != nil
            }
            return text.contains(key)
        }
        return mode == .all ? keywords.allSatisfy(contains) : keywords.contains(where: contains)
    }
    static func load() -> Self {
        guard let data = UserDefaults.standard.data(forKey: "researchFilterV2"), let value = try? JSONDecoder().decode(Self.self, from: data) else { return Self() }
        return value
    }
    func save() { if let data = try? JSONEncoder().encode(self) { UserDefaults.standard.set(data, forKey: "researchFilterV2") } }
}
