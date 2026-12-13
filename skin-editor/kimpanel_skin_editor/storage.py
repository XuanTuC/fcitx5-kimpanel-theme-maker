"""皮肤库存储与导出管理。

皮肤以单个 .json 文件保存在用户数据目录:
  ~/.local/share/kimpanel-skin-editor/skins/<name>.json

导出时在指定目录生成一个可直接运行的皮肤包：
  <out>/<name>/
      stylesheet.css
      org.gnome.shell.extensions.kimpanel.gschema.xml
      panel.png / highlight.png   (视背景图模式)
      install.sh
      uninstall.sh
"""

from __future__ import annotations

import os
import re
import stat

from .model import Skin
from . import generator


def data_dir() -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "kimpanel-skin-editor")


def skins_dir() -> str:
    d = os.path.join(data_dir(), "skins")
    os.makedirs(d, exist_ok=True)
    return d


def _safe_filename(name: str) -> str:
    s = re.sub(r"[^\w\u4e00-\u9fff\- ]", "_", name).strip()
    return s or "skin"


def skin_path(name: str) -> str:
    return os.path.join(skins_dir(), _safe_filename(name) + ".json")


def skin_key(name: str) -> str:
    """皮肤名 → 库中的键（文件名）。列表展示用文件名，比较时要用它。"""
    return _safe_filename(name)


def list_skins() -> list[str]:
    names = []
    for fn in sorted(os.listdir(skins_dir())):
        if fn.endswith(".json"):
            names.append(fn[:-5])
    return names


def unique_name(base: str) -> str:
    """库里已有同名皮肤时追加序号，避免新建/复制时静默覆盖别人。"""
    existing = set(list_skins())
    base = (base or "未命名皮肤").strip()
    if _safe_filename(base) not in existing:
        return base
    i = 2
    while _safe_filename(f"{base} {i}") in existing:
        i += 1
    return f"{base} {i}"


def save_skin(skin: Skin) -> str:
    path = skin_path(skin.name)
    # 先写临时文件再替换，避免中途异常留下半个 JSON 把皮肤弄坏
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(skin.to_json())
    os.replace(tmp, path)
    return path


def load_skin(name: str) -> Skin:
    with open(skin_path(name), encoding="utf-8") as f:
        return Skin.from_json(f.read())


def delete_skin(name: str) -> None:
    path = skin_path(name)
    if os.path.isfile(path):
        os.remove(path)


def _make_executable(path: str) -> None:
    st = os.stat(path)
    os.chmod(path, st.st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def export_skin(skin: Skin, out_root: str) -> str:
    """导出皮肤包到 out_root/<name>/，返回该目录路径。"""
    out_dir = os.path.join(out_root, _safe_filename(skin.name))
    os.makedirs(out_dir, exist_ok=True)

    sheets = generator.render_stylesheets(skin)
    for name, content in sheets.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write(content)

    with open(
        os.path.join(out_dir, "org.gnome.shell.extensions.kimpanel.gschema.xml"),
        "w",
        encoding="utf-8",
    ) as f:
        f.write(generator.render_gschema(skin))

    has_panel, has_highlight = generator.write_background_images(skin, out_dir)

    install_path = os.path.join(out_dir, "install.sh")
    with open(install_path, "w", encoding="utf-8") as f:
        f.write(generator.render_install_sh(skin, list(sheets), has_panel, has_highlight))
    _make_executable(install_path)

    uninstall_path = os.path.join(out_dir, "uninstall.sh")
    with open(uninstall_path, "w", encoding="utf-8") as f:
        f.write(generator.render_uninstall_sh(skin))
    _make_executable(uninstall_path)

    # 同时存一份 .json 方便再次导入编辑
    with open(os.path.join(out_dir, "skin.json"), "w", encoding="utf-8") as f:
        f.write(skin.to_json())

    return out_dir


def kimpanel_ext_dir() -> str:
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "gnome-shell", "extensions", generator.KIMPANEL_UUID)


def kimpanel_installed() -> bool:
    return os.path.isdir(kimpanel_ext_dir())


def current_theme_path() -> str:
    return os.path.join(data_dir(), "current_theme.txt")


def get_current_theme() -> str:
    path = current_theme_path()
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    return ""


def set_current_theme(name: str) -> None:
    with open(current_theme_path(), "w", encoding="utf-8") as f:
        f.write(name)
