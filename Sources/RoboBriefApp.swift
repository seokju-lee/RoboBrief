import SwiftUI

@main
struct RoboBriefApp: App {
    @StateObject private var store = FeedStore()
    var body: some Scene { WindowGroup { RootView(store: store).tint(.blue) } }
}

struct RootView: View {
    @ObservedObject var store: FeedStore
    @AppStorage("feedURL") private var feedURL = FeedAddress.initial
    @Environment(\.scenePhase) private var scenePhase
    @State private var tab = 0
    var body: some View {
        TabView(selection: $tab) {
            Tab("오늘", systemImage: "play.rectangle", value: 0) {
                NavigationStack {
                    HomeView(store: store, feedAddress: store.loadedURL.isEmpty ? feedURL : store.loadedURL, visible: tab == 0)
                }
            }
            Tab("탐색", systemImage: "magnifyingglass", value: 1) {
                NavigationStack { PaperList(store: store, bookmarksOnly: false) }
            }
            Tab("보관함", systemImage: "bookmark", value: 2) {
                NavigationStack { PaperList(store: store, bookmarksOnly: true) }
            }
            Tab("설정", systemImage: "gearshape", value: 3) {
                NavigationStack { SettingsView(store: store) }
            }
        }
        .task { await store.refresh(feedURL) }
        .onChange(of: scenePhase) { _, phase in if phase == .active { Task { await store.refresh(feedURL) } } }
        .alert("피드 갱신", isPresented: Binding(get: { store.error != nil }, set: { if !$0 { store.error = nil } })) {
            Button("확인", role: .cancel) { store.error = nil }
        } message: { Text(store.error ?? "") }
    }
}

struct HomeView: View {
    @ObservedObject var store: FeedStore
    let feedAddress: String
    let visible: Bool
    @State private var selection: String?
    @State private var showFilters = false
    private var items: [Paper] { store.ready.filter { $0.analysis?.videoPath != nil && store.researchFilter.matches($0) } }
    var body: some View {
        VStack(spacing: 0) {
            if items.isEmpty {
                ContentUnavailableView {
                    Label(store.isLoading ? "논문을 가져오는 중" : "브리핑이 없습니다", systemImage: "doc.text.magnifyingglass")
                } description: {
                    Text(store.isLoading ? "" : "완성 영상 제작이 끝나면 표시됩니다. 필터와 일일 제작 로그를 확인하세요.")
                } actions: {
                    if store.isLoading { ProgressView() }
                    else { Button("갱신") { Task { await store.refresh(feedAddress) } }.buttonStyle(.bordered); Button("전체 영상 보기") { store.updateFilter { $0.enabled = false; $0.videoOnly = false } }.buttonStyle(.bordered) }
                }
            } else {
                ScrollView(.vertical) {
                    LazyVStack(spacing: 0) {
                        ForEach(items) { paper in
                            PaperCard(paper: paper, active: visible && !showFilters && selection == paper.id, feedAddress: feedAddress, store: store)
                                .containerRelativeFrame([.horizontal,.vertical]).id(paper.id)
                        }
                    }.scrollTargetLayout()
                }
                .scrollTargetBehavior(.paging)
                .scrollPosition(id: $selection)
                .scrollIndicators(.hidden)
                .sensoryFeedback(.selection, trigger: selection)
                .onChange(of: items.map(\.id), initial: true) { _, ids in
                    if selection == nil || !ids.contains(selection!) { selection = ids.first }
                }
                .onChange(of: store.researchFilter) { _, _ in selection = items.first?.id }
                .refreshable { await store.refresh(feedAddress) }
            }
        }
        .sheet(isPresented: $showFilters) { NavigationStack { ResearchFilterView(store: store) }.presentationDetents([.large]).presentationDragIndicator(.visible) }
        .navigationTitle("RoboBrief").navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarLeading) {
                Button { showFilters = true } label: { Image(systemName: "slider.horizontal.3").foregroundStyle(store.researchFilter.isActive ? Color.blue : Color.primary) }.accessibilityLabel("내 필터")
            }
            ToolbarItem(placement: .topBarTrailing) {
                Button { Task { await store.refresh(feedAddress) } } label: {
                    if store.isLoading { ProgressView() } else { Image(systemName: "arrow.clockwise") }
                }.disabled(store.isLoading).accessibilityLabel("새 논문 갱신")
            }
        }
    }
}

struct PaperList: View {
    @ObservedObject var store: FeedStore
    let bookmarksOnly: Bool
    @State private var query = ""
    private var items: [Paper] {
        let source = bookmarksOnly ? store.bookmarked : store.papers
        let trimmed = ResearchFilter.normalize(query)
        return trimmed.isEmpty ? source : source.filter { $0.searchText.contains(trimmed) }
    }
    var body: some View {
        List {
            if items.isEmpty {
                ContentUnavailableView(bookmarksOnly ? "저장한 논문 없음" : "검색 결과 없음", systemImage: bookmarksOnly ? "bookmark" : "magnifyingglass", description: Text("논문을 저장하거나 다른 검색어를 입력하세요."))
                    .listRowBackground(Color.clear)
            }
            ForEach(items) { paper in
                NavigationLink { PaperDetails(paper: paper, store: store) } label: {
                    VStack(alignment: .leading, spacing: 6) {
                        HStack(spacing: 5) {
                            Text(paper.id).font(.caption.monospacedDigit())
                            if paper.media != nil { Image(systemName: "play.rectangle.fill").foregroundStyle(.blue) }
                            Spacer()
                            Text(paper.analysis?.videoPath != nil ? "영상 재생" : (paper.ready ? "영상 제작 대기" : "분석 대기")).font(.caption2)
                        }.foregroundStyle(.secondary)
                        Text(paper.displayTitle).font(.headline).lineLimit(2)
                        Text(paper.analysis?.summary ?? paper.abstract).font(.subheadline).foregroundStyle(.secondary).lineLimit(2)
                    }.padding(.vertical, 4)
                }
            }
        }.listStyle(.insetGrouped)
            .navigationTitle(bookmarksOnly ? "보관함" : "논문 탐색")
            .searchable(text: $query, prompt: "논문, 저자, 연구 분야 검색")
    }
}

struct PaperDetails: View {
    let paper: Paper
    @ObservedObject var store: FeedStore
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        List {
            Section {
                Text(paper.displayTitle).font(.title2.bold())
                if paper.analysis != nil { Text(paper.title).font(.subheadline).foregroundStyle(.secondary) }
                if !paper.authors.isEmpty { Text(paper.authors).font(.caption).foregroundStyle(.secondary) }
                if let a = paper.analysis { Text(a.tags.joined(separator: " · ")).font(.caption).foregroundStyle(.blue) }
                if let a = paper.analysis {
                    Text(a.summary)
                    if a.videoPath != nil {
                        NavigationLink { PaperCard(paper:paper,active:true,feedAddress:store.loadedURL.isEmpty ? FeedAddress.initial : store.loadedURL,store:store).navigationTitle("숏폼").navigationBarTitleDisplayMode(.inline) } label: { Label("완성 영상 재생", systemImage:"play.rectangle.fill") }
                    } else { Text("한국어 AI 음성 및 영상 제작 대기").font(.caption).foregroundStyle(.secondary) }
                }
            }
            if let a = paper.analysis {
                Section("한계 및 검증 범위") { Text(a.limitations) }
                Section("AI 분석 안내") { Text("해설과 영상 타임스탬프는 AI가 생성하며 오류가 있을 수 있습니다. 실제 근거는 원문과 원본 영상에서 확인하세요.").font(.footnote).foregroundStyle(.secondary) }
            }
            Section("원문 및 프로젝트") {
                link("arXiv 논문", paper.arxivURL, "doc.text")
                link("PDF 원문", paper.pdfURL, "doc.richtext")
                link("프로젝트 페이지", paper.projectURL, "globe")
                if let clips = paper.mediaClips, !clips.isEmpty {
                    ForEach(Array(clips.enumerated()), id: \.offset) { index, clip in
                        link("원본 영상 \(index+1)" + ((clip.label?.isEmpty == false) ? " · " + String((clip.label ?? "").prefix(60)) : ""), clip.url, "play.rectangle")
                    }
                } else { link("원본 영상", paper.media?.url, "play.rectangle") }
                link("Figure 라이선스", paper.analysis?.figureLicense, "doc.text")
            }
            Section("영문 초록") { Text(paper.abstract).font(.subheadline).textSelection(.enabled) }
        }
        .navigationTitle("논문 정보").navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .topBarTrailing) { Button { store.toggle(paper) } label: { Image(systemName: store.saved.contains(paper.id) ? "bookmark.fill" : "bookmark") }.accessibilityLabel("저장") } }
    }
    @ViewBuilder private func link(_ name: String, _ address: String?, _ symbol: String) -> some View {
        if let url = FeedAddress.https(address) { Link(destination:url) { Label(name,systemImage:symbol) } }
    }
}

struct SettingsView: View {
    @ObservedObject var store: FeedStore
    @AppStorage("feedURL") private var feedURL = FeedAddress.initial
    @AppStorage("autoNarration") private var autoNarration = true
    var body: some View {
        Form {
            Section("피드") {
                TextField("https://계정.github.io/저장소/feed.json",text:$feedURL,axis:.vertical)
                    .textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL)
                Button { Task { await store.refresh(feedURL) } } label: {
                    HStack { Label("연결 및 새로고침",systemImage:"arrow.clockwise"); Spacer(); if store.isLoading { ProgressView() } }
                }.disabled(store.isLoading)
                LabeledContent("수집된 논문",value:"\(store.papers.count)편")
                LabeledContent("완성 영상",value:"\(store.ready.filter { $0.analysis?.videoPath != nil }.count)편")
                LabeledContent("분석 대기",value:"\(store.pendingCount)편")
                if !store.updatedAt.isEmpty { Text("서버 업데이트: \(store.updatedAt)").font(.caption).foregroundStyle(.secondary) }
            }
            Section("개인화") {
                NavigationLink { ResearchFilterView(store: store) } label: { Label("내 논문 필터", systemImage: "slider.horizontal.3") }
            }
            Section("재생") {
                Toggle("숏폼 자동 재생",isOn:$autoNarration)
                Text("한국어 AI 음성이 포함된 완성 영상만 재생합니다. 기기 낭독 음성은 사용하지 않습니다.").font(.footnote).foregroundStyle(.secondary)
            }
            Section("운영") {
                LabeledContent("출처",value:"arXiv cs.RO")
                LabeledContent("분석",value:"Gemini Free Tier")
                LabeledContent("앱 버전",value:"0.6.0")
                Text("Gemini API 키는 GitHub Actions Secrets에만 저장합니다. 앱이나 공개 피드에는 키가 포함되지 않습니다.").font(.footnote).foregroundStyle(.secondary)
            }
        }.navigationTitle("설정")
    }
}
