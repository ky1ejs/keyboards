// Isolated test executable. Never include this code in Practice.
import Darwin

func expectDenial(_ result: Int32, _ operation: String) {
    let code = errno
    guard result == -1 && (code == EPERM || code == EACCES) else {
        print("Unexpected result for \(operation): \(result), errno \(code)")
        exit(1)
    }
}

// Use a fresh test path supplied by the parent, never a user document.
expectDenial(open(CommandLine.arguments[1], O_WRONLY | O_CREAT | O_EXCL, 0o600), "file creation")
let fd = socket(AF_INET, SOCK_STREAM, 0)
if fd < 0 {
    expectDenial(fd, "socket creation")
} else {
    var address = sockaddr_in()
    address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
    address.sin_family = sa_family_t(AF_INET)
    address.sin_addr.s_addr = inet_addr("127.0.0.1")
    address.sin_port = UInt16(CommandLine.arguments[2])!.bigEndian
    let status = withUnsafePointer(to: &address) { ptr in
        ptr.withMemoryRebound(to: sockaddr.self, capacity: 1) {
            connect(fd, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
        }
    }
    expectDenial(status, "loopback connection")
    close(fd)
}
print("Denied unrelated write and loopback connection")
