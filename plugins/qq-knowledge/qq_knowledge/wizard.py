"""Three-step desktop onboarding; no QQ access before explicit user actions."""

from __future__ import annotations

import json
import os
import queue
import threading
import tkinter as tk
import uuid
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import RELEASE_VERSION
from . import onboarding as flow
from .config import Settings, _ids
from .db import KnowledgeBase
from .desktop import runtime_asset
from .integration import register, remove  # noqa: F401 -- compatibility for audit hooks
from .napcat import NapCatClient  # noqa: F401 -- compatibility for audit hooks
from .profile import data_directory, private_write, profile_settings, read_profile, save_profile
from .sync import sync_files, sync_recent

NAPCAT_REPOSITORY = "https://github.com/NapNeko/NapCatQQ"


class SourceCard(tk.Frame):
    """One focusable radio-like card; all of its visible area selects the source."""

    def __init__(self, parent, value, title, description, variable, move):
        super().__init__(
            parent,
            background="white",
            highlightthickness=2,
            highlightbackground="#dbe3ee",
            highlightcolor="#246bfd",
            takefocus=True,
            cursor="hand2",
        )
        self.value, self.variable = value, variable
        self.indicator_size = max(26, round(self.winfo_fpixels("16p")) + 6)
        self.indicator = tk.Canvas(
            self,
            width=self.indicator_size,
            height=self.indicator_size,
            background="white",
            highlightthickness=0,
            takefocus=False,
        )
        self.indicator.pack(side="left", padx=(16, 12))
        self.copy = tk.Frame(self, background="white")
        self.copy.pack(side="left", fill="both", expand=True, padx=(0, 16), pady=14)
        self.title = tk.Label(
            self.copy,
            text=title,
            background="white",
            foreground="#152c4a",
            font=("Microsoft YaHei UI", 12),
            anchor="w",
        )
        self.title.pack(anchor="w", fill="x")
        self.description = tk.Label(
            self.copy,
            text=description,
            background="white",
            foreground="#52647a",
            font=("Microsoft YaHei UI", 10),
            anchor="w",
            justify="left",
            wraplength=650,
        )
        self.description.pack(anchor="w", fill="x", pady=(5, 0))
        for widget in (self, self.indicator, self.copy, self.title, self.description):
            widget.bind("<Button-1>", self.select)
        self.bind("<space>", self.select)
        self.bind("<Return>", self.select)
        self.bind("<FocusIn>", lambda event: self.refresh())
        self.bind("<FocusOut>", lambda event: self.refresh())
        self.bind("<Configure>", self._resize)
        for key, delta in (("<Up>", -1), ("<Left>", -1), ("<Down>", 1), ("<Right>", 1)):
            self.bind(key, lambda event, d=delta: move(self.value, d))

    def select(self, event=None):
        self.focus_set()
        self.variable.set(self.value)
        return "break"

    def _resize(self, event):
        self.description.configure(wraplength=max(180, event.width - 90))
        self.refresh()

    def refresh(self):
        selected = self.variable.get() == self.value
        focused = self.focus_get() is self
        color = "#eef4ff" if selected else "white"
        border = "#246bfd" if selected else "#739cff" if focused else "#dbe3ee"
        self.configure(background=color, highlightbackground=border)
        for child in (self.indicator, self.copy, self.title, self.description):
            child.configure(background=color)
        self.indicator.delete("all")
        size = self.indicator_size
        self.indicator.create_oval(
            3, 3, size - 3, size - 3, outline="#246bfd" if selected else "#8091a8", width=2
        )
        if selected:
            inset = round(size * 0.31)
            self.indicator.create_oval(
                inset, inset, size - inset, size - inset, outline="", fill="#246bfd"
            )
        self.title.configure(foreground="#164fc9" if selected else "#152c4a")


class Wizard:
    def __init__(self, root: tk.Tk, *, folder: Path | None = None):
        self.root = root
        self.install_context = flow.managed_context() if folder is None else {}
        saved_folder = self.install_context.get("folder")
        self.base_folder = folder or (
            data_directory() if os.environ.get("QQK_DATA_DIR") else saved_folder or data_directory()
        )
        if saved_folder and self.base_folder.absolute() != saved_folder.absolute():
            self.install_context = {}
        self.folder = self.base_folder
        self.profile = self.folder / "profile.json"
        self.events = queue.Queue()
        self.busy = False
        self.page = "source"
        self.paths = ()
        self.choices = {}
        self.catalog_key = None
        self.source_cards = {}
        self.qq_connected = False
        self.source = tk.StringVar()
        self.mode = tk.StringVar(value="offline")
        self.groups = tk.StringVar()
        self.url = tk.StringVar(value="http://127.0.0.1:3000")
        self.token = tk.StringVar()
        self.hosts = tk.StringVar()
        self.count = tk.StringVar(value="50")
        self.max_files = tk.StringVar(value="100")
        self.download = tk.BooleanVar()
        self.authorized = tk.BooleanVar()
        self.metadata_consent = tk.BooleanVar()
        self.codex_consent = tk.BooleanVar()
        self.codex_path = tk.StringVar()
        self.query = tk.StringVar(value="连接池")
        self.status = tk.StringVar(value="只读检索 · 您决定哪些群可以使用")
        root.title(f"QQ Knowledge v{RELEASE_VERSION} · 您的群知识库")
        root.geometry("900x740")
        root.minsize(640, 520)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(
            ".", font=("Microsoft YaHei UI", 10), background="#f3f6fa", foreground="#152c4a"
        )
        style.configure("TButton", padding=(14, 9))
        style.configure(
            "Primary.TButton",
            background="#246bfd",
            foreground="white",
            font=("Microsoft YaHei UI", 11, "bold"),
        )
        style.map(
            "Primary.TButton",
            background=[("disabled", "#dce4ef"), ("active", "#1855cd")],
            foreground=[("disabled", "#7b8aa0")],
        )
        style.configure("Card.TFrame", background="white")
        style.configure("Card.TLabel", background="white")
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 21, "bold"))
        root.configure(background="#f3f6fa")
        header = ttk.Frame(root, padding=(28, 18, 28, 10))
        header.pack(fill="x")
        ttk.Label(header, text="QQ Knowledge", font=("Microsoft YaHei UI", 16, "bold")).pack(
            anchor="w"
        )
        self.steps = ttk.Label(header, text="")
        self.steps.pack(anchor="w", pady=(8, 0))
        middle = ttk.Frame(root)
        middle.pack(fill="both", expand=True, padx=28)
        self.canvas = tk.Canvas(middle, background="#f3f6fa", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(middle, orient="vertical", command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.configure(yscrollcommand=self._scroll_changed)
        self.body = ttk.Frame(self.canvas, padding=(0, 10, 14, 10))
        self.body_window = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._content_changed)
        self.canvas.bind("<Configure>", self._resize)
        root.bind("<MouseWheel>", self._wheel)
        root.bind("<FocusIn>", self._focus_visible, add="+")
        footer = ttk.Frame(root, padding=(28, 12, 28, 20))
        footer.pack(fill="x")
        self.notice = ttk.Label(footer, textvariable=self.status, wraplength=800)
        self.notice.pack(fill="x", pady=(0, 12))
        self.back = ttk.Button(footer, text="返回", command=self.go_back)
        self.back.pack(side="left")
        self.primary = ttk.Button(footer, style="Primary.TButton")
        self.primary.pack(side="right")
        self.source.trace_add("write", self._source_changed)
        root.bind("<Alt-Left>", lambda e: self.go_back())
        root.bind("<Return>", self._enter)
        root.protocol("WM_DELETE_WINDOW", self._close)
        root.report_callback_exception = lambda *args: self.status.set(
            "操作未完成，请检查输入后重试。"
        )
        self.drop = None
        try:
            from .filedrop import FileDrop

            self.drop = FileDrop(root, self._dropped)
        except (OSError, AttributeError):
            pass
        root.bind("<Destroy>", self._destroy, add="+")
        self._load()
        self.show_source() if not self.profile.exists() else self.show_home()
        self.poll_id = root.after(80, self._poll)

    def _destroy(self, event):
        if event.widget is self.root and self.drop:
            self.drop.close()

    def _dropped(self, paths):
        if self.busy or self.page not in ("import", "import-groups", "documents", "import-result"):
            self.status.set("请先选择“导入本地文件”，再拖入文件。")
            return
        if not paths:
            self.status.set("一次最多拖入20个文件，请分批导入。")
            return
        self._guard(lambda: self.accept_files(paths))()

    def _content_changed(self, event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _scroll_changed(self, first, last):
        self.scrollbar.set(first, last)
        bounds = self.canvas.bbox("all")
        overflow = bool(bounds and bounds[3] - bounds[1] > self.canvas.winfo_height() + 2)
        if overflow and not self.scrollbar.winfo_manager():
            self.scrollbar.pack(side="right", fill="y", before=self.canvas)
        elif not overflow and self.scrollbar.winfo_manager():
            self.scrollbar.pack_forget()

    def _primary_state(self):
        disabled = self.busy or (
            self.page == "source" and self.source.get() not in ("napcat", "offline", "demo")
        )
        self.primary.state(["disabled"] if disabled else ["!disabled"])

    def _source_changed(self, *args):
        for card in self.source_cards.values():
            card.refresh()
        self._primary_state()

    def _move_source(self, value, delta):
        values = tuple(self.source_cards)
        self.source_cards[values[(values.index(value) + delta) % len(values)]].select()
        return "break"

    def _resize(self, event):
        self.canvas.itemconfigure(self.body_window, width=event.width)
        self.notice.configure(wraplength=max(400, self.root.winfo_width() - 70))
        self.steps.configure(wraplength=max(280, self.root.winfo_width() - 56))
        for widget in self.body.winfo_children():
            if isinstance(widget, ttk.Label):
                widget.configure(wraplength=max(280, event.width - 40))
        for label, value in getattr(self, "metric_widgets", []):
            if value.winfo_exists():
                value.configure(wraplength=max(140, event.width - label.winfo_reqwidth() - 55))

    def _focus_visible(self, event):
        widget = event.widget
        parent = widget
        while parent is not None and parent is not self.body:
            parent = getattr(parent, "master", None)
        if parent is not self.body or self.body.winfo_height() <= self.canvas.winfo_height():
            return
        top = widget.winfo_rooty() - self.canvas.winfo_rooty()
        height = self.canvas.winfo_height()
        if top < 0 or top + widget.winfo_height() > height:
            y = widget.winfo_rooty() - self.body.winfo_rooty()
            self.canvas.yview_moveto(max(0, y - 20) / self.body.winfo_height())

    def _wheel(self, event):
        if self.scrollbar.winfo_manager():
            self.canvas.yview_scroll(-int(event.delta / 120), "units")

    def _enter(self, event):
        if not isinstance(
            self.root.focus_get(), (tk.Text, ttk.Checkbutton, ttk.Radiobutton, SourceCard)
        ):
            if not self.busy:
                self.primary.invoke()
            return "break"

    def _close(self):
        if self.busy:
            self.status.set("正在保存或检查，请等待当前操作完成后关闭。")
            return
        self.root.after_cancel(self.poll_id)
        self.root.destroy()

    def _load(self):
        if not self.profile.exists():
            return
        try:
            data = read_profile(self.profile)
            for var, key in (
                (self.mode, "mode"),
                (self.url, "napcat_url"),
                (self.count, "count"),
                (self.max_files, "max_files"),
            ):
                var.set(data.get(key, var.get()))
            self.groups.set(",".join(data["group_ids"]))
            self.hosts.set(",".join(data.get("allowed_download_hosts", [])))
            self.download.set(data.get("download", False))
        except Exception as exc:
            self.status.set(flow.setup_error(exc))

    def _page(self, page, title, subtitle, primary, command, step=0):
        if self.busy:
            return False
        self.page = page
        self.source_cards = {}
        self.metric_widgets = []
        for child in self.body.winfo_children():
            child.destroy()
        self.canvas.yview_moveto(0)
        self.steps.configure(
            text=f"第 {step} 步 / 共 3 步    选择来源  →  配置来源  →  连接 Codex"
            if step
            else "只读群知识库 · 数据保存在本机"
        )
        ttk.Label(self.body, text=title, style="Title.TLabel").pack(anchor="w", pady=(8, 12))
        self._text(subtitle)
        self.primary.configure(text=primary, command=self._guard(command))
        self.back.state(["disabled"] if page in ("source", "home") else ["!disabled"])
        self._primary_state()
        return True

    def _guard(self, command):
        def invoke():
            if self.busy:
                return
            try:
                command()
            except Exception as exc:
                self.status.set(flow.setup_error(exc))

        return invoke

    def _text(self, text):
        width = self.canvas.winfo_width()
        label = ttk.Label(
            self.body,
            text=text,
            wraplength=max(280, width - 40) if width > 1 else 790,
            justify="left",
        )
        label.pack(anchor="w", fill="x", pady=(0, 14))
        return label

    def _entry(self, label, variable, parent=None, secret=False):
        parent = parent or self.body
        ttk.Label(parent, text=label).pack(anchor="w", pady=(8, 3))
        entry = ttk.Entry(parent, textvariable=variable, show="●" if secret else "")
        entry.pack(fill="x", pady=(0, 8))
        return entry

    def _secondary(self, text, command):
        ttk.Button(self.body, text=text, command=self._guard(command)).pack(anchor="w", pady=6)

    def show_source(self):
        if not self._page(
            "source",
            "从哪里开始？",
            "选择一种知识来源。稍后可以更换，或继续添加内容。",
            "继续",
            self.choose_source,
            1,
        ):
            return
        for value, title, description in (
            ("napcat", "连接 QQ 群", "连接已有的本机 QQ 同步服务，逐个选择授权群"),
            ("offline", "导入本地文件", "聊天记录目前支持 JSONL，也可导入文档和代码"),
            ("demo", "体验演示", "使用合成讨论试用检索，不连接 QQ"),
        ):
            card = SourceCard(self.body, value, title, description, self.source, self._move_source)
            card.pack(fill="x", pady=6)
            self.source_cards[value] = card
            card.refresh()
        self._primary_state()
        if self.profile.exists():
            self._secondary("返回我的知识库", self.show_home)

    def choose_source(self):
        source = self.source.get()
        self.authorized.set(False)
        self.metadata_consent.set(False)
        self.choices = {}
        self.paths = ()
        if source == "napcat":
            self.mode.set("napcat")
            self.show_qq()
            self.probe()
        elif source == "offline":
            self.mode.set("offline")
            self.show_import()
        elif source == "demo":
            self._page(
                "demo",
                "先体验，再决定",
                "演示包含两个虚构群的合成讨论，可搜索“连接池”，查看后续纠正与引用。\n不会连接 QQ。已有知识库会保留，演示单独存放。",
                "开始演示",
                self.demo,
                2,
            )
        else:
            self.status.set("请先选择一种知识来源。")

    def show_qq(self, available=None):
        self._page(
            "qq",
            "连接您的 QQ 群",
            "只有您勾选并授权的群，才能读取消息和文件。",
            "检测本机服务",
            self.probe,
            2,
        )
        if available is False:
            self._text(
                "尚未连接 QQ 同步服务\nNapCat 的安装、更新和基本配置由 NapCat 项目维护。完成后回到这里重新检测。"
                "\nNapCat 是第三方项目，并非 QQ 官方接口。"
            )
            self._secondary(
                "打开 NapCat 项目仓库",
                lambda: webbrowser.open(NAPCAT_REPOSITORY),
            )
            self._secondary("改用离线导入", self._choose_offline)
            self.primary.configure(text="重新检测连接")
        elif available:
            self._text("发现本机服务。下一步只读取可选群名称，不会读取聊天内容。")
            self._entry("连接口令（从同步服务设置中复制；已保存时可留空）", self.token, secret=True)
            ttk.Checkbutton(
                self.body,
                text="我同意读取群名称和群号，用于选择（不读取聊天内容）",
                variable=self.metadata_consent,
            ).pack(anchor="w", pady=12)
            self.primary.configure(text="读取可选群", command=self._guard(self.catalog))
        self._secondary("高级设置", self.advanced)

    def _choose_offline(self):
        self.source.set("offline")
        self.choose_source()

    def probe(self):
        url, selected = self.url.get(), self.source.get() == "napcat"
        self._run(
            "正在检查本机服务…",
            lambda: flow.probe_service(url, selected=selected),
            self.show_qq,
        )

    def catalog(self):
        consent = self.metadata_consent.get()
        if not consent:
            raise flow.SetupError("metadata_consent")
        url, entered, profile = self.url.get(), self.token.get(), self.profile
        self.catalog_key = (url, entered)

        def action():
            return flow.group_catalog(
                url, flow.connection_token(profile, entered), consented=consent
            )

        self._run("正在读取可选群名称…", action, self.show_groups)

    def show_groups(self, result):
        self._page(
            "groups",
            "选择允许检索的群",
            "默认不选择任何群。授权后可在设置中撤销，已有索引会立即受新白名单限制。",
            "保存授权并继续",
            self.save_qq,
            2,
        )
        self._group_choices(result["groups"])
        if result.get("truncated"):
            self._text("列表只显示前256个群。其余群可在高级设置中手动添加。")
        self._authorization()
        self._secondary("高级设置", self.advanced)

    def _group_choices(self, groups):
        self.choices = {gid: tk.BooleanVar(value=False) for gid in groups}
        for gid, name in groups.items():
            ttk.Checkbutton(self.body, text=f"{name}  ·  {gid}", variable=self.choices[gid]).pack(
                anchor="w", pady=7
            )

    def _authorization(self):
        self.authorized.set(False)
        ttk.Separator(self.body).pack(fill="x", pady=12)
        ttk.Checkbutton(
            self.body,
            text="我已获得所选群的检索及向 Codex 提供内容的授权",
            variable=self.authorized,
        ).pack(anchor="w", pady=8)

    def _selected(self):
        ids = tuple(gid for gid, var in self.choices.items() if var.get())
        if not ids or not self.authorized.get():
            raise flow.SetupError("choose_groups")
        return ids

    def _values(self, groups, mode):
        return dict(
            mode=mode,
            groups=",".join(groups),
            url=self.url.get(),
            token=self.token.get() or None,
            hosts=self.hosts.get(),
            count=int(self.count.get()),
            max_files=int(self.max_files.get()),
            download=self.download.get(),
            authorized=self.authorized.get(),
        )

    def save_qq(self):
        ids = self._selected()
        if self.catalog_key != (self.url.get(), self.token.get()):
            raise flow.SetupError("settings_changed")
        values, profile = self._values(ids, "napcat"), self.profile

        def action():
            token = flow.connection_token(profile, values["token"] or "")
            settings = Settings(profile.parent / "index.sqlite3", ids, values["url"], token, ())
            flow.verify_selected_groups(settings)
            return save_profile(profile, **values)

        def done(result):
            self.qq_connected = True
            self.token.set("")
            self._load()
            self.show_codex()
            self.status.set("授权已保存。尚未读取消息；完成后可在首页点击“立即同步”。")

        self._run("正在验证所选群并安全保存授权…", action, done)

    def show_import(self):
        self._page(
            "import",
            "导入本地知识",
            "聊天记录目前仅支持 JSONL（UTF-8，每行一条消息），不支持直接读取其他 QQ 导出格式。\n文档支持文本 PDF、DOCX、ZIP 中支持的文件，以及文本、Markdown 和代码配置。\n扫描 PDF 无文字识别；旧 DOC、RAR/7z 和嵌套 ZIP 不解析。一次最多20个文件、合计20 MB。",
            "选择文件",
            self.pick_files,
            2,
        )
        self._text("文件选择后先预览来源，再由您确认授权。不会连接 QQ。")
        self._text(
            "也可以将文件拖到此窗口。" if self.drop else "当前环境未启用拖放，请点击“选择文件”。"
        )

    def pick_files(self):
        paths = filedialog.askopenfilenames(
            parent=self.root,
            title="选择获准导入的文件",
            filetypes=[
                (
                    "支持的知识文件",
                    "*.jsonl *.pdf *.docx *.zip *.txt *.md *.py *.js *.yaml *.toml *.json",
                ),
                ("所有文件", "*.*"),
            ],
        )
        if paths:
            self.accept_files(paths)

    def accept_files(self, paths):
        files, kind = flow.selected_files(paths)
        self.paths = files
        if kind == "messages":
            self._run(
                "正在预览文件中的群来源（尚未导入）…",
                lambda: flow.preview_messages(files),
                self.show_import_groups,
            )
        else:
            self._page(
                "documents",
                "这些文件来自哪个群？",
                f"已选择 {len(files)} 个文档或代码文件。请输入所属群号，以便保留准确来源。",
                "确认授权并导入",
                self.import_documents,
                2,
            )
            self._entry("文件所属群号", self.groups)
            self._authorization()

    def show_import_groups(self, result):
        self._page(
            "import-groups",
            "确认导入范围",
            f"已选择 {len(self.paths)} 个消息文件。请勾选允许导入的群。",
            "确认授权并导入",
            self.import_messages,
            2,
        )
        self._group_choices(result["groups"])
        if result["invalid"] or result["truncated"]:
            self._text(
                f"预览发现 {result['invalid']} 条坏记录。"
                + ("预览范围有限，未列出的群不会导入。" if result["truncated"] else "")
                + "导入后会报告实际结果。"
            )
        self._authorization()
        self._secondary("重新选择文件", self.pick_files)

    def import_messages(self):
        self._import(self._selected())

    def import_documents(self):
        ids = _ids(self.groups.get())
        if len(ids) != 1 or not self.authorized.get():
            raise flow.SetupError("choose_groups")
        self._import(ids, ids[0])

    def _import(self, ids, document_group=""):
        files, profile = self.paths, self.profile
        values = self._values(ids, "offline")
        # Adding files to an existing library retains its previously authorized groups.
        if profile.exists():
            old = read_profile(profile)
            ids = tuple(dict.fromkeys((*old["group_ids"], *ids)))
            values.update(
                mode=old["mode"],
                groups=",".join(ids),
                token=None,
                url=old["napcat_url"],
                hosts=",".join(old["allowed_download_hosts"]),
                count=old["count"],
                max_files=old["max_files"],
                download=old["download"],
            )

        def action():
            save_profile(profile, **values)
            flow.record_activity(profile, "import")
            result = flow.import_selection(files, profile, document_group=document_group)
            flow.record_activity(profile, "import", result)
            return result

        def done(result):
            summary = flow.import_summary(result)
            if (
                result.get("malformed")
                or result.get("failed")
                or not (result.get("imported") or result.get("complete"))
            ):
                self._page(
                    "import-result", "请查看导入结果", summary, "继续连接 Codex", self.show_codex, 2
                )
                self._secondary("重新选择文件", self.show_import)
            else:
                self.show_codex()
            self.status.set(summary)

        self._run("正在导入已授权内容…", action, done)

    def demo(self):
        folder = self.base_folder
        if (folder / "profile.json").exists() or (folder / "index.sqlite3").exists():
            folder = folder / "demos" / uuid.uuid4().hex
        profile = folder / "profile.json"

        def action():
            save_profile(profile, mode="offline", groups="10001,10002", authorized=True)
            flow.record_activity(profile, "demo")
            result = flow.import_selection((runtime_asset("demo.jsonl"),), profile)
            flow.record_activity(profile, "demo", result)
            return result

        def done(result):
            self.folder, self.profile = folder, profile
            self._load()
            self.show_codex()
            self.status.set("合成演示：" + flow.import_summary(result))

        self._run("正在准备合成演示，不连接 QQ…", action, done)

    def show_codex(self):
        if self.folder != self.base_folder:
            self._page(
                "codex",
                "演示知识库已就绪",
                "已有知识库和 Codex 接入保持不变。此独立演示仅供本地试用，避免替换您的正式接入。",
                "查看演示知识库",
                self.show_home,
                3,
            )
            self._secondary("返回原知识库", self.return_original)
            return
        self._page(
            "codex",
            "让 Codex 使用您的知识库",
            "连接后，Codex 可以检索授权范围内的讨论，并给出可追溯的引用。",
            "连接 Codex",
            self.connect,
            3,
        )
        found = flow.discover_codex()
        self._text(
            "已找到 Codex。连接时会检查知识库能否正常检索。"
            if found
            else "还没有找到 Codex。请先安装并打开 Codex，然后回来连接。"
        )
        if not found:
            self._secondary(
                "打开 Codex 安装说明",
                lambda: webbrowser.open("https://developers.openai.com/codex/app/windows"),
            )
        ttk.Checkbutton(
            self.body,
            text="允许连接 Codex 并安装检索说明；原配置会先备份",
            variable=self.codex_consent,
        ).pack(anchor="w", pady=16)
        self._text(
            "不会修改其他项目的说明文件。已被您修改的检索说明不会自动覆盖。\n连接成功后，请重启 Codex。"
        )
        self._secondary("暂不连接，先查看知识库", self.show_home)
        self._secondary("高级设置", self.advanced)

    def connect(self):
        if self.folder != self.base_folder:
            self.status.set("请返回原知识库连接 Codex，独立演示不替换原接入。")
            return
        consent, path, profile = self.codex_consent.get(), self.codex_path.get(), self.profile

        def done(result):
            if (
                not result.get("registered")
                or not result.get("mcp_ok")
                or result.get("tool_count") != 6
            ):
                self.status.set("接入尚未完成，请重新检查 Codex 连接。")
                return
            self.show_home()
            self.status.set(
                f"已连接 Codex，六个检索工具检查通过。索引含 {result.get('messages', 0)} 条消息。请重启 Codex；实际回答仍需在客户端验证。"
            )

        self._run(
            "正在检查检索能力、备份配置并连接 Codex…",
            lambda: flow.connect_codex(
                profile,
                consented=consent,
                codex=Path(path) if path else None,
                codex_home=self.install_context.get("codex_home"),
                skills_home=self.install_context.get("skills_home"),
            ),
            done,
        )

    def show_home(self):
        if not self._page(
            "home",
            "您的知识库",
            "只检索明确授权的内容。索引覆盖有限，空结果不代表群内没有相关讨论。",
            "正在检查…",
            self.show_source,
        ):
            return
        self.metrics = {}
        self.metric_titles = {}
        self.home_title = self.body.winfo_children()[0]
        for key, label in (
            ("codex", "Codex"),
            ("source", "知识来源"),
            ("groups", "已授权群"),
            ("messages", "已索引消息"),
            ("files", "已索引文件"),
            ("sync", "最近操作"),
        ):
            card = ttk.Frame(self.body, style="Card.TFrame", padding=(16, 8))
            card.pack(fill="x", pady=3)
            title = ttk.Label(card, text=label, style="Card.TLabel", width=13)
            title.pack(side="left", anchor="n")
            self.metric_titles[key] = title
            var = tk.StringVar(value="正在检查…")
            self.metrics[key] = var
            wrap = max(140, self.canvas.winfo_width() - title.winfo_reqwidth() - 55)
            value = ttk.Label(card, textvariable=var, style="Card.TLabel", wraplength=wrap)
            value.pack(side="left", fill="x", expand=True)
            self.metric_widgets.append((title, value))
        self.home_actions = ttk.Frame(self.body)
        self.home_actions.pack(fill="x", pady=8)

        def done(data):
            self.metrics["codex"].set("已连接" if data["registered"] else "未连接")
            authorized = data["authorized_groups"]
            has_content = bool(data["messages"] or data["files"])
            if data["is_demo"]:
                self.home_title.configure(text="演示知识库")
                source = "演示模式 · 仅合成数据，不连接 QQ"
                action, command = "测试检索", self.show_search
                self.metric_titles["sync"].configure(text="演示准备")
            elif not authorized:
                source = "未授权 · 请先选择并授权知识来源"
                action, command = "选择知识来源", self.show_source
            elif data["mode"] == "offline":
                source = "已导入 · 本地离线知识库" if has_content else "未导入 · 尚无可检索内容"
                action, command = "添加文件", self.show_import
                self.metric_titles["sync"].configure(text="最近导入")
            else:
                source = (
                    ("已连接 · 本机 QQ 同步服务" if has_content else "已连接 · 尚未同步内容")
                    if self.qq_connected
                    else "未连接 · 本次尚未验证"
                )
                action, command = "立即同步", self.sync
                self.metric_titles["sync"].configure(text="最近同步或导入")
            self.metrics["source"].set(source)
            self.primary.configure(text=action, command=self._guard(command))
            for key, field in (
                ("groups", "authorized_groups"),
                ("messages", "messages"),
                ("files", "files"),
                ("sync", "last_sync"),
            ):
                self.metrics[key].set(str(data[field]))
            if not data["is_demo"]:
                ttk.Button(
                    self.home_actions, text="测试检索", command=self._guard(self.show_search)
                ).pack(side="left", padx=(0, 8))
            ttk.Button(
                self.home_actions, text="设置", command=self._guard(self.show_settings)
            ).pack(side="left")

        self._run(
            "正在检查本地知识库与 Codex 接入…",
            lambda: flow.home_status(self.profile, verify_connection=True),
            done,
        )

    def sync(self):
        data = read_profile(self.profile)
        if data["mode"] == "offline":
            self.show_import()
            return
        profile = self.profile

        def action():
            settings = profile_settings(profile)
            messages = sync_recent(settings, count=data["count"])
            files = sync_files(settings, max_files=data["max_files"], download=data["download"])
            combined = {"operation": "sync", "groups": {}}
            for gid in settings.group_ids:
                parts = [r.get("groups", {}).get(gid, {}) for r in (messages, files)]
                combined["groups"][gid] = {
                    "error": any(p.get("error") for p in parts),
                    "extraction_incomplete": any(
                        p.get("downloads_failed")
                        or p.get("extraction_incomplete")
                        or p.get("skipped")
                        for p in parts
                    ),
                }
            private_write(profile.parent / "last-sync.json", json.dumps(combined).encode())
            return messages, files

        def done(result):
            self.qq_connected = not any(
                v.get("error") for r in result for v in r.get("groups", {}).values()
            )
            summary = (
                "消息：" + flow.sync_summary(result[0]) + "\n文件：" + flow.sync_summary(result[1])
            )
            self.show_home()
            self.status.set(summary)

        self._run("正在只读同步授权群的近期消息和文件…", action, done)

    def show_search(self):
        self._page(
            "search",
            "试着找一条知识",
            "结果来自本机已授权索引，附有来源与附近讨论。",
            "搜索",
            self.search,
        )
        self._entry("关键词", self.query).focus_set()
        self.results = tk.Text(
            self.body,
            height=12,
            wrap="word",
            font=("Microsoft YaHei UI", 10),
            relief="flat",
            padx=12,
            pady=10,
        )
        self.results.pack(fill="both", expand=True)

    def search(self):
        query, profile = self.query.get().strip(), self.profile
        if not query:
            raise flow.SetupError("no_search_text")

        def action():
            with KnowledgeBase(flow.local_settings(profile)) as db:
                return [(hit, db.context(hit["uid"])) for hit in db.search(query)]

        def done(rows):
            self.results.delete("1.0", "end")
            if not rows:
                self.results.insert("end", "本地索引没有匹配。这不证明群中没有相关讨论。")
            for hit, context in rows:
                self.results.insert("end", f"{hit['citation']}\n{hit['content'][:800]}\n")
                for reply in (context or {}).get("nearby", []):
                    if reply["uid"] != hit["uid"]:
                        self.results.insert(
                            "end", f"上下文 {reply['citation']}\n{reply['content'][:500]}\n"
                        )
                self.results.insert("end", "\n")

        self._run("正在检索本地知识库…", action, done)

    def show_settings(self):
        self._page(
            "settings",
            "知识库设置",
            "更换来源或重新选择授权群；已有索引仍保留在本机。",
            "更换来源 / 调整授权",
            self.show_source,
        )
        self._secondary("连接或修复 Codex", self.show_codex)
        self._secondary("管理现有授权群", self.manage_groups)
        self._secondary("高级设置", self.advanced)
        self._secondary("移除 Codex 接入（保留知识库）", self.disconnect)
        if self.folder != self.base_folder:
            self._secondary("返回原知识库", self.return_original)

    def manage_groups(self):
        data = read_profile(self.profile)
        self._page(
            "authorization",
            "管理已有授权",
            "请重新勾选要保留的群。未勾选的群将立即无法检索；本机旧索引不会自动删除。",
            "保存授权范围",
            self.save_authorization,
        )
        self._group_choices({gid: "已保存的群" for gid in data["group_ids"]})
        self._authorization()

    def save_authorization(self):
        ids = self._selected()
        data, profile = read_profile(self.profile), self.profile
        self._run(
            "正在更新授权范围…",
            lambda: save_profile(
                profile,
                mode=data["mode"],
                groups=",".join(ids),
                url=data["napcat_url"],
                hosts=",".join(data["allowed_download_hosts"]),
                count=data["count"],
                max_files=data["max_files"],
                download=data["download"],
                authorized=True,
            ),
            lambda result: self.show_home(),
        )

    def return_original(self):
        self.folder = self.base_folder
        self.profile = self.folder / "profile.json"
        self._load()
        self.show_home()

    def advanced(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("高级设置")
        dialog.geometry("650x620")
        dialog.transient(self.root)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill="both", expand=True)
        variables = {
            key: tk.StringVar(value=var.get())
            for key, var in (
                ("url", self.url),
                ("hosts", self.hosts),
                ("count", self.count),
                ("max_files", self.max_files),
                ("codex_path", self.codex_path),
            )
        }
        for key, label in (
            ("url", "NapCat 本机 HTTP 地址"),
            ("hosts", "批准的 HTTPS 文件下载域名（精确匹配，逗号分隔）"),
            ("count", "每群近期消息上限（1–100）"),
            ("max_files", "每群文件上限（1–1000）"),
            ("codex_path", "Codex 可执行文件（可留空自动检测）"),
        ):
            self._entry(label, variables[key], frame)
        download = tk.BooleanVar(value=self.download.get())
        ttk.Checkbutton(
            frame, text="同步时下载文件正文（必须先批准精确域名）", variable=download
        ).pack(anchor="w")
        manual = tk.StringVar()
        self._entry("群列表不兼容时：手动添加候选群号（不会自动授权）", manual, frame)
        ttk.Label(
            frame,
            text="令牌由 Windows 用户凭证保护加密保存，不写入公开日志。\n关闭窗口取消更改；应用后仍需在向导中确认授权。",
            wraplength=600,
        ).pack(anchor="w", pady=8)

        def apply():
            from .napcat import validate_loopback_url

            validate_loopback_url(variables["url"].get())
            int(variables["count"].get())
            int(variables["max_files"].get())
            ids = _ids(manual.get())
            for key, var in variables.items():
                getattr(self, key).set(var.get())
            self.download.set(download.get())
            dialog.destroy()
            if ids and self.source.get() == "napcat":
                self.catalog_key = (self.url.get(), self.token.get())
                self.show_groups({"groups": {gid: "手动添加的群" for gid in ids}})
                self._entry("连接口令（已保存时可留空）", self.token, secret=True)
                # Manual identifiers need consent, but not a metadata catalog request.
                self.catalog_key = None
                self.primary.configure(command=self._guard(self.save_manual))
            self.status.set("高级设置已应用到当前向导，保存授权后生效。")

        ttk.Button(frame, text="应用到当前向导", command=self._guard(apply)).pack(
            anchor="e", pady=10
        )
        dialog.bind("<Escape>", lambda e: dialog.destroy())

    def save_manual(self):
        self.catalog_key = (self.url.get(), self.token.get())
        self.save_qq()

    def disconnect(self):
        if messagebox.askyesno(
            "移除接入",
            "仅移除本程序管理的接入和未修改的检索说明，保留知识库。继续？",
            parent=self.root,
        ):
            self._run("正在移除接入…", lambda: remove(self.profile), lambda r: self.show_home())

    def go_back(self):
        if self.busy:
            return
        if self.page in ("settings", "search", "codex") and self.profile.exists():
            self.show_home()
        elif self.page not in ("source", "home"):
            self.show_source()

    def _run(self, label, fn, callback=lambda result: None):
        if self.busy:
            return
        self.busy = True
        self.status.set(label)
        self.primary.state(["disabled"])
        self.back.state(["disabled"])

        def worker():
            try:
                self.events.put((fn(), callback, False))
            except Exception as exc:
                self.events.put((flow.setup_error(exc), callback, True))

        threading.Thread(target=worker, daemon=True).start()

    def _poll(self):
        try:
            while True:
                result, callback, failed = self.events.get_nowait()
                self.busy = False
                self._primary_state()
                self.back.state(["disabled"] if self.page in ("source", "home") else ["!disabled"])
                if failed:
                    self.status.set(result)
                else:
                    self.status.set("操作完成。")
                    callback(result)
        except queue.Empty:
            pass
        self.poll_id = self.root.after(80, self._poll)


def main():
    root = tk.Tk()
    try:
        Wizard(root)
    except Exception:
        root.withdraw()
        messagebox.showerror(
            "无法打开知识库",
            "安装信息或数据目录未通过安全检查。请打开当前已安装版本，或从完整安装包修复。原配置没有被覆盖。",
            parent=root,
        )
        root.destroy()
        raise SystemExit(2) from None
    root.mainloop()
