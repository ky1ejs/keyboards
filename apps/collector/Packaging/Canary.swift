import Foundation

@main
struct Canary {
    static func main() throws {
        var session = Session()
        let destination = URL(fileURLWithPath: "export.json")
        session.receive("i")
        session.start()
        session.receive("i")
        for unexpected in ["synthetic-password-87!", "synthetic-key-987", "private test message"] {
            session.receive(unexpected)
        }
        session.receive("f")
        session.receive(" ")
        session.pause()
        session.receive("(")
        guard try session.save(to: destination) else { exit(1) }
        session.delete()
        guard try session.export() == nil else { exit(1) }
    }
}
