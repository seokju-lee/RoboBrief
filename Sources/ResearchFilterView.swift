import SwiftUI

struct ResearchFilterView: View {
    @ObservedObject var store: FeedStore
    @Environment(\.dismiss) private var dismiss
    @State private var draft = ""
    @FocusState private var editing: Bool
    private var filter: ResearchFilter { store.researchFilter }
    private var count: Int { store.ready.filter { filter.matches($0) }.count }
    var body: some View {
        Form {
            Section {
                Toggle("키워드 필터 사용", isOn: Binding(get: { filter.enabled }, set: { v in store.updateFilter { $0.enabled = v } }))
                HStack {
                    TextField("예: humanoid, 강화학습", text: $draft).focused($editing)
                        .textInputAutocapitalization(.never).autocorrectionDisabled().submitLabel(.done).onSubmit(add)
                    Button(action: add) { Image(systemName: "plus.circle.fill").font(.title2).symbolRenderingMode(.hierarchical) }
                        .buttonStyle(.plain).foregroundStyle(Color.accentColor)
                        .disabled(draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty).accessibilityLabel("키워드 추가")
                }
                if filter.keywords.isEmpty { Text("아직 키워드가 없습니다. 모든 분야의 논문을 볼 수 있습니다.").font(.footnote).foregroundStyle(.secondary) }
                ForEach(filter.keywords, id: \.self) { word in
                    HStack {
                        Text(word)
                        Spacer()
                        Button(role: .destructive) { remove(word) } label: { Image(systemName: "minus.circle").foregroundStyle(.red) }
                            .buttonStyle(.plain).accessibilityLabel("\(word) 삭제")
                    }
                }.onDelete { offsets in store.updateFilter { $0.keywords.remove(atOffsets: offsets) } }
            } header: { Text("관심 키워드") } footer: { Text("한국어와 영어 모두 가능하며 쉼표로 여러 키워드를 입력할 수 있습니다. 제목, 초록, 저자, 태그와 한국어 분석에서 찾습니다.") }
            Section("일치 조건") {
                Picker("검색 방식", selection: Binding(get: { filter.mode }, set: { v in store.updateFilter { $0.mode = v } })) {
                    Text("하나 이상 (OR)").tag(ResearchFilter.MatchMode.any)
                    Text("모두 포함 (AND)").tag(ResearchFilter.MatchMode.all)
                }.pickerStyle(.segmented)
                Toggle("영상이 있는 논문만", isOn: Binding(get: { filter.videoOnly }, set: { v in store.updateFilter { $0.videoOnly = v } }))
            }
            Section {
                LabeledContent("현재 해설 가능 논문", value: "\(count) / \(store.ready.count)편")
                Button("필터 초기화", role: .destructive) { store.updateFilter { $0 = ResearchFilter() }; draft = "" }
            } footer: { Text("필터는 이 기기에 저장되며 피드에 즉시 적용됩니다. arXiv 수집과 Gemini 분석 순서는 변경하지 않습니다.") }
        }
        .navigationTitle("내 필터").navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .confirmationAction) { Button("완료") { editing = false; dismiss() }.fontWeight(.semibold) } }
        .sensoryFeedback(.selection, trigger: filter)
    }
    private func add() { store.updateFilter { $0.add(draft) }; draft = "" }
    private func remove(_ word: String) { store.updateFilter { $0.keywords.removeAll { $0 == word } } }
}
