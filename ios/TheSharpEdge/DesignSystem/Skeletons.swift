import SwiftUI

/// Placeholders shaped like the content they stand in for, so a screen settles into
/// place instead of jumping from a spinner to a layout. `LoadingView` stays for
/// loads with no shape (a version body, a book page).

/// One list line: a mono quantity, a title, a meta line.
struct SkeletonRow: View {
    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: Theme.Space.m) {
            Text("250 g")
                .font(Typography.mono(15, weight: .semibold))
                .frame(minWidth: 74, alignment: .leading)
            VStack(alignment: .leading, spacing: 4) {
                Text("An ingredient, about this long")
                    .font(Typography.body(16))
                Text("a shorter meta line")
                    .font(Typography.body(12))
            }
            Spacer(minLength: 0)
        }
        .foregroundStyle(Theme.faint)
        .frame(minHeight: Theme.minTouch)
        .redacted(reason: .placeholder)
    }
}

/// A list that has not arrived yet.
struct ListSkeleton: View {
    var rows = 8

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.Space.s) {
            ForEach(0..<rows, id: \.self) { _ in
                SkeletonRow().padding(.horizontal, Theme.Space.l)
            }
            Spacer(minLength: 0)
        }
        .padding(.vertical, Theme.Space.l)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Loading")
        .allowsHitTesting(false)
    }
}

/// The recipe screen before the recipe: eyebrow, title, the stepper card, six
/// ingredient lines and four steps, in the real layout's spacing.
struct RecipeSkeleton: View {
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Theme.Space.xl) {
                VStack(alignment: .leading, spacing: Theme.Space.s) {
                    Eyebrow(text: "Category")
                    Text("A recipe title")
                        .font(Typography.display(34))
                    Text("Serves four · about forty minutes")
                        .font(Typography.body(15))
                }
                CardSurface {
                    Text("4 servings")
                        .font(Typography.mono(20, weight: .semibold))
                        .frame(maxWidth: .infinity)
                }
                VStack(alignment: .leading, spacing: Theme.Space.m) {
                    Text("Ingredients").font(Typography.display(22))
                    ForEach(0..<6, id: \.self) { _ in SkeletonRow() }
                }
                VStack(alignment: .leading, spacing: Theme.Space.l) {
                    Text("Method").font(Typography.display(22))
                    ForEach(0..<4, id: \.self) { _ in
                        Text("A step of the method, long enough to wrap onto a second line on a phone.")
                            .font(Typography.body(17))
                    }
                }
            }
            .foregroundStyle(Theme.faint)
            .padding(Theme.Space.xl)
            .frame(maxWidth: 760, alignment: .leading)
            .frame(maxWidth: .infinity)
        }
        .redacted(reason: .placeholder)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Loading recipe")
        .allowsHitTesting(false)
    }
}
