import SwiftUI
import UniformTypeIdentifiers

@main
struct PracticeApp: App {
    var body: some Scene {
        Window("Keyboard practice", id: "practice") {
            PracticeView()
        }
        .windowResizability(.contentSize)
    }
}

private struct PracticeView: View {
    @State private var session = Session()
    @State private var message = ""
    @FocusState private var focused: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Text("Keyboard practice").font(.title.bold())
            Text("Type only the highlighted character. Switching windows pauses the exercise.")
            HStack(spacing: 0) {
                ForEach(Session.prompt.indices, id: \.self) { index in
                    let token = Session.prompt[index]
                    Text(token == " " ? "␣" : token)
                        .frame(width: 25, height: 40)
                        .background(index == session.position ? Color.accentColor.opacity(0.3) : .clear)
                        .foregroundStyle(index < session.position ? .secondary : .primary)
                }
            }
            .font(.title.monospaced())
            .focusable()
            .focused($focused)
            .onKeyPress(phases: .down) { key in
                guard session.running, focused, NSApp.keyWindow != nil else { return .ignored }
                if key.key == .escape {
                    session.pause()
                } else if key.modifiers.intersection([.command, .option, .control]).isEmpty {
                    session.receive(key.characters)
                } else {
                    session.pause()
                    return .ignored
                }
                return .handled
            }
            .onChange(of: focused) { _, isFocused in
                if !isFocused { session.pause() }
            }
            .onReceive(NotificationCenter.default.publisher(for: NSWindow.didResignKeyNotification)) { _ in
                session.pause()
            }
            HStack {
                Text(session.complete ? "Complete" : session.running ? "Practicing" : "Paused")
                    .font(.headline)
                Spacer()
                Text("\(session.position) / \(Session.prompt.count) matched").monospacedDigit()
            }
            HStack {
                Button(session.position == 0 ? "Start" : "Resume") {
                    message = ""
                    focused = true
                    session.start()
                }
                .disabled(session.running || session.complete)
                .buttonStyle(.borderedProminent)
                Button("Pause") { session.pause() }.disabled(!session.running)
                Spacer()
                Button("Delete session", role: .destructive) {
                    session.delete()
                    message = ""
                }
                Button("Export JSON…", action: save)
                    .disabled(session.running || session.position == 0)
            }
            Text("Exports contain character and pair counts that may reveal text. Save privately outside Git. Deleting the session leaves exported files in place.")
                .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            Text(message).font(.callout)
        }
        .frame(width: 480)
        .padding(28)
    }

    private func save() {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = "practice.json"
        panel.allowedContentTypes = [.json]
        panel.directoryURL = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask).first
        message = ""
        do {
            guard panel.runModal() == .OK, let url = panel.url, let data = try session.export() else { return }
            try data.write(to: url, options: .atomic)
            message = "Saved session counts."
        } catch {
            message = "Export failed. Check the destination and try again."
        }
    }
}
