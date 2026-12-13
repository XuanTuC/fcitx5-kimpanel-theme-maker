# kimpanel 皮肤编辑器

为 GNOME Shell 的 [kimpanel 扩展](https://github.com/wengxt/gnome-shell-extension-kimpanel)
可视化地制作、管理、导出与安装候选框主题（皮肤）。

本工具基于 [chalmery/gnome-kimpanel-mac-theme](https://github.com/chalmery/gnome-kimpanel-mac-theme)
的项目结构，导出的皮肤包与其完全兼容：
一套皮肤 = `stylesheet.css` + `gschema.xml` + 背景图 + `install.sh`。

![编辑器与实时预览](../docs/screenshots/editor-macos.png)

---

## 前提条件

先把"能不能用"确认清楚，再动手装。

### 操作系统

- **Linux 桌面发行版**，且能装 GNOME Shell。Arch/Manjaro、Debian/Ubuntu、Fedora、
  openSUSE 均已照顾到（依赖命令、安装脚本对四家都给了提示）。
- 不支持 Windows / macOS：生成物是 GNOME Shell 扩展的样式表与 GSettings schema，
  只能在 Linux 上的 GNOME 会话里生效。
- 不需要 root 权限。所有文件都写在你的家目录（遵循 `XDG_DATA_HOME`）。

### 桌面环境

- **必须是 GNOME 桌面，且运行在 GNOME Shell 之上**（不是 KDE、XFCE、Cinnamon、Budgie）。
  皮肤通过扩展目录下的 `stylesheet.css` 被 GNOME Shell 的 St 主题引擎加载，
  别的桌面没有这套机制。
- **GNOME Shell 45 及以上**（推荐；本工具在 **51.1** 上验证）。
  GNOME 42–44 用的是扩展的旧版实现，DOM/样式类可能不同，未验证。
  两个可选功能的门槛更高：
  - **跟随系统深浅模式**（生成 `stylesheet-light.css` / `stylesheet-dark.css`）需要 **GNOME 45+**；
  - **系统强调色**（`-st-accent-color`）需要 **GNOME 47+**，45/46 上取不到值会退回灰色。
- **Wayland 与 X11 都可以**。编辑器本身是 Tk 程序，在 Wayland 会话里经 XWayland 运行。
- 需要能用 `gnome-extensions` 命令（`gnome-shell` 包自带），用于安装后一键重载。

### 输入法

- 需要 **[fcitx5](https://fcitx-im.org/)** 在运行，并带有 kimpanel 模块
  （发行版包通常叫 `fcitx5`，模块文件为 `/usr/lib/fcitx5/libkimpanel.so`）。
- 需要已安装并启用 kimpanel 扩展 `kimpanel@kde.org`
  （[GitHub](https://github.com/wengxt/gnome-shell-extension-kimpanel) /
  [extensions.gnome.org](https://extensions.gnome.org/extension/261/kimpanel/)）。
  本工具会检查
  `$XDG_DATA_HOME/gnome-shell/extensions/kimpanel@kde.org` 是否存在。

### 运行依赖（编辑器本身）

| 依赖 | 版本要求 | 用途 | Manjaro/Arch | Debian/Ubuntu | Fedora |
|---|---|---|---|---|---|
| python3 | ≥ 3.9（实测 3.14） | 运行环境 | `sudo pacman -S python` | `sudo apt install python3` | `sudo dnf install python3` |
| tk (Tkinter) | Tk 8.6+ | GUI | `sudo pacman -S tk` | `sudo apt install python3-tk` | `sudo dnf install python3-tkinter` |
| python-pillow | ≥ 8.2 | 预览渲染、背景图处理（**必需**，缺了程序起不来） | `sudo pacman -S python-pillow` | `sudo apt install python3-pil` | `sudo dnf install python3-pillow` |
| glib2 | 提供 `glib-compile-schemas` / `gsettings` | 安装皮肤时编译 schema、写入设置 | `sudo pacman -S glib2` | `sudo apt install libglib2.0-bin` | `sudo dnf install glib2` |

`fc-list`（fontconfig）用于给字体下拉框取系统字体列表；缺失时回退为
`Sans / Serif / Monospace` 三个选项。

### 已测试环境

```
Manjaro Linux · GNOME Shell 51.1（Wayland 会话）
fcitx5 5.1.23 + libkimpanel.so · kimpanel 扩展 v94（shell-version 51）
Python 3.14.10 · Tk 8.6 · Pillow 13.0.0 · glib 2.90.1
```

### 适用范围

**能做的：**

- 改 GNOME 下 kimpanel 候选框/预编辑框的外观：背景色或背景图、圆角、阴影、描边、
  内边距、文字颜色、候选词高亮（选中/悬停）、候选词排列（横排/竖排）、字体族/字号/字重。
- 跟随系统：选中项用系统强调色（`-st-accent-color`），或用 light/dark 两套样式表随系统深浅模式自动切换。
- 把配置存成皮肤、导出成可分享的皮肤包、备份/还原扩展原有主题。

**不能做的（别踩空）：**

- 改不了其它输入法框架（ibus、fcitx4）或其它候选窗（KDE Plasma 的 kimpanel applet、
  fcitx5 经典 UI、Qt/GTK 应用内嵌候选窗）。
- 改不了应用自己的输入框、系统字体、GTK/Qt 主题——本工具只管 kimpanel 那个弹出框。
- **无法把背景图「定位到某个点」**。GNOME Shell 的 St 引擎会丢弃
  `background-position` 的百分比（journal 里报
  `percentage lengths not currently supported`），图片只能按 `cover` 等比裁剪填满。
  需求是"120×120 图钉在某处"的话，本工具做不到。
- **没有真正的背景模糊**。St 不支持 backdrop blur，只能做半透明（`#RRGGBBAA` 或背景图透明度）。
- 字体 / 横竖排是**全局设置**（写进 GSettings），不是每个皮肤各自独立：
  装皮肤会覆盖当前的 `font` 与 `vertical`。
- light/dark 变体**只切换颜色**：背景图、圆角、阴影、内边距、字体在两套里共用，
  不能给浅色/深色各配一张背景图（需要的话导出两个皮肤）。
- 预览里的系统强调色是**近似色**（按系统 accent 名称映射），实际颜色由 Shell 决定。

### 推荐搭配

| 场景 | 建议 |
|---|---|
| GNOME 版本 | **45–51**；本工具在 51.1（Manjaro/Wayland）实测，45–50 按 ESM 机制应当兼容但未实测 |
| 输入法 | fcitx5 5.1.x + kimpanel 模块，且 kimpanel 扩展处于 ACTIVE |
| 中文字体 | 思源黑体 / Noto Sans CJK SC / 思源宋体 VF，字号 11–14pt；字体名支持中文 |
| 改皮肤 JSON 的编辑器 | 任意 UTF-8 编辑器，**别用 GBK 保存**，否则中文皮肤名会乱码 |

**三套可直接照抄的配色：**

```text
macOS 浅色      bg #ffffff  文字 #000000  悬停 #0000000f  选中 #007aff / 文字 #ffffff
                圆角 6  阴影 8/2/0.1  描边 0  字体 Sans 11
深色             bg #2d2d2d  文字 #ffffff  悬停 #ffffff14  选中 #007aff / 文字 #ffffff
                圆角 8  阴影 8/2/0.2  描边 0
半透明（浅色）   bg #ffffffb0  文字 #1d1d1f  悬停 #0000000f  选中 #007affcc / 文字 #ffffff
                圆角 10  阴影 12/3/0.15  （8 位十六进制最后两位是透明度）
```

---

## 快速开始

```bash
git clone https://github.com/XuanTuC/fcitx5-kimpanel-theme-maker.git
cd fcitx5-kimpanel-theme-maker/skin-editor
./run.sh
```

`run.sh` 依次检查 python3 / Tkinter / Pillow，缺什么就打印对应发行版的安装命令并退出
（Pillow 是硬依赖，不再"降级运行"），通过后 `cd` 到脚本目录执行
`python3 -m kimpanel_skin_editor`。所以依赖齐全时也可以手动用这条命令启动。

---

## 使用说明

### 1. 皮肤库（主窗口）

![皮肤库](../docs/screenshots/skin-library.png)

启动后是「皮肤库」窗口：

- 列表显示库中所有皮肤，**行首带 `*` 的是当前已安装到系统的主题**。
- 按钮：`＋ 新建`、`✎ 编辑`（或双击列表项）、`⧉ 复制`、`✕ 删除`、
  `⚡ 安装选中皮肤`、`📦 导出皮肤包…`、`⬇ 导入皮肤…`。
- 底部「候选词排列」显示系统当前是横排还是竖排，可一键切换
  （直接写 GSettings，立即生效，不用注销）。
- 右上角显示环境检测结果：kimpanel 扩展是否存在、`glib-compile-schemas` 是否可用。

新建/复制/导入都会自动取不重复的名字（「我的皮肤」「我的皮肤 2」…），不会覆盖已有皮肤。

### 2. 编辑（编辑器窗口）

左侧「自定义项」按分组排列，每一项都有 `?` 悬停提示：

| 分组 | 可调项 |
|---|---|
| 背景 | 纯色 / 自定义图片、背景色、`panel.png` 路径、图片不透明度 |
| 选中 | 纯色 / 自定义图片、选中背景色、`highlight.png` 路径 |
| 文字 | 文字色、悬停色、选中文字色、字体、字号、加粗、字重 |
| 外观 | 圆角、阴影模糊/偏移/不透明度、描边粗细/颜色、内容内边距、候选项圆角、候选项上下/左右边距 |
| 排版 | 竖排候选词 |
| 跟随系统 | 跟随系统深浅模式，以及深色变体用的 6 个颜色（背景/文字/悬停/选中背景/选中文字/描边） |

「选中背景」有三种模式：`纯色`、`自定义图片`、`系统强调色`。选「系统强调色」时
`选中背景色` 与 `选中文字色` 会自动隐藏——前景由 `-st-accent-fg-color` 给出，
不用自己猜该配黑字还是白字。

几点说明：

- 颜色支持 `#RGB` / `#RRGGBB` / `#RRGGBBAA`（最后两位是透明度）/ `transparent`，
  也可以点「选色」取色（**会保留原来的透明度**），或勾「透明」。
- 数值项有范围限制，超出会被自动夹回；输入非法内容会回退默认值。
- 「自定义图片」模式下，`bg_color` / `active_bg` 输入框会自动隐藏（它们不再生效）；
  反过来切回纯色时原来的值仍在。
- 图片可以是任意尺寸/比例，导出时会等比裁剪填满；建议 ≥120×120，否则放大后会糊。

### 3. 预览

![竖排 + 自定义背景图](../docs/screenshots/editor-image-vertical.png)

右侧「实时预览」按生成的 CSS 语义近似渲染：会画出预编辑文字 + 5 个候选词
（**第 1 个演示选中态、第 2 个演示悬停态**），背景图按 `cover` 裁剪，宽度/高度自适应。

- 「测试输入」框里的字符串会作为预编辑文字显示，用来试字号和边距。
- 候选词本身就用各自的真实底色和文字色绘制（第 1 个选中态、第 2 个悬停态），
  所以文字色/选中色/悬停色都能直接看出来。
- 预览下方红字是**校验警告**（颜色格式错误、图片不存在、字体名为空、字重非法等），
  保存/导出前会再确认一次。
- 打开了「跟随系统深浅模式」时，预览右上角会有「深色变体」开关（默认跟随系统当前深浅模式），
  用来分别检查两套配色。
- 预览是近似渲染（Tk 画布 vs Pango/St），最终效果以 GNOME Shell 实际渲染为准。
- 预览区放不下全部候选词时会画一个 `…` 表示后面还有（真机上面板会继续变宽）。
- 上文截图均使用示例皮肤。

### 4. 保存到库

点「保存到库」→ 存为
`$XDG_DATA_HOME/kimpanel-skin-editor/skins/<名称>.json`（默认
`~/.local/share/...`），写入是原子操作，不会因中途异常留下半个文件。

- **改名保存**：会自动删掉旧文件，不会在库里留重复条目。
- **改成库里已有的名字**：会先问是否覆盖。
- 关窗时若有未保存改动会问你；保存失败（放弃警告或拒绝覆盖）**不会关窗**，不会悄悄丢改动。

### 5. 导出皮肤包

「导出皮肤包…」→ 选一个目录 → 生成 `<目录>/<名称>/`：

```text
<名称>/
├── stylesheet.css                                    # 皮肤样式（跟随系统时改为 ↓ 两个变体）
├── stylesheet-light.css / stylesheet-dark.css        # 仅"跟随系统深浅模式"时生成
├── org.gnome.shell.extensions.kimpanel.gschema.xml   # font / vertical 默认值
├── panel.png / highlight.png                         # 仅"自定义图片"模式才生成
├── install.sh                                        # 安装（可执行）
├── uninstall.sh                                      # 卸载并还原原主题（可执行）
└── skin.json                                         # 供再次导入编辑
```

把这个目录打包发给别人，对方进去 `./install.sh` 就能装（脚本自带依赖检查与发行版提示）。

### 6. 导入皮肤

「⬇ 导入皮肤…」→ 选一个 `skin.json`（自己导出的包，或别人分享的包）→ 自动改名去重后存进皮肤库。
坏的/非 JSON 文件会给出明确报错，不会污染库。

### 7. 安装到本机

两种方式，效果相同：

- 皮肤库窗口的「⚡ 安装选中皮肤」；
- 编辑器里的「导出并立即安装」。

做的事：导出到 `~/.local/share/kimpanel-skin-editor/<名称>/` → 运行其中的 `install.sh`：

1. 检查 `glib-compile-schemas` 与扩展目录，并按需提示 GNOME Shell 版本不够；
2. **首次安装时**把扩展原有的样式备份到 `.skin-editor-backup/`（之后不再覆盖，
   避免把上一个皮肤误当成"原样式"）；
3. 先删掉 `stylesheet.css` / `stylesheet-light.css` / `stylesheet-dark.css` 三种文件名，
   再拷贝本皮肤需要的样式（+ 需要的 png）——这样"单文件皮肤"和"变体皮肤"可以来回切换而不残留；
4. 把 schema 装进 `$XDG_DATA_HOME/glib-2.0/schemas/` 并编译；
5. **把字体与横竖排写进 GSettings**（会覆盖当前设置，见下文原因）。

**注意**：安装会覆盖你现有的 `font` / `vertical` 设置，这是让皮肤字体真正生效的唯一途径。

### 8. 让皮肤生效

- 推荐：安装成功后点「是」立即重载（内部执行 `gnome-extensions disable/enable`，
  扩展重新读取 `stylesheet.css`，无需注销）。
- 或者注销重新登录，或 `Alt+F2` → `r` → 回车（X11 会话）。
- 只想换横竖排：主窗口「候选词排列」按钮即时生效。

### 9. 卸载 / 还原

进入任一皮肤包目录运行 `./uninstall.sh`：

- 删除扩展目录里的 `stylesheet.css`、`stylesheet-light.css`、`stylesheet-dark.css`、
  `panel.png`、`highlight.png`；
- 若有 `.skin-editor-backup/`，**把备份的原样式还原回去**（旧版本的
  `stylesheet.css.skin-editor.bak` 也兼容）；
- 不动扩展本身，也不动 GSettings（`font` / `vertical` 保持上次安装的值）。

### 文件都在哪

| 内容 | 路径 |
|---|---|
| 皮肤库 | `$XDG_DATA_HOME/kimpanel-skin-editor/skins/<名称>.json` |
| 当前已安装主题的记录 | `$XDG_DATA_HOME/kimpanel-skin-editor/current_theme.txt` |
| GUI 安装时的导出目录 | `$XDG_DATA_HOME/kimpanel-skin-editor/<名称>/` |
| 装到系统的样式表 | `$XDG_DATA_HOME/gnome-shell/extensions/kimpanel@kde.org/stylesheet.css` |
| 原样式备份 | 同目录 `.skin-editor-backup/`（旧版本为 `stylesheet.css.skin-editor.bak`） |
| GSettings schema | `$XDG_DATA_HOME/glib-2.0/schemas/` |

`XDG_DATA_HOME` 未设置时等同于 `~/.local/share`。GUI 的检测与 `install.sh` 的写入位置
用的是同一个变量，不会各写一处。

---

## 字体与横竖排为什么必须写 GSettings

kimpanel 扩展会给每个文字控件设置内联 style（`font-family/font-size/font-weight`，
见扩展的 `panel.js` + `lib.js`），而 GNOME Shell 的 St 主题引擎里**内联样式优先于样式表**，
所以 `stylesheet.css` 里的字体设置会被忽略；扩展又优先读取自己 `schemas/` 目录里的
schema，用户级 schema 的默认值同样改不动它。

所以生成的 `install.sh` 会额外执行：

```bash
gsettings set org.gnome.shell.extensions.kimpanel font 'Noto Sans CJK SC Bold 12'
gsettings set org.gnome.shell.extensions.kimpanel vertical true
```

字体值必须是 **Pango 能解析的写法**：`字体族 [Style/Weight] 字号`。
字重只认关键字（`Light` / `Book` / `Medium` / `Semi-Bold` / `Bold` / `Heavy` 等），
`weight=700` 这种写法会被当成字体名的一部分，从而找不到字体而静默回退。

同理，St 的 `background-position` 只接受长度、会丢弃百分比，所以背景图统一按
`background-size: cover` 裁剪填满，不提供"把图片定位到某个点"的功能。

---

## 跟随系统强调色与深浅模式

**强调色**：GNOME Shell 的 St 引擎不认 GTK 的 `var(--accent-bg-color)` 这类变量，
写了会静默失效并回退成灰色。要跟随系统强调色必须用 Shell 原生变量：

```css
.kimpanel-candidate-item:active {
  background-color: -st-accent-color;
  color: -st-accent-fg-color;   /* 强调色上的对比色，由 Shell 计算 */
}
```

工具里把「选中背景」设为 **系统强调色** 就会生成上面这段。注意 `-st-accent-color`
是 **GNOME 47** 引入的，45/46 上仍然会退回灰色（编辑器与 `install.sh` 都会提示）。

**深浅模式**：GNOME Shell 加载扩展样式表时按这个顺序找，**命中第一个就停**：

```text
${sessionMode}-${variant}.css   →   stylesheet-${variant}.css
   →   ${sessionMode}.css       →   stylesheet.css
```

`${variant}` 由 `Main.getStyleVariant()` 给出（`light` / `dark`），所以只要提供
`stylesheet-light.css` 和 `stylesheet-dark.css`，候选框就会随系统深浅模式自动切换——
切换是**实时**的，不用注销（Shell 会重新加载 `-light.css` / `-dark.css`）。
也正因为"命中第一个就停"，变体文件存在时 `stylesheet.css` 不会被加载，
不需要像某些教程那样清空 `stylesheet.css`。

打开「跟随系统深浅模式」后，编辑器会要求你填深色变体的 6 个颜色，导出时同时生成两个文件。
版本门槛是 **GNOME 45+**（变体机制从 45 开始有）。

![跟随系统 + 强调色（深色变体）](../docs/screenshots/editor-follow-system.png)

---

## 常见问题排查

**装完没有任何变化**
1. `gnome-extensions info kimpanel@kde.org` → 「已启用: 是」且「状态: ACTIVE」，
   如果显示 `ERROR` / `OUT_OF_DATE` 先解决扩展本身的问题；
2. 确认 `~/.local/share/gnome-shell/extensions/kimpanel@kde.org/stylesheet.css` 里有
   `Generated by kimpanel Skin Editor` 字样；
3. 注销重登，或 `gnome-extensions disable kimpanel@kde.org && gnome-extensions enable kimpanel@kde.org`。

**文字字体/字号没变**
```bash
gsettings get org.gnome.shell.extensions.kimpanel font
```
确认值形如 `'Noto Sans CJK SC 12'`。如果写成了 `'思源宋体 VF weight=250 11'`
这类形式，Pango 会把它整串当字体名 → 找不到 → 回退默认字体。在编辑器里重设字体并重装即可。

**横竖排没变**：`gsettings get org.gnome.shell.extensions.kimpanel vertical`，
或直接用主窗口的「设为横排/竖排」按钮。

**GUI 提示「未检测到 kimpanel 扩展」但实际装了**
多半是 `XDG_DATA_HOME` 指向了别处，而扩展在 `~/.local/share` 下。
用 `echo $XDG_DATA_HOME` 确认，或临时 `env -u XDG_DATA_HOME ./run.sh`。

**`install.sh` 报找不到 schema / gsettings 失败**
先在同一个会话里跑一次 `install.sh`（它会把 schema 编译进
`$XDG_DATA_HOME/glib-2.0/schemas/`），再执行 `gsettings set`。
如果是 SSH/无图形会话，可能没有 D-Bus session，此时只能手动设置。

**选中项是灰色 / 强调色不生效**
`-st-accent-color` 需要 GNOME 47+；用 `gnome-shell --version` 确认。另外别自己把它改成
`var(--accent-bg-color)` 之类 GTK 变量——St 不认，会静默失效。

**切换系统深色模式，候选框没跟着变**
1. 皮肤必须是「跟随系统深浅模式」，导出包里要有 `stylesheet-light.css` **和**
   `stylesheet-dark.css`（只装一个的话另一个模式会退回 `stylesheet.css`）；
2. 确认扩展目录里没有残留的旧 `stylesheet.css`（本工具的安装脚本会自动清掉三种文件名）；
3. `gnome-extensions disable/enable kimpanel@kde.org` 后重试。

**journal 里刷 `percentage lengths not currently supported`**
这是旧版本生成器写的 `background-position: 50% 50%`。用当前版本重新导出并安装即可。

**候选框整体变透明，只剩文字**
旧版本在「自定义图片」模式但图片丢失时，CSS 会引用一张没有被打包的 png。
当前版本会检测文件是否存在并回退成纯色。重新导出 + 安装，或先切回纯色模式。

**想彻底恢复扩展自带外观**
```bash
cd <某个皮肤包目录> && ./uninstall.sh
```
它会把 `stylesheet.css.skin-editor.bak` 还原回去。

**皮肤 JSON 手改坏了**
编辑器保存是原子写入；加载时会按字段类型强制转换并夹回范围（`"8"` → `8`）。
如果文件已经无法解析，主窗口会明确报错并给出文件路径，移走该文件即可。

---

## 防错设计

- 安装前检测 kimpanel 扩展目录与 `glib-compile-schemas`，缺失时给出各发行版安装命令。
- 颜色格式、图片路径（空/不存在）、空字体名、非法字重都会在预览区红字提示，
  保存/导出前二次确认。
- 「自定义图片」但文件缺失时，CSS 真的回退为 `background-color`，不会出现
  "预览正常、装完候选框全透明"。
- 数值越界自动夹回；皮肤 JSON 里的类型错误在加载时修正。
- 皮肤名先转义再写进 CSS 注释、gschema 与 shell 脚本，不会被 `*/`、引号或命令替换破坏
  （导入别人分享的皮肤包不会执行其中的命令）。
- 安装时备份扩展自带 `stylesheet.css`，卸载时还原，来回切换不丢原主题。
- 新建/复制/导入自动去重命名；改名保存删旧文件；覆盖同名皮肤要确认。
- 所有路径遵循 `XDG_DATA_HOME`，GUI 检测与脚本写入位置一致。

---

## 跨发行版说明

kimpanel 是 GNOME Shell 扩展，主题机制在各发行版上一致（同一套文件路径）。
本工具在以下环节做了发行版无关处理：

- **依赖提示**：`run.sh` 与生成的 `install.sh` 均覆盖 Arch/Manjaro、Debian/Ubuntu、
  Fedora、openSUSE 的包管理器命令。
- **路径**：遵循 XDG（`XDG_DATA_HOME`），默认落在 `~/.local/share`，不硬编码用户名。
- **脚本**：使用 `#!/usr/bin/env bash`，不依赖特定 shell 路径。
- **不假设 root**：全部写在用户目录，无需 `sudo`。

---

## 目录结构

```text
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

## 二次开发

新增可自定义项时，只需在 `model.py` 的 `FIELD_DEFS` 里添加一条带 `help` 文案的字段：
GUI 会自动生成控件与提示（界面顺序清单里没写的字段会自动排到末尾），再在
`generator.py` 中使用该字段即可。

生成逻辑有两条硬约束，改代码前请记住：

1. 文字类属性（字体族/字号/字重）会被扩展的内联 style 覆盖 → 必须走 GSettings。
2. `background-position` 只接受长度，百分比会被 St 丢弃 → 背景图只能整体填充。
