import Foundation

struct Session {
    static let prompt = Array("if (a) { log(b); }").map(String.init)
    private(set) var running = false
    private(set) var position = 0
    private var counts: [String: Int] = [:]
    private var pairs: [String: [String: Int]] = [:]
    private var contiguous = false

    var complete: Bool { position == Self.prompt.count }

    mutating func start() {
        running = !complete
    }

    mutating func pause() {
        running = false
        contiguous = false
    }

    mutating func delete() {
        self = Session()
    }

    mutating func receive(_ characters: String) {
        guard running else { return }
        let token = Self.prompt[position]
        guard characters == token else {
            contiguous = false
            return
        }
        // All dictionary keys come from the prompt, never from an input event.
        counts[token, default: 0] += 1
        if contiguous {
            pairs[Self.prompt[position - 1], default: [:]][token, default: 0] += 1
        }
        contiguous = true
        position += 1
        if complete { pause() }
    }

    func save(to destination: URL?) throws -> Bool {
        guard let destination, destination.isFileURL, let data = try export() else { return false }
        try data.write(to: destination, options: .atomic)
        return true
    }

    func export() throws -> Data? {
        guard !running, !counts.isEmpty else { return nil }
        var rows: [[Any]] = []
        for (first, successors) in pairs.sorted(by: { $0.key < $1.key }) {
            for (second, count) in successors.sorted(by: { $0.key < $1.key }) {
                rows.append([first, second, count])
            }
        }
        return try JSONSerialization.data(
            withJSONObject: ["version": 1, "counts": counts, "pairs": rows],
            options: [.sortedKeys, .prettyPrinted]
        )
    }
}
