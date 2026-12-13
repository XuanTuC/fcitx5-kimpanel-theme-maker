#!/usr/bin/env bash
# kimpanel 皮肤编辑器 启动脚本（跨发行版友好）
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# --- 检查 Python ---
if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: 未找到 python3。请先安装 Python 3。"
    echo "  Arch/Manjaro : sudo pacman -S python"
    echo "  Debian/Ubuntu: sudo apt install python3"
    echo "  Fedora       : sudo dnf install python3"
    exit 1
fi

# --- 检查 Tkinter ---
if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    echo "Error: 缺少 Tkinter（Python 的 GUI 库）。请安装："
    echo "  Arch/Manjaro : sudo pacman -S tk"
    echo "  Debian/Ubuntu: sudo apt install python3-tk"
    echo "  Fedora       : sudo dnf install python3-tkinter"
    echo "  openSUSE     : sudo zypper install python3-tk"
    exit 1
fi

# --- 检查 Pillow（预览渲染与背景图生成必需，缺了程序无法启动）---
if ! python3 -c "import PIL" >/dev/null 2>&1; then
    echo "Error: 缺少 Pillow（Python 图像库）。请安装："
    echo "  Arch/Manjaro : sudo pacman -S python-pillow"
    echo "  Debian/Ubuntu: sudo apt install python3-pil"
    echo "  Fedora       : sudo dnf install python3-pillow"
    echo "  或           : pip install --user Pillow"
    exit 1
fi

cd "$SCRIPT_DIR"
exec python3 -m kimpanel_skin_editor
