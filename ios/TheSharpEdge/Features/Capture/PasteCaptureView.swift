import SwiftUI

/// Paste recipe text (from a chat, a message, a note) and have it structured. Same
/// contract as photo import and dictation: the result seeds the editor for review,
/// and nothing here saves.
///
/// Works in both notebook modes. The device structures the text itself
/// (`PassageParse`); with a server, text it cannot read goes to the local model there.
struct PasteCaptureView: View {
    @EnvironmentObject var env: AppEnvironment
    @Environment(\.dismiss) private var dismiss

    let onDraft: (RecipeCreate) -> Void

    @State private var text = ""
    @State private var reading = false
    @State private var error: String?
    @FocusState private var editing: Bool

    /// The server refuses anything shorter, and no recipe fits in fewer characters.
    static let minimumLength = 20

    static func isReadable(_ text: String) -> Bool {
        text.trimmingCharacters(in: .whitespacesAndNewlines).count >= minimumLength
    }

    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 12) {
                Text("Title first, then the ingredients one per line, then the steps. You review everything before it saves.")
                    .font(Typography.body(13))
                    .foregroundStyle(Theme.faint)

                ZStack(alignment: .topLeading) {
                    TextEditor(text: $text)
                        .font(Typography.mono(14))
                        .focused($editing)
                        .scrollContentBackground(.hidden)
                        .padding(8)
                        .accessibilityLabel("Recipe text")
                    if text.isEmpty {
                        Text("Paste the recipe here")
                            .font(Typography.mono(14))
                            .foregroundStyle(Theme.faint)
                            .padding(.horizontal, 13)
                            .padding(.vertical, 16)
                            .allowsHitTesting(false)
                    }
                }
                .frame(maxHeight: .infinity)
                .background(Theme.card)
                .clipShape(RoundedRectangle(cornerRadius: Theme.Radius.md))
                .overlay(RoundedRectangle(cornerRadius: Theme.Radius.md).stroke(Theme.line, lineWidth: 1))

                if let error {
                    Text(error)
                        .font(Typography.body(13))
                        .foregroundStyle(Theme.accent)
                }

                HStack(spacing: 12) {
                    Button {
                        if let pasted = UIPasteboard.general.string, !pasted.isEmpty {
                            text = pasted
                            error = nil
                        } else {
                            error = "The clipboard has no text."
                        }
                    } label: {
                        Label("Paste", systemImage: "doc.on.clipboard")
                            .font(Typography.body(16, weight: .semibold))
                            .frame(maxWidth: .infinity, minHeight: 30)
                    }
                    .buttonStyle(.bordered)
                    .tint(Theme.primary)
                    .disabled(reading)

                    Button {
                        Task { await read() }
                    } label: {
                        Group {
                            if reading {
                                ProgressView().tint(Theme.offWhite)
                            } else {
                                Label("Read recipe", systemImage: "text.badge.checkmark")
                                    .font(Typography.body(16, weight: .semibold))
                            }
                        }
                        .frame(maxWidth: .infinity, minHeight: 30)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(Theme.primaryDeep)
                    .disabled(reading || !Self.isReadable(text))
                }
            }
            .padding(16)
            .background(Theme.paper)
            .navigationTitle("From pasted text")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }.disabled(reading)
                }
            }
        }
    }

    @MainActor
    private func read() async {
        reading = true
        error = nil
        editing = false
        defer { reading = false }
        do {
            let result = try await env.dataSource.parseText(TextDraftRequest(text: text))
            guard !result.draft.ingredients.isEmpty || !result.draft.steps.isEmpty else {
                error = "No ingredients or steps found in that text."
                return
            }
            // Best-effort slug from the title; editable like everything else.
            let slug = (try? await env.dataSource.slug(for: result.draft.title))?.slug ?? ""
            onDraft(result.toRecipeCreate(slug: slug))
            dismiss()
        } catch let apiError as APIError {
            error = apiError.errorDescription ?? "Could not read that text."
        } catch {
            self.error = "Could not read that text."
        }
    }
}
