#!/bin/bash
# 构建「HEIC 转换.app」到 build/ 目录（同时支持 Apple 芯片和 Intel）
set -euo pipefail
cd "$(dirname "$0")"

APP="build/HEIC 转换.app"
TMP="build/tmp"
rm -rf "$APP" "$TMP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" "$TMP"

echo "▸ 编译…"
for arch in arm64 x86_64; do
  swiftc -parse-as-library -O -swift-version 5 \
    -target "$arch-apple-macos13.0" \
    app/HEICConverter.swift -o "$TMP/HEICConverter-$arch"
done
lipo -create "$TMP"/HEICConverter-* -output "$APP/Contents/MacOS/HEICConverter"

echo "▸ 生成图标…"
swift app/make_icon.swift "$TMP/icon.png"
ICONSET="$TMP/AppIcon.iconset"
mkdir -p "$ICONSET"
for s in 16 32 128 256 512; do
  sips -z $s $s "$TMP/icon.png" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) "$TMP/icon.png" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"

cp app/Info.plist "$APP/Contents/Info.plist"
codesign --force --sign - "$APP" >/dev/null
rm -rf "$TMP"
# 不让系统把 build/ 里的副本登记成应用，避免启动台里出现两个
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -u "$APP" 2>/dev/null || true

echo "✅ 已生成：$APP"
