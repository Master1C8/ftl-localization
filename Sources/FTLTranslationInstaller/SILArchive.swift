import CryptoKit
import Foundation

func digest(_ data: Data) -> String {
    SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
}

struct SILArchive {
    struct Entry { let name: String; let index, start, length: Int }
    let data: Data
    let entries: [Entry]

    init(_ data: Data) throws {
        func invalid() -> InstallerError { .invalid("The FTL resource archive is invalid or unsupported.") }
        guard data.count >= 16, data.prefix(4) == Data([80, 75, 71, 10]) else { throw invalid() }
        func number(_ offset: Int, _ size: Int) throws -> Int {
            guard offset >= 0, offset + size <= data.count else { throw invalid() }
            return data[offset..<(offset + size)].reduce(0) { ($0 << 8) | Int($1) }
        }
        let head = try number(4, 2), size = try number(6, 2)
        let count = try number(8, 4), namesSize = try number(12, 4)
        let namesStart = head + count * size
        guard head == 16, size == 20, count > 0, namesStart + namesSize <= data.count else { throw invalid() }
        var found: [Entry] = [], seen = Set<String>()
        for index in 0..<count {
            let record = head + index * size
            let flags = try number(record + 4, 4)
            let offset = try number(record + 8, 4), length = try number(record + 12, 4)
            let plain = try number(record + 16, 4), nameStart = namesStart + (flags & 0xffffff)
            guard flags >> 24 == 0, length == plain, offset + length <= data.count,
                  nameStart < namesStart + namesSize,
                  let end = data[nameStart..<(namesStart + namesSize)].firstIndex(of: 0),
                  let name = String(data: data[nameStart..<end], encoding: .utf8),
                  !name.isEmpty, seen.insert(name).inserted else { throw invalid() }
            found.append(Entry(name: name, index: index, start: offset, length: length))
        }
        self.data = data
        entries = found
    }

    func bytes(_ entry: Entry) -> Data.SubSequence { data[entry.start..<(entry.start + entry.length)] }

    func replacing(_ replacements: [String: Data], orderedPaths: [String]? = nil) throws -> Data {
        guard Set(replacements.keys).isSubset(of: Set(entries.map(\.name))) else {
            throw InstallerError.invalid("A translation member is absent from this FTL version.")
        }
        var result = data
        let selected: [Entry]
        if let orderedPaths {
            guard orderedPaths.count == Set(orderedPaths).count, Set(orderedPaths) == Set(replacements.keys) else { throw InstallerError.invalid("Invalid archive stage order.") }
            let byName = Dictionary(uniqueKeysWithValues: entries.map { ($0.name, $0) })
            selected = orderedPaths.map { byName[$0]! }
        } else { selected = entries }
        for entry in selected {
            guard let value = replacements[entry.name], value != bytes(entry) else { continue }
            result.append(contentsOf: repeatElement(UInt8(0), count: (4 - result.count % 4) % 4))
            let start = result.count
            result.append(value)
            guard result.count <= Int(UInt32.max) else { throw InstallerError.invalid("FTL archive is too large.") }
            for (index, number) in [start, value.count, value.count].enumerated() {
                var big = UInt32(number).bigEndian
                withUnsafeBytes(of: &big) { result.replaceSubrange((24 + entry.index * 20 + index * 4)..<(28 + entry.index * 20 + index * 4), with: $0) }
            }
        }
        let verified = try SILArchive(result)
        guard verified.entries.map(\.name) == entries.map(\.name) else {
            throw InstallerError.invalid("FTL archive membership changed unexpectedly.")
        }
        for (before, after) in zip(entries, verified.entries) {
            let expected = replacements[before.name].map { $0[...] } ?? bytes(before)
            guard verified.bytes(after) == expected else { throw InstallerError.invalid("FTL archive readback failed: \(before.name)") }
        }
        return result
    }
}
