# 数据与同步说明 · Data & Sync

本文档说明系列数据从哪里来、如何合并、父子层级与统计口径如何计算，以及本地状态文件的格式。用户操作说明见 [USAGE.md](USAGE.md)。

---

## 1. 数据源

| 数据源 | 接口 | 用途 |
| --- | --- | --- |
| [Scryfall](https://scryfall.com) | `GET https://api.scryfall.com/sets` | 系列主数据：缩写 `code`、英文名 `name`、发售日 `released_at`、类型 `set_type`、父系列 `parent_set_code`、牌张数、数字版标记、图标地址 `icon_svg_uri` |
| [大学院废墟 mtgch](https://mtgch.com) | `GET https://mtgch.com/api/v1/sets` | 简中系列名 `translated_name`，以及少数 Scryfall 未提供父级时的补充 `parent_set_code` |

请求头：

- Scryfall：`User-Agent: MtgSetChecklist/1.0 (local desktop checklist)` + `Accept: application/json`（遵循 Scryfall 对 UA / Accept 的要求）。
- mtgch：浏览器 UA + `Accept: application/json`。

每次同步只发出这 2 个请求（另有极少数新系列图标下载请求）。两路并发，单次超时：连接 6 秒 / 读取 18 秒。

> 程序不抓取网页、不使用私有接口、不发送遥测数据。

---

## 2. 合并规则

实现位于 [`app/data_merge.py`](../app/data_merge.py)，打包快照工具 [`tools/build_snapshot.py`](../tools/build_snapshot.py) 复用同一函数。

### 2.1 规范化字段

每个系列在内存 / 缓存 / 前端中的结构：

```json
{
  "code": "lci",
  "name": "The Lost Caverns of Ixalan",
  "name_zh": "依夏兰迷窟",
  "released_at": "2023-11-17",
  "set_type": "expansion",
  "parent": null,
  "card_count": 415,
  "digital": false,
  "icon_uri": "https://svgs.scryfall.io/sets/lci.svg?1797829200"
}
```

- `code`：统一小写，须匹配 `^[a-z0-9][a-z0-9_-]{0,23}$`。
- `name_zh`：可以为空字符串（目前仅 `smsh`、`stla` 两个衍生物替身牌没有简中译名）。
- `parent`：已规范化为小写或 `null`；保证是有效集合内、无自环、无环的父级。
- `icon_uri`：保留原始来源地址，仅在新系列需要运行时下载图标时使用。
- 任何缺少 `name` 或 `released_at`（须为 `YYYY-MM-DD`）的条目会被丢弃。

### 2.2 合并优先级

对每个 `code`，按当前可用的数据源决定：

| 字段 | 两路都成功 | 仅 Scryfall 成功 | 仅 mtgch 成功 |
| --- | --- | --- | --- |
| 主数据（英文名、日期、类型、牌张数、digital、icon） | Scryfall 优先，缺项用 mtgch | Scryfall | mtgch（缺项用上次数据） |
| `name_zh` | mtgch 的 `translated_name`（为空也照实为空） | 沿用上次数据的 `name_zh` | mtgch 的 `translated_name` |
| `parent` | Scryfall 有则用；为空时用 mtgch 的父级 | Scryfall 有则用；为空时沿用上次数据 | mtgch 有则用；为空时沿用上次数据 |

- 「沿用上次数据」指同步前内存中的当前清单（启动时来自缓存或内置快照）。
- **父级补充**：当 Scryfall 返回 `parent_set_code = null` 而 mtgch 有父级时采用 mtgch 的父级。当前快照中因此补充了 3 个关系：`c20 → iko`、`c21 → stx`、`sum → 3ed`。
- **父子校验**：父级不存在、父级等于自身、或任何链路成环的边会被置为 `null`，保证结果是一片森林。

### 2.3 单源 / 双源失败处理

`Backend.sync_now()`（[`app/backend.py`](../app/backend.py)）的行为：

| 情况 | 结果 | 缓存 / 状态 |
| --- | --- | --- |
| 两路都成功 | `ok=true, partial=false` | 写入 `sets_cache.json`，`updated_at` 更新 |
| 仅一路成功 | `ok=true, partial=true`，`sources` 标注失败源 | 用成功一路 + 上次数据合并后写缓存 |
| 两路都失败 | `ok=false`，返回中文提示信息 | 不改写缓存与清单，只记录 `last_error`；前端显示离线状态 |

返回字段（成功时）：`sets`（完整合并结果）、`added` / `removed`（相比同步前的增删代码）、`partial`、`sources`、`sync`（元信息）。

对 HTTP 状态、超时、连接错误、JSON / 响应结构异常都会转成中文的简短原因（`无法连接网络`、`连接超时`、`服务返回 HTTP 500` 等）展示在提示与悬停说明里。

---

## 3. 内置快照与图标

- `data/sets_snapshot.json`：随程序打包的离线快照，包含 `schema`、`generated_at`、`sources` 和 `sets` 数组。
- `web/icons/set_<code>.svg`：1,070 个系列符号 SVG（Scryfall 提供），文件名加 `set_` 前缀以规避 Windows 保留设备名（例如 `con.svg` 不可用）。
- 运行时通过本地 `127.0.0.1` 静态服务器提供界面与图标；请求的图标不存在时返回统一的内置宝石占位图，不会出现 404 破图。
- 新系列图标：同步合并后，对既无内置图标、又无用户图标缓存的系列，最多一次下载 24 个（并发 4，超时 8 秒），保存到 `%APPDATA%\MtgChecklist\icons\`；下载失败则继续使用占位图，下次同步再补。

刷新内置快照：

```powershell
.\.venv\Scripts\python.exe tools\build_snapshot.py            # 在线抓取 + 补缺图标
.\.venv\Scripts\python.exe tools\build_snapshot.py --from-raw # 离线开发：使用 research/ 下的原始 JSON
```

`--force-icons` 强制重新下载所有图标，`--skip-icons` 跳过图标步骤。

### 缓存优先级

启动时只读取「缓存」或「内置快照」之一：

1. 若 `sets_cache.json` 合法且其 `updated_at` **不早于** 内置快照的 `generated_at`，使用缓存（`origin = "cache"`）。
2. 否则使用随程序附带的内置快照（`origin = "bundled"`）——这样新版本程序携带的新快照不会被旧缓存覆盖。
3. 缓存文件损坏时静默回退到内置快照。

---

## 4. 类型、隐藏与统计口径

### 4.1 类型标签

`set_type` → 界面上显示的中文类型（见 `web/app.js` 的 `TYPE_LABELS`）：

| set_type | 中文 | set_type | 中文 |
| --- | --- | --- | --- |
| `expansion` | 扩展系列 | `core` | 核心系列 |
| `masters` | 大师系列 | `draft_innovation` | 轮抽创新 |
| `commander` | 指挥官 | `eternal` | 永恒系列 |
| `masterpiece` | 珍宝系列 | `promo` | 纪念牌 |
| `box` | 礼盒套装 | `starter` | 入门系列 |
| `alchemy` | 炼金系列 | `funny` | 趣味系列 |
| `minigame` | 小游戏 | `memorabilia` | 插画牌 |
| `token` | 衍生物 | `duel_deck` | 对决套牌 |
| `from_the_vault` | 秘库系列 | `planechase` | 时空竞逐 |
| `archenemy` | 魔王系列 | `premium_deck` | 高级套牌 |
| `spellbook` | 法术书 | `treasure_chest` | 宝藏礼盒 |
| `vanguard` | 先锋系列 | `arsenal` | 军械库 |

除真实 `set_type` 外，`TYPE_LABELS` 还包含一个伪类型 `digital: 纯数字系列`，仅用于隐藏筛选项的名称与按钮提示，不会出现在系列自身的类型文字中（纯数字系列仍显示它原本的系列类型，例如 `box` 显示为「礼盒套装」）。

同组子系列的排序优先级（`TYPE_ORDER`）：扩展 → 核心 → 大师 → 轮抽创新 → 指挥官 → 永恒 → 珍宝 → 纪念牌 → 礼盒/入门 → 炼金 → 趣味 → 小游戏 → 插画牌 → 衍生物；同优先级按发售日、再按缩写排序。父系列「本体」永远排在最前。

### 4.2 隐藏项（excluded types / digital）

- 可隐藏项共四种，保存在 `state.json → settings.excluded_types`，后端白名单校验只接受这四个值：

| 值 | 含义 | 匹配规则 | 数量（当前快照） |
| --- | --- | --- | --- |
| `token` | 衍生物 | `set_type == "token"` | 220 |
| `memorabilia` | 插画牌 / 纪念品 | `set_type == "memorabilia"` | 104 |
| `alchemy` | 炼金系列 | `set_type == "alchemy"` | 19 |
| `digital` | 纯数字系列（Arena / MTGO，无实体卡） | `digital == true` | 62 |

- 数量存在重叠：`alchemy` 的 19 个与 `memorabilia` 的 1 个（`xana`）本身就是 `digital`，所以集合之间存在交集：
  - 只隐藏 `digital`：隐藏 62 个，剩余 **1,008** 个系列 / **462** 个顶级条目。
  - 隐藏三类 `token + memorabilia + alchemy`：隐藏 343 个，剩余 **727** 个系列 / **476** 个顶级条目。
  - 四项全部隐藏：唯一隐藏 385 个（343 + 42 个非炼金 / 非插画牌的纯数字系列），剩余 **685** 个系列 / **439** 个顶级条目。
  - 典型影响：`SPM` 的活跃成员由 6 个变为 3 个（`spm / pspm / spe`，去掉了 `om1`、`tspm`、`aspm`）；`LCI` 仍为 4 个（`lci / lcc / rex / plci`）。
- `digital` 不是 `set_type`，而是 Scryfall 的布尔字段。回退缓存 / 旧版快照中缺少该字段时按 `false` 处理。
- 前端在 `rebuildActiveTree()` 中为每个节点计算：
  - `ownActive = !excluded.has(set_type) && !(excluded.has("digital") && set.digital)`；
  - `activeChildren`：`activeLeaves` 非空的子节点；
  - `activeLeaves`：若 `ownActive` 先放入自身 `code`，再按顺序拼接各 `activeChildren` 的 `activeLeaves`。
  - 同时统计 `typeCounts`（`token / memorabilia / alchemy / digital` 的独立总数，用于浮层里的计数显示）。
- 所有统计、筛选、搜索、展开与整组勾选都只基于 `activeLeaves`；被隐藏的 `code` 对应的 `checks` / `pending` 标记保留，但既不显示也不计数。
- 一个被隐藏的节点若仍有 `activeLeaves`，它会作为分组保留：`ownActive=false`，界面类型文字显示「分组」，不渲染「本体」行；渲染时用 `activeChildren.length > 0` 判断是否为分组，而不是原始子节点数。例如 `30a`（插画牌）下有纪念牌子系列、`past`（纯数字）下有非数字的 `pmic`。

### 4.3 单个系列与分组的状态计算

对任意活跃叶集合 `L = activeLeaves`：

```
total   = |L|
done    = |{ c ∈ L : checks[c] 存在 }|
pending = |{ c ∈ L : pending[c] 存在 且 checks[c] 不存在 }|   （写入时已保证互斥）
todo    = total - done - pending

state =
  done    == total           → done      （绿色）
  done    > 0                → partial   （黄色；分组）
  pending > 0                → pending   （蓝色）
  否则                        → todo      （灰色）
```

- 单个活跃叶节点 `total = 1`，因此只可能是 `done` / `pending` / `todo`，不会是 `partial`。
- 分组行的徽标：`done/partial/todo` 显示 `done/total`；`pending` 状态显示 `待 pending/total`。

### 4.4 页签计数 vs 汇总栏

- **页签**：
  - `已上传` = 活跃叶中 `done` 的数量；
  - `待上传` = 活跃叶中 `pending` 的数量；
  - `未上传` = 活跃叶中 `todo` 的数量（三者互斥且相加等于活跃叶总数）；
  - `部分` = 状态为 `partial` 的**活跃顶级节点**数量。
- **汇总栏**：
  - `已上传 D / 总数` 与百分比 = 活跃叶的 `done / total`；
  - `完整 / 部分 / 待上传 / 未开始` 按**活跃顶级节点**的 `nodeStats().state` 归类计数，`共 N 个条目` = 活跃顶级节点总数。
  - 一个顶级节点被归为 `pending` 的条件是：它没有任何已上传成员、但至少一个成员待上传（既可以是所有成员都待上传，也可以是部分待上传其余未开始）。
- **年份表头**：按顶级节点的发售年份分桶，`done / total` 分别是该年份桶内活跃叶的已上传数与总数。

### 4.5 筛选计划（`computePlan`）

- 对每个节点递归生成可见计划；`filter` 为 `all / done / pending / todo / partial` 之一。
- 叶节点通过条件：`all` 全部通过；`done/pending/todo` 要求 `markState(code)` 等于对应状态；`partial` 不直接过滤叶（只在顶级要求状态为 `partial`）。
- 分组节点：若 `ownActive`，自身「本体」行的可见性按同样规则判断；子节点只遍历 `activeChildren`。`searching` 时：
  - 若某节点的自身 `code` 命中搜索且它在活跃集合中，则 `forceShowAll` 打开，该分支下的活跃成员不再逐个匹配（整棵家族显示）；
  - 否则只有命中搜索的路径与叶节点被保留。
- 搜索匹配串为 `code + name + name_zh + 中文类型` 的小写拼接，关键词按空白切分后要求全部包含；不活跃的 `code` 直接视为不匹配。
- 自动展开（`isAutoExpand`）：搜索中、`待上传` 页签、`部分` 页签下默认展开；用户手动收起记录在各页签独立的 `collapsed` 集合里，普通页签使用 `expanded` 集合。

---

## 5. 实时更新与本地服务流程

1. `main.py` 启动本地 `ThreadingHTTPServer`，绑定 `127.0.0.1` 随机端口，只提供 `web/` 静态文件与 `/icons/set_<code>.svg`。
2. 创建不透明无边框 WebView2 窗口（440 逻辑像素宽、高度按屏幕自适应），窗口显示后校准尺寸并用 `SetWindowRgn` 按 DPI 裁剪 20 px 圆角。
3. 前端 `boot()` 经 JS ↔ Python 桥调用 `bootstrap()`，拿到 `sets / checks / pending / settings / sync / version` 后立即渲染；约 350 ms 后调用 `sync()`。
4. `sync()` 在 Python 工作线程执行并发抓取与合并，返回新数据；前端增量更新树结构并重绘，保留展开状态与全部标记。
5. 前端定时器：每 10 分钟自动同步；窗口 `focus` 时若 `max(lastSuccessAt, lastAttemptAt)` 距今超过 5 分钟则同步。
6. 每次勾选 / 待上传操作立即调用 `save_checks(checks, pending, seq)`；后端用自增 `seq` 防止旧请求覆盖新状态，并在 `bootstrap()` 时把 `_last_save_seq` 归零，以适配页面重载后前端计数从头开始。
7. 状态写入采用「写临时文件 + `os.replace`」的原子替换，并由锁串行化。

---

## 6. 本地状态文件 `state.json`

```json
{
  "schema": 1,
  "checks": {
    "lci": "2026-12-28T07:18:41.204Z",
    "lcc": "2026-12-28T07:18:41.204Z"
  },
  "pending": {
    "rex": "2026-12-28T07:20:03.511Z"
  },
  "settings": {
    "pinned": true,
    "theme": "dark",
    "window": { "x": 1197, "y": 34 },
    "excluded_types": ["token", "memorabilia", "alchemy", "digital"]
  }
}
```

- `checks` / `pending`：`code → ISO 时间戳`。同一 `code` 不会同时存在于两者中（已上传优先）；读取与保存时都会清理冲突与不合法的 key。
- `settings`：
  - `pinned`：启动时是否置顶（默认 `true`）；
  - `theme`：`dark` / `light`（界面同时使用 WebView 本地存储记住主题，后端字段作为回退）；
  - `window`：窗口左上角逻辑像素坐标，拖动后防抖 0.6 秒保存；
  - `excluded_types`：隐藏项数组，仅允许 `token / memorabilia / alchemy / digital`（`digital` 表示隐藏纯数字 / 无实体卡系列）；读取时按白名单过滤并保序。
- 旧版（1.0.0）文件没有 `pending` / `excluded_types` 时按空值处理，已有 `checks`、置顶与窗口位置原样保留。
- 不在线时保留的孤儿标记（例如某 code 暂时从数据源消失）不会被删除，仍占用极小空间；重新出现时继续生效。

### 系列缓存 `sets_cache.json`

```json
{
  "schema": 1,
  "updated_at": "2026-12-28T07:30:02+08:00",
  "sources_status": { "scryfall": "ok", "mtgch": "ok" },
  "sets": [ /* 同第 2.1 节的结构 */ ]
}
```

---

## 7. 性能与实现备注

- 500 个顶级条目的整表重绘（筛选 / 搜索 / 展开变化）约 80–90 ms，可以接受。
- `全部` 页签且无筛选变化时，勾选 / 待上传采用 **局部 DOM 更新**（`patchAfterCheckChange`）：只更新受影响节点自身、所有祖先分组的复选框 / 徽标 / 卡片状态、相关年份表头与汇总栏，一次操作约 1 ms。
- 子系列跨年提示：渲染时比较节点自身与所在顶级节点年份，不同则在第二行追加金色日期。
- 无边框圆角：不依赖 WebView2 透明窗口（Win10 下会出现不透明底色矩形），而是不透明窗口 + `SetWindowRgn`（半径 = 20 × DPI 缩放），圆角外的区域不属于窗口本身，可点击穿透。
- 标题栏拖动：JS `mousedown` → Python 在 UI 线程调用 `ReleaseCapture()` + `SendMessage(WM_NCLBUTTONDOWN, HTCAPTION)`，进入系统原生移动循环。

---

## 8. 目录索引

| 路径 | 说明 |
| --- | --- |
| `app/main.py` | 入口：单实例互斥、日志、无边框窗口、圆角裁剪、托盘、JS API |
| `app/backend.py` | 状态 / 缓存读写、数据同步、图标补下载 |
| `app/data_merge.py` | 两路数据合并与父子关系校验 |
| `app/server.py` | 本机静态服务器、图标路由与占位图 |
| `web/` | 前端 HTML / CSS / JS 与 1,070 个图标 |
| `data/sets_snapshot.json` | 内置系列快照 |
| `tools/build_snapshot.py` | 重建快照与图标 |
| `tools/make_icon.py` | 生成应用图标 `app.ico` / `app.png` |
| `tests/test_backend.py` | 离线单元测试（19 项） |
| `docs/USAGE.md` | 用户手册 |
| `docs/DATA.md` | 本文档：数据与同步说明 |
| `CHANGELOG.md` | 版本更新记录 |
| `.github/workflows/` | CI（测试 + 构建 artifact）与 Release（构建并附加 exe）工作流 |
