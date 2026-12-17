<p align="center">
  <img src="docs/icon.png" width="128" alt="HEIC 转换图标">
</p>

<h1 align="center">HEIC 转换</h1>

<p align="center">批量把 iPhone 拍的 HEIC / HEIF 照片转换成 JPG 或 PNG 的 macOS 小工具</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇️ 下载最新版</b></a> ·
  macOS 13+ · Apple 芯片 / Intel 通用 · MIT 开源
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
- 🪶 **零依赖**：基于系统自带的 ImageIO，Apple 芯片 / Intel 通用

```
相册/IMG_001.heic       →  相册/jpg/IMG_001.jpg
相册/旅行/IMG_002.heic  →  相册/旅行/jpg/IMG_002.jpg
```

## 下载安装

到 [Releases](../../releases) 下载 `HEIC-Converter.zip`，解压后把「HEIC 转换.app」拖进「应用程序」文件夹。

> 应用未经 Apple 公证，首次打开请在 Finder 中**右键 →「打开」**，或执行：
> `xattr -dr com.apple.quarantine "/Applications/HEIC 转换.app"`

要求 macOS 13 或更高版本。

## 使用

1. 把 HEIC 图片或文件夹拖到窗口里（也可以拖到 Dock 图标上，或按 ⌘O 选择）
2. 选择输出格式 JPG / PNG，按需调整 JPG 质量
3. 点击「开始转换」，完成后可点「在 Finder 中显示」

## 从源码构建

需要安装 Xcode 或 Command Line Tools：

```bash
./build.sh          # 生成 build/HEIC 转换.app
```

## 命令行版

仓库里还附带一个 Python 命令行脚本 `heic2.py`。装了 `pillow-heif`（`pip install pillow-heif`，跨平台）就用它，否则在 macOS 上使用自带的 `sips`：

```bash
python3 heic2.py ~/Pictures/iphone                # 转成 jpg，输出到源文件旁边
python3 heic2.py ~/Pictures -r -f png -o ./out    # 递归、转 png、输出到 ./out
```

运行 `python3 heic2.py -h` 查看全部参数。

## 许可证

[MIT](LICENSE)
