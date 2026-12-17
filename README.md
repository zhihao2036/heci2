<p align="center">
  <img src="docs/icon.png" width="128" alt="HEIC Converter icon">
</p>

<h1 align="center">HEIC Converter</h1>

<p align="center">A tiny desktop app that batch-converts iPhone HEIC / HEIF photos to JPG or PNG</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇️ Download latest</b></a> ·
  macOS · Windows · Linux · MIT licensed
</p>

<p align="center">
  <b>English</b> · <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <img src="docs/screenshot-empty.png" width="49%" alt="Drop images or folders">
  <img src="docs/screenshot-done.png" width="49%" alt="Batch conversion finished">
</p>

> The app's interface is currently in Simplified Chinese.

- 🖱 **Drag and drop**: select multiple images and folders; HEIC files inside are found automatically (recursively)
- 📁 **Output next to the originals**: a `jpg/` (or `png/`) folder is created in each image's own directory
- 🧾 **Metadata preserved**: EXIF, GPS, orientation and color profiles are kept
- ⚡️ **Parallel** across all CPU cores; originals are never touched, and files already converted are skipped by default
- 🪶 **Native on Mac**: the macOS app is built with SwiftUI + ImageIO, no dependencies
- 🪟 **Windows / Linux too**: a cross-platform version with the same features, as a single executable

```
Photos/IMG_001.heic         →  Photos/jpg/IMG_001.jpg
Photos/Trip/IMG_002.heic    →  Photos/Trip/jpg/IMG_002.jpg
```

## Install

Grab the file for your system from [Releases](../../releases/latest):

| System | File | How |
|---|---|---|
| macOS 13+ (Apple silicon / Intel) | `HEIC-Converter-macOS.zip` | Unzip and drag **HEIC 转换.app** into Applications |
| Windows 10 / 11 (x64) | `HEIC-Converter-Windows-x64.exe` | Double-click to run, no install needed |
| Linux (x64) | `HEIC-Converter-Linux-x64.tar.gz` | `tar xzf HEIC-Converter-Linux-x64.tar.gz && ./HEIC-Converter` |

> None of the builds are code-signed, so the OS may warn on first launch:
> - **macOS**: right-click the app → **Open**, or run `xattr -dr com.apple.quarantine "/Applications/HEIC 转换.app"`
> - **Windows**: if SmartScreen appears, click **More info → Run anyway**

## Usage

1. Drop HEIC images or folders onto the window (or onto the Dock icon, or press ⌘O to choose)
2. Pick the output format (JPG / PNG) and adjust JPG quality if needed
3. Click **开始转换** (Start). When it's done, click **在 Finder 中显示** (Show in Finder)

## Build from source

**macOS app** (requires Xcode or the Command Line Tools):

```bash
./build.sh          # produces build/HEIC 转换.app
```

**Windows / Linux version** (Python 3.8+ with Tkinter; also runs on macOS):

```bash
pip install pillow-heif tkinterdnd2   # tkinterdnd2 is optional, enables drag & drop
python heic2_gui.py
```

On Debian / Ubuntu you may need `sudo apt install python3-tk` first. Pushing a `v*` tag makes GitHub Actions build all three platforms and publish a release.

## Command-line version (macOS / Linux / Windows)

The repo also includes a single-file Python CLI, `heic2.py` (Python 3.8+). It uses `pillow-heif` if installed, otherwise falls back to the built-in `sips` on macOS, so on a Mac it works with no extra install.

**Linux / Windows**: install the dependency first

```bash
pip install pillow-heif
```

Examples:

```bash
python3 heic2.py ~/Pictures/iphone                # convert to jpg, written next to the originals
python3 heic2.py ~/Pictures -r -s                 # recursive; put results in a jpg/ folder beside each image (same as the app)
python3 heic2.py ~/Pictures -r -f png -o ./out    # recursive, png, output to ./out (subfolder structure kept)
python heic2.py "D:\Photos\*.heic" -s             # Windows: wildcards work even in cmd / PowerShell
```

| Option | Description |
|---|---|
| `-f jpg\|png` | Output format (default jpg) |
| `-s, --subdir` | Create a `jpg/` (or `png/`) folder in each image's directory |
| `-o DIR` | Write everything to DIR instead (cannot be combined with `-s`) |
| `-r` | Include subfolders |
| `-q 1-100` | JPG quality (default 92) |
| `-j N` | Parallel jobs (default: CPU cores) |
| `--overwrite` | Overwrite existing output (skipped by default) |
| `--delete-source` | Delete the HEIC after a successful conversion (use with care) |

Run `python3 heic2.py -h` for all options.

## License

[MIT](LICENSE)
