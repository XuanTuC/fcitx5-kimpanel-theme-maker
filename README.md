# fcitx5-kimpanel-theme-maker

为 GNOME Shell 的 [kimpanel 扩展](https://github.com/wengxt/gnome-shell-extension-kimpanel)
可视化制作、管理、导出与安装候选框皮肤（主题）。

![编辑器与实时预览](docs/screenshots/editor-macos.png)

| 路径 | 说明 |
|---|---|
| [`skin-editor/`](skin-editor/) | 皮肤编辑器本体（Python + Tkinter GUI） |
| [`skin-editor/README.md`](skin-editor/README.md) | **完整文档**：前提条件、使用说明、常见问题排查 |

## 快速开始

**前提**：Linux + GNOME Shell 45–51 + 运行中的 fcitx5（含 kimpanel 模块）+
已启用的 `kimpanel@kde.org` 扩展。编辑器自身需要 python3、Tkinter、Pillow、glib2。

```bash
git clone https://github.com/XuanTuC/fcitx5-kimpanel-theme-maker.git
cd fcitx5-kimpanel-theme-maker/skin-editor
./run.sh
```

`run.sh` 会先检查 python3 / Tkinter / Pillow，缺什么就打印对应发行版的安装命令。
**严格的前提条件（操作系统、桌面环境、输入法、依赖版本、已测试环境）和完整的
9 步使用说明见 [skin-editor/README.md](skin-editor/README.md)。**

## 能做什么

- 表单化编辑候选框外观：背景色或背景图、圆角、阴影、描边、内边距、文字色、
  选中/悬停高亮、候选词横排竖排、字体族/字号/字重
- **跟随系统**：选中项使用系统强调色（`-st-accent-color`），以及 light/dark 两套样式表
  随系统深浅模式自动切换（`stylesheet-light.css` / `stylesheet-dark.css`）
- 实时预览：画出预编辑文字 + 5 个候选词（第 1 个演示选中、第 2 个演示悬停）
- 皮肤库：新建 / 复制 / 删除 / 保存 / 导入 / 导出
- 导出可直接安装的皮肤包：`stylesheet.css` + `gschema.xml` + 背景图 +
  `install.sh` / `uninstall.sh` / `skin.json`
- 安装时备份扩展原样式，卸载时还原

## 已知边界

- GNOME Shell 的 St 引擎会丢弃 `background-position` 的百分比，
  **背景图只能 `cover` 整体填充，无法定位到某个点**
- **没有背景模糊**，只能做半透明（`#RRGGBBAA` 或背景图透明度）
- 字体与横竖排是**全局 GSettings**，不是每个皮肤各自独立
- 系统强调色需要 **GNOME 47+**，light/dark 变体需要 **GNOME 45+**；变体只切换颜色，
  背景图/圆角/阴影/字体两套共用
- 只在 Manjaro + GNOME Shell 51.1（Wayland）+ kimpanel v94 上实测

## 截图

编辑器 · 竖排候选词 + 自定义背景图（按 `cover` 裁剪填满）：

![编辑器竖排](docs/screenshots/editor-image-vertical.png)

跟随系统：选中项用系统强调色，预览可切换 light/dark 两套配色：

![跟随系统深浅模式](docs/screenshots/editor-follow-system.png)

皮肤库（行首 `*` 为当前已安装主题）：

![皮肤库](docs/screenshots/skin-library.png)

> 截图使用示例皮肤，仅用于展示界面；实际效果以 GNOME Shell 渲染为准。

## 兼容性

导出的皮肤包与 [chalmery/gnome-kimpanel-mac-theme](https://github.com/chalmery/gnome-kimpanel-mac-theme)
的文件结构完全兼容。该项目为上游参考，未纳入本仓库（见 `.gitignore`）。
