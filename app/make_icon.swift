// 生成 1024x1024 的应用图标 PNG：swift make_icon.swift out.png
import AppKit

let size: CGFloat = 1024
let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "icon.png"

let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(size), pixelsHigh: Int(size),
                           bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                           colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)

// 背景：圆角方块 + 渐变
let inset: CGFloat = 100
let bgRect = NSRect(x: inset, y: inset, width: size - inset * 2, height: size - inset * 2)
let bg = NSBezierPath(roundedRect: bgRect, xRadius: 185, yRadius: 185)
NSGradient(colors: [NSColor(calibratedRed: 1.0, green: 0.62, blue: 0.25, alpha: 1),
                    NSColor(calibratedRed: 0.93, green: 0.27, blue: 0.40, alpha: 1)])!
    .draw(in: bg, angle: -60)

// 图片符号
if let sym = NSImage(systemSymbolName: "photo.on.rectangle.angled", accessibilityDescription: nil)?
    .withSymbolConfiguration(.init(pointSize: 330, weight: .regular)) {
    let tinted = NSImage(size: sym.size, flipped: false) { r in
        sym.draw(in: r)
        NSColor.white.set()
        r.fill(using: .sourceAtop)
        return true
    }
    let s = tinted.size
    tinted.draw(in: NSRect(x: (size - s.width) / 2, y: 430, width: s.width, height: s.height))
}

// 文字
let para = NSMutableParagraphStyle()
para.alignment = .center
let attrs: [NSAttributedString.Key: Any] = [
    .font: NSFont.systemFont(ofSize: 120, weight: .heavy),
    .foregroundColor: NSColor.white,
    .paragraphStyle: para,
]
("HEIC → JPG" as NSString).draw(in: NSRect(x: inset, y: 210, width: size - inset * 2, height: 160), withAttributes: attrs)

NSGraphicsContext.restoreGraphicsState()
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: out))
