// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "Practice",
    platforms: [.macOS(.v14)],
    targets: [
        .executableTarget(name: "Practice"),
        .testTarget(name: "PracticeTests", dependencies: ["Practice"]),
    ]
)
