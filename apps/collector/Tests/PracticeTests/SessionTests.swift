import Foundation
import Testing
@testable import Practice

@Test func consentPauseAndDeletion() throws {
    var session = Session()
    session.receive("i")
    #expect(session.position == 0)
    session.start()
    session.receive("i")
    #expect(try session.export() == nil)
    session.pause()
    session.receive("f")
    #expect(session.position == 1)
    session.start()
    session.receive("f")
    session.pause()
    let data = try #require(try session.export())
    let json = try #require(JSONSerialization.jsonObject(with: data) as? [String: Any])
    #expect(json["counts"] as? [String: Int] == ["i": 1, "f": 1])
    #expect((json["pairs"] as? [Any])?.isEmpty == true)
    session.delete()
    #expect(try session.export() == nil)
    #expect(session.position == 0)
    #expect(!session.running)
}

@Test func rejectUnexpectedInputAndBreakAdjacency() throws {
    var session = Session()
    session.start()
    for token in ["i", "x", "f ", "f", " "] { session.receive(token) }
    session.pause()
    let data = try #require(try session.export())
    let json = try #require(JSONSerialization.jsonObject(with: data) as? [String: Any])
    #expect(Set(json.keys) == ["version", "counts", "pairs"])
    #expect(json["version"] as? Int == 1)
    #expect(json["counts"] as? [String: Int] == ["i": 1, "f": 1, " ": 1])
    let rows = try #require(json["pairs"] as? [[Any]])
    try #require(rows.count == 1 && rows[0].count == 3)
    #expect(rows[0][0] as? String == "f")
    #expect(rows[0][1] as? String == " ")
    #expect(rows[0][2] as? Int == 1)
}

@Test func promptCompletionStopsAndAggregates() throws {
    var session = Session()
    session.start()
    for token in Session.prompt { session.receive(token) }
    #expect(session.complete)
    #expect(!session.running)
    session.start()
    session.receive("i")
    #expect(!session.running)
    let data = try #require(try session.export())
    let json = try #require(JSONSerialization.jsonObject(with: data) as? [String: Any])
    #expect((json["counts"] as? [String: Int])?[")"] == 2)
    let pairs = try #require(json["pairs"] as? [[Any]])
    #expect(pairs.compactMap { $0.last as? Int }.reduce(0, +) == Session.prompt.count - 1)
}

@Test func explicitFileOrCancel() throws {
    let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: false)
    defer { try? FileManager.default.removeItem(at: directory) }
    let output = directory.appendingPathComponent("exercise.json")
    var session = Session()
    session.start()
    session.receive("i")
    #expect(try !session.save(to: output))
    session.pause()
    #expect(try !session.save(to: nil))
    #expect(try FileManager.default.contentsOfDirectory(atPath: directory.path).isEmpty)
    #expect(try session.save(to: output))
    #expect(try Data(contentsOf: output) == session.export())
}
