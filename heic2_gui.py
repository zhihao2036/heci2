#!/usr/bin/env python3
"""HEIC 转换：跨平台图形界面（Windows / Linux / macOS）。

和 macOS 版 App 一样：选择或拖入 HEIC 图片/文件夹，自动查找其中的 HEIC，
在每张图所在目录下新建 jpg/（或 png/）文件夹存放结果。

运行：pip install pillow-heif tkinterdnd2   # tkinterdnd2 可选，用于拖放
      python heic2_gui.py
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import heic2

try:  # 拖放支持是可选的
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:  # noqa: BLE001
    TkinterDnD = None

APP_NAME = "HEIC 转换"
STATUS_TEXT = {"pending": "", "ok": "完成", "skip": "已存在，跳过", "fail": "失败"}


def resource(name: str) -> str:
    """找到随程序打包的资源文件（兼容 PyInstaller）。"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    for p in (os.path.join(base, name), os.path.join(base, "docs", name)):
        if os.path.exists(p):
            return p
    return ""


def open_in_file_manager(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.items: list[dict] = []          # {src, iid, status}
        self.known: set[str] = set()
        self.events: queue.Queue = queue.Queue()
        self.running = False
        self.scanning = 0
        self.finished = 0

        self.fmt = tk.StringVar(value="jpg")
        self.quality = tk.IntVar(value=92)
        self.recursive = tk.BooleanVar(value=True)
        self.overwrite = tk.BooleanVar(value=False)

        try:
            self.backend_name, self.convert = heic2.pick_backend("auto")
        except RuntimeError as e:
            messagebox.showerror(APP_NAME, str(e))
            raise SystemExit(1)

        self._setup_window()
        self._build_ui()
        self._refresh()
        self.root.after(80, self._poll)

    # ------------------------------------------------------------ 界面
    def _setup_window(self) -> None:
        r = self.root
        r.title(APP_NAME)
        r.geometry("780x560")
        r.minsize(660, 460)
        icon = resource("icon.png")
        if icon:
            try:
                self._icon = tk.PhotoImage(file=icon)
                r.iconphoto(True, self._icon)
            except tk.TclError:
                pass
        style = ttk.Style(r)
        if sys.platform.startswith("linux") and "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=30)
        style.configure("Big.TButton", padding=(18, 6))
        style.configure("Hint.TLabel", foreground="#888")
        style.configure("Title.TLabel", font=("TkDefaultFont", 11, "bold"))

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=14)
        outer.pack(fill="both", expand=True)

        # 顶部：数量 + 按钮
        top = ttk.Frame(outer)
        top.pack(fill="x")
        self.count_label = ttk.Label(top, style="Title.TLabel")
        self.count_label.pack(side="left")
        self.clear_btn = ttk.Button(top, text="清空", command=self.clear)
        self.clear_btn.pack(side="right")
        self.add_dir_btn = ttk.Button(top, text="添加文件夹…", command=self.choose_dir)
        self.add_dir_btn.pack(side="right", padx=(0, 6))
        self.add_files_btn = ttk.Button(top, text="添加图片…", command=self.choose_files)
        self.add_files_btn.pack(side="right", padx=(0, 6))

        # 中间：文件列表（为空时显示提示）
        mid = ttk.Frame(outer)
        mid.pack(fill="both", expand=True, pady=10)
        self.tree = ttk.Treeview(mid, columns=("name", "folder", "status"), show="headings", selectmode="none")
        self.tree.heading("name", text="文件", anchor="w")
        self.tree.heading("folder", text="所在文件夹", anchor="w")
        self.tree.heading("status", text="状态", anchor="w")
        self.tree.column("name", width=190, minwidth=120, anchor="w")
        self.tree.column("folder", width=380, minwidth=150, anchor="w")
        self.tree.column("status", width=110, minwidth=80, anchor="w", stretch=False)
        self.tree.tag_configure("ok", foreground="#1a9e3f")
        self.tree.tag_configure("skip", foreground="#888888")
        self.tree.tag_configure("fail", foreground="#d63333")
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        dnd_tip = "把 HEIC 图片或文件夹拖到这里，或点右上角按钮添加" if TkinterDnD else "点右上角按钮添加 HEIC 图片或文件夹"
        self.hint = ttk.Label(
            mid, justify="center", style="Hint.TLabel",
            text=f"{dnd_tip}\n\n会自动查找其中的 HEIC，并在每张图所在目录下\n新建「jpg」（或「png」）文件夹存放结果",
        )

        # 选项
        opts = ttk.Frame(outer)
        opts.pack(fill="x")
        ttk.Label(opts, text="格式").pack(side="left")
        self.fmt_btns = [
            ttk.Radiobutton(opts, text="JPG", value="jpg", variable=self.fmt, command=self._refresh),
            ttk.Radiobutton(opts, text="PNG", value="png", variable=self.fmt, command=self._refresh),
        ]
        for b in self.fmt_btns:
            b.pack(side="left", padx=(6, 0))
        self.q_label = ttk.Label(opts, text="质量")
        self.q_label.pack(side="left", padx=(22, 6))
        self.q_value = ttk.Label(opts, width=4, text=str(self.quality.get()))
        self.q_scale = ttk.Scale(opts, from_=50, to=100, length=130, command=self._on_quality)
        self.q_scale.set(self.quality.get())
        self.q_scale.pack(side="left")
        self.q_value.pack(side="left", padx=(6, 0))
        self.overwrite_cb = ttk.Checkbutton(opts, text="覆盖已有文件", variable=self.overwrite)
        self.overwrite_cb.pack(side="right")
        self.recursive_cb = ttk.Checkbutton(opts, text="包含子文件夹", variable=self.recursive)
        self.recursive_cb.pack(side="right", padx=(0, 14))

        # 底部
        bottom = ttk.Frame(outer)
        bottom.pack(fill="x", pady=(12, 0))
        self.start_btn = ttk.Button(bottom, text="开始转换", style="Big.TButton", command=self.start)
        self.start_btn.pack(side="right")
        self.reveal_btn = ttk.Button(bottom, text="打开输出文件夹", command=self.reveal)
        self.progress = ttk.Progressbar(bottom, mode="determinate")
        self.summary = ttk.Label(bottom, style="Hint.TLabel")
        self.summary.pack(side="left")

        if TkinterDnD:
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind("<<Drop>>", self._on_drop)

    def _on_quality(self, value: str) -> None:
        v = int(float(value))
        self.quality.set(v)
        self.q_value.configure(text=str(v))

    def _on_drop(self, event) -> str:
        self.add_paths(self.root.tk.splitlist(event.data))
        return event.action

    def _refresh(self) -> None:
        n = len(self.items)
        busy = self.running or self.scanning > 0
        self.count_label.configure(text=f"共 {n} 张 HEIC" if n else "添加 HEIC 图片")
        if n:
            self.hint.place_forget()
        else:
            self.hint.place(relx=0.5, rely=0.5, anchor="center")

        state = ["disabled"] if self.running else ["!disabled"]
        for w in (self.add_files_btn, self.add_dir_btn, self.clear_btn, self.overwrite_cb,
                  self.recursive_cb, *self.fmt_btns):
            w.state(state)
        jpg = self.fmt.get() == "jpg"
        self.q_scale.state(["!disabled"] if jpg and not self.running else ["disabled"])
        for w in (self.q_label, self.q_value):
            w.configure(foreground="" if jpg else "#aaa")
        self.start_btn.state(["disabled"] if busy or not n else ["!disabled"])
        self.start_btn.configure(text="转换中…" if self.running else "开始转换")

        if self.running:
            self.reveal_btn.pack_forget()
            self.summary.pack_forget()
            self.progress.configure(maximum=max(n, 1), value=self.finished)
            self.progress.pack(side="left", fill="x", expand=True, padx=(0, 12))
        else:
            self.progress.pack_forget()
            self.summary.pack(side="left")
            has_output = any(i["status"] in ("ok", "skip") for i in self.items)
            if has_output and self.finished:
                self.reveal_btn.pack(side="right", padx=(0, 8))
            else:
                self.reveal_btn.pack_forget()

    # ------------------------------------------------------------ 添加文件
    def choose_files(self) -> None:
        paths = filedialog.askopenfilenames(
            title="选择 HEIC 图片",
            filetypes=[("HEIC 图片", "*.heic *.HEIC *.heif *.HEIF *.hif"), ("所有文件", "*.*")],
        )
        self.add_paths(paths)

    def choose_dir(self) -> None:
        path = filedialog.askdirectory(title="选择包含 HEIC 的文件夹", mustexist=True)
        if path:
            self.add_paths([path])

    def add_paths(self, paths) -> None:
        paths = [p for p in paths if p]
        if not paths or self.running:
            return
        self.scanning += 1
        self.summary.configure(text="正在查找 HEIC…")
        self._refresh()
        recursive = self.recursive.get()

        def scan():
            found = heic2.collect(list(paths), recursive)
            self.events.put(("found", [f for f, _ in found]))

        threading.Thread(target=scan, daemon=True).start()

    def clear(self) -> None:
        if self.running:
            return
        self.tree.delete(*self.tree.get_children())
        self.items.clear()
        self.known.clear()
        self.finished = 0
        self.summary.configure(text="")
        self._refresh()

    # ------------------------------------------------------------ 转换
    def start(self) -> None:
        if self.running or not self.items:
            return
        self.running = True
        self.finished = 0
        for it in self.items:
            self._set_status(it, "pending")
        self._refresh()

        fmt, quality, overwrite = self.fmt.get(), self.quality.get(), self.overwrite.get()
        jobs = [(idx, it["src"]) for idx, it in enumerate(self.items)]

        def work(job):
            idx, src = job
            dst = heic2.target_path(src, src.parent, None, fmt, subdir=True)
            status, err = heic2.convert_file(self.convert, src, dst, fmt, quality, overwrite)
            self.events.put(("result", idx, status, str(err) if err else ""))

        def run():
            with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
                list(pool.map(work, jobs))
            self.events.put(("finished",))

        threading.Thread(target=run, daemon=True).start()

    def _set_status(self, it: dict, status: str, msg: str = "") -> None:
        it["status"] = status
        text = STATUS_TEXT[status] + (f"：{msg}" if msg else "")
        self.tree.set(it["iid"], "status", text)
        self.tree.item(it["iid"], tags=(status,))

    def _poll(self) -> None:
        try:
            while True:
                ev = self.events.get_nowait()
                if ev[0] == "found":
                    self.scanning -= 1
                    added = 0
                    for src in ev[1]:
                        key = os.path.normcase(str(src.resolve()))
                        if key in self.known:
                            continue
                        self.known.add(key)
                        iid = self.tree.insert("", "end", values=(src.name, str(src.parent), ""))
                        self.items.append({"src": src, "iid": iid, "status": "pending"})
                        added += 1
                    if self.scanning == 0:
                        self.summary.configure(text="" if added or self.items else "所选位置中没有找到 HEIC 图片")
                elif ev[0] == "result":
                    _, idx, status, msg = ev
                    self._set_status(self.items[idx], status, msg)
                    self.finished += 1
                    self.progress.configure(value=self.finished)
                    continue  # 进度条单独更新，避免每张图都重排界面
                elif ev[0] == "finished":
                    self.running = False
                    c = {s: sum(1 for i in self.items if i["status"] == s) for s in ("ok", "skip", "fail")}
                    self.summary.configure(
                        text=f"完成：成功 {c['ok']}，跳过 {c['skip']}，失败 {c['fail']}",
                        foreground="#d63333" if c["fail"] else "",
                    )
                self._refresh()
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    def reveal(self) -> None:
        fmt = self.fmt.get()
        dirs = sorted({i["src"].parent / fmt for i in self.items if i["status"] in ("ok", "skip")})
        dirs = [d for d in dirs if d.is_dir()]
        if not dirs:
            return
        if len(dirs) <= 3:
            for d in dirs:
                open_in_file_manager(d)
        else:
            open_in_file_manager(Path(os.path.commonpath([str(d) for d in dirs])))


def main() -> None:
    if sys.platform.startswith("win"):  # 高分屏下不模糊
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass
    root = TkinterDnD.Tk() if TkinterDnD else tk.Tk()
    app = App(root)
    if len(sys.argv) > 1:  # 支持把文件拖到 exe 图标上 / 命令行传入路径
        app.add_paths(sys.argv[1:])
    root.mainloop()


if __name__ == "__main__":
    main()
