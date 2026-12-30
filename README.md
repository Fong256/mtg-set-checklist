# 万智牌上传清单 · MTG Set Checklist

[![Release](https://img.shields.io/github/v/release/Fong256/mtg-set-checklist?label=release)](https://github.com/Fong256/mtg-set-checklist/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6)](#系统要求)
[![Python](https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white)](#运行源码)
[![Tests](https://img.shields.io/badge/tests-19%20passed-brightgreen)](#测试)

一个悬浮插件风格的 Windows 桌面小工具（单文件 exe，约 21 MB），用来记录和追踪 **哪些万智牌系列已经做好上架表（待上传）、哪些已经上传完成**。

![界面预览](docs/screenshot.png)

---

## 下载

前往 **[Releases](https://github.com/Fong256/mtg-set-checklist/releases/latest)** 下载最新版 `MtgChecklist.exe`，双击即可运行。

- 单文件、免安装、不需要管理员权限，不上传任何数据。
- 当前版本：[v1.2.0](https://github.com/Fong256/mtg-set-checklist/releases/tag/v1.2.0)（更新内容见 [CHANGELOG.md](CHANGELOG.md)）。
- 未做代码签名，首次运行如遇 SmartScreen 提示，请选择「更多信息 → 仍要运行」。

### 系统要求

- Windows 10 / 11（64 位）。
- **Microsoft Edge WebView2 Runtime**：Windows 11 自带，Windows 10 通常已随 Edge 安装；如缺失请到 [微软官网](https://developer.microsoft.com/microsoft-edge/webview2/) 安装。

---

## 功能亮点

- **完整系列清单**：1,070 个万智牌系列（动态更新），展示 **简中名、缩写、英文名、系列类型** 与官方系列符号，按发售年份倒序排列。
- **数据双源合并**：[Scryfall](https://scryfall.com/sets) 提供结构、发售日、类型、父子关系与图标；[大学院废墟 mtgch](https://mtgch.com/sets) 提供简中译名并补充父子关系。
- **实时更新**：启动自动同步；之后每 10 分钟、窗口重新聚焦且距上次同步超过 5 分钟、或手动点击刷新时更新。新增系列自动加入；单源失败仍可更新，双源失败自动使用本地缓存 / 内置快照离线工作。
- **三种进度状态**：**未开始**（灰）→ **待上传**（蓝，点击行右侧时钟图标标记）→ **已上传**（绿，点击复选框或行）。父子状态自动汇总：
  - 全部成员已上传 → 绿色完成；已上传一部分 → **黄色部分完成**（`3/4`）；
  - 尚无已上传但有成员待上传 → **蓝色待上传**（`待 3/4`）；
  - 完全未标记 → 灰色未开始。
  - 点击父级复选框可一键把整组（当前显示范围内）标为已上传并清除待上传标记。
- **五个筛选页签**：`全部 / 已上传 / 待上传 / 未上传 / 部分`。`待上传` 与 `部分` 自动展开，方便直接处理待上传队列。
- **类型隐藏**：列表上方「类型」按钮可隐藏 **衍生物（220）**、**插画牌（104）**、**炼金系列（19）**，以及 **纯数字系列（Arena / MTGO，无实体卡，62 个）**——包括史迹合集、探险合集、竞技场合集、重制版、`J21`、`OM1` 等。隐藏后不计入进度、父子完成度、年份统计、页签计数和搜索，已有标记会保留并在恢复显示后生效。
  - 只隐藏纯数字系列：1,008 个系列 / 462 个条目；四项全部隐藏：**685 个系列 / 439 个条目**（合计隐藏 385 个），`LCI` 组只保留 `LCI / LCC / REX / PLCI` 四个成员，`SPM` 只保留 `SPM / PSPM / SPE` 三个成员。
- **搜索**：简中名、英文名、缩写或类型，支持空格分词（如 `lci 纪念`）；`/` 或 `Ctrl+F` 聚焦搜索框。
- **悬浮体验**：无边框圆角小窗、默认置顶、标题栏拖动、置顶切换、隐藏到托盘、托盘菜单、深色 / 浅色主题、窗口位置记忆、单实例运行。
- **本地持久化**：每次操作立即写入 `%APPDATA%\MtgChecklist\state.json`，重启和版本升级不丢；支持清空全部进度标记（带确认弹窗）。

---

## 快速操作

| 操作 | 说明 |
| --- | --- |
| 标记为已上传 | 点击行或复选框 |
| 标记为待上传（已做好上架表） | 点击行右侧时钟图标；再次点击时钟或蓝色「待上传」徽标取消；对已上传的系列点击时钟会改回待上传 |
| 整组标记为已上传 / 取消 | 点击系列组前的复选框（部分完成或待上传时点击 = 全部标记为已上传；全部完成时点击 = 全部取消） |
| 展开 / 收起子系列 | 点击箭头或系列组所在行 |
| 查看已上传 / 待上传 / 未上传 / 部分完成 | 顶部五个页签 |
| 隐藏衍生物 / 插画牌 / 炼金系列 / 纯数字系列 | 列表上方「类型」按钮 → 勾选要隐藏的内容；「全部显示」一键恢复 |
| 搜索 | 输入简中名、英文名、缩写或类型；按 `/` 或 `Ctrl+F` 聚焦 |
| 立即同步 | 标题栏刷新图标，或点击底部同步状态 |
| 置顶 / 隐藏到托盘 | 标题栏图钉按钮；`—` 隐藏，单击托盘图标恢复 |
| 清空所有进度标记 | 右下角 `⋯` → 清空所有进度标记…（`Enter` 确认 / `Esc` 取消） |

更完整的界面说明、状态转换、常见问题见 **[用户手册 docs/USAGE.md](docs/USAGE.md)**。

---

## 文档

| 文档 | 内容 |
| --- | --- |
| [docs/USAGE.md](docs/USAGE.md) | 用户手册：安装、界面、状态规则、筛选与类型隐藏、同步与离线、快捷键、数据备份、FAQ |
| [docs/DATA.md](docs/DATA.md) | 数据与同步说明：数据源、合并规则、父子与统计口径、隐藏类型算法、本地状态文件格式、性能实现 |
| [CHANGELOG.md](CHANGELOG.md) | 版本更新记录 |
| [Releases](https://github.com/Fong256/mtg-set-checklist/releases) | 下载各版本 `MtgChecklist.exe` |

---

## 开发与构建

### 目录结构

```text
app/
  main.py             # 入口：单实例、托盘、无边框圆角窗口、JS ↔ Python 桥
  backend.py          # 状态/缓存持久化、Scryfall + mtgch 同步与失败回退
  data_merge.py       # 两路数据合并、父子关系校验
  server.py           # 仅本机 127.0.0.1 的静态资源与系列图标服务
  assets/             # 应用图标（app.ico / app.png）
web/
  index.html          # 界面骨架
  styles.css          # 深/浅两套主题与全部组件样式
  app.js              # 前端逻辑（无框架、无构建步骤）
  icons/              # 随程序附带的 1,070 个系列符号 SVG
data/
  sets_snapshot.json  # 内置系列快照
docs/
  USAGE.md            # 用户手册
  DATA.md             # 数据与同步说明
  screenshot.png      # 界面预览
tools/
  build_snapshot.py   # 在线抓取 Scryfall + mtgch，重建快照与图标
  make_icon.py        # 生成 app.ico / app.png
  version_info.txt    # Windows EXE 版本信息
tests/
  test_backend.py     # 离线单元测试（19 项）
.github/workflows/
  ci.yml              # GitHub Actions：测试 + 构建 exe 并上传 artifact
  release.yml         # GitHub Actions：构建并在 Release 中附加 MtgChecklist.exe
run.py                # PyInstaller 入口
build.ps1             # 本地打包脚本
CHANGELOG.md          # 更新日志
```

### 运行源码

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.main      # 或：.\.venv\Scripts\python.exe run.py
```

调试环境变量（可选）：

| 变量 | 作用 |
| --- | --- |
| `MTG_CHECKLIST_DEBUG=1` | 打开详细日志与 WebView 调试能力 |
| `MTG_CHECKLIST_DEBUG_PORT=9333` | 开放 WebView2 CDP 调试端口 |
| `MTG_CHECKLIST_DATA_DIR=<路径>` | 把本地数据目录指到别处，便于测试而不影响真实记录 |
| `MTG_CHECKLIST_MUTEX=<名称>` | 覆盖单实例互斥体名称，便于在正式版运行时并行测试新构建 |
| `MTG_CHECKLIST_SCRYFALL_URL` / `MTG_CHECKLIST_MTGCH_URL` | 指向本地 mock 服务，便于测试同步逻辑 |

### 刷新内置数据

```powershell
.\.venv\Scripts\python.exe tools\build_snapshot.py
```

请求 `https://api.scryfall.com/sets` 与 `https://mtgch.com/api/v1/sets`，合并后写入 `data/sets_snapshot.json`，并把缺失的系列图标补到 `web/icons/set_<code>.svg`（已有图标会跳过；`--force-icons` 强制重下，`--skip-icons` 跳过图标）。

### 打包 exe

在允许执行本地脚本的 PowerShell 中：

```powershell
.\build.ps1
```

如果执行策略不允许本地脚本，可直接运行与 `build.ps1` 等价的 PyInstaller 命令（`build.ps1` 里使用绝对路径，因为 spec 位于 `build\` 下会按 spec 所在目录解析相对路径）：

```powershell
$r = (Get-Location).Path
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed `
  --name MtgChecklist --icon "$r\app\assets\app.ico" --version-file "$r\tools\version_info.txt" `
  --add-data "$r\web;web" --add-data "$r\data;data" --add-data "$r\app\assets;app\assets" `
  --paths $r --exclude-module tkinter `
  --distpath dist --workpath build\pyinstaller --specpath build "$r\run.py"
```

产物：`dist\MtgChecklist.exe`（单文件，约 21.3 MB）。重新生成应用图标：`.\.venv\Scripts\python.exe tools\make_icon.py`。

### 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

19 个离线用例，覆盖：双源合并、简中名 / 父级回退、环检测、快照完整性与图标齐全、已上传 / 待上传标记持久化与序号防乱序（含页面重载后的序号重置）、隐藏类型 / 纯数字过滤持久化与白名单校验、旧版 `state.json` 兼容、设置持久化、同步成功 / 半失败 / 全失败、缓存损坏回退、本地服务器与图标兜底。

### 持续集成与发布

- [`.github/workflows/ci.yml`](.github/workflows/ci.yml)：推送与 PR 时在 `windows-latest` 上检查 JS 语法、运行 19 项单元测试、用 PyInstaller 构建 `MtgChecklist.exe`，并作为 workflow artifact `MtgChecklist-windows-x64` 上传。
- [`.github/workflows/release.yml`](.github/workflows/release.yml)：推送 `v*` 标签或手动触发（`workflow_dispatch`，可指定要附加的已有标签）时运行测试、构建 `MtgChecklist.exe`，并自动附加到对应的 GitHub Release（若 Release 不存在则创建）。当前 [v1.2.0](https://github.com/Fong256/mtg-set-checklist/releases/tag/v1.2.0) 的 exe 即由该工作流构建并上传。

---

## 技术说明

- **界面**：原生 HTML / CSS / JavaScript 运行在 WebView2 中；Python 只负责本地静态文件服务、数据同步、状态落盘和窗口控制。
- **圆角窗口**：不透明无边框窗口 + `SetWindowRgn` 按 DPI 裁剪 20 px 圆角（避免 Win10 下 WebView2 透明窗口出现底色矩形）；窗口显示后按逻辑像素强制校准为 440 × 800（小屏幕自动降低高度）。
- **拖拽**：标题栏按下时经 JS 桥调用 Win32 `ReleaseCapture` + `WM_NCLBUTTONDOWN / HTCAPTION` 进入系统原生移动循环，拖动结束后位置延迟 0.6 秒落盘。
- **性能**：`全部` 页签下勾选 / 待上传采用局部 DOM 更新（只改受影响的行、祖先分组徽标、年份表头与汇总），单次约 1 ms；筛选 / 搜索 / 展开时整表渲染约 80–90 ms。
- **数据更新**：双源并发请求（连接 6 秒 / 读取 18 秒超时），任一失败仍可用另一路 + 上次缓存继续更新；两路都失败则保留原数据并进入离线状态。
- 更多实现细节与文件格式见 [docs/DATA.md](docs/DATA.md)。

---

## 数据来源与致谢

- [Scryfall](https://scryfall.com) — 系列数据与系列符号（icon SVG）。
- [大学院废墟 mtgch](https://mtgch.com) — 简中系列译名与补充父子关系。

本工具仅用于个人整理上传进度，与威世智（Wizards of the Coast）及上述数据站点无关联。万智牌（Magic: The Gathering）是其各自权利人的商标。仓库暂未附带开源许可证，默认保留所有权利。
