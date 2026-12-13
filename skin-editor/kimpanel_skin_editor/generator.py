"""根据 Skin 生成皮肤文件：stylesheet.css / gschema.xml / install.sh / 背景图。

所有输出都对应原项目 gnome-kimpanel-mac-theme 的文件结构，
因此生成的目录可直接被原 install.sh 同样的方式使用。

有两条必须记住的渲染约束（GNOME Shell 的 St 主题引擎，不是 GTK）：

* 扩展会给每个文字控件设置内联 style（font-family / font-size / font-weight），
  而 St 里内联样式优先于样式表 —— 所以字体必须通过 GSettings 的 `font` 键下发，
  样式表里的 font-* 只在没有内联样式时起兜底作用。
* `background-position` 只接受长度，百分比会被 `percentage lengths not currently
  supported` 丢弃，图片永远居中。所以背景图只能用 cover/contain 这类整体填充。
"""

from __future__ import annotations

import os
import shutil
from xml.sax.saxutils import escape as _xml_escape

from .model import Skin

KIMPANEL_UUID = "kimpanel@kde.org"
SCHEMA_ID = "org.gnome.shell.extensions.kimpanel"


# ---------------------------------------------------------------------------
# 颜色处理
# ---------------------------------------------------------------------------
def _hex_to_rgba(value: str) -> tuple[int, int, int, float]:
    """支持 #RGB / #RRGGBB / #RRGGBBAA / transparent，返回 (r,g,b,a)。"""
    v = value.strip().lower()
    if v == "transparent":
        return 0, 0, 0, 0.0
    v = v.lstrip("#")
    if len(v) == 3:
        r, g, b = (int(c * 2, 16) for c in v)
        return r, g, b, 1.0
    if len(v) == 6:
        r, g, b = int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)
        return r, g, b, 1.0
    if len(v) == 8:
        r, g, b = int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)
        a = int(v[6:8], 16) / 255
        return r, g, b, round(a, 3)
    return 0, 0, 0, 1.0


def _css_color(value: str) -> str:
    if value.strip().lower() == "transparent":
        return "transparent"
    r, g, b, a = _hex_to_rgba(value)
    if a >= 1.0:
        return f"#{r:02x}{g:02x}{b:02x}"
    return f"rgba({r}, {g}, {b}, {a})"


# ---------------------------------------------------------------------------
# 字体：Pango 字体描述串
# ---------------------------------------------------------------------------
# Pango 只认这些字重关键字，不认 "weight=700" 这种写法
_PANGO_WEIGHT_KEYWORDS = {
    "normal": "", "400": "",
    "bold": "Bold", "bolder": "Bold", "700": "Bold",
    "lighter": "Light", "300": "Light", "100": "Thin", "200": "Extra-Light",
    "500": "Medium", "600": "Semi-Bold", "800": "Extra-Bold", "900": "Heavy",
}


def pango_weight_keyword(skin: Skin) -> str:
    """font_weight 优先于 font_bold，与 CSS 的取值规则保持一致。"""
    weight = skin.font_weight or "normal"
    if weight == "normal":
        weight = "bold" if skin.font_bold else "normal"
    return _PANGO_WEIGHT_KEYWORDS.get(weight, "")


def pango_font_string(skin: Skin) -> str:
    """GSettings `font` 键的写法，例如 'Noto Sans CJK SC Bold 12'。"""
    family = " ".join(str(skin.font_family).split()) or "Sans"
    keyword = pango_weight_keyword(skin)
    size = max(int(skin.font_size), 1)
    return f"{family} {keyword} {size}" if keyword else f"{family} {size}"


# ---------------------------------------------------------------------------
# 文本转义：皮肤名/字体名会进入 CSS 注释、shell 脚本和 XML
# ---------------------------------------------------------------------------
def _sh_display(value: str) -> str:
    """压成单行并去掉能破坏 shell/CSS 注释的字符，仅用于展示与注释。"""
    text = " ".join(str(value).split())
    for ch in ('"', "'", "`", "$", "\\"):
        text = text.replace(ch, "")
    return text.replace("*/", "*_/")


def _sh_quote(value: str) -> str:
    """生成安全可嵌入 bash 的单引号字符串（支持其中含单引号）。"""
    return "'" + str(value).replace("'", "'\\''") + "'"


# ---------------------------------------------------------------------------
# 背景图判定：CSS 与打包必须用同一套判断
# ---------------------------------------------------------------------------
def panel_image_used(skin: Skin) -> bool:
    return (
        skin.panel_bg_mode == "自定义图片"
        and bool(skin.panel_image_path)
        and os.path.isfile(skin.panel_image_path)
    )


def highlight_image_used(skin: Skin) -> bool:
    return (
        skin.highlight_bg_mode == "自定义图片"
        and bool(skin.highlight_image_path)
        and os.path.isfile(skin.highlight_image_path)
    )


# ---------------------------------------------------------------------------
# stylesheet.css（浅色 / 深色变体）
# ---------------------------------------------------------------------------
ACCENT_BG = "-st-accent-color"      # GNOME 47+ 的 Shell 原生强调色变量
ACCENT_FG = "-st-accent-fg-color"


def _palette(skin: Skin, dark: bool) -> dict[str, str]:
    """深色变体只换配色，几何 / 背景图 / 字体两套共用。"""
    if not dark:
        return {
            "bg_color": skin.bg_color,
            "text_color": skin.text_color,
            "hover_color": skin.hover_color,
            "active_bg": skin.active_bg,
            "active_text": skin.active_text,
            "panel_border_color": skin.panel_border_color,
        }
    return {
        "bg_color": skin.dark_bg_color,
        "text_color": skin.dark_text_color,
        "hover_color": skin.dark_hover_color,
        "active_bg": skin.dark_active_bg,
        "active_text": skin.dark_active_text,
        "panel_border_color": skin.dark_panel_border_color,
    }


def render_css(skin: Skin, dark: bool = False) -> str:
    p = _palette(skin, dark)
    # panel 背景
    if panel_image_used(skin):
        bg_props = (
            "background: transparent url('panel.png') no-repeat;"
            "\n  background-size: cover;"
        )
    else:
        bg_props = f"background-color: {_css_color(p['bg_color'])};"

    text = _css_color(p["text_color"])
    hover = _css_color(p["hover_color"])

    # highlight 背景：自定义图片 / 系统强调色 / 自定义颜色
    if highlight_image_used(skin):
        active_bg_props = (
            "background-color: transparent;"
            "\n  background-image: url('highlight.png');"
            "\n  background-repeat: no-repeat;"
            "\n  background-size: cover;"
        )
        active_text_prop = f"color: {_css_color(p['active_text'])};"
    elif skin.highlight_bg_mode == "系统强调色":
        active_bg_props = f"background-color: {ACCENT_BG};"
        # 强调色上的前景由 Shell 给出，比手写颜色更稳
        active_text_prop = f"color: {ACCENT_FG};"
    else:
        active_bg_props = f"background-color: {_css_color(p['active_bg'])};"
        active_text_prop = f"color: {_css_color(p['active_text'])};"
    weight = skin.font_weight if skin.font_weight != "normal" else ("bold" if skin.font_bold else "normal")
    shadow = (
        "none"
        if skin.shadow_blur == 0
        else f"0 {skin.shadow_offset_y}px {skin.shadow_blur}px "
        f"rgba(0, 0, 0, {skin.shadow_alpha})"
    )

    variant = "（深色变体）" if dark else ("（浅色变体）" if skin.follow_system else "")
    return f"""/* Generated by kimpanel Skin Editor — theme: {_sh_display(skin.name)}{variant} */

/* 外层容器：必须完全透明，否则会出现高白条 */
.popup-menu-boxpointer.kimpanel-popup-boxpointer {{
  -arrow-background-color: transparent;
  -arrow-border-color: transparent;
  -arrow-border-width: 0px;
  background-color: transparent;
  border: 0px;
  border-radius: 0px;
  box-shadow: none;
  padding: 0px;
  margin: 0px;
}}

.popup-menu.kimpanel-popup-boxpointer {{
  background-color: transparent;
  border: 0px;
  border-radius: 0px;
  box-shadow: none;
  padding: 0px;
  margin: 0px;
}}

/* 内部内容：真正的视觉样式 */
.popup-menu-content.kimpanel-popup-content {{
  {bg_props}
  border: {skin.panel_border_width}px solid {_css_color(p['panel_border_color'])};
  border-radius: {skin.border_radius}px;
  box-shadow: {shadow};
  padding: {skin.content_padding}px;
  margin: 0px;
}}

/* 字体/字号/字重由 GSettings 的 font 键下发，扩展会用内联样式覆盖这里 */
.kimpanel-label {{
  font-family: "{_sh_display(skin.font_family)}";
  font-weight: {weight};
  color: {text};
  padding: 0px;
}}

/* 预编辑文字区域 */
.kimpanel-label:not(.kimpanel-candidate-item) {{
  padding: 2px 6px;
}}

/* 单个候选项 */
.kimpanel-candidate-item {{
  cursor: pointer;
  transition-duration: 0ms;
  border-radius: {skin.item_radius}px;
  margin: 0px;
  padding: {skin.item_padding_v}px {skin.item_padding_h}px !important;
}}

.kimpanel-candidate-item:hover {{
  background-color: {hover};
}}

.kimpanel-candidate-item:active {{
  {active_bg_props}
  {active_text_prop}
  border: 0px;
  box-shadow: none;
}}

.kimpanel-candidate-item:active:hover {{
  {active_bg_props}
  {active_text_prop}
}}

.minwidth-zero {{
  min-width: 0;
}}

.icon-disable {{
  color: rgba(150, 150, 150, 0.5);
}}
"""


def render_stylesheets(skin: Skin) -> dict[str, str]:
    """跟随系统时输出 light/dark 两个变体，否则只输出 stylesheet.css。

    GNOME Shell 按 `${sessionMode}-${variant}.css` → `stylesheet-${variant}.css`
    → `${sessionMode}.css` → `stylesheet.css` 的顺序查找，命中第一个就停，
    因此变体存在时 stylesheet.css 不会再生效。
    """
    if skin.follow_system:
        return {
            "stylesheet-light.css": render_css(skin, dark=False),
            "stylesheet-dark.css": render_css(skin, dark=True),
        }
    return {"stylesheet.css": render_css(skin)}


# ---------------------------------------------------------------------------
# gschema.xml
# ---------------------------------------------------------------------------
def render_gschema(skin: Skin) -> str:
    vertical = "true" if skin.vertical else "false"
    # <default> 的内容是 GVariant 文本，字符串必须带单引号；字体名里再出现单引号会破坏它
    font = _xml_escape(pango_font_string(skin).replace("'", ""))
    return f"""<?xml version="1.0" encoding="UTF-8" ?>
<schemalist>
  <schema path="/org/gnome/shell/extensions/kimpanel/" id="{SCHEMA_ID}">
    <key type="b" name="vertical">
        <default>{vertical}</default>
        <summary>vertical candidate text</summary>
        <description>whether to show candidate text vertically in panel.</description>
    </key>
    <key type="s" name="font">
        <default>'{font}'</default>
        <summary>Font of input and candidate text panel</summary>
        <description>Set font of kimpanel input and candidate text.</description>
    </key>
  </schema>
</schemalist>
"""


# ---------------------------------------------------------------------------
# install.sh / uninstall.sh
# ---------------------------------------------------------------------------
SHEET_NAMES = ("stylesheet.css", "stylesheet-light.css", "stylesheet-dark.css")


def _version_warning_block(lines: list[str]) -> str:
    """把"GNOME Shell 版本不够"的提示包成带类型检查的片段；没有提示时返回空串。"""
    if not lines:
        return ""
    body = "\n".join(lines)
    return f"""
SHELL_MAJOR="$(gnome-shell --version 2>/dev/null | sed -n 's/.*GNOME Shell \\([0-9]*\\).*/\\1/p')"
case "$SHELL_MAJOR" in '' | *[!0-9]*) SHELL_MAJOR=0 ;; esac
if [ "$SHELL_MAJOR" -gt 0 ]; then
{body}
fi
"""


def render_install_sh(skin: Skin, sheet_names, has_panel: bool, has_highlight: bool) -> str:
    copies = [f'"$SRC_DIR/{name}"' for name in sheet_names]
    if has_panel:
        copies.append('"$SRC_DIR/panel.png"')
    if has_highlight:
        copies.append('"$SRC_DIR/highlight.png"')
    copy_line = " \\\n   ".join(copies)

    warn: list[str] = []
    if skin.highlight_bg_mode == "系统强调色":
        warn.append(
            '    if [ "$SHELL_MAJOR" -lt 47 ]; then\n'
            '        echo "Warning: -st-accent-color 需要 GNOME 47+（当前 $SHELL_MAJOR），'
            '选中项会退回灰色。"\n'
            "    fi")
    if skin.follow_system:
        warn.append(
            '    if [ "$SHELL_MAJOR" -lt 45 ]; then\n'
            '        echo "Warning: light/dark 变体样式需要 GNOME 45+（当前 $SHELL_MAJOR），'
            '只会用到 stylesheet.css。"\n'
            "    fi")
    version_block = _version_warning_block(warn)

    title = _sh_display(skin.name)
    font = _sh_quote(pango_font_string(skin))
    font_display = _sh_display(pango_font_string(skin))
    vertical = "true" if skin.vertical else "false"
    sheet_list = " ".join(SHEET_NAMES)
    sheet_rm = " ".join(f'"$EXT_DIR/{n}"' for n in SHEET_NAMES)

    return f"""#!/usr/bin/env bash
# Generated by kimpanel Skin Editor — theme: {title}
set -e

UUID="{KIMPANEL_UUID}"
SCHEMA_ID="{SCHEMA_ID}"
DATA_HOME="${{XDG_DATA_HOME:-$HOME/.local/share}}"
EXT_DIR="$DATA_HOME/gnome-shell/extensions/$UUID"
SCHEMA_DIR="$DATA_HOME/glib-2.0/schemas"
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKUP_DIR="$EXT_DIR/.skin-editor-backup"
KIMPANEL_FONT={font}
KIMPANEL_VERTICAL={vertical}

# --- 依赖检查（跨发行版）---
if ! command -v glib-compile-schemas >/dev/null 2>&1; then
    echo "Error: 'glib-compile-schemas' not found."
    echo "Please install GLib tools first:"
    echo "  Arch/Manjaro : sudo pacman -S glib2"
    echo "  Debian/Ubuntu: sudo apt install libglib2.0-bin"
    echo "  Fedora       : sudo dnf install glib2"
    echo "  openSUSE     : sudo zypper install glib2-tools"
    exit 1
fi

if [ ! -d "$EXT_DIR" ]; then
    echo "Error: kimpanel extension not found at:"
    echo "  $EXT_DIR"
    echo "Install it first: https://github.com/wengxt/gnome-shell-extension-kimpanel"
    exit 1
fi
{version_block}
echo "==> Applying theme '{title}' ..."
# 只在第一次安装时备份扩展自带的样式，之后不再覆盖，
# 否则第二次安装会把上一个皮肤误当成"原样式"备份下来。
if [ ! -f "$BACKUP_DIR/.initialized" ]; then
    mkdir -p "$BACKUP_DIR"
    for f in {sheet_list}; do
        if [ -f "$EXT_DIR/$f" ]; then
            cp -f "$EXT_DIR/$f" "$BACKUP_DIR/$f"
        fi
    done
    : > "$BACKUP_DIR/.initialized"
fi

# 先清掉三种样式文件名，避免"单文件皮肤"与"light/dark 变体皮肤"互相残留
rm -f {sheet_rm}
cp {copy_line} \\
   "$EXT_DIR/"

echo "==> Registering GSettings schema ..."
mkdir -p "$SCHEMA_DIR"
cp "$SRC_DIR/$SCHEMA_ID.gschema.xml" "$SCHEMA_DIR/"
glib-compile-schemas "$SCHEMA_DIR"

# 扩展自带 schemas/ 目录，优先于用户级 schema，所以 schema 的默认值改不动它。
# 字体与横竖排只有写进 GSettings/dconf 才真正生效。
echo "==> Applying settings (font / vertical) ..."
if command -v gsettings >/dev/null 2>&1; then
    gsettings set "$SCHEMA_ID" font "$KIMPANEL_FONT" \\
        || echo "Warning: failed to set 'font' (is a D-Bus session running?)"
    gsettings set "$SCHEMA_ID" vertical "$KIMPANEL_VERTICAL" \\
        || echo "Warning: failed to set 'vertical' (is a D-Bus session running?)"
else
    echo "Warning: 'gsettings' not found. Set them manually:"
    echo "  gsettings set $SCHEMA_ID font '{font_display}'"
    echo "  gsettings set $SCHEMA_ID vertical $KIMPANEL_VERTICAL"
fi

echo "==> Done! Log out and back in (or restart GNOME Shell) to apply."
"""


def render_uninstall_sh(skin: Skin) -> str:
    sheet_list = " ".join(SHEET_NAMES)
    return f"""#!/usr/bin/env bash
# Remove theme files installed by this skin. Restores the extension's original styles.
set -e

UUID="{KIMPANEL_UUID}"
DATA_HOME="${{XDG_DATA_HOME:-$HOME/.local/share}}"
EXT_DIR="$DATA_HOME/gnome-shell/extensions/$UUID"
BACKUP_DIR="$EXT_DIR/.skin-editor-backup"
LEGACY_BACKUP="$EXT_DIR/stylesheet.css.skin-editor.bak"

echo "==> Removing theme files from $EXT_DIR ..."
rm -f "$EXT_DIR/panel.png" "$EXT_DIR/highlight.png"

# 兼容更早版本安装脚本留下的单文件备份
if [ -f "$LEGACY_BACKUP" ] && [ ! -f "$BACKUP_DIR/stylesheet.css" ]; then
    mv -f "$LEGACY_BACKUP" "$EXT_DIR/stylesheet.css"
else
    rm -f "$LEGACY_BACKUP"
fi

# 三种样式文件：有备份就还原，没有就删掉
for f in {sheet_list}; do
    if [ -f "$BACKUP_DIR/$f" ]; then
        mv -f "$BACKUP_DIR/$f" "$EXT_DIR/$f"
        echo "==> Restored $f"
    else
        rm -f "$EXT_DIR/$f"
    fi
done

rm -f "$BACKUP_DIR/.initialized"
rmdir "$BACKUP_DIR" 2>/dev/null || true

echo "==> Done. The kimpanel extension itself is untouched."
echo "    Log out and back in to see the change."
"""


# ---------------------------------------------------------------------------
# 背景图
# ---------------------------------------------------------------------------

def write_background_images(skin: Skin, out_dir: str) -> tuple[bool, bool]:
    """按皮肤设置写出 panel.png / highlight.png。

    只有 CSS 真正引用（自定义图片模式且文件存在）时才写，返回的
    (has_panel, has_highlight) 用于决定 install.sh 是否拷贝它们，
    这样"CSS 引用了但没打包"或"打包了但没人引用"都不会发生。
    """
    has_p = has_h = False
    op = skin.image_opacity

    if panel_image_used(skin):
        target = os.path.join(out_dir, "panel.png")
        shutil.copy2(skin.panel_image_path, target)
        _rewrite_png(target, op)
        has_p = True

    if highlight_image_used(skin):
        target = os.path.join(out_dir, "highlight.png")
        shutil.copy2(skin.highlight_image_path, target)
        _rewrite_png(target, op)
        has_h = True

    return has_p, has_h


def _rewrite_png(path: str, opacity: float) -> None:
    """统一转成真正的 PNG 并烘焙不透明度（源文件可能是 jpg 或带透明度）。"""
    from PIL import Image

    with Image.open(path) as im:
        img = im.convert("RGBA")
    if opacity < 1.0:
        from PIL import ImageChops

        r, g, b, a = img.split()
        a = ImageChops.multiply(a, Image.new("L", img.size, int(max(0.0, min(1.0, opacity)) * 255)))
        img = Image.merge("RGBA", (r, g, b, a))
    img.save(path, format="PNG")
