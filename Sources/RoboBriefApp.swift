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
    private var items: [Paper] { store.ready.filter { store.researchFilter.matches($0) } }
    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 8) {
                Button {
                    store.updateFilter { $0.enabled = false; $0.videoOnly = false }
                } label: {
                    Text("전체").font(.subheadline.weight(.semibold)).padding(.horizontal, 14).padding(.vertical, 9)
                        .foregroundStyle(store.researchFilter.isActive ? Color.primary : Color.white)
                        .background(store.researchFilter.isActive ? Color(uiColor: .secondarySystemGroupedBackground) : Color.accentColor, in: Capsule())
                }.buttonStyle(.plain)
                Button { showFilters = true } label: {
                    Label(store.researchFilter.isActive ? "필터 적용 중" : "내 필터", systemImage: "slider.horizontal.3")
                        .font(.subheadline.weight(.medium)).padding(.horizontal, 13).padding(.vertical, 9)
                        .foregroundStyle(store.researchFilter.isActive ? Color.accentColor : Color.primary)
                        .background(Color(uiColor: .secondarySystemGroupedBackground), in: Capsule())
                }.buttonStyle(.plain)
                Spacer(minLength: 0)
                Text("\(items.count)편").font(.caption.monospacedDigit()).foregroundStyle(.secondary)
            }.padding(.horizontal,16).padding(.vertical,8)
            if store.researchFilter.enabled && !store.researchFilter.keywords.isEmpty {
                ScrollView(.horizontal) {
                    HStack(spacing: 6) {
                        ForEach(store.researchFilter.keywords, id: \.self) { keyword in
                            Text(keyword).font(.caption.weight(.medium)).padding(.horizontal,10).padding(.vertical,5)
                                .background(Color.accentColor.opacity(0.09), in: Capsule()).foregroundStyle(Color.accentColor)
                        }
                    }.padding(.horizontal,16)
                }.scrollIndicators(.hidden).padding(.bottom,4)
            }
            HStack {
                Text("arXiv Robotics").font(.caption.weight(.medium))
                Spacer()
                if store.pendingCount > 0 { Text("분석 대기 \(store.pendingCount)편").font(.caption) }
            }.foregroundStyle(.secondary).padding(.horizontal,18).padding(.bottom,4)
            if items.isEmpty {
                ContentUnavailableView {
                    Label(store.isLoading ? "논문을 가져오는 중" : "브리핑이 없습니다", systemImage: "doc.text.magnifyingglass")
                } description: {
                    Text(store.isLoading ? "" : "피드 설정과 일일 분석 실행 여부를 확인하거나 다른 필터를 선택하세요.")
                } actions: {
                    if store.isLoading { ProgressView() }
                    else { Button("갱신") { Task { await store.refresh(feedAddress) } }.buttonStyle(.bordered) }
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
                Text("cs.RO").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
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
                            Text(paper.ready ? "해설 제공" : "분석 대기").font(.caption2)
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
    @StateObject private var narrator = Narration()
    @AppStorage("speechRate") private var speechRate = 0.52
    var body: some View {
        List {
            Section {
                Text(paper.displayTitle).font(.title2.bold())
                if paper.analysis != nil { Text(paper.title).font(.subheadline).foregroundStyle(.secondary) }
                if !paper.authors.isEmpty { Text(paper.authors).font(.caption).foregroundStyle(.secondary) }
                if let a = paper.analysis { Text(a.tags.joined(separator: " · ")).font(.caption).foregroundStyle(.blue) }
                if let a = paper.analysis {
                    Text(a.summary)
                    Button {
                        if narrator.playing { narrator.pause() } else { narrator.toggle() }
                    } label: { Label(narrator.playing ? "해설 일시 정지" : "전체 해설 듣기", systemImage: narrator.playing ? "pause.fill" : "play.fill") }
                }
            }
            if let a = paper.analysis {
                Section(a.basis == "PDF" ? "논문 원문 기반 해설" : "초록 기반 해설 — 본문 미확인") {
                    ForEach(Array(a.segments.enumerated()), id: \.offset) { i,s in
                        VStack(alignment:.leading,spacing:8) {
                            Text(s.heading).font(.headline)
                            Text(s.narration).font(.body)
                            Text(s.evidence).font(.caption).foregroundStyle(.secondary)
                            if a.videoAnalyzed, s.videoStart >= 0, let media = paper.media, let url = FeedAddress.original(media, start:s.videoStart) {
                                Link(destination:url) { Label(String(format:"원본 영상 %d:%02d",s.videoStart/60,s.videoStart%60),systemImage:"play.rectangle") }.font(.caption)
                            }
                        }.padding(.vertical,4)
                    }
                }
                Section("한계 및 검증 범위") { Text(a.limitations) }
                Section("AI 분석 안내") { Text("해설과 영상 타임스탬프는 AI가 생성하며 오류가 있을 수 있습니다. 실제 근거는 원문과 원본 영상에서 확인하세요.").font(.footnote).foregroundStyle(.secondary) }
            }
            Section("원문 및 프로젝트") {
                link("arXiv 논문", paper.arxivURL, "doc.text")
                link("PDF 원문", paper.pdfURL, "doc.richtext")
                link("프로젝트 페이지", paper.projectURL, "globe")
                link("원본 영상", paper.media?.url, "play.rectangle")
            }
            Section("영문 초록") { Text(paper.abstract).font(.subheadline).textSelection(.enabled) }
        }
        .navigationTitle("논문 정보").navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .topBarTrailing) { Button { store.toggle(paper) } label: { Image(systemName: store.saved.contains(paper.id) ? "bookmark.fill" : "bookmark") }.accessibilityLabel("저장") } }
        .onAppear { narrator.configure(paper.analysis?.segments ?? [], rate:Float(speechRate), audioURL:FeedAddress.audio(feed:store.loadedURL,path:paper.analysis?.audioPath)) }
        .onDisappear { narrator.stop() }
    }
    @ViewBuilder private func link(_ name: String, _ address: String?, _ symbol: String) -> some View {
        if let url = FeedAddress.https(address) { Link(destination:url) { Label(name,systemImage:symbol) } }
    }
}

struct SettingsView: View {
    @ObservedObject var store: FeedStore
    @AppStorage("feedURL") private var feedURL = FeedAddress.initial
    @AppStorage("autoNarration") private var autoNarration = true
    @AppStorage("speechRate") private var speechRate = 0.52
    @AppStorage("expressiveVoice") private var expressiveVoice = true
    var body: some View {
        Form {
            Section("피드") {
                TextField("https://계정.github.io/저장소/feed.json",text:$feedURL,axis:.vertical)
                    .textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL)
                Button { Task { await store.refresh(feedURL) } } label: {
                    HStack { Label("연결 및 새로고침",systemImage:"arrow.clockwise"); Spacer(); if store.isLoading { ProgressView() } }
                }.disabled(store.isLoading)
                LabeledContent("수집된 논문",value:"\(store.papers.count)편")
                LabeledContent("해설 제공",value:"\(store.ready.count)편")
                LabeledContent("분석 대기",value:"\(store.pendingCount)편")
                if !store.updatedAt.isEmpty { Text("서버 업데이트: \(store.updatedAt)").font(.caption).foregroundStyle(.secondary) }
            }
            Section("개인화") {
                NavigationLink { ResearchFilterView(store: store) } label: { Label("내 논문 필터", systemImage: "slider.horizontal.3") }
            }
            Section("재생") {
                Toggle("자동 음성 해설",isOn:$autoNarration)
                VStack(alignment:.leading) {
                    Text("음성 속도")
                    HStack { Text("느리게").font(.caption); Slider(value:$speechRate,in:0.35...0.58); Text("빠르게").font(.caption) }
                }
                Toggle("Gemini AI 보이스 우선 사용",isOn:$expressiveVoice)
                Text("AI 음성이 없으면 설치된 고품질 한국어 시스템 음성으로 재생합니다. YouTube 원본은 별도 모드입니다.").font(.footnote).foregroundStyle(.secondary)
            }
            Section("운영") {
                LabeledContent("출처",value:"arXiv cs.RO")
                LabeledContent("분석",value:"Gemini Free Tier")
                LabeledContent("앱 버전",value:"0.3.0")
                Text("Gemini API 키는 GitHub Actions Secrets에만 저장합니다. 앱이나 공개 피드에는 키가 포함되지 않습니다.").font(.footnote).foregroundStyle(.secondary)
            }
        }.navigationTitle("설정")
    }
}
