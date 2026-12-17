#!/usr/bin/env python3
r"""批量将 HEIC/HEIF 图片转换为 JPG 或 PNG。

支持 macOS / Linux / Windows。转换后端（自动选择）：
  1. pillow-heif（跨平台，需 `pip install pillow-heif`）
  2. macOS 自带的 sips（无需任何依赖）

示例：
  python3 heic2.py ~/Pictures/iphone                # 转成 jpg，输出到源文件旁边
  python3 heic2.py ~/Pictures -r -s                 # 递归，在每张图所在目录新建 jpg/ 存放（同 App）
  python3 heic2.py ~/Pictures -r -f png -o ./out    # 递归、转成 png、输出到 ./out
  python3 heic2.py a.heic b.HEIC -q 85              # 指定文件和 JPG 质量
  python heic2.py "D:\照片\*.heic"                  # Windows 下也可以用通配符
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HEIC_EXTS = {".heic", ".heif", ".hif"}


# ---------------------------------------------------------------- 终端输出
def _setup_console() -> dict[str, str]:
    """避免在 GBK / ASCII 等终端编码下因 emoji、中文而崩溃（如 Windows 重定向输出、LANG=C）。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    fancy = {"ok": "✅", "skip": "⏭️ ", "fail": "❌", "warn": "⚠️ ", "arrow": "→"}
    plain = {"ok": "[OK]", "skip": "[SKIP]", "fail": "[FAIL]", "warn": "[WARN]", "arrow": "->"}
    try:
        "".join(fancy.values()).encode(sys.stdout.encoding or "ascii")
        return fancy
    except (UnicodeEncodeError, LookupError):
        return plain


SYM = {"ok": "[OK]", "skip": "[SKIP]", "fail": "[FAIL]", "warn": "[WARN]", "arrow": "->"}


# ---------------------------------------------------------------- 后端
def _pillow_backend():
    try:
        import pillow_heif
        from PIL import Image, ImageOps
    except ImportError:
        return None
    pillow_heif.register_heif_opener()

    def convert(src: Path, dst: Path, fmt: str, quality: int) -> None:
        with Image.open(src) as im:
            exif = im.info.get("exif")
            icc = im.info.get("icc_profile")
            im = ImageOps.exif_transpose(im)
            kwargs = {}
            if icc:
                kwargs["icc_profile"] = icc
            if fmt == "jpg":
                if im.mode not in ("RGB", "L"):
                    im = im.convert("RGB")
                if exif:
                    kwargs["exif"] = exif
                im.save(dst, "JPEG", quality=quality, optimize=True, **kwargs)
            else:
                im.save(dst, "PNG", optimize=True, **kwargs)

    return "pillow-heif", convert


def _sips_backend():
    if sys.platform != "darwin" or not shutil.which("sips"):
        return None

    def convert(src: Path, dst: Path, fmt: str, quality: int) -> None:
        cmd = ["sips", "-s", "format", "jpeg" if fmt == "jpg" else "png"]
        if fmt == "jpg":
            cmd += ["-s", "formatOptions", str(quality)]
        cmd += [str(src), "--out", str(dst)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not dst.exists():
            raise RuntimeError((r.stderr or r.stdout).strip() or "sips 转换失败")

    return "sips", convert


def pick_backend(name: str):
    order = {"auto": [_pillow_backend, _sips_backend],
             "pillow": [_pillow_backend],
             "sips": [_sips_backend]}[name]
    for factory in order:
        b = factory()
        if b:
            return b
    raise RuntimeError("没有可用的转换后端：请运行 `pip install pillow-heif`（macOS 上也可直接使用 sips）。")


# ---------------------------------------------------------------- 文件收集
def collect(inputs: list[str], recursive: bool) -> list[tuple[Path, Path]]:
    """返回 (文件路径, 相对根目录) 列表，用于在输出目录中保留子目录结构。"""
    found: list[tuple[Path, Path]] = []
    expanded: list[str] = []
    for item in inputs:
        item = os.path.expanduser(item)
        # Windows 的 cmd / PowerShell 不会展开通配符，这里自己展开
        if not os.path.exists(item) and glob.has_magic(item):
            matches = sorted(glob.glob(item, recursive=True))
            if matches:
                expanded.extend(matches)
                continue
        expanded.append(item)

    for item in expanded:
        p = Path(item)
        if p.is_file():
            if p.suffix.lower() in HEIC_EXTS:
                found.append((p, p.parent))
        elif p.is_dir():
            it = p.rglob("*") if recursive else p.glob("*")
            for f in it:
                if f.is_file() and f.suffix.lower() in HEIC_EXTS and not f.name.startswith("._"):
                    found.append((f, p))
        else:
            print(f"{SYM['warn']} 路径不存在：{p}", file=sys.stderr)
    # 去重并排序
    seen, result = set(), []
    for f, root in sorted(found):
        key = f.resolve()
        if key not in seen:
            seen.add(key)
            result.append((f, root))
    return result


def target_path(src: Path, root: Path, out_dir: Path | None, fmt: str, subdir: bool = False) -> Path:
    if subdir:
        return src.parent / fmt / (src.stem + "." + fmt)
    if out_dir is None:
        return src.with_suffix("." + fmt)
    return (out_dir / src.relative_to(root)).with_suffix("." + fmt)


def convert_file(convert, src: Path, dst: Path, fmt: str, quality: int,
                 overwrite: bool = False, delete_source: bool = False) -> tuple[str, Exception | None]:
    """转换单个文件，返回 ("ok" | "skip" | "fail", 错误)。先写临时文件再改名，避免留下半截文件。"""
    if dst.exists() and not overwrite:
        return "skip", None
    tmp = dst.with_name(f".{dst.stem}.{os.getpid()}.{threading.get_ident()}.part{dst.suffix}")
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        convert(src, tmp, fmt, quality)
        os.replace(tmp, dst)
        if delete_source:
            src.unlink()
        return "ok", None
    except Exception as e:  # noqa: BLE001
        try:
            tmp.unlink()
        except OSError:
            pass
        return "fail", e


# ---------------------------------------------------------------- 主流程
def main() -> int:
    ap = argparse.ArgumentParser(description="批量将 HEIC/HEIF 转换为 JPG 或 PNG")
    ap.add_argument("inputs", nargs="+", help="HEIC 文件或包含 HEIC 的目录")
    ap.add_argument("-f", "--format", choices=["jpg", "png"], default="jpg", help="输出格式（默认 jpg）")
    where = ap.add_mutually_exclusive_group()
    where.add_argument("-o", "--output", help="输出到指定目录（保留子目录结构）")
    where.add_argument("-s", "--subdir", action="store_true",
                       help="在每张图所在目录新建 jpg/（或 png/）文件夹存放结果，与 App 行为一致")
    ap.add_argument("-q", "--quality", type=int, default=92, help="JPG 质量 1-100（默认 92）")
    ap.add_argument("-r", "--recursive", action="store_true", help="递归处理子目录")
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 4, help="并行任务数")
    ap.add_argument("--overwrite", action="store_true", help="覆盖已存在的输出文件（默认跳过）")
    ap.add_argument("--delete-source", action="store_true", help="转换成功后删除原 HEIC 文件（谨慎）")
    ap.add_argument("--backend", choices=["auto", "pillow", "sips"], default="auto", help="转换后端")
    args = ap.parse_args()
    SYM.update(_setup_console())

    if not 1 <= args.quality <= 100:
        ap.error("--quality 必须在 1-100 之间")

    try:
        backend_name, convert = pick_backend(args.backend)
    except RuntimeError as e:
        sys.exit(str(e))
    out_dir = Path(args.output).expanduser() if args.output else None
    files = collect(args.inputs, args.recursive)
    if not files:
        print("没有找到 HEIC/HEIF 文件。")
        return 0

    print(f"共 {len(files)} 个文件 {SYM['arrow']} {args.format.upper()}，后端：{backend_name}，并行：{args.jobs}")

    ok = skipped = failed = 0

    def job(src: Path, root: Path):
        dst = target_path(src, root, out_dir, args.format, args.subdir)
        status, err = convert_file(convert, src, dst, args.format, args.quality,
                                   args.overwrite, args.delete_source)
        return status, src, dst, err

    total = len(files)
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = [pool.submit(job, f, root) for f, root in files]
        for i, fut in enumerate(as_completed(futures), 1):
            status, src, dst, err = fut.result()
            if status == "ok":
                ok += 1
                print(f"[{i}/{total}] {SYM['ok']} {src.name} {SYM['arrow']} {dst}")
            elif status == "skip":
                skipped += 1
                print(f"[{i}/{total}] {SYM['skip']} 已存在，跳过：{dst}")
            else:
                failed += 1
                print(f"[{i}/{total}] {SYM['fail']} {src}：{err}", file=sys.stderr)

    print(f"\n完成：成功 {ok}，跳过 {skipped}，失败 {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
