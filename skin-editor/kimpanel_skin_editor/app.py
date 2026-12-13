"""kimpanel 皮肤编辑器 — 皮肤库 + 独立编辑器窗口。"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tkinter as tk
from dataclasses import replace
from tkinter import ttk, colorchooser, filedialog, messagebox, font as tkfont

from PIL import Image, ImageTk, ImageDraw, ImageChops

from .model import Skin, FIELD_DEFS, FIELD_DEFS_BY_KEY
from . import storage, generator


class ToolTip:
    """鼠标悬停时显示的浮动提示框。"""

    def __init__(self, widget, text: str):
        self.widget = widget
        self.text = text
        self.tip_window = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)
        # 字段重建会销毁控件，此时不会触发 <Leave>，绑定 <Destroy> 防止浮窗永久残留
        widget.bind("<Destroy>", self._hide)

    def _show(self, event=None):
        if self.tip_window or not self.text:
            return
        if not self.widget.winfo_exists():
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 2
        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        label = tk.Label(tw, text=self.text, justify="left",
                         background="#ffffe0", relief="solid", borderwidth=1,
                         font=("Sans", 9), wraplength=350)
        label.pack()

    def _hide(self, event=None):
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None


def _get_system_fonts() -> list[str]:
    try:
        out = subprocess.check_output(
            ["fc-list", "--format=%{family[0]}\n"],
            text=True, timeout=5, stderr=subprocess.DEVNULL,
        )
        fonts: set[str] = set()
        for line in out.splitlines():
            for f in line.split(","):
                f = f.strip()
                if f:
                    fonts.add(f)
        return sorted(fonts)
    except Exception:
        return ["Sans", "Serif", "Monospace"]


_SYSTEM_FONTS = _get_system_fonts()


_GNOME_SHELL_MAJOR: int | None = None


def _gnome_shell_major() -> int | None:
    """当前 GNOME Shell 主版本号（拿不到返回 None）。"""
    global _GNOME_SHELL_MAJOR
    if _GNOME_SHELL_MAJOR is None:
        try:
            out = subprocess.check_output(["gnome-shell", "--version"], text=True,
                                          timeout=5, stderr=subprocess.DEVNULL)
            m = re.match(r"[^0-9]*(\d+)", out.strip())
            _GNOME_SHELL_MAJOR = int(m.group(1)) if m else 0
        except Exception:
            _GNOME_SHELL_MAJOR = 0
    return _GNOME_SHELL_MAJOR or None


def _gsettings_get(key: str) -> str:
    try:
        out = subprocess.check_output(["gsettings", "get", "org.gnome.desktop.interface", key],
                                      text=True, timeout=5, stderr=subprocess.DEVNULL)
        return out.strip().strip("'")
    except Exception:
        return ""


def _system_is_dark() -> bool:
    return _gsettings_get("color-scheme") == "prefer-dark"


# org.gnome.desktop.interface accent-color 的取值 → 近似色（预览用，实际由 Shell 决定）
_ACCENT_HEX = {
    "blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800",
    "orange": "#ed5b00", "red": "#e62d42", "pink": "#d56199", "purple": "#9141ac",
    "slate": "#6f8396",
}


def _system_accent_hex() -> str:
    return _ACCENT_HEX.get(_gsettings_get("accent-color"), "#3584e4")


def _contrast_fg(color: str) -> str:
    """给强调色挑一个可读的黑/白前景（近似 -st-accent-fg-color）。"""
    r, g, b, _ = generator._hex_to_rgba(color)
    return "#000000" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#ffffff"


def _active_colors(skin: Skin, over: str) -> tuple[str, str]:
    """选中项的背景/文字色；「系统强调色」模式按系统强调色近似。"""
    if skin.highlight_bg_mode == "系统强调色":
        bg = _blend_hex(_system_accent_hex(), over)
        return bg, _contrast_fg(bg)
    bg = _blend_hex(skin.active_bg, over)
    return bg, _blend_hex(skin.active_text, bg)


def _tk_weight(skin: Skin) -> str:
    """Tk 只支持 normal/bold，映射规则与写进 GSettings 的 Pango 字重保持一致。"""
    return "bold" if generator.pango_weight_keyword(skin) in (
        "Bold", "Semi-Bold", "Extra-Bold", "Heavy") else "normal"


def _blend_hex(fg: str, over: str) -> str:
    """把带 alpha 的颜色合成到背景色上，返回 #rrggbb（Tk canvas 不支持 alpha）。"""
    fr, fg_g, fb, fa = generator._hex_to_rgba(fg)
    br, bg_g, bb, ba = generator._hex_to_rgba(over)
    if ba < 1.0:
        br, bg_g, bb, _ = generator._hex_to_rgba("#e8e8ed")
    r = int(fr * fa + br * (1 - fa))
    g = int(fg_g * fa + bg_g * (1 - fa))
    b = int(fb * fa + bb * (1 - fa))
    return f"#{r:02x}{g:02x}{b:02x}"


def _check_install_prereq(parent=None) -> bool:
    """安装前检查扩展目录与 GLib 工具。"""
    if not storage.kimpanel_installed():
        messagebox.showerror(
            "未检测到 kimpanel 扩展",
            "未找到目录：\n" + storage.kimpanel_ext_dir() +
            "\n\n请先安装 GNOME kimpanel 扩展：\n"
            "https://github.com/wengxt/gnome-shell-extension-kimpanel",
            parent=parent)
        return False
    if not shutil.which("glib-compile-schemas"):
        messagebox.showerror(
            "缺少依赖",
            "未找到 glib-compile-schemas。请安装 GLib 工具：\n"
            "  Arch/Manjaro : sudo pacman -S glib2\n"
            "  Debian/Ubuntu: sudo apt install libglib2.0-bin\n"
            "  Fedora       : sudo dnf install glib2\n"
            "  openSUSE     : sudo zypper install glib2-tools",
            parent=parent)
        return False
    return True


def _run_install_script(out_dir: str, parent=None):
    """运行导出目录里的 install.sh，成功返回输出文本，失败返回 None。"""
    try:
        proc = subprocess.run(
            ["bash", os.path.join(out_dir, "install.sh")],
            capture_output=True, text=True, timeout=120)
    except Exception as e:
        messagebox.showerror("安装失败", str(e), parent=parent)
        return None
    if proc.returncode != 0:
        messagebox.showerror("安装脚本返回错误",
                             (proc.stdout or "") + "\n" + (proc.stderr or ""),
                             parent=parent)
        return None
    return proc.stdout or ""


def _reload_kimpanel_extension(parent=None):
    """重载 kimpanel 扩展（禁用+启用会重新读取 stylesheet.css）。"""
    ext_id = generator.KIMPANEL_UUID
    if shutil.which("gnome-extensions"):
        try:
            subprocess.run(["gnome-extensions", "disable", ext_id],
                           capture_output=True, timeout=15, check=True)
            subprocess.run(["gnome-extensions", "enable", ext_id],
                           capture_output=True, timeout=15, check=True)
            messagebox.showinfo("已重载", "kimpanel 扩展已重新加载，新皮肤应已生效。", parent=parent)
            return
        except Exception:
            pass
    messagebox.showinfo(
        "需手动重载",
        "自动重载失败。请注销重新登录，或按 Alt+F2 输入 r 回车后重启 GNOME Shell。",
        parent=parent)


def _ordered_field_keys() -> list[str]:
    """界面展示顺序。

    这只是一份"偏好顺序"：FIELD_DEFS 里新增但没写进来的字段会自动追加到末尾，
    不会再像以前那样静默不显示。
    """
    preferred = [
        "panel_bg_mode", "bg_color", "panel_image_path",
        "highlight_bg_mode", "active_bg", "highlight_image_path",
        "image_opacity",
        "text_color", "hover_color", "active_text",
        "font_family", "font_size", "font_bold", "font_weight",
        "border_radius", "shadow_blur", "shadow_offset_y", "shadow_alpha",
        "panel_border_width", "panel_border_color",
        "content_padding", "item_radius", "item_padding_v", "item_padding_h",
        "vertical",
        "follow_system", "dark_bg_color", "dark_text_color", "dark_hover_color",
        "dark_active_bg", "dark_active_text", "dark_panel_border_color",
    ]
    keys = [k for k in preferred if k in FIELD_DEFS_BY_KEY]
    keys += [f.key for f in FIELD_DEFS if f.key not in preferred]
    return keys


# =========================================================================
# 编辑器窗口（Toplevel）
# =========================================================================
class EditorWindow:
    def __init__(self, parent: tk.Tk, skin: Skin, on_save_callback=None):
        self.parent = parent
        self.original_name = skin.name
        self.on_save_callback = on_save_callback
        self.skin = skin
        self.vars: dict[str, tk.Variable] = {}
        self._swatches: dict[str, tk.Label] = {}
        self._loading = False
        self._rebuilding = False
        self._modified = False
        self._preview_after = None

        self.win = tk.Toplevel(parent)
        self.win.title(f"编辑皮肤 — {skin.name}")
        screen_w = self.win.winfo_screenwidth()
        screen_h = self.win.winfo_screenheight()
        win_w = min(1320, screen_w - 80)
        win_h = min(880, screen_h - 80)
        x = max(0, (screen_w - win_w) // 2)
        y = max(0, (screen_h - win_h) // 2)
        self.win.geometry(f"{win_w}x{win_h}+{x}+{y}")
        self.win.minsize(min(960, screen_w - 80), min(640, screen_h - 80))
        self.win.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_style()
        self._build_layout()

        # _build_form 已经建好一次控件（此时用默认值）；这里灌入真实值，
        # 再重建一次让可见性规则与 panel_bg_mode 等取值一致。
        self._load_vars_from_skin()
        self._rebuild_fields()
        self.update_preview()
        self._modified = False

    def _build_style(self):
        bg = "#f4f5f7"
        fg = "#1d1d1f"
        self.win.configure(background=bg)
        style = ttk.Style(self.win)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=bg, foreground=fg, font=("Sans", 10))
        style.configure("TLabelframe", background=bg, foreground=fg, font=("Sans", 10, "bold"),
                        borderwidth=1, relief="solid")
        style.configure("TLabelframe.Label", background=bg, foreground=fg, font=("Sans", 10, "bold"))
        style.configure("TFrame", background=bg)
        style.configure("Hint.TLabel", foreground="#787880", font=("Sans", 9))
        style.configure("Title.TLabel", font=("Sans", 13, "bold"), foreground="#1d1d1f", background=bg)
        style.configure("Warn.TLabel", foreground="#d32f2f", font=("Sans", 9))
        style.configure("Ok.TLabel", foreground="#2e7d32", font=("Sans", 9))
        style.configure("TButton", padding=(14, 6), font=("Sans", 10))
        style.configure("Accent.TButton", padding=(14, 6), font=("Sans", 10), foreground="#2563eb")
        style.configure("TEntry", fieldbackground="#ffffff", padding=4)
        style.configure("TSpinbox", fieldbackground="#ffffff", padding=10)
        style.map("TButton", background=[("active", "#e8e8ed")])

    def _build_layout(self):
        bar = ttk.Frame(self.win, padding=(12, 10))
        bar.pack(side="top", fill="x")
        self._title_label = ttk.Label(bar, text=f"编辑皮肤 — {self.skin.name}", style="Title.TLabel")
        self._title_label.pack(side="left")
        ttk.Button(bar, text="✕ 关闭", command=self._on_close).pack(side="right")

        paned = ttk.Panedwindow(self.win, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._build_form(paned)
        self._build_preview(paned)
        self.win.bind("<Map>", lambda e: self.win.after_idle(
            lambda: self._adjust_sash(paned)), add="+")

    def _adjust_sash(self, paned):
        """等窗口真正布局出宽度后再定分隔位置，否则 sashpos 会被忽略。"""
        try:
            w = paned.winfo_width()
        except tk.TclError:
            return
        if w < 400:
            self.win.after(80, lambda: self._adjust_sash(paned))
            return
        paned.sashpos(0, int(w * 0.5))

    # ----- 字段可见性规则 -----
    _FIELD_ORDER = _ordered_field_keys()

    # 这些字段一变就要重建表单（它们控制别的字段是否显示）
    _REBUILD_ON_CHANGE = {"panel_bg_mode", "highlight_bg_mode", "follow_system"}

    # 依赖其它字段取值的可见性规则；没有列出的字段始终可见
    _VISIBLE_WHEN = {
        "bg_color": lambda v: v["panel_bg_mode"] == "纯色",
        "panel_image_path": lambda v: v["panel_bg_mode"] == "自定义图片",
        "active_bg": lambda v: v["highlight_bg_mode"] == "纯色",
        # 强调色模式下前景由 -st-accent-fg-color 决定，不让用户瞎猜
        "active_text": lambda v: v["highlight_bg_mode"] != "系统强调色",
        "highlight_image_path": lambda v: v["highlight_bg_mode"] == "自定义图片",
        "image_opacity": lambda v: "自定义图片" in (
            v["panel_bg_mode"], v["highlight_bg_mode"]),
        "dark_bg_color": lambda v: v["follow_system"],
        "dark_text_color": lambda v: v["follow_system"],
        "dark_hover_color": lambda v: v["follow_system"],
        "dark_active_bg": lambda v: v["follow_system"],
        "dark_active_text": lambda v: v["follow_system"],
        "dark_panel_border_color": lambda v: v["follow_system"],
    }

    @classmethod
    def _visible_field_keys(cls, values: dict) -> list[str]:
        keys = []
        for key in cls._FIELD_ORDER:
            rule = cls._VISIBLE_WHEN.get(key)
            if rule is not None and not rule(values):
                continue
            keys.append(key)
        return keys

    def _build_form(self, parent):
        outer = ttk.LabelFrame(parent, text="自定义项", padding=4)
        parent.add(outer, weight=1)

        canvas = tk.Canvas(outer, highlightthickness=0, background="#f4f5f7")
        scroll = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        self.form = ttk.Frame(canvas)
        self.form.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win = canvas.create_window((0, 0), window=self.form, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        def _scroll(event):
            if event.num == 4:
                canvas.yview_scroll(-3, "units")
            elif event.num == 5:
                canvas.yview_scroll(3, "units")
            return "break"
        canvas.bind("<Button-4>", _scroll)
        canvas.bind("<Button-5>", _scroll)
        scroll.bind("<Button-4>", _scroll)
        scroll.bind("<Button-5>", _scroll)

        # ---- 永久行 ----
        name_row = ttk.Frame(self.form, padding=(6, 8, 6, 4))
        name_row.pack(fill="x")
        ttk.Label(name_row, text="皮肤名称", width=11).pack(side="left")
        self.name_var = tk.StringVar(value=self.skin.name)
        self.name_var.trace_add("write", lambda *_: self._on_change())
        ttk.Entry(name_row, textvariable=self.name_var, width=16,
                  font=("Sans", 11, "bold")).pack(side="left", fill="x", expand=True)

        ttk.Separator(self.form).pack(fill="x", pady=4)

        # ---- 动态字段区域 ----
        self.fields_frame = ttk.Frame(self.form)
        self.fields_frame.pack(fill="x")

        self._rebuild_fields()

    def _rebuild_fields(self):
        self._rebuilding = True

        # 先铺一层"皮肤当前值"，再用控件实时值覆盖。
        # 否则首屏不可见、之后才显示的字段（如 panel_image_path）会退回到字段默认值，
        # 把已保存的图片路径丢掉。
        saved = {f.key: getattr(self.skin, f.key) for f in FIELD_DEFS}
        for key, var in self.vars.items():
            if key not in FIELD_DEFS_BY_KEY:
                continue
            try:
                saved[key] = var.get()
            except (tk.TclError, ValueError):
                pass

        # 销毁旧 widget
        for w in self.fields_frame.winfo_children():
            w.destroy()
        self._swatches.clear()

        values = {
            "panel_bg_mode": self.vars["panel_bg_mode"].get()
            if "panel_bg_mode" in self.vars else "纯色",
            "highlight_bg_mode": self.vars["highlight_bg_mode"].get()
            if "highlight_bg_mode" in self.vars else "纯色",
            "follow_system": bool(self.vars["follow_system"].get())
            if "follow_system" in self.vars else False,
        }

        for key in self._visible_field_keys(values):
            self._build_field_row(FIELD_DEFS_BY_KEY[key], saved.get(key))

        self._rebuilding = False
        if hasattr(self, "preview_bg"):
            self._on_change()

    def _schedule_rebuild(self):
        if self._loading or self._rebuilding:
            return
        self.win.after_idle(self._rebuild_fields)

    def _add_help(self, row, text):
        if not text:
            return
        lbl = ttk.Label(row, text="?", style="Hint.TLabel", cursor="hand2")
        lbl.pack(side="left", padx=(4, 0))
        ToolTip(lbl, text)

    def _build_field_row(self, fdef, saved_value=None):
        row = ttk.Frame(self.fields_frame, padding=(6, 1))
        row.pack(fill="x")
        ttk.Label(row, text=fdef.label, width=11).pack(side="left")

        if fdef.kind == "color":
            default = saved_value if saved_value is not None else str(fdef.default)
            var = tk.StringVar(value=default)
            # 颜色值可能是 9 个字符（#RRGGBBAA），让它随行宽伸缩，窄窗口也不会被截断到看不清
            ttk.Entry(row, textvariable=var, width=9).pack(side="left", fill="x", expand=True)
            swatch = tk.Label(row, width=2, relief="solid", borderwidth=1)
            swatch.pack(side="left", padx=4)

            trans_var = tk.BooleanVar(value=var.get().strip().lower() == "transparent")
            var._saved_color = var.get() if not trans_var.get() else "#ffffff"

            def _toggle_trans(*_):
                if trans_var.get():
                    if var.get().strip().lower() != "transparent":
                        var._saved_color = var.get()
                    var.set("transparent")
                elif var.get().strip().lower() == "transparent":
                    var.set(getattr(var, "_saved_color", None) or "#ffffff")

            trans_var.trace_add("write", lambda *_a: _toggle_trans())
            ttk.Checkbutton(row, text="透明", variable=trans_var).pack(side="left", padx=2)

            def pick(v=var, tv=trans_var):
                cur = v.get().strip()
                init = cur[:7] if cur.startswith("#") and len(cur) >= 7 else "#ffffff"
                alpha = cur[7:9] if cur.startswith("#") and len(cur) == 9 else ""
                rgb = colorchooser.askcolor(color=init, parent=self.win)
                if rgb and rgb[1]:
                    v.set(rgb[1] + alpha)  # 保留原有 alpha，避免选色后透明度被清零
                    tv.set(False)

            ttk.Button(row, text="选色", width=4, command=pick).pack(side="left")
            var.trace_add("write", lambda *_a, v=var, s=swatch: self._sync_color(v, s))
            def _sync_trans_from_var(*_):
                is_trans = var.get().strip().lower() == "transparent"
                if is_trans != trans_var.get():
                    trans_var.set(is_trans)
            var.trace_add("write", lambda *_a: _sync_trans_from_var())
            self._sync_color(var, swatch)
            self._swatches[fdef.key] = swatch
            self._add_help(row, fdef.help)

        elif fdef.kind in ("int", "float"):
            default = saved_value if saved_value is not None else str(fdef.default)
            var = tk.StringVar(value=default)
            ttk.Spinbox(row, textvariable=var, width=7,
                        from_=fdef.minimum if fdef.minimum is not None else 0,
                        to=fdef.maximum if fdef.maximum is not None else 1000,
                        increment=0.05 if fdef.kind == "float" else 1).pack(side="left")
            self._add_help(row, f"{fdef.help}（范围 {fdef.minimum}~{fdef.maximum}）")

        elif fdef.kind == "bool":
            default = saved_value if saved_value is not None else bool(fdef.default)
            var = tk.BooleanVar(value=default)
            ttk.Checkbutton(row, variable=var).pack(side="left")
            self._add_help(row, fdef.help)

        elif fdef.kind == "choice":
            default = saved_value if saved_value is not None else str(fdef.default)
            var = tk.StringVar(value=default)
            if len(fdef.choices) > 4:
                # 选项太多（如字重 12 种）用单选框会溢出，改下拉框
                ttk.Combobox(row, textvariable=var, values=list(fdef.choices),
                             state="readonly", width=12).pack(side="left")
            else:
                for choice in fdef.choices:
                    ttk.Radiobutton(row, text=choice, variable=var,
                                    value=choice).pack(side="left", padx=2)
            if fdef.key in self._REBUILD_ON_CHANGE:
                var.trace_add("write", lambda *_: self._schedule_rebuild())
            self._add_help(row, fdef.help)

        elif fdef.kind == "font":
            default = saved_value if saved_value is not None else str(fdef.default)
            var = tk.StringVar(value=default)
            cb = ttk.Combobox(row, textvariable=var, values=_SYSTEM_FONTS,
                              state="normal", width=16)
            cb.pack(side="left")
            self._add_help(row, fdef.help)

        else:  # str
            default = saved_value if saved_value is not None else str(fdef.default)
            var = tk.StringVar(value=default)
            ttk.Entry(row, textvariable=var, width=14).pack(side="left", fill="x", expand=True)
            if "path" in fdef.key:
                ttk.Button(row, text="浏览", width=4,
                           command=lambda v=var: self._pick_file(v)).pack(side="left", padx=4)
            self._add_help(row, fdef.help)

        var.trace_add("write", lambda *_: self._on_change())
        self.vars[fdef.key] = var

    def _pick_file(self, var):
        path = filedialog.askopenfilename(
            title="选择图片", parent=self.win,
            filetypes=[("图片", "*.png *.jpg *.jpeg *.bmp"), ("所有文件", "*.*")])
        if path:
            var.set(path)

    def _sync_color(self, var, swatch):
        val = var.get().strip().lower()
        if val == "transparent":
            swatch.configure(background="white")
        else:
            try:
                swatch.configure(background=val[:7] if val.startswith("#") else "#ffffff")
            except tk.TclError:
                pass
        self._on_change()

    def _build_preview(self, parent):
        frame = ttk.LabelFrame(parent, text="实时预览 / 操作", padding=10)
        parent.add(frame, weight=1)

        title_row = ttk.Frame(frame)
        title_row.pack(anchor="w", fill="x")
        ttk.Label(title_row, text="模拟候选框效果：", style="Hint.TLabel").pack(side="left")
        self._layout_label = ttk.Label(title_row, text="", style="Hint.TLabel")
        self._layout_label.pack(side="left", padx=8)
        self._preview_dark_var = tk.BooleanVar(value=_system_is_dark())
        self._dark_toggle = ttk.Checkbutton(title_row, text="深色变体",
                                            variable=self._preview_dark_var,
                                            command=self._on_change)
        self._dark_toggle.pack(side="right")

        # -- 模拟候选框（高度随内容自适应，竖排不会被裁掉）--
        self.preview_bg = tk.Canvas(frame, width=346, height=140, highlightthickness=0,
                                    background="#e8e8ed")
        self.preview_bg.pack(fill="both", expand=True, pady=(0, 6))
        self.preview_bg.bind("<Configure>", lambda e: self._schedule_preview(150))

        # -- 字体效果预览（普通 / 选中 文字颜色对比）--
        ttk.Label(frame, text="字体效果预览", style="Hint.TLabel").pack(anchor="w")
        self.preview_font = tk.Canvas(frame, height=72, highlightthickness=0,
                                      background="#e8e8ed")
        self.preview_font.pack(fill="x")
        self.preview_font.bind("<Configure>", lambda e: self._schedule_preview(150))

        test_row = ttk.Frame(frame)
        test_row.pack(fill="x", pady=(6, 6))
        ttk.Label(test_row, text="测试输入:").pack(side="left")
        self._test_input_var = tk.StringVar(value="ni hao")
        self._test_input_var.trace_add("write", lambda *_: self._on_change())
        ttk.Entry(test_row, textvariable=self._test_input_var).pack(side="left", fill="x", expand=True, padx=4)

        ttk.Separator(frame).pack(fill="x", pady=6)

        self.warn_label = ttk.Label(frame, text="", style="Warn.TLabel",
                                    wraplength=300, justify="left")
        self.warn_label.pack(fill="x", pady=(0, 8))

        actions = ttk.Frame(frame)
        actions.pack(fill="x")
        ttk.Button(actions, text="保存到库", command=self.save_to_library).pack(fill="x", pady=3)
        ttk.Button(actions, text="导出皮肤包…", command=self.export_skin).pack(fill="x", pady=3)
        ttk.Button(actions, text="导出并立即安装", command=self.export_and_install).pack(fill="x", pady=3)
        ttk.Button(actions, text="查看生成的 CSS", command=self.show_css).pack(fill="x", pady=3)

        ttk.Label(frame, style="Hint.TLabel", wraplength=300, justify="left",
                  text=(
                      "操作规范：\n"
                      "1) 调整各项，预览实时变化。\n"
                      "2) 满意后『保存到库』。\n"
                      "3) 『导出皮肤包』生成可分享目录。\n"
                      "4) 『导出并立即安装』写入本机扩\n"
                      "   展目录并编译 schema。\n"
                      "5) 安装后需注销重新登录。\n"
                      "注意：预览为近似效果。"
                  )).pack(fill="x", pady=(12, 0))

    # ----- 数据同步 -----
    def _collect_skin(self) -> Skin:
        data = {"name": self.name_var.get().strip() or "未命名皮肤"}
        for fdef in FIELD_DEFS:
            if fdef.key not in self.vars:
                data[fdef.key] = getattr(self.skin, fdef.key)
                continue
            raw = self.vars[fdef.key].get()
            if fdef.kind == "int":
                data[fdef.key] = self._safe_int(raw, fdef)
            elif fdef.kind == "float":
                data[fdef.key] = self._safe_float(raw, fdef)
            elif fdef.kind == "bool":
                data[fdef.key] = bool(raw)
            else:
                data[fdef.key] = raw
        return Skin(**data)

    def _safe_int(self, raw, fdef):
        try:
            v = int(float(raw))
        except (TypeError, ValueError):
            v = int(fdef.default)
        if fdef.minimum is not None:
            v = max(v, int(fdef.minimum))
        if fdef.maximum is not None:
            v = min(v, int(fdef.maximum))
        return v

    def _safe_float(self, raw, fdef):
        try:
            v = float(raw)
        except (TypeError, ValueError):
            v = float(fdef.default) if fdef is not None else 0.0
        if fdef is not None and fdef.minimum is not None:
            v = max(v, float(fdef.minimum))
        if fdef is not None and fdef.maximum is not None:
            v = min(v, float(fdef.maximum))
        return round(v, 3)

    def _load_vars_from_skin(self):
        self._loading = True
        self.name_var.set(self.skin.name)
        for fdef in FIELD_DEFS:
            if fdef.key not in self.vars:
                continue
            self.vars[fdef.key].set(getattr(self.skin, fdef.key))
            if fdef.key in self._swatches:
                self._sync_color(self.vars[fdef.key], self._swatches[fdef.key])
        self._loading = False

    def _on_change(self):
        if self._loading or self._rebuilding:
            return
        self._modified = True
        self._schedule_preview()

    def _schedule_preview(self, delay: int = 80):
        """合并连续的变量变化，避免每敲一个字符就整屏重绘（图片模式下尤其慢）。"""
        if self._preview_after is not None:
            self.win.after_cancel(self._preview_after)
        self._preview_after = self.win.after(delay, self._run_preview)

    def _run_preview(self):
        self._preview_after = None
        self.update_preview()

    # ----- 预览 -----
    # ----- 预览 -----
    def update_preview(self, _event=None):
        """按生成的 CSS 语义绘制候选框：cover 填充、padding、圆角、选中/悬停。"""
        base_skin = self._collect_skin()
        self._update_warnings(base_skin)

        orientation = "【竖排】" if base_skin.vertical else "【横排】"
        skin = base_skin
        if base_skin.follow_system:
            dark = bool(self._preview_dark_var.get())
            self._dark_toggle.state(["!disabled"])
            self._layout_label.config(
                text=orientation + ("· 深色变体" if dark else "· 浅色变体"))
            if dark:
                skin = replace(
                    base_skin,
                    bg_color=base_skin.dark_bg_color,
                    text_color=base_skin.dark_text_color,
                    hover_color=base_skin.dark_hover_color,
                    active_bg=base_skin.dark_active_bg,
                    active_text=base_skin.dark_active_text,
                    panel_border_color=base_skin.dark_panel_border_color,
                )
        else:
            self._dark_toggle.state(["disabled"])
            self._layout_label.config(text=orientation)

        c = self.preview_bg
        c.delete("all")
        self._panel_tk = None
        self._hl_tks = []

        canvas_bg = "#e8e8ed"
        canvas_w = max(c.winfo_width(), 160)
        canvas_h = max(c.winfo_height(), 1)

        tf = self._preview_tkfont(skin)
        line_h = tf.metrics("linespace")

        cp = max(skin.content_padding, 0)
        ipad_h = max(skin.item_padding_h, 0)
        ipad_v = max(skin.item_padding_v, 0)
        item_h = line_h + 2 * ipad_v
        item_gap = 4

        labels = [f"{i + 1}.{t}" for i, t in enumerate(("你好", "拟好", "尼号", "泥嚎", "你嚎"))]
        item_ws = [tf.measure(lb) + 2 * ipad_h for lb in labels]
        preedit = self._test_input_var.get().strip() or "ni hao"
        preedit_w = tf.measure(preedit) + 8
        preedit_h = line_h + 4

        if skin.vertical:
            content_w = max([preedit_w] + item_ws)
            content_h = preedit_h + 6 + len(labels) * (item_h + item_gap)
        else:
            content_w = max(preedit_w, sum(item_ws) + item_gap * (len(labels) - 1))
            content_h = preedit_h + 6 + item_h

        box_w = min(content_w + 2 * cp + 2, max(canvas_w - 32, 100))
        box_h = content_h + 2 * cp + 2

        needed_h = box_h + 32
        if canvas_h < needed_h:
            c.configure(height=needed_h)

        box_x0 = max(4, (canvas_w - box_w) / 2)
        box_y0 = 14
        box_x1 = box_x0 + box_w
        box_y1 = box_y0 + box_h
        r = min(max(skin.border_radius, 0), int(min(box_w, box_h) // 2))

        # -- 阴影 --
        if skin.shadow_blur > 0:
            alpha = max(0.0, min(skin.shadow_alpha, 1.0))
            layers = min(max(skin.shadow_blur, 1), 12)
            for i in range(layers, 0, -1):
                frac = i / (layers + 1)
                g = int(255 - (255 - 40) * frac * alpha)
                expand = layers - i + 1
                self._round_rect(
                    c, box_x0 - expand, box_y0 + skin.shadow_offset_y - expand,
                    box_x1 + expand, box_y1 + skin.shadow_offset_y + expand,
                    r, fill=f"#{g:02x}{g:02x}{g:02x}", outline="")

        # -- 面板背景：图片模式用 cover 填满，与生成的 CSS 完全一致 --
        base_bg = canvas_bg
        drew_image = False
        if generator.panel_image_used(skin):
            try:
                img = self._cover_image(skin.panel_image_path, box_w, box_h,
                                        skin.image_opacity, r)
                self._panel_tk = ImageTk.PhotoImage(img)
                c.create_image(box_x0, box_y0, anchor="nw", image=self._panel_tk)
                drew_image = True
                base_bg = self._sample_color(img) or base_bg
            except Exception:
                drew_image = False
        if not drew_image:
            base_bg = _blend_hex(skin.bg_color, canvas_bg)
            if generator._hex_to_rgba(skin.bg_color)[3] > 0:
                self._round_rect(c, box_x0, box_y0, box_x1, box_y1, r,
                                 fill=base_bg, outline="")

        # -- 描边：只有真的设了描边才画（0 就是没有）--
        if skin.panel_border_width > 0:
            self._round_rect(c, box_x0, box_y0, box_x1, box_y1, r, fill="",
                             outline=_blend_hex(skin.panel_border_color, base_bg),
                             width=skin.panel_border_width)

        # -- 内容：预编辑文字 + 候选词（第 1 个演示选中，第 2 个演示悬停）--
        text_color = _blend_hex(skin.text_color, base_bg)
        hover_bg = _blend_hex(skin.hover_color, base_bg)
        active_bg, active_text = _active_colors(skin, base_bg)
        hl_path = skin.highlight_image_path if generator.highlight_image_used(skin) else ""

        x = box_x0 + cp + 2
        y = box_y0 + cp + 2
        c.create_text(x, y, text=preedit, fill=text_color, anchor="nw", font=tf)
        cursor_x = x + preedit_w - 6
        c.create_line(cursor_x, y + 1, cursor_x, y + line_h, fill=text_color, width=1)
        y += preedit_h + 6

        dropped = 0
        for i, (label, item_w) in enumerate(zip(labels, item_ws)):
            state = "active" if i == 0 else ("hover" if i == 1 else "")
            if skin.vertical:
                self._draw_item(c, x, y, item_w, item_h, skin, tf, label, state,
                                text_color, hover_bg, active_bg, active_text, hl_path)
                y += item_h + item_gap
            else:
                # +1 是容差：测量与实际绘制差一两个像素时不要把最后一个挤掉
                if x + item_w > box_x1 - cp + 1:
                    dropped = len(labels) - i
                    break
                self._draw_item(c, x, y, item_w, item_h, skin, tf, label, state,
                                text_color, hover_bg, active_bg, active_text, hl_path)
                x += item_w + item_gap

        if dropped:
            # 预览区宽度有限；真机上面板会继续变宽，这里用省略号说明后面还有候选词
            c.create_text(box_x1 - cp - 6, y + item_h / 2, text="…", anchor="e",
                          fill=text_color, font=tf)

        self._update_font_preview(skin, base_bg)

    def _preview_tkfont(self, skin: Skin) -> tkfont.Font:
        size = max(int(skin.font_size), 6)
        try:
            return tkfont.Font(family=skin.font_family, size=size, weight=_tk_weight(skin))
        except Exception:
            return tkfont.Font(family="Sans", size=size, weight="normal")

    def _cover_image(self, path: str, w, h, opacity: float, radius: int) -> Image.Image:
        """复刻 CSS 的 `background-size: cover`：等比放大填满后居中裁剪，再套圆角。"""
        w, h = max(int(w), 1), max(int(h), 1)
        with Image.open(path) as im:
            img = im.convert("RGBA")
        if img.width < 1 or img.height < 1:
            raise ValueError("空图片")
        scale = max(w / img.width, h / img.height)
        size = (max(int(img.width * scale), w), max(int(img.height * scale), h))
        img = img.resize(size, Image.LANCZOS)
        left = (img.width - w) // 2
        top = (img.height - h) // 2
        img = img.crop((left, top, left + w, top + h))
        if opacity < 1.0:
            r, g, b, a = img.split()
            a = ImageChops.multiply(
                a, Image.new("L", (w, h), int(max(0.0, min(1.0, opacity)) * 255)))
            img = Image.merge("RGBA", (r, g, b, a))
        ir = int(min(max(radius, 0), w // 2, h // 2))
        if ir > 0:
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=ir, fill=255)
            r, g, b, a = img.split()
            img = Image.merge("RGBA", (r, g, b, ImageChops.multiply(a, mask)))
        return img

    @staticmethod
    def _sample_color(img: Image.Image) -> str | None:
        """取图片平均色，用作叠加半透明高亮时的底色。"""
        try:
            r, g, b, a = img.convert("RGBA").resize((1, 1), Image.LANCZOS).getpixel((0, 0))
        except Exception:
            return None
        return f"#{r:02x}{g:02x}{b:02x}" if a > 0 else None

    def _draw_item(self, c, x, y, w, h, skin, tf, label, state,
                   text_color, hover_bg, active_bg, active_text, hl_path):
        r = max(0, min(skin.item_radius, int(w // 2), int(h // 2)))
        fill = text_color
        if state == "active":
            drawn = False
            if hl_path:
                try:
                    img = self._cover_image(hl_path, w, h, skin.image_opacity, r)
                    tk_img = ImageTk.PhotoImage(img)
                    self._hl_tks.append(tk_img)
                    c.create_image(x, y, anchor="nw", image=tk_img)
                    drawn = True
                except Exception:
                    drawn = False
            if not drawn:
                self._round_rect(c, x, y, x + w, y + h, r, fill=active_bg, outline="")
            fill = active_text
        elif state == "hover":
            self._round_rect(c, x, y, x + w, y + h, r, fill=hover_bg, outline="")
        c.create_text(x + skin.item_padding_h, y + h / 2, text=label,
                      fill=fill, anchor="w", font=tf)

    def _round_rect(self, c, x0, y0, x1, y1, r, **kw):
        r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
               x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
        return c.create_polygon(pts, smooth=True, **kw)

    def _update_font_preview(self, skin=None, base_bg=None):
        c = self.preview_font
        c.delete("all")
        skin = skin or self._collect_skin()
        tf = self._preview_tkfont(skin)
        line_h = tf.metrics("linespace")
        if c.winfo_height() < line_h * 2 + 56:
            c.configure(height=line_h * 2 + 56)

        canvas_bg = "#e8e8ed"
        # 用候选框/选中项的真实底色做衬底，否则深色皮肤的白字在这块浅灰画布上看不见。
        # base_bg 由 update_preview 传入（图片模式下是图片取样色），保证和候选框一致。
        panel_bg = base_bg or _blend_hex(skin.bg_color, canvas_bg)
        active_bg, _ = _active_colors(skin, panel_bg)
        sample = "候选词 ABC abc 123"
        pad = 3
        label_font = ("Sans", 9)

        y1 = 10
        tag = c.create_text(12, y1 + line_h / 2, text="普通:", fill="#666",
                            anchor="w", font=label_font)
        x1 = c.bbox(tag)[2] + 10
        w_sample = tf.measure(sample)
        c.create_rectangle(x1 - pad, y1 - pad, x1 + w_sample + pad, y1 + line_h + pad,
                           fill=panel_bg, outline="")
        c.create_text(x1, y1, text=sample, fill=_blend_hex(skin.text_color, panel_bg),
                      anchor="nw", font=tf)

        y2 = y1 + line_h + 12
        tag2 = c.create_text(12, y2 + line_h / 2, text="选中:", fill="#666",
                             anchor="w", font=label_font)
        x2 = c.bbox(tag2)[2] + 10
        c.create_rectangle(x2 - pad, y2 - pad, x2 + w_sample + pad, y2 + line_h + pad,
                           fill=active_bg, outline="")
        c.create_text(x2, y2, text=sample, fill=_active_colors(skin, panel_bg)[1],
                      anchor="nw", font=tf)

    def _update_warnings(self, skin):
        msgs = []
        for key in ("bg_color", "text_color", "hover_color", "active_bg", "active_text",
                    "panel_border_color"):
            if not self._valid_color(getattr(skin, key)):
                msgs.append(f"· 颜色 {key} 格式不正确")
        for mode_key, path_key, name in (
                ("panel_bg_mode", "panel_image_path", "候选框背景"),
                ("highlight_bg_mode", "highlight_image_path", "选中项背景")):
            if getattr(skin, mode_key) != "自定义图片":
                continue
            path = getattr(skin, path_key)
            if not path:
                msgs.append(f"· {name}：选了自定义图片但没指定文件，将回退为纯色")
            elif not os.path.isfile(path):
                msgs.append(f"· {name}：图片不存在 {path}，将回退为纯色")
        if not skin.font_family.strip():
            msgs.append("· 字体名为空，将回退到系统默认字体")
        if skin.font_weight not in (FIELD_DEFS_BY_KEY["font_weight"].choices or ()):
            msgs.append("· 字重取值非法，将回退为 normal")
        major = _gnome_shell_major()
        if major:
            if skin.highlight_bg_mode == "系统强调色" and major < 47:
                msgs.append(f"· 「系统强调色」需要 GNOME 47+（当前 {major}），选中项会显示为灰色")
            if skin.follow_system and major < 45:
                msgs.append(f"· light/dark 变体样式需要 GNOME 45+（当前 {major}），只会用到 stylesheet.css")
        self.warn_label.configure(text="\n".join(msgs))

    def _valid_color(self, v):
        v = str(v).strip().lower()
        if v == "transparent":
            return True
        if not v.startswith("#"):
            return False
        h = v[1:]
        return len(h) in (3, 6, 8) and all(ch in "0123456789abcdefABCDEF" for ch in h)

    # ----- 保存 / 导出 -----
    def _guard_valid(self, skin):
        self._update_warnings(skin)
        txt = self.warn_label.cget("text")
        if txt:
            return messagebox.askyesno("存在警告",
                                       "检测到以下问题：\n\n" + txt + "\n\n仍要继续吗？",
                                       parent=self.win)
        return True

    def _on_close(self):
        if self._modified:
            ret = messagebox.askyesnocancel(
                "未保存的更改",
                f"皮肤『{self.name_var.get() or self.skin.name}』有未保存的更改。\n是否保存再关闭？",
                parent=self.win)
            if ret is None:
                return
            # 保存失败（用户在警告框里放弃、或拒绝覆盖）就不关窗，避免悄悄丢改动
            if ret and not self.save_to_library():
                return
        self.win.destroy()

    def save_to_library(self) -> bool:
        skin = self._collect_skin()
        if not self._guard_valid(skin):
            return False
        if not self._save_library_sidecar(skin):
            return False
        messagebox.showinfo("已保存", f"皮肤『{skin.name}』已保存到库。", parent=self.win)
        return True

    def _save_library_sidecar(self, skin: Skin) -> bool:
        """存到皮肤库。改名时删掉旧文件，避免库里留下重复条目。"""
        new_path = storage.skin_path(skin.name)
        old_path = storage.skin_path(self.original_name)
        renamed = new_path != old_path
        if os.path.isfile(new_path) and (renamed or self.original_name != skin.name):
            if not messagebox.askyesno(
                    "覆盖确认",
                    f"皮肤库中已存在『{skin.name}』，是否覆盖它？",
                    parent=self.win):
                return False
        storage.save_skin(skin)
        if renamed and os.path.isfile(old_path):
            os.remove(old_path)
        self.original_name = skin.name
        self.skin = skin
        self.win.title(f"编辑皮肤 — {skin.name}")
        self._title_label.config(text=f"编辑皮肤 — {skin.name}")
        self._modified = False
        if self.on_save_callback:
            self.on_save_callback()
        return True

    def _do_export(self, skin: Skin, out_root: str):
        try:
            return storage.export_skin(skin, out_root)
        except Exception as e:
            messagebox.showerror("导出失败", str(e), parent=self.win)
            return None

    def export_skin(self):
        skin = self._collect_skin()
        if not self._guard_valid(skin):
            return None
        if not self._save_library_sidecar(skin):
            return None
        out = filedialog.askdirectory(title="选择导出目录", parent=self.win)
        if not out:
            return None
        path = self._do_export(skin, out)
        if path:
            messagebox.showinfo("导出成功",
                                f"皮肤已导出到：\n{path}\n\n进入该目录运行 ./install.sh 即可安装。",
                                parent=self.win)
        return path

    def export_and_install(self):
        skin = self._collect_skin()
        if not self._guard_valid(skin):
            return
        if not self._save_library_sidecar(skin):
            return
        if not _check_install_prereq(self.win):
            return
        if not messagebox.askyesno(
                "确认安装",
                f"将把皮肤『{skin.name}』写入本机 kimpanel 扩展目录、编译 schema，\n"
                "并把字体/横竖排写进 GSettings（会覆盖当前设置）。是否继续？",
                parent=self.win):
            return
        out_dir = self._do_export(skin, storage.data_dir())
        if not out_dir:
            return
        output = _run_install_script(out_dir, self.win)
        if output is None:
            return
        storage.set_current_theme(skin.name)
        if messagebox.askyesno(
                "安装成功",
                f"{output}\n是否立即重新加载 kimpanel 扩展（无需注销）？",
                parent=self.win):
            _reload_kimpanel_extension(parent=self.win)
        else:
            messagebox.showinfo("安装成功", "请注销并重新登录以生效。", parent=self.win)

    def show_css(self):
        skin = self._collect_skin()
        css = "\n\n".join(
            f"/* ===== {name} ===== */\n{content}"
            for name, content in generator.render_stylesheets(skin).items())
        win = tk.Toplevel(self.win)
        win.title(f"生成的 stylesheet.css — {skin.name}")
        win.geometry("680x560")
        txt = tk.Text(win, wrap="none", font=("Monospace", 10))
        txt.insert("1.0", css)
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True)


# =========================================================================
# 主窗口 — 皮肤库
# =========================================================================
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("kimpanel 皮肤编辑器")
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        win_w = max(680, min(1060, screen_w - 80))
        win_h = max(530, min(1060, screen_h - 80))
        x = max(0, (screen_w - win_w) // 2)
        y = max(0, (screen_h - win_h) // 2)
        self.geometry(f"{win_w}x{win_h}+{x}+{y}")
        self.minsize(680, 530)
        self._library_names: list[str] = []
        self._build_style()
        self._build_layout()
        self.refresh_library()
        self._check_environment()
        self._update_layout_status()

    def _build_style(self):
        bg = "#f4f5f7"
        fg = "#1d1d1f"
        self.configure(background=bg)
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=bg, foreground=fg, font=("Sans", 10))
        style.configure("TLabelframe", background=bg, foreground=fg, font=("Sans", 10, "bold"),
                        borderwidth=1, relief="solid")
        style.configure("TLabelframe.Label", background=bg, foreground=fg, font=("Sans", 10, "bold"))
        style.configure("TFrame", background=bg)
        style.configure("Hint.TLabel", foreground="#787880", font=("Sans", 9))
        style.configure("Title.TLabel", font=("Sans", 13, "bold"), foreground="#1d1d1f", background=bg)
        style.configure("Ok.TLabel", foreground="#2e7d32", font=("Sans", 9))
        style.configure("TButton", padding=(16, 8), font=("Sans", 10))
        style.configure("TEntry", fieldbackground="#ffffff", padding=4)

    def _build_layout(self):
        bar = ttk.Frame(self, padding=(12, 10))
        bar.pack(side="top", fill="x")
        ttk.Label(bar, text="kimpanel 皮肤编辑器", style="Title.TLabel").pack(side="left")
        # 链接先 pack 到右侧：pack 后装的控件在窗口变窄时先被压缩
        self._setup_kimpanel_link(bar)
        self.env_label = ttk.Label(bar, text="", style="Hint.TLabel")
        self.env_label.pack(side="right", padx=(14, 10))

        main = ttk.Frame(self, padding=(10, 0, 10, 10))
        main.pack(fill="both", expand=True)

        # 皮肤列表
        self.listbox = tk.Listbox(main, exportselection=False,
                                  font=("Sans", 11), borderwidth=0,
                                  highlightthickness=1, highlightcolor="#d0d0d5",
                                  highlightbackground="#d0d0d5")
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<Double-Button-1>", lambda e: self._edit_selected())

        # 按钮行
        btns = ttk.Frame(main)
        btns.pack(fill="x", pady=(10, 0))

        ttk.Button(btns, text="＋ 新建", command=self._new_skin).grid(row=0, column=0, sticky="ew", padx=3, pady=3)
        ttk.Button(btns, text="✎ 编辑", command=self._edit_selected).grid(row=0, column=1, sticky="ew", padx=3, pady=3)
        ttk.Button(btns, text="⧉ 复制", command=self._duplicate).grid(row=0, column=2, sticky="ew", padx=3, pady=3)
        ttk.Button(btns, text="✕ 删除", command=self._delete).grid(row=0, column=3, sticky="ew", padx=3, pady=3)
        btns.columnconfigure((0, 1, 2, 3), weight=1)

        install_row = ttk.Frame(main)
        install_row.pack(fill="x", pady=(3, 0))
        ttk.Button(install_row, text="⚡ 安装选中皮肤", command=self._install_selected).pack(fill="x", expand=True, padx=3, pady=3)

        # 导出 / 导入
        export_row = ttk.Frame(main)
        export_row.pack(fill="x", pady=(3, 0))
        ttk.Button(export_row, text="📦 导出皮肤包…",
                   command=self._export_selected).pack(side="left", fill="x", expand=True, padx=3, pady=3)
        ttk.Button(export_row, text="⬇ 导入皮肤…",
                   command=self._import_skin).pack(side="left", fill="x", expand=True, padx=3, pady=3)

        # 候选词排列
        layout_row = ttk.LabelFrame(main, text="候选词排列", padding=6)
        layout_row.pack(fill="x", pady=(8, 0))
        row = ttk.Frame(layout_row)
        row.pack(fill="x")
        self._layout_status = ttk.Label(row, text="", font=("Sans", 11))
        self._layout_status.pack(side="left", padx=(0, 10))
        ttk.Button(row, text="设为横排", command=self._set_layout_horizontal).pack(side="left", padx=2)
        ttk.Button(row, text="设为竖排", command=self._set_layout_vertical).pack(side="left", padx=2)

        ttk.Label(main, style="Hint.TLabel",
                  text="选择皮肤后点「编辑」或双击进入编辑器。\n库目录：~/.local/share/kimpanel-skin-editor/skins/").pack(fill="x", pady=(6, 0))

    def refresh_library(self, keep: str | None = None):
        """重新列出皮肤库，并尽量保留原来的选中项。"""
        if keep is None:
            keep = self._selected_name()
        self._library_names = storage.list_skins()
        self.listbox.delete(0, "end")
        current = storage.get_current_theme()
        for name in self._library_names:
            self.listbox.insert("end", f"* {name}" if name == current else name)
        if keep and keep in self._library_names:
            idx = self._library_names.index(keep)
            self.listbox.selection_set(idx)
            self.listbox.see(idx)

    def _selected_name(self):
        sel = self.listbox.curselection()
        if not sel:
            return None
        idx = sel[0]
        return self._library_names[idx] if idx < len(self._library_names) else None

    def _load_skin_or_warn(self, name: str):
        try:
            return storage.load_skin(name)
        except Exception as e:
            messagebox.showerror(
                "无法读取皮肤",
                f"皮肤文件『{name}』无法解析：\n{e}\n\n文件位置：{storage.skin_path(name)}\n\n"
                "可以把该文件移走后重新打开列表。")
            return None

    def _new_skin(self):
        EditorWindow(self, Skin(name=storage.unique_name("我的皮肤")),
                     on_save_callback=self._on_library_changed)

    def _edit_selected(self):
        name = self._selected_name()
        if not name:
            messagebox.showinfo("提示", "请先在列表中选择一个皮肤。")
            return
        skin = self._load_skin_or_warn(name)
        if skin is None:
            return
        EditorWindow(self, skin, on_save_callback=lambda: self._on_library_changed(name))

    def _on_library_changed(self, name: str | None = None):
        self.refresh_library(keep=name)

    def _duplicate(self):
        name = self._selected_name()
        if not name:
            messagebox.showinfo("提示", "请先选择要复制的皮肤。")
            return
        skin = self._load_skin_or_warn(name)
        if skin is None:
            return
        new = skin.copy_as(storage.unique_name(f"{name} 副本"))
        try:
            storage.save_skin(new)
        except Exception as e:
            messagebox.showerror("复制失败", str(e))
            return
        self.refresh_library(keep=storage.skin_key(new.name))

    def _delete(self):
        name = self._selected_name()
        if not name:
            messagebox.showinfo("提示", "请先选择要删除的皮肤。")
            return
        if not messagebox.askyesno("确认删除", f"确定删除皮肤『{name}』？此操作不可撤销。"):
            return
        try:
            storage.delete_skin(name)
        except Exception as e:
            messagebox.showerror("删除失败", str(e))
            return
        if storage.get_current_theme() == name:
            storage.set_current_theme("")  # 主题已删除，别再标记为"当前"
        self.refresh_library()

    def _export_selected(self):
        name = self._selected_name()
        if not name:
            messagebox.showinfo("提示", "请先选择要导出的皮肤。")
            return
        skin = self._load_skin_or_warn(name)
        if skin is None:
            return
        out = filedialog.askdirectory(title="选择导出目录")
        if not out:
            return
        try:
            path = storage.export_skin(skin, out)
        except Exception as e:
            messagebox.showerror("导出失败", str(e))
            return
        messagebox.showinfo("导出成功",
                            f"皮肤已导出到：\n{path}\n\n进入该目录运行 ./install.sh 即可安装。")

    def _import_skin(self):
        path = filedialog.askopenfilename(
            title="导入皮肤文件（skin.json 或导出的皮肤包里的 skin.json）",
            filetypes=[("皮肤文件", "*.json"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                skin = Skin.from_json(f.read())
        except Exception as e:
            messagebox.showerror("导入失败", f"无法解析该文件：\n{e}")
            return
        skin.name = storage.unique_name(skin.name)
        try:
            storage.save_skin(skin)
        except Exception as e:
            messagebox.showerror("导入失败", str(e))
            return
        self.refresh_library(keep=storage.skin_key(skin.name))
        messagebox.showinfo("已导入", f"已把『{skin.name}』导入皮肤库。")

    def _install_selected(self):
        name = self._selected_name()
        if not name:
            messagebox.showinfo("提示", "请先选择要安装的皮肤。")
            return
        skin = self._load_skin_or_warn(name)
        if skin is None:
            return
        if not _check_install_prereq(self):
            return
        if not messagebox.askyesno(
                "确认安装",
                f"将把皮肤『{name}』写入本机 kimpanel 扩展目录、编译 schema，\n"
                "并把字体/横竖排写进 GSettings（会覆盖当前设置）。是否继续？"):
            return
        try:
            out_dir = storage.export_skin(skin, storage.data_dir())
        except Exception as e:
            messagebox.showerror("导出失败", str(e))
            return
        output = _run_install_script(out_dir, self)
        if output is None:
            return
        storage.set_current_theme(name)
        self.refresh_library(keep=name)
        self._update_layout_status()
        if messagebox.askyesno(
                "安装成功",
                f"{output}\n是否立即重新加载 kimpanel 扩展（无需注销）？"):
            _reload_kimpanel_extension(parent=self)

    def _check_environment(self):
        # 顶部空间有限，用短标签；完整说明放在悬停提示里
        parts = []
        if storage.kimpanel_installed():
            parts.append("✓ kimpanel 扩展")
        else:
            parts.append("✗ 无 kimpanel 扩展")
        if shutil.which("glib-compile-schemas"):
            parts.append("✓ glib")
        else:
            parts.append("✗ 缺 glib")
        self.env_label.configure(text="    ".join(parts))
        ToolTip(self.env_label, "✓/✗ 表示是否检测到 kimpanel 扩展目录与 glib-compile-schemas")

    def _setup_kimpanel_link(self, parent):
        self.kimpanel_link = tk.Label(parent, text="安装 kimpanel 扩展",
                                      fg="#2563eb", cursor="hand2",
                                      font=("Sans", 9), bg="#f4f5f7")
        self.kimpanel_link.pack(side="right", padx=(0, 8))
        self.kimpanel_link.bind("<Button-1>", lambda e: self._open_kimpanel_url())

    def _open_kimpanel_url(self):
        import webbrowser
        webbrowser.open("https://extensions.gnome.org/extension/261/kimpanel/")

    def _read_layout(self) -> bool | None:
        try:
            out = subprocess.check_output(
                ["gsettings", "get", generator.SCHEMA_ID, "vertical"],
                text=True, timeout=5, stderr=subprocess.DEVNULL,
            )
            return out.strip() == "true"
        except Exception:
            return None

    def _update_layout_status(self):
        v = self._read_layout()
        if v is None:
            self._layout_status.config(text="未检测到 kimpanel 设置")
        else:
            self._layout_status.config(text="竖排" if v else "横排")

    def _set_layout(self, vertical: bool):
        try:
            subprocess.run(
                ["gsettings", "set", generator.SCHEMA_ID, "vertical",
                 "true" if vertical else "false"],
                check=True, timeout=10, capture_output=True, text=True)
        except Exception as e:
            detail = (getattr(e, "stderr", "") or str(e)).strip()
            messagebox.showerror(
                "设置失败",
                f"写入 GSettings 失败：\n{detail}\n\n"
                "如果提示 schema 不存在，先用『安装选中皮肤』装一次以注册 schema。")
            return
        self._update_layout_status()

    def _set_layout_horizontal(self):
        self._set_layout(False)

    def _set_layout_vertical(self):
        self._set_layout(True)


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
