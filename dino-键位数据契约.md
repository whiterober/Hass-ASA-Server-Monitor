# dino-import 键位数据契约（防错基准）

> 目的：把「键位改动」的隐性规则写成可核对的契约，避免反复出现
> 「以为加了 → 界面看起来像默认」「改了一层漏了另一层」这类错误。
> 任何键位相关改动完成后，**必须**在浏览器执行 `lbKeymapAudit()`，`ok === false` 时不得汇报完成。

---

## 一、三层结构（必须同时理解）

| 层 | 存储位置 | 作用 | 漏改的后果 |
|---|---|---|---|
| **① 动作定义层** | `LB_KEYMAP_CUSTOM.actions`（localStorage `lb_keymap_actions_<玩家>_<游戏>`） | 有哪些动作、默认键位、备注、`custom`（是否新增动作） | 动作不存在，界面无此行 |
| **② 玩家键位层** | `LB_KEYMAP.profiles[<game>].map[aid]`（localStorage `lb_keymap_<玩家>`）：`pad`（共享）/ `padDev[<设备id>]`（手柄独立）/ `kbm` + `_mark` | 玩家对每条动作的**实际**绑定 + `_mark` | 界面无法区分「改过」与「没改过」 |
| **③ 展示层** | `lbKeymapRender()` / `lbKeymapRowHtml()` / `lbKeymapCellHtml()` / `lbKmChips()` | 表格、按键、图标、紫点、备注 | 数据对了但界面没刷新 / 渲染条件写窄了 |

> ⚠️ **用户口中的「默认动作 / 自定义动作」= 界面表现**（有无紫点、是否进「只看改动」）。
>
> 🔴 **v5438 语义定稿（用户口径「附件这种就是官方默认的键鼠键位，为啥要显示自定义样式」）：**
>
> | 概念 | 判定 | 用途 |
> |---|---|---|
> | **新增动作** | ① 层 `custom === 1` | 动作属性，与玩家操作无关（当前仅鼠标三键） |
> | **本列改动** | `lbKmColCustom(aid, col)`（真 diff，与默认不同才算） | **键帽底色**只认这个 |
> | **行级自定义** | `a.custom===1 \|\| 当前列真改动 \|\| 当前列标记` | 紫点 / 进「只看改动」/ 动作名变白 |
>
> **官方动作（`custom !== 1`）绝不允许带 `_mark` / `_markPad` / `_markKbm`** —— 否则官方默认键（如 内射 `J`）会被误染成自定义样式。
>
> 🔴 **v5439：标记必须列级** —— `_mark` 是**行级单份**，手柄列与键鼠列共用，动一边必然连带另一边（用户实测报障）。
> 现改用 `_markPad` / `_markKbm`；旧 `_mark` 仅当两列都未设时兼容回退。
>
> 🔴 **v5439：键名归一必须用 `lbKmStoreKey()`** —— 旧实现用 `lbKeymapSkinKey()` 比字符串，
> 而 `steamdeck_button_options` 与 `xbox_button_menu` 换算后**不相等** ⇒ 同一颗 Menu 键被误判成「改过」。

### 🔴 v7096：手柄「特殊键」独立存储（padDev）

> 用户口径：「不同手柄的特殊键位要独立存储」。
> 根因：v5388 起所有设备键统一归一成 Xbox 基准键、只写 `map[aid].pad` 一份 ⇒
> Steam L4/L5、Xbox 背键、PS5 Edge FN 落在同一条记录，改一个覆盖全部。

| 字段 | 语义 | 谁写入 |
|---|---|---|
| `map[aid].pad` | **跨设备共用绑定**（普通键：面键 / 肩键 / 扳机 / 十字 / 摇杆 / 菜单） | 普通键改键 |
| `map[aid].padDev[<设备id>]` | **该手柄的独立绑定** —— **仅限无跨设备语义位的键**（触控板 / 陀螺仪 / Steam LG·RG 握把键 / 设备专有键）。<br>⚠️ **v7110 起**：有语义位的背键（`p1~p4` ↔ Steam `L4/L5/R4/R5` ↔ PS5 精英 `FN L/R`）改回**共享层** `pad`，见下文 | 含**真设备独有键**的改键 |

- 读取**必须**走 `lbKmEffRaw(aid,'pad')`（`padDev[当前设备]` → `pad` → 动作默认），禁止其它位置直读 `map[aid].pad`；
- 特殊键判定唯一入口：`lbKmIsSpecialPadKey()`；
- 写入唯一入口：`lbKmWrite()`（普通键写共享层时会先撤掉当前设备的旧 `padDev` 覆盖）；
- 还原：`lbKeymapResetRow()` 清 `pad` / `kbm` / `padDev` 三层；
- 老存档：`lbKeymapMigrateDevPad()` 在首次加载时把「共享层里含特殊键」的记录整条移入当前手柄的 `padDev`（一次性，标记 `_devPadMig`）；
- `lbKeymapAudit()` 规则 6：`padDev` 只允许已知设备 id + 特殊键。

### 🔴 v7110：「特殊键」的唯一判据 = 有无跨设备语义位

> 用户口径：「L4 L5 R4 R5 应该和 xbox 的 4 个背键是一致的，也就是说就算是特殊键，也应该有部分对应才对」。

v7096 曾把整组「背键 / 附加」判为设备独有 ⇒ Steam 的 L4/L5/R4/R5 与 Xbox Elite 四个背键被拆成两份互不相干的记录。

| 判据 | 结论 |
|---|---|
| 键名能在 `LB_KEYMAP_SEM` 或 `LB_KEYMAP_SKIN_REV` 中查到 ⇒ 有跨设备对应 | **共享层 `pad`**（按 `LB_KEYMAP_SKIN` 映射到各设备对应键） |
| 都查不到 ⇒ 真设备独有 | **独立层 `padDev[dev]`** |

- **组别不能当判据**：「看起来是背键/触控板」≠「没有跨设备对应」。`lbKmIsSpecialPadKey()` 已不再调用 `lbKeymapGrpOf`。
- 现状分类：
  - 共享：Xbox 4 背键 `xbox_elite_paddle_*`(p1~p4)、Steam `controller_button_l4/r4/l5/r5`、PS5 精英 `playstation5_elite_fn_l/r`、所有面键/肩键/扳机/十字/摇杆/菜单键
  - 独立：`steamdeck_trackpad_l/r`、`steamdeck_gyro`、`controller_lg`、`controller_rg`、各设备专有键
- 反向迁移 `lbKeymapMigrateDevPadBack()`：`padDev` 中「只含可跨设备键 + 只有单一设备条目」的记录搬回 `pad`（设备层的值接管），多设备各自配置或仍含真特殊键的保留。
- 验证：9 个背键动作在 Steam / Xbox 两设备下读出**完全相同**的绑定（`sameAcrossDevices === true`），`padDev` 只剩含触控板的 `transfer`。

### 🔴 v7097：键帽「操作方式图标」位置（唯一渲染源 `lbKmKeyFrags`）

> 规则来自 v5379（用户口径「要把操作方式放到 被操作键的左侧」），
> v6827/v6829 把 `lbKmChips` 重写成 `lbKmKeyFrags` 时**漏搬**，导致图标恒拼在末尾。
> v7097 恢复：`_one()` 内按被作用键定位，禁止再写成 `h += _modOf(...)`。

| 场景 | 顺序 |
|---|---|
| 作用主键 + 无组合键 | `[方式图标][主键]` |
| 作用主键 + 有组合键 | `[组合键][方式图标][主键]` |
| 作用组合键（`modeOn==='chord'`） | `[方式图标][组合键][主键]` |
| `mode === 'chord'`（纯组合键） | `[组合键][主键]`（不画方式图标） |

- 影响面：按动作主表 / 只看改动 / 改键浮窗「当前」行（同源 `lbKmKeyFrags`）；
- **不受影响**：「按按键」与模拟视图的功能行走 `lbKmActionRowHtml`，其位置规则是 v5350（被作用键=本卡 ⇒ 标识在后）。

### 🔴 v7098：`lbKeymapBindMap()` 必须「每组各自成条」

> 规则来自 v7092 之后用户实测「主键的**组合键**被显示到**备选键**上了」。
> 根因：备选键只被塞进主键组那条 entry，`keys / chord / mode / peer` 全部复用主键组
> ⇒ 备选键卡片继承主键组的组合键与操作方式。
> 次因：`isAltKey:(_altMount[kk] ? 1 : 0)` 把首个备选键索引 `0` 当 falsy。

| 要求 | 说明 |
|---|---|
| 每组独立 entry | 主键组与每个备选键组分别展开自己的 `disp / mount`，携带**本组** `mode / chord / peer` |
| 取组口径唯一 | 备选组一律走 `lbKmSeg(nn, idx)`（与按动作表格同源），禁止再手写 `alt[i].k` 拼装 |
| `isAltKey` | 由 `seg !== 'main'` 判定（`0` 是合法索引） |
| `isMain / isChordKey` | 相对**本组**计算，不跨组继承 |
| 挂载条件 | `!k.length && !chord && !alt.length` 才跳过（仅备选键的动作也要挂载） |

### 🔴 v7099：模拟视图面板必须按「动作内容指纹」去重

> 用户实测「`#lbKmsimPanel` 这里怎么两条一样的？」——等价键组 `LB_KM_EQUIV`
> （steam：`controller_icon` ↔ `steamdeck_button_guide`）会把同一动作挂到多个键位，
> `lbKmsimPanelShow` 原先逐键位各推一条 ⇒ 面板出现完全相同的两行。

- 去重键 = `动作 id + 操作方式 + 组合键 + 本组键位`（`a.keys.join('+')`）
- **内容相同才合并**：等价键的多条合并成一行（保留主键位那条，`data-k` 取主键位）
- **不同键位组不合并**：同一功能的主键组与备选键组指纹不同，仍分别显示

### 🔴 v7100：模拟视图实体键旁标注「已改动功能清单」

> 用户口径：「在模拟视图 实体键傍边 要标出 改的 功能列表」。

- **只列改动项**：`lbKeymapBindMap()` 里 `entry.custom === true` 的才进清单；无改动不渲染
- **去重**：沿用 v7099 内容指纹（等价键不重复）
- **命名**：`zhPad || zh`（手柄叫法优先，与 `lbKmBindName` 同口径）；带操作方式小图标（组合键不画）
- **位置**：`left: 热区x% + (热区半宽+8px)`；`x > 52%` 改 `right:` 挂到热区左侧，避免出画/被右侧面板压住
- **上限**：最多 6 条，超出显示 `+N`；样式类 `.lb-kmsim-tags / .lb-kmsim-tag`（`pointer-events:none`，纯只读）
- **禁止**：为标注写入任何键位数据或改动热区点击行为

### 🔴 v7101/v7102：标签避让（不互遮、不压实体键）

> 用户口径：「标签不要互相遮挡 也不允许挡住实体键」。

| 机制 | 实现 |
|---|---|
| 尺寸可预测 | 宽度按文本估算（中文 11px / 其它 6.5px + padding/border 12）写入 inline `width`；CSS **不得**再加 `max-width` —— 否则计算矩形 ≠ 实际矩形，避让必失效 |
| 定位基准 | `.lb-kmsim-tags` 的 `left/top` 就是**左上角**（`transform:translateY(-50%)` 已移除） |
| 候选搜索 | 纵向 5px 一档（±160px）、横向 8px 一档；顺序：右→左→上→下 |
| 碰撞对象 | **全部实体键热区**（外扩 3px）+ **已放置标签**（外扩 2px） |
| 放置顺序 | 按热区 y 自上而下，避免推挤成链 |
| 降级 | 零冲突找不到 ⇒ 条目数 6→4→3→2→1 逐级收短（1 条渲染成 `+N`，20px 小方块） |
| 最后一道闸 | 仍压住任一实体键 ⇒ **放弃显示该组**（压键优先级低于「不遮挡」） |
| 兜底安全 | `.lb-kmsim-tags` 永久 `pointer-events:none` ⇒ 即使极端误判也不会挡住点击 |

**验证方法（强制）**：构造/载入改动数据后，取 `.lb-kmsim-tags` 与 `.lb-kmsim-hs` 的 `getBoundingClientRect()` 两两求交，`tag×tag` 与 `tag×hot` 必须都为 0；宽窄两种视口各测一次。

### 🔴 v7103/v7104：标签归属引线

> 用户口径：「看不出和实体键的归属」+「标签要尽量设计的简洁一点」。

| 项 | 规则 |
|---|---|
| 引线 | 从标签**边界**连到**键图标边缘**，正交折线（v7106）；端点画 `r=1.6` 小圆；`<svg class="lb-kmsim-leads">` 铺满 host，`z-index:2`、`pointer-events:none` |
| 折线路由（v7106） | 按主轴（`|dx| >= |dy|`）决定水平/垂直优先：<br>· 水平优先：`(标签左/右边缘, 标签中心y) → (图标边缘 ∓10, 同y) → (同x, 图标中心y) → (图标边缘, 图标中心y)`<br>· 垂直优先：同理换成 y 轴<br>· 四点为 `polyline`（`stroke-linejoin/linecap:round`），同轴时自然退化为直线 |
| 两端精确算法（v7105） | 终点必须落在 **键图标边缘**（`max(5, iconPx/2 + 1)`），不是热区矩形边 |
| ⚠️ 常见错误 | 终点若用热区矩形边缘（R STICK 热区 182×182 vs 图标 45），线头会悬空几十像素 —— 用户实测报「线没有连到位 不精确」 |

### 🔴 v7106：标签只列「主键是本实体键」的功能

> 用户口径：「只显示主键是当前实体键的改键功能」。
> 组合键成员与备选键成员也会在 `lbKeymapBindMap()` 里挂载同一功能（如「排泄」同时挂 LB 与 L STICK），
> 若不过滤，同一功能会在多个实体键的标签上重复出现、归属错乱。

- 过滤条件：收集 `_chg` 时 `if (!a.isMain) continue;`
- **备选键功能不会被误删**：v7098「每组各自成条」已保证备选键组的 `isMain === 1`
- 实测：Steam 页标签组由 8 组降为 7 组（`lb` 那组消失，因其功能主键都在别的键上），7 组分别对应 `lsp / rsp / rp / p1 / p2 / p3 / p4`
| 间距 | `GAP = 12`（引线有可见长度）；v7103 初版 `GAP=6` + 阈值 `>12` ⇒ 全部被过滤、一条线都不画 |
| 绘制阈值 | `_d > 2` —— 几乎总是画线 |
| 标签样式 | 无边框、`padding:0 var(--kmsim-pad)`、`border-radius:3px`、`background:rgba(34,30,48,.76)` |
| 字号（v7107/v7108） | `fz = clamp(下限, 画布宽 × 0.013, 14)`；下限：触屏 **12px**、桌面 **11px**（移动端可读性）<br>实测：画布 1078 → 14px / 925 → 12px / 532 → 11px（保底）<br>行高 `round(fz+5)`、左右内边距 `max(3, round(fz*0.4))`、操作方式图标 `round(fz)`，全部随 fz 同步 |
| ⚠️ 尺寸同步（强制） | `lbKmsimTagTextW(s, fz)` / `lbKmsimTagBox(items, fz)` 必须接收**同一个 fz**；中文按 `fz`、其它按 `fz*0.58` 估算；高度 `n*行高 + (n-1)*2`。字号变了而估算没变 ⇒ 避让立即失效 |

### ⚠️ 模拟视图验证禁写真实账号（2026-11-29 事故固化）

> 本次为验证标签布局，用 `lbKmWrite()` 往**登录态真实账号**写测试绑定，随后清理时连带删除了
> `lb_keymap_whiterober` 等 12 个真实键位 key ⇒ 用户真实配置被覆盖/清空。
> 已从云端 `/api/user_prefs` 拉回并按 v7096 基线逐条修回 9 条（详见进度文件）。

**强制规则**：

1. 模拟视图/键位布局验证 **优先用真实数据**（用户已有改动足够触发标签），零写入即可验证；
2. 确需构造数据时：**先 `localStorage` 快照全部 `lb_keymap*`**，验证后原样写回，禁止「清空式清理」；
3. 禁止在未确认当前是游客态（`lbKeymapOwner()` 返回「游客」）的情况下执行 `removeItem` 清理；
4. 清理前必须打印将删除的 key 列表并核对是否属于测试账号。

---

## 二、不变量（`lbKeymapAudit()` 会逐条检查）

| # | 规则 | 违反表现 |
|---|---|---|
| 1 | `LB_KEYMAP_CUSTOM.deleted` 里的 id **不得**仍存在于 `actions` | 已删动作又冒出来 |
| 2 | `_mark` / `_markPad` / `_markKbm` **只允许**长在「新增动作」（`custom === 1`）上；官方动作带任一种即 FAIL | 官方默认键位被显示成自定义样式（v5438/v5439 事故） |
| 3 | 主键位表格**不得**出现删除图标 `.lb-km-del` | 玩家界面误出删除入口 |
| 4 | SCUM 业务断言：鼠标左键→`mouse_left`、中键→`mouse_scroll`、右键→`mouse_right`；<br>陀螺仪必须做主键（不得出现在 `chord`）；<br>`scum_rpt` / `scum_mode_prev` / `scum_mode_next` 不得存在 | 键位错位、被删动作复活 |
| 5 | 键帽 `.lb-km-key.custom` 必须与 `lbKmColCustom(aid, 当前列)` 一致 | 键帽配色与「本列是否真改动」脱钩（v5438 事故直接原因） |

---

## 三、「新增自定义动作」标准流程（三件套，缺一不可）

1. **① 层**：`LB_KEYMAP_CUSTOM.actions` 加动作条目（`{id, g, zh, zhPad, pad, kbm, note, custom:1}`）
2. **② 层**：`profile.map[aid] = { pad, kbm, _mark: 1 }`
3. **验收**：`lbKeymapAudit().ok === true`

> 通过 **动作管理 UI** 保存新动作时，代码已自愈（v5438 起自动补 `custom:1` + ② 层 + `_mark:1`）；
> **编辑既有官方动作时不再写 `_mark`**（改动由列级 diff 自动识别）。
>
> 🔴 **`custom:1` 的含义 = 游戏官方没有这个动作（我们新增的）**，不是「玩家改过」。
> 官方动作即使被玩家改键，也**不得**打 `custom:1` / `_mark:1`。

---

## 四、常见错法（历史案例）

| 错法 | 现象 | 正确做法 |
|---|---|---|
| 只写 ① 层不写 ② 层 | 「为什么是默认动作？」 | 三件套 |
| 把用户删掉的动作「恢复」回来 | 「为啥非要恢复毫无关系的东西」 | 删了就是删了；`deleted` 只清记录不复活实体 |
| 用「改名既有动作」代替「新增动作」 | 「谁让你当成默认动作添加」 | 用户说"加 X"默认=新增自定义动作，不是改写既有动作 |
| 给未改过的行加图标 | 「未改过就不该有删除按钮」 | 右侧图标严格 `e.isCustom` 才出 |
| 红叉删除图标 | 已作废（v5427） | 主表格只有紫点；删除只在「动作管理」 |
| 单键 + `chord` 不写 `mode:'chord'` | 组合键被静默吞掉 | 显式 `mode:'chord'` |
| 陀螺仪放进 `k` 数组第 2 位 | 被当组合键 | `k:['steamdeck_gyro']` + `chord:实体键` |
| 用 `_ver_check_b.py` 判部署 | 读到 CF 边缘缓存旧版本 | 页面内 `fetch(url+'?t='+Date.now(), {cache:'no-store'})` |
| **键帽底色用行级 `e.isCustom`** | 官方默认键（内射 `J`）被染成自定义紫底（v5438） | 键帽只用列级 `lbKmColCustom(aid, col)` |
| **给官方动作批量写 `_mark:1`** | 整表显示成「已修改」，紫点泛滥（v5438） | `_mark` 只给 `custom:1` 的新增动作 |

---

## 五、验收命令

```js
// 浏览器控制台 / Playwright evaluate
lbKeymapAudit()          // → {ok:true/false, fails:[], warns:[], info:{}}
```

`info` 会给出：`profileId / acts / baseActs / customActs / mapLen / isCustomActs / dots / deleted`

---

## 六、数据文件同步四处（改 SCUM 动作表时）

1. `堕落玩偶_动作表_v1.json`（权威源）
2. `堕落玩偶_导入_全部39条_v4.json` / `堕落玩偶_导入_黑色36条_v4.json`（重跑 `tmp/_scum_export3.py`，**必须保留 `custom` 字段**）
3. 浏览器 localStorage：`lb_keymap_actions_<玩家>_scum`（① 层）+ `lb_keymap_<玩家>`（② 层）
4. `_preview_scum_actions.html`（重跑 `tmp/_gen_preview_scum3.py`）


---

## v7111-v7113 · 取消「特殊键」概念，改「语义位 → 支持设备」自动推导表

### 用户口径
> 「其实不应该有特殊键的概念，应该是每个键 哪几种设备有，要有这么一个表」

### 契约变更（**推翻 v7096 的 padDev 设计**）
| 项 | v7096-v7110 | v7111 起 |
|---|---|---|
| 存储 | `pad`（共享）+ `padDev[dev]`（特殊键设备独立层） | **只有 `pad`**（padDev 全量迁回并删除） |
| 设备差异 | 写入时分流到不同层 | **读取时**按「键 → 支持设备」表过滤 |
| 判定 | `lbKmIsSpecialPadKey()`（组别 + 语义位） | `lbKmDevSupports(dev, key)`（纯查表） |

### 三张表（**全部自动推导，禁止手写键名**）
| 表 | 含义 | 数据源 |
|---|---|---|
| `LB_KM_SEM_DEVS` | **语义位 → 支持的设备集合**（核心） | `LB_KEYMAP_SEM`（xbox 基准）+ `LB_KEYMAP_SKIN[dev]` + `LB_KEYMAP_SKIN_MULTI[dev]` |
| `LB_KM_KEY_DEVS` | 键名 → 直接归属设备 | SKIN / SKIN_MULTI 里登记过的键 |
| `LB_KM_DEVPRE` | 设备键前缀 → 设备 id | `steamdeck`/`steam`/`controller`/`playstation`/`switch`/`frame`/`index`/`wiiu`/`wii`/`gamecube`/`playdate`/`quest`/`xbox` |

`lbKmKeyDevs(k)` **三级查询**：语义位 → 键名直接归属 → 设备前缀。
`lbKmDevSupports(dev, k)`：查不到归属 ⇒ **返回 true（不过滤）** —— 保守策略，绝不误删玩家绑定。

### 关键认知（务必记住）
> **跨设备共享的本质是「语义位相同」，不是「键名相同」。**
> `xbox_elite_paddle_top_left` / `controller_button_l4` / `playstation5_elite_fn_l` 是三个不同键名 = 同一个语义位 `p1`。
> ⇒ 表必须按 **sem** 索引（v7111 首版按键名索引，导致背键共享失效）。

### 推导结果（线上实测）
| 语义位 | 支持设备 |
|---|---|
| `p1` `p2`（Xbox 背键上排 / Steam L4·R4 / PS5 精英 FN L·R） | xbox + steam + playstation |
| `p3` `p4`（Steam L5·R5 / Xbox 背键下排） | xbox + steam |
| `ax` `bx` `xx` `yx` `lt` `rt` `du` `dd` `dl` `dr` `menu` | xbox + steam + playstation + switch + frame + wii + wiiu + gamecube + playdate + quest + index |
| `lsv` `lsh` `rsv` `rsh`（摇杆轴） | xbox + steam + playstation |
| 触控板 / 陀螺仪 / LG·RG（**无语义位**） | 仅 steam |

### 读取过滤（`lbKmPadFiltered(usr, dft)`）
1. 逐键 `lbKmDevSupports(当前设备, key)`，不支持的剔除
2. `chord` 同样过滤
3. 玩家配置**全部被剔除** ⇒ 回退动作默认值 `a.pad`

### 数据迁移（`lbKeymapMigrateDevPadBack`）
- v7110：仅当 `!lbKmPadHasSpecial(v)` 才搬回
- **v7111 起：无条件全量搬回** + `delete r.padDev`；多设备各自配置的仍保留（尊重）

### 验证（线上 v20261130-7113，零写入）
- `LB_KM_SEM_DEVS` 25 个语义位 / `LB_KM_KEY_DEVS` 213 个键
- `xbox_elite_paddle_top_left` / `controller_button_l4` / `playstation5_elite_fn_l` 三者均 → `["playstation","steam","xbox"]`
- `transfer`：steam 下 `alt=[steamdeck_trackpad_r]`；xbox 下 `alt=[]`
- `padDev` 1 条 → 0 条，`transfer.pad` 原值保留

### 踩坑（**必记**）
- ❌ `var _padCmp = (... && padN.k.length)` 若写在 `var padN = ...` **之前** ⇒ var 提升使 `padN === undefined` ⇒ `lbKeymapEff` 全线抛错。**新增变量必须检查声明顺序**。

---

## v7114 · 摇杆「按下」图标与「摇杆」本体区分

### 用户口径
> 「摇杆组的按下操作，你错误的用了实体键（无操作）的图标」

### 根因
`LB_KM_ICONK_STEAM`（v7085 正面清单）把 `stick_l_press` / `stick_r_press` 也映射成 `steamdeck_stick_l` / `steamdeck_stick_r`（摇杆本体圆环，**无按下三角**）
⇒ 「摇杆」组与「摇杆按键」组的图标完全相同，按下键看起来像"未绑定"。

### 修正
```js
'stick_l':'steamdeck_stick_l', 'stick_l_press':'steamdeck_stick_l_press',
'stick_r':'steamdeck_stick_r', 'stick_r_press':'steamdeck_stick_r_press'
```
- 本体 = 圆环 + L/R（无三角）
- 按下 = 圆环 + L/R + **顶部向下三角**

### 其他设备
`lbKmIconKey` 的 Steam 正面清单只在 `LB_KEYMAP.device === 'steam'` 时生效
⇒ Xbox 页用 `xbox_stick_l_press`、PS 页用 `playstation_stick_l_press`（各自设备的按下字形），已验证无覆盖。

### 验证（线上 v20261130-7114）
| 键 | 图标 |
|---|---|
| `steamdeck_stick_l_press` | `lbk-steamdeck_stick_l_press`（三角）|
| `steam_stick_l_press` | `lbk-steamdeck_stick_l_press`（统一用 deck 字形）|
| `steamdeck_stick_r_press` | `lbk-steamdeck_stick_r_press`（三角）|
| `steamdeck_stick_l` / `stick_r` | 本体圆环（不变）|
| `xbox_stick_l_press`（Xbox 页） | `lbk-xbox_stick_l_press` |

### 已知未处理
`steamdeck_stick_top_l` / `_top_r`（未绑定动作）图标仍是圆环 + L/R，与摇杆本体视觉相同 —— 因无绑定、不影响功能，暂不改。

### 线上版本
`v20261130-7114`

## v7115 · 「算不算改动」的判定统一到设备支持表

### 用户口径
> 「button.lb-km-key.lb-tipb 附件这个明明不是改键」

### 现象
Xbox 页「只看改动」里出现「整组转移」，主键按钮显示 **R2 按住 + A**（正是默认键位），玩家在 Xbox 上并没有改过它。

### 两处根因（口径分裂）
| # | 位置 | 问题 |
|---|---|---|
| 1 | `lbKeymapSkinKey(k)` 被当成「当前设备是否有此键」用 | 它只做「语义 → 当前设备键名」映射，对 `steamdeck_trackpad_r` 原样返回 ⇒ 认不出 Steam 独有键在 Xbox 下不存在 ⇒ 备选键差异未被过滤 |
| 2 | `lbKeymapEff` 的 `_padCmp` 取 `_padRaw`（原始存储值） | v7111 已把 Xbox 下不支持的备选键剔除（`padN.alt=[]`），有效配置**等于默认**，但判定仍按原始值 ⇒ isCustom=true |
| 3 | `lbKmSegSameAsDefault`：`if (seg !== 'main') return false` | 「默认没有备选键 ⇒ 任何备选键都算改过」不看该键在当前设备是否存在 |

### 根治（换判定口径，非调参）
- 新增 **`lbKmKeyInDev(k)`** = `lbKmDevSupports(lbKmDevId(), k)` —— 全项目「当前设备是否支持此键」的**唯一**判定，收口到 v7111 的 `LB_KM_SEM_DEVS`
- `lbKmSameAsDefault` / `lbKmActDiff` 的 `_u` 全部改用 `lbKmKeyInDev`
- `lbKmSegSameAsDefault` 备选段：该备选键在当前设备不存在 ⇒ 返回 true（等同未改）
- `lbKeymapEff._padCmp` 改用**过滤后的 `padN`**（不再用原始值）

> `lbKeymapSkinKey` 本身**不动** —— 它是「语义 → 当前设备键名」的渲染映射，被 20 处使用。
> 「是否有此键」是另一件事，两者不可混用。

### 验证（线上 v20261130-7115）
| 检查项 | Xbox | Steam |
|---|---|---|
| `lbKmKeyInDev('steamdeck_trackpad_r')` | **false** | true |
| `lbKmSameAsDefault('transfer')` | **true** | false |
| `lbKeymapEff('transfer').isCustom` | **false** | true |
| `lbKmSegCustom('transfer','pad',0)`（备选段） | **false** | true |
| `lbKmActDiff('transfer')` | **false** | true |
| 「只看改动」是否含 transfer | **否** | 是（仅渲染备选键那一段）|
| 底部「已改 N」 | **12**（原 13）| 13 |

Xbox 「只看改动」12 条真实改动：排泄、吹哨"你跟随我"、口哨"待在原地"、口哨"让飞行生物降落"、吹哨"全部跟随我"、吹哨"全部停下"、循环目标跟随距离、恐龙空中减速、球形镜头、拉近镜头、拉远镜头、更改恐龙镜头模式。

### 线上版本
`v20261130-7115`

---


## v7116 · 隐藏「非独立输入」的轴占位键位

### 用户口径
> 「div.lb-km-kv.lb-tipb 这两个按键到底是啥？」
> 「stick_top 是不是触摸摇杆？这个在 steam 里面是能绑键的」

### 结论
- `steamdeck_stick_l` = 左摇杆**本体**；`steamdeck_stick_l_down` = 左摇杆**向下单方向**
- 两者**没有语义位** ⇒ 永远不会被任何动作绑定（ARK 摇杆是轴输入，绑定挂在 `_horizontal` / `_vertical` 轴键位上）
- `steamdeck_stick_top_l/r` = Steam Deck 摇杆顶部**电容触摸**（Steam Input: Stick Touch）⇒ **独立可绑输入，保留**

### 判定口径（领域知识，非映射推导）
`LB_KM_NON_INPUT`（用 `lbKmSemBase` 去设备前缀匹配，新增设备自动套用）：

| 键 | 原因 |
|---|---|
| `stick_l` / `stick_r` | 摇杆本体，不是独立输入 |
| `stick_l_up/down/left/right` | 左摇杆单方向，无轴语义位 |
| `stick_r_down/left/right` | 右摇杆单方向（`stick_r_up` 有语义位 `rsu` ⇒ 保留）|
| `dpad` / `dpad_all` / `dpad_horizontal` / `dpad_vertical` | 十字键本体与组合 |

> **不要**用「无语义位」当判据 —— 触控板 24 个、`gyro`、`LG/RG`、`QUICKACCESS`、`stick_top_l/r`
> 都无语义位，但都是**真能绑的物理输入**。

### 入口
`lbKeymapPickGroups()`（唯一键池来源，同时服务「按按键」视图 + 改键器 + 动作管理选键器）
在 `lbKeymapDevKeys()` 之后过滤 `lbKmIsNonInput(k)`。

### 验证（线上 v20261130-7116）
| 组 | 改前 | 改后 |
|---|---|---|
| 面键 / 肩键 / 扳机 | 4 / 2 / 4 | 4 / 2 / 4 |
| **十字键** | 8 | **4**（`du` `dd` `dl` `dr`）|
| **摇杆** | 14 | **5**（`lsh` `lsv` `rsh` `rsv` `rsu`）|
| 摇杆按键 | 6 | 6（含 `stick_top_l/r`）|
| 触控板 | 24 | 24 |
| 菜单 / 系统 | 5 | 5 |
| 背键 / 附加 | 6 | 6 |
| 体感 / 手势 | 1 | 1 |
| **合计** | 74 | **61** |

- `lbKmIsNonInput` 抽查：`stick_l`/`stick_l_down`/`stick_r`/`dpad`/`dpad_horizontal_outline` = **true**；
  `stick_top_l`/`stick_top_r`/`stick_l_horizontal`/`stick_r_up`/`trackpad_l_outline`/`gyro` = **false**
- 已有绑定零丢失（底部「已改 13」不变，十字键 4 张卡绑定齐全）

### 线上版本
`v20261130-7116`

---


## v7117 · 摇杆轴键位拆成单方向 + 同义键名去重

### 用户口径
> 「摇杆 中 上下、左右 这种也可以判定为无语义，因为 上、下、左、右（放出）均可以单独映射；并随手把上下、左右 的映射拆出来放到 上、下、左、右 上」
> 「摇杆按键 按下 重复了，找根因」
> 「另：其他设备看看有没有同类问题」

### 一、轴键位 → 单方向

新增 8 个单方向语义位（`rsu` 原本只有 PS/Steam 侧有映射，补上 xbox 基准）：

| 语义位 | 含义 | xbox 基准键 | steam | playstation |
|---|---|---|---|---|
| `lsu` | 左摇杆上 | `xbox_stick_l_up` | `steamdeck_stick_l_up` | `playstation_stick_l_up` |
| `lsd` | 左摇杆下 | `xbox_stick_l_down` | `steamdeck_stick_l_down` | `playstation_stick_l_down` |
| `lsl` | 左摇杆左 | `xbox_stick_l_left` | `steamdeck_stick_l_left` | `playstation_stick_l_left` |
| `lsr` | 左摇杆右 | `xbox_stick_l_right` | `steamdeck_stick_l_right` | `playstation_stick_l_right` |
| `rsu` | 右摇杆上 | `xbox_stick_r_up`（补齐）| `steamdeck_stick_r_up` | `playstation_stick_r_up` |
| `rsd` | 右摇杆下 | `xbox_stick_r_down` | `steamdeck_stick_r_down` | `playstation_stick_r_down` |
| `rsl` | 右摇杆左 | `xbox_stick_r_left` | `steamdeck_stick_r_left` | `playstation_stick_r_left` |
| `rsr` | 右摇杆右 | `xbox_stick_r_right` | `steamdeck_stick_r_right` | `playstation_stick_r_right` |

旧轴语义位 `lsh`/`lsv`/`rsh`/`rsv` **保留定义**（历史数据兼容），但对应键位加入 `LB_KM_NON_INPUT` 隐藏。

`app_data.js` 8 条动作默认值已拆到单方向：

| 动作 | 旧 | 新 |
|---|---|---|
| `move_fwd` 向前 | `xbox_stick_l_vertical` | `xbox_stick_l_up` |
| `move_back` 向后 | `xbox_stick_l_vertical` | `xbox_stick_l_down` |
| `move_left` 向左平移 | `xbox_stick_l_horizontal` | `xbox_stick_l_left` |
| `move_right` 向右平移 | `xbox_stick_l_horizontal` | `xbox_stick_l_right` |
| `turn_left` 向左转 | `xbox_stick_r_horizontal` | `xbox_stick_r_left` |
| `turn_right` 向右转 | `xbox_stick_r_horizontal` | `xbox_stick_r_right` |
| `look_up` 向上看 | `xbox_stick_r_vertical` | `xbox_stick_r_up` |
| `look_down` 向下看 | `xbox_stick_r_vertical` | `xbox_stick_r_down` |

模拟视图无需改 `LB_KM_PHYS` —— `lbKmPhysOf` 的 fam 前缀最长优先匹配，`stick_l_up` 仍以 `stick_l` 为前缀 ⇒ 自动归 L STICK。实测 L/R STICK 各 6 个键位，聚合正常。

### 二、「按下重复」根因

`LB_KEYMAP_SKIN_MULTI.steam` 里一个语义位对应**一组同义键名**（v5328 设计）：

```js
lsp: ['steamdeck_stick_l_press', 'steam_stick_l_press', 'steamdeck_stick_side_l', 'steam_stick_side_l']
rsp: ['steamdeck_stick_r_press', 'steam_button_rp_outline', 'steamdeck_stick_side_r']
```

`_side` 是 `_press` 的另一种画法（侧视图），**共享同一批绑定** —— 设计正确。
但 `lbKeymapBindMap()` 给每个别名键名各出一张卡 ⇒ 两张卡内容必然完全相同（用户看到的「按下重复」）。

**修法**：`lbKeymapPickGroups()` 末尾按语义位去重（`lbKmDedupSem`），只保留 `disp[0]`：

- `disp[0]` 取值优先级：`LB_KEYMAP_SKIN_MULTI[dev][sem][0]` → `LB_KEYMAP_SKIN[dev][sem]` → `LB_KEYMAP_XBOX_SEM[sem]`
- 无语义位的键（触控板 / gyro / LG·RG / stick_top）各自独立，不参与去重

### 三、其他设备的同类重复（全部已消除）

| 设备 | 重复语义位 | 别名 |
|---|---|---|
| xbox | `du` `dd` `dl` `dr` | `xbox_dpad_*_outline` ↔ `xbox_dpad_round_*`（十字 / 圆盘两种画法）|
| playstation | `lsp` `rsp` | `playstation_button_l3` ↔ `playstation_stick_l_press` |
| playstation | `view` | `playstation3_button_select` + `playstation4_button_share` + `playstation5_button_create`（三代）|
| playstation | `menu` | `playstation3_button_start` + `playstation4_button_options` + `playstation5_button_options` |
| steam | `lt` `rt` | `controller_button_l2` ↔ `steamdeck_button_l2` |
| steam | `lsp` `rsp` | `steamdeck_stick_l_press` ↔ `steamdeck_stick_side_l` |
| 其余 8 个设备 | 无 | — |

### 四、验证（线上 v20261130-7117）

**全设备 `dup` 均为空数组**（去重生效）：

| 设备 | 键数 | 摇杆 | 摇杆按键 | 十字键 |
|---|---|---|---|---|
| xbox | 46 | 8 | 7 | 9（原 13）|
| playstation | 68 | 8 | 6（原 8）| 5 |
| switch | 64 | 9 | 6 | 17 |
| steam | 60 | 8 | **4**（原 6）| 4 |
| valveindex / steamframe / wii / wiiu / gamecube / playdate / metaquest | 24/34/43/33/39/13/29 | — | — | 无重复 |

Steam 摇杆 8 张卡绑定正确：`stick_l_up`→向前、`stick_l_down`→向后、`stick_l_left`→向左平移、`stick_l_right`→向右平移、`stick_r_up`→向上看、`stick_r_down`→向下看、`stick_r_left`→向左转、`stick_r_right`→向右转。

Steam 摇杆按键 4 张卡：`stick_l_press`、`stick_r_press`、`stick_top_l`、`stick_top_r`（`_side` 重复卡已消失）。

模拟视图：L STICK / R STICK 各 6 个键位，折叠引线与标签正常。

### 线上版本
`v20261130-7117`

---


## v7118 · 修回模拟视图实体键图标（v7116 引入的回归）

### 用户口径
> 「我服了你了 上一轮你怎么把本来正确的实体键图标也给换掉了？」

### 现象
模拟视图 L STICK / R STICK 热区图标变成子键位图形：
- L STICK → `steamdeck_stick_top_l`（v7116 时）/ `steamdeck_stick_l_up`（v7117 时）
- R STICK → `steamdeck_stick_r_up`

正确值应为摇杆本体 `steamdeck_stick_l` / `steamdeck_stick_r`（带 L / R 字母的圆环）。

### 根因
`lbKmsimMainKeyOf(ent)` 从**可绑定键池**（`ent.keys`）里挑「实体键本身」：

```js
if (fam0 && b === fam0) return k;          // base === 'stick_l' 才算本体
if (b.length < bestLen) { best = k; }      // 找不到 ⇒ 退化成 base 最短的子键位
```

v7116 把摇杆本体（`stick_l` / `stick_r`）判为「非独立输入」从键池移除 ⇒ `fam[0]` 再也匹配不上 ⇒ 退化成子键位。

**本质错误：把「可绑定键池」和「实体键图标来源」混成一件事。**

### 修法
`lbKmsimMainKeyOf` 新增第三级回退：键池里没有本体键时，用「**设备前缀 + fam[0]**」合成本体键名并校验字体：

```js
var cut = fb.length - bb.length;           // fb = lbKmBase(k)，bb = lbKmSemBase(k)
var cand = fb.slice(0, cut) + fam0;        // steamdeck_stick_l_up → steamdeck_stick_l
if (window.LB_KEYFONT && LB_KEYFONT[cand]) return cand;
```

键池保持 v7116 的隐藏状态不变（本体确实绑不了），只是**图标来源独立出来**，以后键池怎么变都不会再退化。

### 验证（线上 v20261130-7118）
模拟视图 27 个热区图标：
- L STICK → `lbk-steamdeck_stick_l` ✅
- R STICK → `lbk-steamdeck_stick_r` ✅
- 其余不变：A/B/X/Y → `steam_button_*`、LB/RB → `controller_button_l1/r1`、LT/RT → `controller_button_l2/r2`、触控板 → `steamdeck_trackpad_l/r`、VIEW/OPTIONS/QUICKACCESS/GUIDE、L4/L5/R4/R5、LG/RG、GYRO
- 截图目视：L/R STICK 为带字母的摇杆圆环，标签与折线引线正常

### 线上版本
`v20261130-7118`

---


## v7119-v7122 · 模拟视图热区改用字形孔洞几何（根治「不精确」）

### 用户口径
> 「div.lb-kmsim-hs ... 附件这类按键 没有严格精确的位于图形空洞的几何中心；找根因」

### 根因（三层，逐层剥出来）
| # | 层 | 事实 |
|---|---|---|
| 1 | **坐标是手写估值** | `LB_KMSIM_POS` 是硬编码百分比，注释自写「估值」。与字形孔洞实测比：能对上的项 <1.3%，**字形没画孔洞的项偏差 7%~26%**（Steam `view` 19.2%、Switch `view` 26.4%、PS5 `guide` 18.9%）|
| 2 | **字形本身就是数据源** | fontTools 解析 `controller_*` 字形：contour#0 = 机身外轮廓，其余为**逆时针孔洞**。孔洞 bbox 中心就是该部件「图形空洞」的严格几何中心 —— 完全可算，不用目测 |
| 3 | **度量口径错误** | ① `measureText` 在字体未加载完时量到 **fallback**（PS5/Switch 实测 1625×2031，真值 1459×970）② 即使已加载也有口径差 ③ 我用点极值算 bbox 时**把贝塞尔控制点也算进去了** ⇒ bbox 偏大（Steam 高 1064 vs 真实 1037，2.6%）⇒ 底图垂直拉伸、热区 y 系统性偏移 |

### 修法
1. 新增 `LB_KMSIM_BBOX`（fontTools `BoundsPen` 真实曲线 bbox）+ `LB_KMSIM_POS_MEAS`（孔洞中心）+ `LB_KMSIM_SIZE_DEV`（孔洞尺寸，按设备分表）
2. `lbKmsimMetrics` 优先用精确 bbox，不再依赖 `measureText`；返回里带 `px` 供绘制口径对齐
3. `lbKmsimPaintSil` 字号改为 `met.px * scale`（原来写死 `200 * scale`，与 2000px 度量不一致会把底图画小 10 倍）
4. `lbKmsimDraw` 尺寸取值改走 `lbKmsimSizeOf(dev, sem)`
5. 未列入 `POS_MEAS` 的语义位 = **该设备字形未画孔洞** ⇒ 沿用旧估值（按用户选定口径标注）

### 孔洞 → 语义位映射（经字形可视化逐设备核对）
| 设备 | 字形孔洞 | 可精确的语义位 |
|---|---|---|
| xbox | 8 | lsp rsp guide yx ax bx xx |
| steam | 7 | lp rp xx bx ax yx |
| playstation | 11 | touchpad rsp lsp dl dr dd du bx xx ax yx |
| switch | 7 | rsp lsp ax bx xx yx |

> Steam 的十字键 / 摇杆、各设备的 VIEW/MENU/GUIDE 字形未画孔洞 ⇒ 估值。

### 验证（线上 v20261130-7122）
| 指标 | 修复前 | 修复后 |
|---|---|---|
| host 宽高比 vs 字体真值 | 1.3533 vs 1.3853（**2.3%**）| **1.4172 vs 1.4166（0.04%）** |
| 字形墨迹盒 vs host | 高 717.6 / 736（差 2.4%）| **x0=0 y0=0 w=1019=host宽 h=719.1≈host高719（完全重合）** |
| 热区中心 vs 实测孔洞中心 | — | dx ≤ 0.01px，dy ≤ 0.01px |
| 目视 | Y/B/触控板肉眼可见偏移 | A/B/X/Y/L·R STICK/触控板 全部落在孔洞中心 |

### 线上版本
`v20261130-7122`

---


## v7123 · Xbox 背键不上模拟视图（根因：设备前缀被剥两次）

### 用户口径
> 「xbox的背键 为啥没在模拟视图上？查同类问题，修根因」

### 根因
`lbKmSemBase()` 用 `LB_KM_DEV_PRE` 循环剥离设备前缀（最多 4 层），而该正则里含 `elite`：

```
xbox_elite_paddle_top_left_outline
  -> lbKmBase 去 _outline -> xbox_elite_paddle_top_left
  -> 剥 xbox_  -> elite_paddle_top_left
  -> 再剥 elite_ -> paddle_top_left        <-- 多剥一刀
```

`LB_KM_PHYS` 里 p1 的 fam 是 `['button_l4','elite_paddle_top_left','l4']`
=> `paddle_top_left` 永远匹配不上 => `lbKmPhysOf()` 返回 null => 4 个背键进不了 bySem => 不画热区。

### 全设备扫描（133 个键未识别）分类
| 类别 | 键 | 结论 |
|---|---|---|
| ① elite 二次剥离 | `xbox_elite_paddle_*` ×4 | **真 bug，已修** |
| ② 实体键表缺定义 | `xbox_button_share`、`xbox_button_back`、`xbox_button_back_icon` | **漏定义，已补** |
| ③ 子键位 / 装饰图 | `steam_stick_*`、`steam_pad_*`、`trackpad_*`、`switch_buttons_*`、`switch_joycon_*`、`gamecube_stick_*`、`wii_controller_*`、`index_track_*`、`playdate_crank_*`、`xbox_ls/rs` | 正常，本不该单独成热区 |
| ④ 键鼠字体 | `PC_btn_*`、`IconLeftClick` | 不进模拟视图 |

### 修法
1. `LB_KM_DEV_PRE` 移除 `elite`（全局无任何键名以 `elite_` 作**首个**设备前缀；`elite_*` 形态反而能正常匹配 fam）
2. `view` 的 fam 追加 `button_back` / `back`（Xbox 的 Back 键 = 不同世代对 VIEW 的叫法，同一物理键）
3. `LB_KM_PHYS` 新增 `{sem:'share', name:'SHARE', fam:['button_share','share']}`
4. `LB_KMSIM_BACK` 新增 `share:[50,26]`（字形未画 => 估值：View/Menu 之间下方）
5. 背键位置沿用现有 `LB_KMSIM_BACK` 四角（p1/p3 左、p2/p4 右）

### 验证（线上 v20261130-7123，Xbox）
| 项 | 修复前 | 修复后 |
|---|---|---|
| 模拟视图热区数 | 17 | **22** |
| p1/p2/p3/p4 背键 | 无 | **有**（L4 16%/66%、R4 84%/66%、L5 11%/80%、R5 89%/80%）|
| SHARE | 无 | **有**（50%/26%）|
| `xbox_button_back_outline` | null | **view / VIEW** ✓ |
| VIEW 聚合键位数 | 1 | **3**（view + back + back_icon）|

### 线上版本
`v20261130-7123`

---


## v7124-v7126 · 分组合并 + 触控板/摇杆混合语义隐藏 + 菜单去重

### 用户口径
> 1. 摇杆、摇杆按键 分类合并
> 2. 触控板有大量无语义按键没有隐藏
> 3. 菜单系统里面有重复键位
> 4. 肩键 和扳机 分类合并
> 修正口径：「触控板 就像十字键一样，只保留实际独立语义的键，比如上、下、左、右、L、R，而混合语义的应该隐藏，比如没显示 L/R 的，比如 上下、左右 等」

### 改动
| # | 项 | 改法 |
|---|---|---|
| 1 | 摇杆 + 摇杆按键 | `lbKeymapGrpOf` 的 `摇杆按键` 分支返回 `摇杆`；`order` 去掉 `摇杆按键` |
| 4 | 肩键 + 扳机 | `肩键` / `扳机` 两个分支都返回 `肩键 / 扳机`；`order` 合并 |
| 2 | 触控板隐藏 | `LB_KM_NON_INPUT` 扩充：混合语义（`_horizontal`/`_vertical`/`_all`/`grid`/`selected`）+ 无 L/R 归属（`trackpad*`、`steam_pad*`）+ PlayStation 触控板混合方向 |
| 2 | 摇杆补充 | `steam_stick*`（1 代无 L/R）、`xbox_ls/rs`、`switch_stick_side` |
| 3 | 菜单去重 | `lbKmSemOf` 增加第三级「实体键表 fam **精确相等**匹配」；fam 补 `button_back_icon`、`button_start_icon`、`button_options_alternative`、`button_create_alternative` |

### 关键设计（防误杀）
- **`LB_KM_MIX_SEM = {lsh,lsv,rsh,rsv}`**：混合语义位**即使有语义位也必须隐藏** ——
  `lbKmIsNonInput` 里「有语义位就不隐藏」的保护只适用于单方向（如 `steam_stick_up` 是 `rsu` 的别名）。
  首版没区分，导致 `steamdeck_stick_l_horizontal`（lsh）被当成合法键位没隐藏。
- **fam 必须精确相等，不能前缀扩展** —— 否则 `stick_l_up` 会被当成 `stick_l` 的同义键被去重吞掉。
- **硬保护**：键位当前有绑定 ⇒ 一律不隐藏（即使命中清单），避免藏掉玩家真实配置。

### 验证（线上 v20261130-7126）
| 设备 | 改前总数 | 改后总数 | 摇杆 | 触控板 | 菜单 / 系统 | 肩键 / 扳机 |
|---|---|---|---|---|---|---|
| steam | 60 | **43** | 14→**10** | 30→**10** | 7→**4** | 4+4→**4** |
| xbox | 46 | **36** | 15→**10** | — | 4 | **4** |
| playstation | 68 | **55** | 14→**10** | 26→**19** | 5→**4** | **10** |
| switch | 64 | **59** | 11→**10** | — | **4** | **8** |

Steam 明细：
- 摇杆 10 = `stick_l/r` 的 `up/down/left/right`（8）+ `stick_l_press` / `stick_r_press`（2）
- 触控板 10 = `trackpad_l` + `trackpad_l_up/down/left/right` + `trackpad_r` + `trackpad_r_up/down/left/right`
- 菜单 4 = `view` / `options` / `quickaccess` / `guide`（`controller_icon` 与 `steamdeck_button_guide` 已合并）

### 已知未处理
- PlayStation 触控板仍是 19 个（PS4 与 PS5 两代画法各一套，属「旧世代」问题 —— 需接 `lbKmHideOld` 开关，独立于本次）
- `playstation5_button_create_alternative` 尚未与 `create` 合并（`lbKmSemOf` 对其返回的语义位需再核）

### 线上版本
`v20261130-7126`

---


## v7127-v7131 · 移除旧设备切换 + 分组标题代表图标

### 用户口径
> 1. `span.lb-km-oldbtn.lb-tipb` 直接不要这个切换了，steam1代的永久隐藏
> 2. 按按键 每个分类 要显示代表图标（大部分可以复用实体键图标），但是有特殊的，比如十字键 你直接找一个通用的十字（没着色的用来代表所有方向）
> 「摇杆、触控板 明明有不带LR图标的通用图标啊？」「能和十字键通用逻辑的尽量用通用逻辑」

### 一、旧设备切换彻底移除
- `lbKmHideOld()` 恒返回 `true`（不再读 `localStorage.lb_km_hideold`）
- 删除 `lbKeymapToggleOld()`
- `lbKmOldBtnHtml()` 恒返回 `''`（切换按钮消失）
- `lbKmIsOld` / `LB_KM_OLD_PRE` 保留（隐藏逻辑仍需）

### 二、组标题代表图标（一套通用逻辑）
`LB_KM_GRP_ICON`：每组只配**基础字形名候选**，运行时拼设备前缀：

```js
面键 ['button_a'] | 肩键/扳机 ['button_l1','lb','trigger_l1','button_l']
十字键 ['dpad'] | 摇杆 ['stick','stick_l'] | 触控板 ['trackpad','touchpad','pad','trackpad_l']
菜单 ['button_view','view','button_plus','button_home'] | 背键 ['button_l4','elite_paddle_top_left']
体感 ['gyro'] | 整手图 []（特判用 LB_KMSIM_SIL 整机剪影）| 其它 ['button_quickaccess','quickaccess']
```

`lbKmGrpIcon(grpName, keys)` 三级回退：
1. 前缀 × 候选名（**前缀顺序 = `LB_KM_PRE_FAM[dev]` 显式配置优先，组内推导的 pres 追加在后**）
2. 校验 `LB_KEYFONT[cand]` 存在
3. 全部不中 ⇒ 回退该组第一个键位的图标

### 踩的两个坑
| # | 现象 | 根因 | 修法 |
|---|---|---|---|
| 1 | Xbox 页显示 `steamdeck_button_l1` / `steam_stick` | 通用前缀列表含跨设备前缀 | `LB_KM_PRE_FAM` 按设备分（steam / xbox / playstation / switch…），只试同族 |
| 2 | Steam 摇杆显示 `steamdeck_stick_l`（带 L 本体）| `pres`（组内前缀 steamdeck_）排在 `fam` 之前，先命中具体键 | **fam 优先于 pres** |
| 3 | Steam 摇杆要 `steam_stick`（通用）而非 `steamdeck_stick_l` | Steam 的通用图形在 1 代 `steam_` 前缀下 | `LB_KM_PRE_FAM.steam = ['steam_','steamdeck_','controller_']` |

### 验证（线上 v20261130-7131）
| 组 | Steam | Xbox | PlayStation | Switch |
|---|---|---|---|---|
| 面键 | steam_button_a | xbox_button_a | playstation_button_circle | switch_button_a |
| 肩键 / 扳机 | steam_lb | xbox_lb | playstation_trigger_l1 | switch_button_l |
| **十字键** | **steam_dpad** | **xbox_dpad** | **playstation_dpad** | **switch_dpad** |
| **摇杆** | **steam_stick**（通用）| xbox_stick_l | playstation_stick_l | switch_stick_l |
| **触控板** | **steam_pad**（通用）| — | playstation5_touchpad | — |
| 菜单 / 系统 | steam_button_view | xbox_button_view | playstation5_button_create | switch_button_plus |
| 背键 / 附加 | steamdeck_button_l4 | xbox_elite_paddle_top_left | playstation5_elite_fn_l | — |
| 体感 / 手势 | steamdeck_gyro | — | — | switch_joycon_left_diagonal |
| 整手图 / 设备 | — | controller_xboxseries | — | controller_switch_pro |

- 旧设备切换按钮：`document.querySelector('.lb-km-oldbtn') === null`、`lbKeymapToggleOld === undefined`、`lbKmHideOld() === true`

### 线上版本
`v20261130-7131`

---



### v7136（2026-11-30 01:39:31）组图标「可渲染性」判据

> 铁律：判断某个 `lbk-XXX` 字形能不能显示，**唯一可信来源是真实渲染**，不是 `LB_KEYFONT`。

- `LB_KEYFONT` 只是 JS 侧登记表，`app.css` 的 `.lbk-XXX:before{content}` 才是渲染源，两者可能不同步
  （已知缺失：`steamdeck_gyro`、`keyboard_alt_left`）。
- 统一入口 `lbKmIconOk(name)`：离屏建 `<i class="lbk lbk-name">` → 测 `getBoundingClientRect().width > 0.5` → 缓存。
- 禁止用 `document.styleSheets` 扫描替代（线上取不到规则，会全空）。
- 组图标必须保证非空：候选链全落空时兜底 `controller_icon`。
- 组图标候选名支持 `设备:名` 语法（如 `steam:stick`），只在该设备下生效，用于单个设备跨命名体系取通用图形的特例。


### v7138（2026-11-30 01:46:05）组图标候选名三种语法

| 语法 | 含义 | 例 |
|---|---|---|
| `名` | 拼设备前缀（默认） | `['stick']` → `steam_stick` |
| `设备:名` | 只在该设备下生效，拼该设备前缀 | `['steam:stick']` → 仅 Steam 得 `steam_stick` |
| `=完整名` | **直接用该字形**，不拼前缀 | `['=touch_rotate_left']` |

- 字体命名体系外的字形（体感手势在 `lbk-touch`、键鼠 Alt 在键盘族）必须用 `=完整名`。
- 兜底按设备分流：`keymouse` → `generic_button`；手柄类 → `controller_icon`（后者属 `lbk-steam` 字体）。
- **已知不存在**：`steamdeck_gyro`、`keyboard_alt_left`（字体 + CSS 均无），勿再写入候选表。
- 全部 17 个字体中**没有任何 gyro/motion/sensor 字形**；体感请用 `touch_rotate_left/right`。


### v7140（2026-11-30 01:51:31）图标三级源（**最高优先级认知**）

| 级 | 源 | 判定 | 渲染 |
|---|---|---|---|
| ① | `LB_KEYSVG[name]` | 存在即有图形 | `<svg class="lbk-svg">...</svg>` |
| ② | `LB_KEYFONT[name]` + `app.css` `.lbk-name:before` | **必须测宽**（KEYSVG 之外 KEYFONT 可能与 CSS 不同步） | `<i class="lbk lbk-name">` |
| ③ | CDN PNG | 前两级都没有 | `<img>` |

- **禁止**用 `lbKeyChipHtml()` 渲染「组图标」—— 它内部走 `lbKeySrc()` 归一化键名，
  会把 `steamdeck_button_a` 之类设备专属键换掉（表现为"Steam 又被换成 1 代图标"）。
- **禁止**在 `document.fonts.status !== 'loaded'` 时缓存测宽结论（会永久误判）。
- `LB_KEYSVG` 里**只有一个陀螺仪图形** `steamdeck_gyro`（球体+轨道+中心点）；
  `xbox_gyro` / `playstation5_gyro` / `switch_gyro` **都不存在**，跨设备请用候选 `=steamdeck_gyro`。
- 键鼠分组：`alt_left` / `alt_right` / `ctrl_left` / `ctrl_right` 归「编辑 / 控制」（正则已改 `alt.*|ctrl.*`）。
- 体感键位：`lbKeymapDevKeys` 按设备前缀自动补 `XXX_gyro`（字体集 `ks` 未登记）。


### v7141（{ts}）陀螺仪图标别名

- 全项目**只有** `LB_KEYSVG['steamdeck_gyro']` 一个陀螺仪图形；`xbox_gyro` / `playstation5_gyro` / `switch_gyro`
  在 SVG / 字体 / CDN PNG **三级源里都不存在**。
- 显示层统一入口 `lbKmIconAlias(name)`：`XXX_gyro` → `steamdeck_gyro`。
  必须同时接入 `lbKeySrc()`（卡片）、`lbKmIconOk()`、`lbKmGrpIconHtml()`（组标题）—— 少一处就会出现空白。
- 数据层键名保持设备专属（`xbox_gyro` 等），别名只作用于显示。
- **键鼠设备禁止补 gyro 键位**（无陀螺仪；补了会因分组正则不识别而落「其它」）。


### v7143（{ts}）键池净化与体感硬件白名单

- **体感键位按硬件**：`LB_KM_HAS_IMU` 白名单制。Xbox 全系（含 Elite Series 1/2）**无陀螺仪/加速度计**；
  GameCube、Playdate 无；键鼠无 ⇒ 这些设备不显示「体感 / 手势」组。
- **装饰图剔除只能按精确名字**：禁止用 `/_outline$/` 一刀切 —— `g.ks` 保留的是 outline 版，
  显示层由 `lbKeySrc()` 归一成实心图形；删掉 outline 会让 `lbKmOutlineInUse()` 反向剔除实心版，键池崩塌。
  已知装饰图黑名单：`keyboard_outline`、`mouse_outline`、`switch_joycon_*`、`wii_controller_*`、
  `playdate_icon_outline`、`frame_icon_outline`、`index_button_outline`、`xbox_rs*`、`playstation_button_analog*`。
- **`wiiu_controller_*`** 属「整手图 / 设备」（`lbKeymapGrpOf` 的 `_controller` 规则）。
- **候选名语法只有一套** `[限定:]名`：`名` 拼设备前缀 / `设备:名` 限定设备 / `*:完整名` 全局直用。
- `lbKeymapDevKeys` 的 `LB_KEYMAP_KCACHE` 必须在 `LB_KEYSVG` 就绪后才写，否则会缓存错误结果。


### v7144（{ts}）同构键位按设备独立配置

- **层模型**（既有）：`map[aid].pad` 跨设备共用；`map[aid].padDev[dev]` 该设备独立覆盖；`lbKmEffRaw()` 读取时 padDev 优先。
- **写入规则（v7144 更新）**：`lbKmWrite(aid,'pad',nn)` 满足任一即写设备层：
  1. `lbKmPadHasSpecial(nn)` —— 绑定含「无语义位」键（触控板 / 陀螺仪 / 握把键 / 设备专有键）
  2. `m[aid].padDev[dev] !== undefined` —— 该设备**已有**独立条目（用户显式开了「仅本手柄」）
  否则写共享层，并**先撤掉**该设备的旧覆盖。
- **开关**：`lbKmToggleDevOnly(aid)`。开 ⇒ 复制当前生效值进 `padDev[dev]`；关 ⇒ 删除 `padDev[dev]`。
  UI 位置：「按动作」视图 `pad` 列行内、动作名右侧（`.lb-km-devon`，文案 `共用` / `仅本手柄`）。
- ⚠️ 一旦设备层存在，该动作在此设备页的**所有**改键都只影响本设备，直至手动关闭。
- 模拟视图弹层：`lbKmsimPanelShow()` 按热区实际矩形换边停靠（右半→停左，左半→停右），
  `lbKmsimPanelHide()` 必须清理内联 `left/right/top/bottom/visibility`。
