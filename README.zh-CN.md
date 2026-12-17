<p align="center">
  <img src="docs/icon.png" width="128" alt="HEIC 转换图标">
</p>

<h1 align="center">HEIC 转换</h1>

<p align="center">批量把 iPhone 拍的 HEIC / HEIF 照片转换成 JPG 或 PNG 的桌面小工具</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇️ 下载最新版</b></a> ·
  macOS · Windows · Linux · MIT 开源
</p>

<p align="center">
  <a href="README.md">English</a> · <b>简体中文</b>
</p>

<p align="center">
  <img src="docs/screenshot-empty.png" width="49%" alt="拖入图片或文件夹">
  <img src="docs/screenshot-done.png" width="49%" alt="批量转换完成">
</p>

- 🖱 **拖进来就能转**：支持多选图片和文件夹，自动递归查找其中的 HEIC
- 📁 **结果就近存放**：在每张图片所在目录下自动新建 `jpg/`（或 `png/`）文件夹
- 🧾 **保留元数据**：EXIF、GPS、拍摄方向、色彩配置文件都会保留
- ⚡️ **多核并行**，原图不动；已转换过的文件默认跳过
- 🪶 **Mac 原生**：macOS 版基于 SwiftUI + 系统 ImageIO，零依赖
- 🪟 **Windows / Linux 也能用**：功能一致的跨平台版本，单个可执行文件，双击即用

```
相册/IMG_001.heic       →  相册/jpg/IMG_001.jpg
相册/旅行/IMG_002.heic  →  相册/旅行/jpg/IMG_002.jpg
```

## 下载安装

到 [Releases](../../releases/latest) 下载对应系统的文件：

| 系统 | 文件 | 用法 |
|---|---|---|
| macOS 13+（Apple 芯片 / Intel） | `HEIC-Converter-macOS.zip` | 解压后把「HEIC 转换.app」拖进「应用程序」 |
| Windows 10 / 11（x64） | `HEIC-Converter-Windows-x64.exe` | 双击运行，无需安装 |
| Linux（x64） | `HEIC-Converter-Linux-x64.tar.gz` | `tar xzf HEIC-Converter-Linux-x64.tar.gz && ./HEIC-Converter` |

> 各版本都没有代码签名，首次打开时系统可能会拦一下：
> - **macOS**：右键 App →「打开」，或执行 `xattr -dr com.apple.quarantine "/Applications/HEIC 转换.app"`
> - **Windows**：如果弹出 SmartScreen，点「更多信息 → 仍要运行」

## 使用

1. 把 HEIC 图片或文件夹拖到窗口里（也可以拖到 Dock 图标上，或按 ⌘O 选择）
2. 选择输出格式 JPG / PNG，按需调整 JPG 质量
3. 点击「开始转换」，完成后可点「在 Finder 中显示」

## 从源码构建

**macOS App**（需要 Xcode 或 Command Line Tools）：

```bash
./build.sh          # 生成 build/HEIC 转换.app
```

**Windows / Linux 版**（需要带 Tkinter 的 Python 3.8+，macOS 上也能运行）：

```bash
pip install pillow-heif tkinterdnd2   # tkinterdnd2 可选，用于拖放
python heic2_gui.py
```

Debian / Ubuntu 上可能需要先 `sudo apt install python3-tk`。推送 `v*` 标签后，GitHub Actions 会自动打包三个平台并发布 Release。

## 命令行版（macOS / Linux / Windows）

仓库里还附带一个单文件 Python 命令行脚本 `heic2.py`（需要 Python 3.8+）。装了 `pillow-heif` 就用它，否则在 macOS 上使用自带的 `sips`，所以在 Mac 上不用额外安装任何东西。

**Linux / Windows**：先安装依赖

```bash
pip install pillow-heif
```

示例：

```bash
python3 heic2.py ~/Pictures/iphone                # 转成 jpg，输出到源文件旁边
python3 heic2.py ~/Pictures -r -s                 # 递归，在每张图所在目录新建 jpg/ 存放（与 App 一致）
python3 heic2.py ~/Pictures -r -f png -o ./out    # 递归、转 png、输出到 ./out（保留子目录结构）
python heic2.py "D:\照片\*.heic" -s               # Windows：cmd / PowerShell 里也能用通配符
```

| 参数 | 作用 |
|---|---|
| `-f jpg\|png` | 输出格式，默认 jpg |
| `-s, --subdir` | 在每张图所在目录新建 `jpg/`（或 `png/`）文件夹存放结果 |
| `-o DIR` | 统一输出到指定目录（不能和 `-s` 同时用） |
| `-r` | 包含子文件夹 |
| `-q 1-100` | JPG 质量，默认 92 |
| `-j N` | 并行任务数，默认等于 CPU 核数 |
| `--overwrite` | 覆盖已有文件，默认跳过 |
| `--delete-source` | 转换成功后删除原 HEIC 文件，请慎用 |

运行 `python3 heic2.py -h` 查看全部参数。

## 许可证

[MIT](LICENSE)
