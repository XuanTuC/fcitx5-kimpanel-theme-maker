"""皮肤数据模型。

一个 kimpanel 皮肤由以下可自定义部分组成，全部集中在本模块的 Skin 数据类里：

* 候选框外观（背景色、圆角、阴影、内边距）
* 文字（字体、字号、颜色、加粗）
* 选中/悬停高亮颜色
* 排版（横排 / 竖排）
* 背景图（panel.png / highlight.png：纯色或自定义图片）

字段说明里的 `help` 文本会被 GUI 直接读取并显示给用户，
因此新增字段时只需在这里写好提示，界面会自动呈现。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from typing import Any

SCHEMA_VERSION = 2


@dataclass
class FieldHelp:
    """单个可自定义项的元信息，供 GUI 自动生成表单与提示。"""

    key: str
    label: str
    kind: str  # color | int | float | str | bool | choice | font
    help: str
    default: Any = None
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple[str, ...] | None = None


# ---------------------------------------------------------------------------
# 所有可自定义字段的定义（顺序即界面展示顺序）
# ---------------------------------------------------------------------------
FIELD_DEFS: list[FieldHelp] = [
    # --- 候选框外观 ---
    FieldHelp(
        "bg_color", "候选框背景色", "color",
        "候选词整个弹出框的背景颜色。浅色主题用白色(#ffffff)，深色主题用深灰(#2d2d2d)。",
        "#ffffff",
    ),
    FieldHelp(
        "border_radius", "圆角半径(px)", "int",
        "候选框四角的圆角大小。0 为直角，6~12 较圆润。macOS 风格常用 6。",
        6, 0, 40,
    ),
    FieldHelp(
        "shadow_blur", "阴影模糊(px)", "int",
        "候选框投影的模糊程度。0 表示无阴影。数值越大阴影越柔和扩散。",
        8, 0, 60,
    ),
    FieldHelp(
        "shadow_offset_y", "阴影下偏移(px)", "int",
        "投影向下偏移的距离。配合阴影模糊使用，2~4 比较自然。",
        2, 0, 40,
    ),
    FieldHelp(
        "shadow_alpha", "阴影不透明度", "float",
        "投影颜色的不透明度，范围 0(完全透明)~1(纯黑)。0.1 表示淡淡的灰影。",
        0.1, 0.0, 1.0,
    ),
    FieldHelp(
        "content_padding", "内容内边距(px)", "int",
        "候选框边缘到内部文字的留白。0 表示紧贴，过大候选框会显得空旷。",
        0, 0, 30,
    ),
    FieldHelp(
        "panel_border_width", "候选框描边(px)", "int",
        "候选框外围描边粗细。0 表示无描边。",
        0, 0, 10,
    ),
    FieldHelp(
        "panel_border_color", "候选框描边颜色", "color",
        "候选框外围描边颜色。",
        "#000000",
    ),
    # --- 文字 ---
    FieldHelp(
        "font_family", "字体", "font",
        "候选词与预编辑文字使用的字体族。下拉列表来自 fc-list 检测到的系统已装字体。如 Sans、Noto Sans CJK SC。",
        "Sans",
    ),
    FieldHelp(
        "font_size", "字号(pt)", "int",
        "候选词字号(点)。同时写入 GSettings 的 font 项。常用 10~14。",
        11, 6, 48,
    ),
    FieldHelp(
        "font_bold", "文字加粗", "bool",
        "是否将候选词文字加粗显示。",
        False,
    ),
    FieldHelp(
        "font_weight", "字重", "choice",
        "字体粗细。优先于「文字加粗」。normal=正常, bold=粗体, 100~900=精确数值。",
        "normal", choices=("normal", "bold", "bolder", "lighter", "100", "200", "300", "400", "500", "600", "700", "800", "900"),
    ),
    FieldHelp(
        "text_color", "文字颜色", "color",
        "普通候选词文字颜色。浅色主题用黑色(#000000)，深色主题用白色(#ffffff)。",
        "#000000",
    ),
    # --- 高亮/选中 ---
    FieldHelp(
        "item_radius", "候选项圆角(px)", "int",
        "单个候选词被选中/悬停时高亮块的圆角。一般比候选框圆角略小。",
        4, 0, 30,
    ),
    FieldHelp(
        "item_padding_v", "候选项上下边距(px)", "int",
        "单个候选词高亮块的上下内边距。控制每行高度。",
        2, 0, 20,
    ),
    FieldHelp(
        "item_padding_h", "候选项左右边距(px)", "int",
        "单个候选词高亮块的左右内边距。控制候选词之间的疏密。",
        7, 0, 30,
    ),
    FieldHelp(
        "hover_color", "悬停背景色", "color",
        "鼠标悬停在候选词上时的背景色。通常是很淡的灰色。",
        "#0000000f",
    ),
    FieldHelp(
        "active_bg", "选中背景色", "color",
        "当前选中候选词(按数字键命中的那个)的背景色。macOS 风格用蓝色 #007aff。",
        "#007aff",
    ),
    FieldHelp(
        "active_text", "选中文字颜色", "color",
        "当前选中候选词的文字颜色。深色背景应配白色 #ffffff。",
        "#ffffff",
    ),
    # --- 排版 ---
    FieldHelp(
        "vertical", "竖排候选词", "bool",
        "候选词是否纵向排列(每行一个)。关闭则横向排列。写入 GSettings。",
        False,
    ),
    # --- 背景图 ---
    FieldHelp(
        "panel_bg_mode", "候选框背景", "choice",
        "候选框背景的生成方式。'纯色'使用 background-color；'自定义图片'把图片等比裁剪填满整个"
        "候选框（GNOME Shell 的 St 只支持整体填充，无法把图片定位到某个点上）。",
        "纯色", choices=("纯色", "自定义图片"),
    ),
    FieldHelp(
        "highlight_bg_mode", "选中背景", "choice",
        "选中候选项背景的生成方式。'纯色'使用 background-color；'自定义图片'把图片等比裁剪填满"
        "候选项区域；'系统强调色'使用 GNOME 的 -st-accent-color，随系统强调色设置变化"
        "（需要 GNOME 47+，45/46 上会取不到值而显示为灰色）。",
        "纯色", choices=("纯色", "自定义图片", "系统强调色"),
    ),
    FieldHelp(
        "panel_image_path", "panel.png 路径", "str",
        "导出时作为 panel.png 的图片。任意尺寸/比例都可以，会等比裁剪填满整个候选框，"
        "所以建议用 120×120 以上的图，否则放大后会模糊。",
        "",
    ),
    FieldHelp(
        "highlight_image_path", "highlight.png 路径", "str",
        "导出时作为 highlight.png 的图片。任意尺寸/比例都可以，会等比裁剪填满选中项区域。",
        "",
    ),
    FieldHelp(
        "follow_system", "跟随系统深浅模式", "bool",
        "开启后导出 stylesheet-light.css + stylesheet-dark.css 两个变体，GNOME Shell 会按"
        "系统「深浅模式」自动选用对应的一个（需要 GNOME 45+）。变体只改变颜色，"
        "背景图、圆角、阴影、内边距、字体在两套里共用。",
        False,
    ),
    FieldHelp(
        "dark_bg_color", "深色·背景色", "color",
        "深色变体里候选框的背景色。",
        "#2d2d2d",
    ),
    FieldHelp(
        "dark_text_color", "深色·文字色", "color",
        "深色变体里候选词的文字色。",
        "#f0f0f0",
    ),
    FieldHelp(
        "dark_hover_color", "深色·悬停背景色", "color",
        "深色变体里鼠标悬停时的背景色，通常是很淡的白色。",
        "#ffffff1a",
    ),
    FieldHelp(
        "dark_active_bg", "深色·选中背景色", "color",
        "深色变体里选中候选词的背景色（仅在「选中背景 = 纯色」时使用）。",
        "#0a84ff",
    ),
    FieldHelp(
        "dark_active_text", "深色·选中文字色", "color",
        "深色变体里选中候选词的文字色。",
        "#ffffff",
    ),
    FieldHelp(
        "dark_panel_border_color", "深色·描边颜色", "color",
        "深色变体里候选框描边颜色（仅在「候选框描边」大于 0 时可见）。",
        "#ffffff33",
    ),
    FieldHelp(
        "image_opacity", "图片不透明度", "float",
        "背景图片的不透明度。1.0 为完全不透明，0.0 为完全透明。"
        "可用于制作半透明毛玻璃效果。",
        1.0, 0.0, 1.0,
    ),
]

FIELD_DEFS_BY_KEY = {f.key: f for f in FIELD_DEFS}


def _coerce(fdef: FieldHelp, value: Any) -> Any:
    """把从 JSON 读到的值强制成字段声明的类型并夹进合法范围。

    JSON 是用户可能手改的文件（也可能来自旧版本），类型写错（"8" 而不是 8）
    会让生成的 CSS 或预览直接抛异常，所以这里统一兜底。
    """
    if fdef.kind == "bool":
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "on")
        return bool(value)
    if fdef.kind == "int":
        try:
            v = int(float(value))
        except (TypeError, ValueError):
            return int(fdef.default)
        if fdef.minimum is not None:
            v = max(v, int(fdef.minimum))
        if fdef.maximum is not None:
            v = min(v, int(fdef.maximum))
        return v
    if fdef.kind == "float":
        try:
            v = float(value)
        except (TypeError, ValueError):
            return float(fdef.default)
        if fdef.minimum is not None:
            v = max(v, float(fdef.minimum))
        if fdef.maximum is not None:
            v = min(v, float(fdef.maximum))
        return round(v, 3)
    if fdef.kind == "choice":
        return value if value in (fdef.choices or ()) else fdef.default
    return str(value)



@dataclass
class Skin:
    """一套完整皮肤的全部参数。"""

    name: str = "我的皮肤"

    # 外观
    bg_color: str = "#ffffff"
    border_radius: int = 6
    shadow_blur: int = 8
    shadow_offset_y: int = 2
    shadow_alpha: float = 0.1
    content_padding: int = 0
    panel_border_width: int = 0
    panel_border_color: str = "#000000"

    # 文字
    font_family: str = "Sans"
    font_size: int = 11
    font_bold: bool = False
    font_weight: str = "normal"
    text_color: str = "#000000"

    # 高亮
    item_radius: int = 4
    item_padding_v: int = 2
    item_padding_h: int = 7
    hover_color: str = "#0000000f"
    active_bg: str = "#007aff"
    active_text: str = "#ffffff"

    # 排版
    vertical: bool = False

    # 跟随系统深浅模式
    follow_system: bool = False
    dark_bg_color: str = "#2d2d2d"
    dark_text_color: str = "#f0f0f0"
    dark_hover_color: str = "#ffffff1a"
    dark_active_bg: str = "#0a84ff"
    dark_active_text: str = "#ffffff"
    dark_panel_border_color: str = "#ffffff33"

    # 背景图
    panel_bg_mode: str = "纯色"
    highlight_bg_mode: str = "纯色"
    panel_image_path: str = ""
    highlight_image_path: str = ""
    image_opacity: float = 1.0

    def to_json(self) -> str:
        data = asdict(self)
        data["_schema_version"] = SCHEMA_VERSION
        return json.dumps(data, ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, text: str) -> "Skin":
        data = json.loads(text)
        data.pop("_schema_version", None)
        # 迁移旧版 bg_image_mode → per-component 模式
        if "bg_image_mode" in data and "panel_bg_mode" not in data and "highlight_bg_mode" not in data:
            data["panel_bg_mode"] = data["bg_image_mode"]
            data["highlight_bg_mode"] = data["bg_image_mode"]
        # 迁移 font_bold → font_weight
        if "font_bold" in data and "font_weight" not in data:
            data["font_weight"] = "bold" if data.pop("font_bold") else "normal"
        # 旧版的裁切/锚点字段（St 不支持背景定位，已废弃）直接丢弃
        for k in ("bg_image_mode", "bg_crop_x", "bg_crop_y", "bg_crop_w", "bg_crop_h",
                  "hl_crop_x", "hl_crop_y", "hl_crop_w", "hl_crop_h",
                  "bg_image_pos_x", "bg_image_pos_y", "hl_image_pos_x", "hl_image_pos_y"):
            data.pop(k, None)

        clean: dict[str, Any] = {}
        if "name" in data:
            clean["name"] = str(data["name"]).strip() or cls.name
        for fdef in FIELD_DEFS:
            if fdef.key in data:
                clean[fdef.key] = _coerce(fdef, data[fdef.key])
        return cls(**clean)

    def copy_as(self, new_name: str) -> "Skin":
        data = asdict(self)
        data["name"] = new_name
        return Skin(**data)
