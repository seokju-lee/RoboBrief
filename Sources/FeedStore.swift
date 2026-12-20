import Foundation
import SwiftUI
import Combine

@MainActor
final class FeedStore: ObservableObject {
    @Published private(set) var papers: [Paper] = []
    @Published private(set) var researchFilter = ResearchFilter.load()
    @Published private(set) var updatedAt: String = ""
    @Published private(set) var saved: Set<String> = []
    @Published private(set) var isLoading = false
    @Published var error: String?
    @Published private(set) var loadedURL = ""
    private let cacheURL: URL
    init() {
        let dir = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first!
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        cacheURL = dir.appendingPathComponent("robobrief-feed.json")
        saved = Set(UserDefaults.standard.stringArray(forKey: "savedPapers") ?? [])
        loadedURL = UserDefaults.standard.string(forKey: "cachedFeedURL") ?? ""
        if let data = try? Data(contentsOf: cacheURL), let feed = try? JSONDecoder().decode(Feed.self, from: data) { apply(feed) }
    }
    private func apply(_ feed: Feed) {
        papers = feed.papers.sorted { $0.id > $1.id }
        updatedAt = feed.updatedAt ?? ""
    }
    var ready: [Paper] { papers.filter(\.ready) }
    var pendingCount: Int { papers.filter { !$0.ready }.count }
    var bookmarked: [Paper] { papers.filter { saved.contains($0.id) } }
    func updateFilter(_ edit: (inout ResearchFilter) -> Void) {
        var next = researchFilter
        edit(&next)
        researchFilter = next
        next.save()
    }
    func toggle(_ paper: Paper) {
        if saved.contains(paper.id) { saved.remove(paper.id) } else { saved.insert(paper.id) }
        UserDefaults.standard.set(Array(saved), forKey: "savedPapers")
    }
    func refresh(_ address: String) async {
        guard !isLoading else { return }
        guard let url = FeedAddress.https(address.trimmingCharacters(in: .whitespacesAndNewlines)) else { error = "설정에서 HTTPS 피드 주소를 입력해 주세요."; return }
        isLoading = true; error = nil
        defer { isLoading = false }
        do {
            var req = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 30)
            req.setValue("application/json", forHTTPHeaderField: "Accept")
            let (data, response) = try await URLSession.shared.data(for: req)
            guard let response = response as? HTTPURLResponse, response.statusCode == 200 else { throw URLError(.badServerResponse) }
            let feed = try JSONDecoder().decode(Feed.self, from: data)
            guard feed.schemaVersion == 1 else { throw URLError(.cannotDecodeContentData) }
            try data.write(to: cacheURL, options: .atomic)
            loadedURL = address
            UserDefaults.standard.set(address, forKey: "cachedFeedURL")
            withAnimation(.smooth(duration: 0.35)) { apply(feed) }
        } catch {
            self.error = "피드 갱신 실패. 기존 캐시는 유지됩니다.\n\(error.localizedDescription)"
        }
    }
}
