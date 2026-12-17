<p align="center">
  <img src="docs/icon.png" width="128" alt="HEIC Converter icon">
</p>

<h1 align="center">HEIC Converter</h1>

<p align="center">A tiny macOS app that batch-converts iPhone HEIC / HEIF photos to JPG or PNG</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇️ Download latest</b></a> ·
  macOS 13+ · Universal (Apple silicon / Intel) · MIT licensed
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
- 🪶 **Zero dependencies**: built on the system's ImageIO framework

```
Photos/IMG_001.heic         →  Photos/jpg/IMG_001.jpg
Photos/Trip/IMG_002.heic    →  Photos/Trip/jpg/IMG_002.jpg
```

## Install

Download `HEIC-Converter.zip` from [Releases](../../releases), unzip it, and drag **HEIC 转换.app** into your Applications folder.

> The app is not notarized by Apple. On first launch, **right-click → Open** in Finder, or run:
> `xattr -dr com.apple.quarantine "/Applications/HEIC 转换.app"`

Requires macOS 13 or later.

## Usage

1. Drop HEIC images or folders onto the window (or onto the Dock icon, or press ⌘O to choose)
2. Pick the output format (JPG / PNG) and adjust JPG quality if needed
3. Click **开始转换** (Start). When it's done, click **在 Finder 中显示** (Show in Finder)

## Build from source

Requires Xcode or the Command Line Tools:

```bash
./build.sh          # produces build/HEIC 转换.app
```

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
