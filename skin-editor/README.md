# kimpanel 皮肤编辑器

为 GNOME Shell 的 [kimpanel 扩展](https://github.com/wengxt/gnome-shell-extension-kimpanel)
可视化地制作、管理、导出与安装候选框主题（皮肤）。

本工具基于 [chalmery/gnome-kimpanel-mac-theme](https://github.com/chalmery/gnome-kimpanel-mac-theme)
的项目结构，导出的皮肤包与其完全兼容：
一套皮肤 = `stylesheet.css` + `gschema.xml` + 背景图 + `install.sh`。

## 功能

1. **自定义皮肤** — 表单化编辑候选框背景、圆角、阴影、字体、颜色、高亮、横竖排、背景图。
2. **导出安装脚本** — 一键生成可分享的皮肤目录，内含 `install.sh` / `uninstall.sh`。
3. **皮肤库管理** — 在界面内新建 / 复制 / 删除 / 保存 / 导入 / 导出多套皮肤。
4. **全程提示** — 每个可自定义项都有悬停提示 + 常驻说明，并实时校验，避免出错。
5. **跨发行版** — 依赖检测与安装脚本对 Arch/Manjaro、Debian/Ubuntu、Fedora、openSUSE 都给出对应命令。

## 运行

```bash
cd skin-editor
./run.sh
```

`run.sh` 会自动检查 Python3、Tkinter、Pillow 是否就绪，缺失时给出对应发行版的安装命令。

### 依赖

| 依赖 | 用途 | Manjaro 安装 |
|------|------|--------------|
| python3 | 运行环境 | `sudo pacman -S python` |
| tk (Tkinter) | GUI | `sudo pacman -S tk` |
| python-pillow | 预览渲染与背景图处理（必需） | `sudo pacman -S python-pillow` |
| glib2 (glib-compile-schemas) | 安装时编译 schema | `sudo pacman -S glib2` |

## 操作规范（重要）

1. **编辑**：在左侧「皮肤库」选择或新建，在中间「自定义项」逐项调整。
   - 鼠标悬停每个标签可看简要说明；标签下方常驻完整说明。
   - 颜色支持 `#RGB` / `#RRGGBB` / `#RRGGBBAA`（最后两位为透明度）。
   - 数值项有范围限制，超出会被自动夹回安全区间。
2. **预览**：右侧「实时预览」随编辑即时刷新，会画出预编辑文字 + 5 个候选词
   （第 1 个演示选中、第 2 个演示悬停），背景图按 `cover` 语义裁剪填满。
   > 注意：预览为近似渲染，最终以 GNOME Shell 实际渲染为准。
3. **保存到库**：满意后点「保存到库」，皮肤存于
   `~/.local/share/kimpanel-skin-editor/skins/<名称>.json`，可反复编辑。
   - 改名保存会删掉旧文件；改成库里已有的名字会先询问是否覆盖。
4. **导出皮肤包**：生成 `<导出目录>/<名称>/`，包含全部文件。
   分享给他人后，对方进入该目录运行 `./install.sh` 即可安装。
   **「导入皮肤…」** 可以把这个目录里的 `skin.json` 重新放回皮肤库。
5. **导出并立即安装**：写入本机扩展目录、编译 schema，
   **并把字体与横竖排写进 GSettings**（会覆盖当前设置）。
   - 安装前会检查 kimpanel 扩展是否已安装、glib 工具是否可用。
   - **安装完成后需注销重新登录**（或重启 GNOME Shell，或点「立即重载」）。

### 字体与横竖排为什么必须写 GSettings

kimpanel 扩展会给每个文字控件设置内联 style（`font-family/size/weight`），而 GNOME
Shell 的 St 主题引擎里内联样式优先于样式表，所以 `stylesheet.css` 里的字体设置会被忽略；
扩展又优先读取自己 `schemas/` 目录里的 schema，用户级 schema 的默认值同样改不动它。
因此生成的 `install.sh` 会额外执行：

```bash
gsettings set org.gnome.shell.extensions.kimpanel font 'Noto Sans CJK SC Bold 12'
gsettings set org.gnome.shell.extensions.kimpanel vertical true
```

同理，St 的 `background-position` 只接受长度、会丢弃百分比，所以背景图统一按
`background-size: cover` 裁剪填满，不提供"把图片定位到某个点"的功能。

## 防错设计

- 安装前检测 kimpanel 扩展目录是否存在，不存在直接提示并给出扩展安装地址。
- 安装前检测 `glib-compile-schemas`，缺失时列出各发行版安装命令。
- 颜色格式、图片路径、空字体名、非法字重等问题会在预览区红字提示，保存/导出前二次确认。
  「自定义图片」但文件为空/不存在时，会回退成纯色并在 CSS 里真的写 background-color，
  不会出现"预览正常、装完候选框全透明"的情况。
- 数值越界自动夹回；皮肤 JSON 里的类型错误（如 `"8"` 而不是 `8`）在加载时被修正，
  避免预览或导出抛异常。
- 皮肤名会先转义再写进 CSS 注释、gschema 和 shell 脚本，不会被 `*/`、引号、
  命令替换破坏（导入别人分享的皮肤包也不会执行其中的命令）。
- 安装时会把扩展自带的 `stylesheet.css` 备份成 `stylesheet.css.skin-editor.bak`，
  `uninstall.sh` 会还原它，所以装/卸可来回切换不丢原主题。
- 所有路径遵循 `XDG_DATA_HOME`（GUI 的检测与 install.sh 写入的位置保持一致）。

## 跨发行版说明

kimpanel 是 GNOME Shell 扩展，主题机制在各发行版上一致（同一套文件路径）。
本工具在以下环节做了发行版无关处理：

- **依赖提示**：`run.sh` 与生成的 `install.sh` 均覆盖主流包管理器命令。
- **路径**：遵循 XDG（`XDG_DATA_HOME`），默认落在 `~/.local/share`，非硬编码用户名。
- **脚本**：使用 `#!/usr/bin/env bash`，不依赖特定 shell 路径。

## 目录结构

```
skin-editor/
├── run.sh                      # 启动脚本（含依赖检查）
├── kimpanel_skin_editor/
│   ├── __init__.py
│   ├── __main__.py             # python -m kimpanel_skin_editor
│   ├── model.py                # 皮肤数据模型 + 字段定义/提示文案
│   ├── generator.py            # 生成 CSS / gschema / install.sh / 背景图
│   ├── storage.py              # 皮肤库存取 + 导出打包
│   └── app.py                  # Tkinter GUI
└── README.md
```

新增可自定义项时，只需在 `model.py` 的 `FIELD_DEFS` 里添加一条带 `help` 文案的字段：
GUI 会自动生成控件与提示（界面顺序清单里没写的字段会自动排到末尾），再在
`generator.py` 中使用该字段即可。
