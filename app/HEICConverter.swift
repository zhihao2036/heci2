import AppKit
import ImageIO
import SwiftUI
import UniformTypeIdentifiers

// MARK: - 数据模型

enum OutFormat: String, CaseIterable, Identifiable {
    case jpg, png
    var id: String { rawValue }
    var label: String { rawValue.uppercased() }
    var utType: CFString { (self == .jpg ? UTType.jpeg : UTType.png).identifier as CFString }
}

enum ItemStatus: Equatable {
    case pending, done, skipped, failed(String)
}

struct Item: Identifiable {
    let id = UUID()
    let src: URL
    var status: ItemStatus = .pending
}

let heicExts: Set<String> = ["heic", "heif", "hif"]

// MARK: - 扫描与转换（在后台线程运行）

enum Worker {
    /// 从选中的文件/文件夹中找出所有 HEIC
    static func scan(_ urls: [URL], recursive: Bool) -> [URL] {
        let fm = FileManager.default
        var result: [URL] = []
        for url in urls {
            var isDir: ObjCBool = false
            guard fm.fileExists(atPath: url.path, isDirectory: &isDir) else { continue }
            if !isDir.boolValue {
                if heicExts.contains(url.pathExtension.lowercased()) { result.append(url) }
                continue
            }
            var opts: FileManager.DirectoryEnumerationOptions = [.skipsHiddenFiles, .skipsPackageDescendants]
            if !recursive { opts.insert(.skipsSubdirectoryDescendants) }
            guard let e = fm.enumerator(at: url, includingPropertiesForKeys: [.isRegularFileKey], options: opts) else { continue }
            for case let f as URL in e where heicExts.contains(f.pathExtension.lowercased()) {
                if (try? f.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true {
                    result.append(f)
                }
            }
        }
        return result
    }

    /// 输出位置：HEIC 所在目录下的 jpg/（或 png/）文件夹
    static func destination(for src: URL, format: OutFormat) -> URL {
        src.deletingLastPathComponent()
            .appendingPathComponent(format.rawValue, isDirectory: true)
            .appendingPathComponent(src.deletingPathExtension().lastPathComponent)
            .appendingPathExtension(format.rawValue)
    }

    static func convert(_ src: URL, format: OutFormat, quality: Double, overwrite: Bool) -> ItemStatus {
        let fm = FileManager.default
        let dst = destination(for: src, format: format)
        if fm.fileExists(atPath: dst.path) && !overwrite { return .skipped }

        do {
            try fm.createDirectory(at: dst.deletingLastPathComponent(), withIntermediateDirectories: true)
        } catch {
            return .failed("无法创建文件夹：\(error.localizedDescription)")
        }

        guard let source = CGImageSourceCreateWithURL(src as CFURL, nil) else {
            return .failed("无法读取图片")
        }
        let index = CGImageSourceGetPrimaryImageIndex(source)

        // 先写临时文件，成功后再改名，避免留下半截文件
        let tmp = dst.deletingLastPathComponent()
            .appendingPathComponent(".\(UUID().uuidString).\(format.rawValue)")
        guard let dest = CGImageDestinationCreateWithURL(tmp as CFURL, format.utType, 1, nil) else {
            return .failed("无法创建输出文件")
        }
        var props: [CFString: Any] = [:]
        if format == .jpg { props[kCGImageDestinationLossyCompressionQuality] = quality }
        // 从源图直接拷贝，会保留 EXIF / GPS / 方向 / 色彩配置
        CGImageDestinationAddImageFromSource(dest, source, index, props as CFDictionary)
        guard CGImageDestinationFinalize(dest) else {
            try? fm.removeItem(at: tmp)
            return .failed("编码失败")
        }
        do {
            if fm.fileExists(atPath: dst.path) { try fm.removeItem(at: dst) }
            try fm.moveItem(at: tmp, to: dst)
        } catch {
            try? fm.removeItem(at: tmp)
            return .failed(error.localizedDescription)
        }
        return .done
    }
}

// MARK: - 界面状态

@MainActor
final class Model: ObservableObject {
    static let shared = Model()

    @Published var items: [Item] = []
    @Published var format: OutFormat = .jpg
    @Published var quality: Double = 0.92
    @Published var recursive = true
    @Published var overwrite = false
    @Published var isRunning = false
    @Published var isScanning = false
    @Published var finished = 0
    @Published var lastRunSummary: String?

    private var known = Set<String>()

    var doneCount: Int { items.filter { $0.status == .done }.count }
    var skippedCount: Int { items.filter { $0.status == .skipped }.count }
    var failedCount: Int { items.filter { if case .failed = $0.status { return true } else { return false } }.count }

    func add(_ urls: [URL]) {
        guard !isRunning, !urls.isEmpty else { return }
        isScanning = true
        let recursive = recursive
        Task.detached(priority: .userInitiated) {
            let found = Worker.scan(urls, recursive: recursive)
            await MainActor.run {
                for u in found {
                    let key = u.standardizedFileURL.path
                    if self.known.insert(key).inserted { self.items.append(Item(src: u)) }
                }
                self.isScanning = false
                self.lastRunSummary = found.isEmpty ? "所选位置中没有找到 HEIC 图片" : nil
            }
        }
    }

    func clear() {
        guard !isRunning else { return }
        items.removeAll()
        known.removeAll()
        finished = 0
        lastRunSummary = nil
    }

    func choose() {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = true
        panel.allowsMultipleSelection = true
        panel.allowedContentTypes = [.heic, .heif, .folder]
        panel.prompt = "添加"
        panel.message = "选择 HEIC 图片或包含 HEIC 的文件夹（可多选）"
        if panel.runModal() == .OK { add(panel.urls) }
    }

    func start() {
        guard !isRunning, !items.isEmpty else { return }
        isRunning = true
        finished = 0
        lastRunSummary = nil
        for i in items.indices { items[i].status = .pending }

        let jobs = items.enumerated().map { ($0.offset, $0.element.src) }
        let fmt = format, q = quality, ow = overwrite
        let limit = max(2, ProcessInfo.processInfo.activeProcessorCount)

        Task.detached(priority: .userInitiated) {
            await withTaskGroup(of: (Int, ItemStatus).self) { group in
                var iter = jobs.makeIterator()
                for _ in 0..<limit {
                    guard let (i, u) = iter.next() else { break }
                    group.addTask { (i, Worker.convert(u, format: fmt, quality: q, overwrite: ow)) }
                }
                while let (i, st) = await group.next() {
                    await MainActor.run {
                        self.items[i].status = st
                        self.finished += 1
                    }
                    if let (j, u) = iter.next() {
                        group.addTask { (j, Worker.convert(u, format: fmt, quality: q, overwrite: ow)) }
                    }
                }
            }
            await MainActor.run {
                self.isRunning = false
                self.lastRunSummary = "完成：成功 \(self.doneCount)，跳过 \(self.skippedCount)，失败 \(self.failedCount)"
            }
        }
    }

    func revealOutputs() {
        let dirs = Set(items.filter { $0.status == .done || $0.status == .skipped }
            .map { Worker.destination(for: $0.src, format: format).deletingLastPathComponent() })
        guard !dirs.isEmpty else { return }
        NSWorkspace.shared.activateFileViewerSelecting(Array(dirs).sorted { $0.path < $1.path })
    }
}

// MARK: - 界面

struct ContentView: View {
    @EnvironmentObject var m: Model
    @State private var targeted = false

    var body: some View {
        VStack(spacing: 12) {
            if m.items.isEmpty {
                dropZone
            } else {
                fileList
            }
            options
            footer
        }
        .padding(16)
        .frame(minWidth: 600, minHeight: 500)
        .dropDestination(for: URL.self) { urls, _ in
            m.add(urls)
            return true
        } isTargeted: { targeted = $0 }
    }

    private var dropZone: some View {
        VStack(spacing: 14) {
            Image(systemName: "photo.stack")
                .font(.system(size: 52, weight: .light))
                .foregroundStyle(.secondary)
            Text("把 HEIC 图片或文件夹拖到这里")
                .font(.title3.weight(.medium))
            Text("会自动查找其中的 HEIC，并在每张图所在目录下新建「\(m.format.rawValue)」文件夹存放结果")
                .font(.callout)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
            Button("选择图片或文件夹…") { m.choose() }
                .controlSize(.large)
                .keyboardShortcut("o")
            if m.isScanning { ProgressView().controlSize(.small) }
            if let s = m.lastRunSummary { Text(s).font(.callout).foregroundStyle(.orange) }
        }
        .padding(30)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(
            RoundedRectangle(cornerRadius: 14)
                .strokeBorder(style: StrokeStyle(lineWidth: 2, dash: [8, 6]))
                .foregroundStyle(targeted ? Color.accentColor : Color.secondary.opacity(0.4))
        )
        .background(
            RoundedRectangle(cornerRadius: 14)
                .fill(targeted ? Color.accentColor.opacity(0.08) : Color.clear)
        )
    }

    private var fileList: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text("共 \(m.items.count) 张 HEIC").font(.headline)
                if m.isScanning { ProgressView().controlSize(.small) }
                Spacer()
                Button("添加…") { m.choose() }.disabled(m.isRunning)
                Button("清空") { m.clear() }.disabled(m.isRunning)
            }
            List(m.items) { item in
                HStack(spacing: 10) {
                    statusIcon(item.status).frame(width: 18)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(item.src.lastPathComponent).lineLimit(1)
                        Text(item.src.deletingLastPathComponent().path)
                            .font(.caption).foregroundStyle(.secondary)
                            .lineLimit(1).truncationMode(.middle)
                    }
                    Spacer()
                    statusText(item.status)
                }
                .padding(.vertical, 2)
            }
            .overlay(
                RoundedRectangle(cornerRadius: 8)
                    .stroke(targeted ? Color.accentColor : Color.clear, lineWidth: 2)
            )
        }
    }

    @ViewBuilder
    private func statusIcon(_ s: ItemStatus) -> some View {
        switch s {
        case .pending:
            if m.isRunning { ProgressView().controlSize(.mini) }
            else { Image(systemName: "photo").foregroundStyle(.secondary) }
        case .done: Image(systemName: "checkmark.circle.fill").foregroundStyle(.green)
        case .skipped: Image(systemName: "arrow.uturn.right.circle.fill").foregroundStyle(.gray)
        case .failed: Image(systemName: "xmark.octagon.fill").foregroundStyle(.red)
        }
    }

    @ViewBuilder
    private func statusText(_ s: ItemStatus) -> some View {
        switch s {
        case .pending: EmptyView()
        case .done: Text("完成").font(.caption).foregroundStyle(.green)
        case .skipped: Text("已存在，跳过").font(.caption).foregroundStyle(.secondary)
        case .failed(let msg): Text(msg).font(.caption).foregroundStyle(.red).lineLimit(1).help(msg)
        }
    }

    private var options: some View {
        HStack(spacing: 18) {
            HStack(spacing: 6) {
                Text("格式").fixedSize()
                Picker("格式", selection: $m.format) {
                    ForEach(OutFormat.allCases) { Text($0.label).tag($0) }
                }
                .pickerStyle(.segmented)
                .labelsHidden()
                .frame(width: 110)
            }

            if m.format == .jpg {
                HStack(spacing: 6) {
                    Text("质量").fixedSize()
                    Slider(value: $m.quality, in: 0.5...1.0).frame(width: 110)
                    Text("\(Int((m.quality * 100).rounded()))").monospacedDigit().frame(width: 28, alignment: .trailing)
                }
            }
            Spacer()
            Toggle("包含子文件夹", isOn: $m.recursive)
                .help("添加文件夹时是否也查找子文件夹里的 HEIC")
            Toggle("覆盖已有文件", isOn: $m.overwrite)
        }
        .disabled(m.isRunning)
    }

    private var footer: some View {
        HStack(spacing: 12) {
            if m.isRunning {
                ProgressView(value: Double(m.finished), total: Double(max(m.items.count, 1)))
                Text("\(m.finished)/\(m.items.count)").monospacedDigit().foregroundStyle(.secondary)
            } else if let s = m.lastRunSummary, !m.items.isEmpty {
                Text(s).foregroundStyle(m.failedCount > 0 ? .red : .secondary)
                Spacer()
                Button("在 Finder 中显示") { m.revealOutputs() }
                    .disabled(m.doneCount + m.skippedCount == 0)
            } else {
                Spacer()
            }
            Button {
                m.start()
            } label: {
                Text(m.isRunning ? "转换中…" : "开始转换").frame(minWidth: 80)
            }
            .keyboardShortcut(.defaultAction)
            .buttonStyle(.borderedProminent)
            .controlSize(.large)
            .disabled(m.items.isEmpty || m.isRunning || m.isScanning)
        }
    }
}

// MARK: - App

final class AppDelegate: NSObject, NSApplicationDelegate {
    // 支持把文件/文件夹拖到 Dock 图标上，或在 Finder 中「打开方式」
    func application(_ sender: NSApplication, open urls: [URL]) {
        Task { @MainActor in Model.shared.add(urls) }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

@main
struct HEICConverterApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    @StateObject private var model = Model.shared

    var body: some Scene {
        Window("HEIC 转换", id: "main") {
            ContentView().environmentObject(model)
        }
        .windowResizability(.contentMinSize)
        .commands {
            CommandGroup(replacing: .newItem) {
                Button("选择图片或文件夹…") { model.choose() }.keyboardShortcut("o")
            }
        }
    }
}
