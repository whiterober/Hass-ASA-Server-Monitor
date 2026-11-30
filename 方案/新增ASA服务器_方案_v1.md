# 新增 ASA 服务器 · 功能方案 v1

- 创建时间：2026-11-30
- **最后更新：2026-11-30（v7150 已上线：S1 统一事实源 + HA 链路全量清理已落地；同日补充 §11 网络可达性自动检查）**
- 对象：`独立后端/dino_backend.py`、`ark_backup.py`、`app_core.js`、`srv_registry.json`
- 本文性质：实施文档。只写「要做什么 / 怎么做 / 怎么验 / 怎么回滚」
- 前置背景：脱离 ASM 已推进到阶段 5（起停、状态源、参数渲染均已自建），ASM 不再参与新增服务器；**同时已彻底脱离 HA**（前端 `LB_ARCH` 恒 `new`，HA token/sensor/AppDaemon 链路全部删除）

> 阅读约定：正文中 `✅ 已完成（v7150）` 表示该项已在 2026-11-30 上线并验证；其余为待实施。

---

## 0. 结论速览

| 维度 | 现状 | 本方案动作 | 性质 | 状态 |
|---|---|---|---|---|
| 服务器清单 | 曾有 **7 份口径各写各的**（见 §2） | 以 `srv_registry.json` 为**唯一事实源**，其余全部派生 | 换口径（根治） | ✅ 已完成（v7150） |
| 新增一台服 | 只能手工改代码常量 + 建目录 + 补注册表 | 面板「新建服务器」向导 + 后端创建 API（预演/执行/回滚） | 新增能力 | ✅ 已完成（S2 后端 v7151 / S4 向导 v7152） |
| 文件来源 | 无 | 三模式：`copy` 复制现有服 / `cache` 从更新缓存分发 / `register` 仅注册已有目录；`auto` 自动判断 | 新增能力 | ⏳ 待实施（S3） |
| 端口分配 | 人工挑 | 按现有编排规律自动取下一组可用端口 + 三重冲突校验 | 换口径（根治） | ✅ 已完成（v7151） |
| 参数模板 | 已有 `_srv_argv_build_template` 基座 | 复用，不另写一套 | 复用 | — |
| 纳管 | 靠人记住改哪些地方 | 创建时一次性自动纳入：状态 / 更新 / 备份 / MOD / 插件 / 启动队列 | 换口径（根治） | ✅ 口径已统一（v7150）/ 创建自动化待实施 |
| 删除服务器 | 无 | 只做「归档停用」，不做真删 | 新增能力 | ✅ 已完成（v7151） |

---

## 1. 现状基线：已有能力（不重复造轮子）

| 能力 | 实现 | 位置 | 状态 |
|---|---|---|---|
| 参数注册表 | `_srv_registry()` 读 `srv_registry.json`（30s 缓存） | `dino_backend.py` | 已有 |
| **清单派生（唯一事实源）** | `_srv_registry_raw()` / `_srv_list_build()` / `_srv_themes_build()` / `_srv_list_reload()`；安全阀：缺任一内置服即回落常量；`SRV_LIST_SRC=const` 可一键回退 | 同上 | ✅ v7150 |
| **统一清单接口** | `GET /api/servers`（含 `format=js` 生成前端兜底）、`GET /api/servers/diff`（双源对照）、`POST /api/servers/reload`（仅主宰者） | 同上 | ✅ v7150 |
| **状态缓存规范路径** | `GET /api/mem_status/<name>`（旧 `/api/states/sensor.*` 保留 DEPRECATED 兼容） | 同上 | ✅ v7150 |
| 配置驱动渲染命令行 | `_srv_argv_render()`、`_srv_argv_build_template()`、`_srv_argv_validate()` | 同上 | 已有 |
| 注册表写入（改已有服） | `_srv_argv_apply()`：校验 → 重建 template → 备份(10 个) → 原子替换 → 读回自检 → 失败自动还原 | 同上 | 已有 |
| 自建起服/停服 | `/api/srvctl/direct`、`_srv_direct_plan/start/stop` | 同上 | 已有 |
| 自建状态源 | `_srv_state()`（进程 + RCON TCP + 日志阶段）、`/api/srvctl/state` | 同上 | 已有 |
| 更新缓存与分发 | `_upd_cache_status()`、`_upd_make_plan()`、`_upd_walk()`、`_upd_apply_acf_from_src()`、`/api/update/apply` | 同上 | 已有 |
| 更新自动触发（默认关） | `UPDCACHE_AUTO` / `_updcache_auto_cfg()` | 同上 | 已有 |
| MOD 三件套 | `_mods_profile_sync()` / `_mods_lib_sync()` / `_mods_argv_sync()`、`_mods_policy()` | 同上 | 已有 |
| 插件分发 | `_asa_pkg_*`、`API_REQUIRED_PLUGINS=('Permissions','ServerOpsKitAPI')` | 同上 | 已有 |
| 安全回档 | `ark_backup.py`（`set_servers()` 由后端注入、备份/换档/校验） | `ark_backup.py` | ✅ v7150 注入 |
| 启动队列 | `_startq_loop`（队列 + 重试上限 + 静默护栏） | `dino_backend.py` | 已有 |
| 面板「规则」浮窗 | 启动参数 / GameUserSettings.ini / Game.ini 三 TAB，启动参数可编辑（仅主宰者） | `app_core.js` | 已有 |
| 前端服务器列表 | `LB.SERVERS`（`/api/servers` → `/api/themes` 回落 → localStorage 快照 → 兜底常量） | `app_core.js` | ✅ v7150 |

> 结论：**新增服务器 = 把已有能力串起来 + 新建一条注册链路**，不需要重写启停、状态、更新、备份。
> 口径层（S1）已于 v7150 完成，剩下的只是「创建动作」本身（S2~S4）。

---

## 2. 根因：一台服曾有 7 份口径（这是所有坑的来源）

| # | 口径 | 位置 | 当时现状 | 漏改后果 | 现在 |
|---|---|---|---|---|---|
| 1 | 后端服务器清单 | `dino_backend.py` `SERVERS` | 硬编码 11 台；全文约 327 行引用、28 处 `SERVERS.keys()` | 状态 / 更新 / RCON / 启动队列 / MOD 全部看不到新服 | ✅ 由 `_srv_list_build()` 派生（`SERVERS` 保持 dict 引用，热重载原地更新） |
| 2 | 后端展示主题 | `SERVER_THEMES` | 硬编码 11 台 | 前端无名称无图标 | ✅ 由 `_srv_themes_build()` 派生（`_SERVER_THEMES_CONST` 作兜底，11 台外观零变化） |
| 3 | 备份清单 | `ark_backup.py` `_ALL_SERVERS` | 硬编码 **10 台（漏 Bob）** | 新服不进备份/回档 | ✅ `set_servers()` 由后端注入，Bob 已归位（10 → 11 台） |
| 4 | 前端兜底清单 | `app_core.js` `LB_FALLBACK_SERVERS` | 硬编码 11 台 | 后端不可达时新服不显示 | ✅ 标注为 `GET /api/servers?format=js` 的生成物；运行时优先 `/api/servers` → localStorage 快照 |
| 5 | HA 主题传感器 | `sensor.asa_server_themes` | 外部配置（原优先源） | 前端不出现新服 | ✅ **已删除**（前端不再读，后端别名路由已移除） |
| 6 | 运行时注册表 | `srv_registry.json` | 每服 map/端口/template/flags 等 | 无条目则无法起服 | ✅ **成为唯一事实源** |
| 7 | HA 监控脚本参数 | AppDaemon `rcon_ports` / `server_themes` | 外部配置 | HA 传感器缺新服 | ✅ **已消失**（`asa_server_monitor_reliable.py` 归档到 `归档/`） |

**同一判断（这台服存不存在）曾有 7 份实现 ⇒ 必须先统一口径，再谈新增功能。**
只加一个「新建」按钮而不统一清单 = 打补丁，一年后每加一台服仍要手工改 7 处。

> ✅ 2026-11-30 v7150：7 份已全部收口为 1 份（`srv_registry.json`），线上 `GET /api/servers/diff` 返回 `zeroDiff=true`。

---

## 3. 目标架构：注册表 = 唯一事实源

### 3.1 注册表条目扩展（向后兼容）

`srv_registry.json` 现有字段全部保留，新增**元数据**（缺省时可从 abbr 推导，不强制）：

| 字段 | 必填 | 说明 |
|---|---|---|
| `map` / `sessionName` / `port` / `queryPort` / `rconPort` | 是 | 已有 |
| `clusterId` / `clusterDir` / `culture` / `maxPlayers` / `platform` / `flags` / `template` / `useDll` | 是 | 已有 |
| `enabled` | 否（默认 true） | false = 归档停用，不参与任何枚举 |
| `meta.name` | 否 | 中文名（缺省 = abbr） |
| `meta.icon` / `meta.emoji` / `meta.color` | 否 | 前端展示（缺省用中性默认） |
| `meta.createdAt` / `meta.createdBy` | 否 | 审计 |

> 兼容红线：`_srv_argv_apply()` 重建 template 的逻辑**不动**；新增字段只在 `_srv_registry()` 读出时透传。

### 3.2 派生链（改一次，全链路生效）— ✅ 已实现（v7150）

```
srv_registry.json  (唯一事实源)
   ├─ 启动/热重载 → _srv_list_reload() → SERVERS（动态字典，clear+update 保持引用）
   │     ├─ 状态：_srv_state / _srvctl_proc_snapshot
   │     ├─ 更新：_upd_status / _upd_make_plan / /api/update/apply
   │     ├─ MOD：_mods_*（策略不变，全服套用）
   │     ├─ 插件：_asa_pkg_*（全服分发）
   │     └─ 启动队列：_startq_loop
   ├─ _srv_themes_build() → SERVER_THEMES（meta 优先；无 meta 沿用 _SERVER_THEMES_CONST）
   ├─ ark_backup.set_servers(list) → _ALL_SERVERS（常量仅作未被注入时兜底）
   └─ GET /api/servers → 前端 LB.SERVERS（abbr/name/icon/ports/map/enabled）
         └─ 前端回落链：/api/servers → /api/themes → localStorage 快照 → 兜底常量
```

**派生常量清单（哪些改、哪些不改）**：

| 常量 | 原样 | 处理 | 说明 |
|---|---|---|---|
| `SERVERS` | `{abbr: rconPort}` | ✅ 派生（dict 引用不变） | 全部服务端枚举的唯一来源 |
| `SERVER_THEMES` | `{abbr: {...}}` | ✅ 派生（`_SERVER_THEMES_CONST` 兜底） | meta 覆盖，缺省零变化 |
| `ark_backup._ALL_SERVERS` | `tuple` | ✅ 注入（`set_servers()`） | 兜底常量保留 10 台原值 |
| `CRAFTING_COST_SERVERS` | `set(SERVERS.keys())` | **保持常量（不派生）** | 属**业务白名单**：代表「已部署 CraftingCost 插件命令的服」。新服必须先在插件侧部署该命令，再手工加入，否则查询会失败 |
| `ONLINE_XCHECK_SERVERS` | `{'Bob'}` | 保持常量 | 业务白名单（Bob 的 ListPlayers 会挂住已退服连接） |
| `VOLCANO_SERVERS` | `{'Gen'}` | 保持常量 | 业务白名单 |
| `API_REQUIRED_PLUGINS` | 常量 | 保持常量 | 插件名，不是服 |

> 判定原则：**「业务白名单」不改；「服务器全集」一律派生。**
> ⚠️ 新增服务器时，除注册表外唯一需要人工判断的就是 `CRAFTING_COST_SERVERS`（该服是否已部署 CraftingCost 命令）。

### 3.3 后端 API

| 路由 | 方法 | 作用 | 状态 |
|---|---|---|---|
| `/api/servers` | GET | 统一清单（含 enabled/ports/map；`format=js` 返回前端兜底常量片段） | ✅ v7150 |
| `/api/servers/diff` | GET | 双源对照：注册表派生 vs 内置常量（`zeroDiff` + `diffs[]`） | ✅ v7150 |
| `/api/servers/reload` | POST | 热重载清单（`SERVERS` / `SERVER_THEMES` / 备份模块），仅主宰者 | ✅ v7150 |
| `/api/mem_status/<name>` | GET | 状态缓存规范路径（旧 `/api/states/sensor.*` 保留 DEPRECATED 兼容） | ✅ v7150 |
| `/api/servers/plan` | POST | **预演**：端口分配、目录、文件来源判断、参数渲染、纳管项、风险，不写任何文件 | ✅ 已上线（v7151，仅 register） |
| `/api/servers/create` | POST | 执行创建（需 `confirm='CREATE'`；仅 register 模式；写注册表带备份+自检） | ✅ 已上线（v7151，仅 register） |
| `/api/servers/archive` | POST | 归档停用（需 `confirm='ARCHIVE'`；在跑则 409 拒绝；只置 `enabled=false`） | ✅ 已上线（v7151） |
| `/api/net/check` | GET | 单服四层网络体检 | ✅ 已上线（v7151） |
| `/api/net/check/all` | GET | 全服网络巡检（含 summary） | ✅ 已上线（v7151） |

> 权限：写操作 `_role_level >= 3`（主宰者）；读操作（`/api/servers`、`/api/servers/diff`）与 `/api/themes` 同级公开（不含敏感信息）。
> ⚠️ 路径注意：**不要用 `/api/status/<server>`** —— 该前缀已被「按缩写查 RCON 端口」占用（返回 `{server, port}`），状态缓存必须走 `/api/mem_status/`。

**预演输出样例（契约）**：

```json
{
  "ok": true,
  "abbr": "Vul",
  "ports": {"port": 7797, "queryPort": 27032, "rconPort": 32330},
  "dir": "D:\\ARK Server\\Servers\\Vul",
  "fileSource": {"mode": "cache", "reason": "缓存就绪(buildId=xxx)且目标不存在"},
  "disk": {"freeGB": 120.5, "needGB": 13.2, "ok": true},
  "argv": {"ok": true, "cmdline": "\"...AsaApiLoader.exe\" \"Volcano_WP\"?SessionName=..."},
  "managed": ["registry", "srv_list", "ark_backup", "mods", "plugins", "ini", "startq"],
  "warnings": ["该服未配置 meta，前端将使用中性默认主题", "CRAFTING_COST_SERVERS 需人工确认是否已部署插件命令"]
}
```

### 3.4 前端入口与向导 — ✅ 已实现（v7152）

- **入口**：`lbPwRowBuild()` 生成的工具行（「生存者选择」浮窗下方权限浮条 `#lbPwRow`）内，`_rlLv >= 3` 才显示，图标 `mdi-server-plus`，文案「**建服**」（v7153 由「新建服」缩短 —— 加入第 7 个入口后浮条内容宽约 397px、容器 399px 刚好挤不下会被 `flex-wrap` 甩到第二行，少一个字收回 11px（58→47px）后总宽 335px，7 项同排一行；`aria-label` 保留完整语义「新建服务器」）。
  > 与原计划的差异：**只在工具行放一个**，未在「系统管理」弹窗重复放第二个（避免两处入口维护分裂）。
- **向导 4 步**（复用 `.lb-picker-*` 浮窗骨架，`LB_SRVADD` 单例状态）：
  1. **基本信息**：缩写（2~8 位字母/数字，实时提示 `D:\ARK Server\Servers\<缩写>`，建后不可改）/ 中文名（可选）/ 地图（10 项下拉，含 `_WP` 后缀对照）/ 会话名（前缀 + 缩写自动拼接，可改）
  2. **端口与参数**：端口留空 = 自动分配（界面直接显示「当前推算 7797 / 27032 / 32330」）；集群 ID / 语言 / 最大人数 / 平台（PC·PS5·XSX）/ 集群目录；7 个附加参数胶囊点选切换
  3. **来源与预演**：`register`（可选）/ `copy`·`cache`（**S3 未开放，置灰**）；点「预演」调 `POST /api/servers/plan`，展示端口 / 目录存在性 / exe·acf 有无 / 完整命令行预览 / 阻塞项清单
  4. **执行结果**：调 `POST /api/servers/create`（需二次确认），返回注册结果与后续动作
- **交互红线（已落地）**：
  - 预演**绝不写任何文件**（纯只读检查）
  - **预演未通过 ⇒ 「下一步」被拦**（实测提示「请先预演并通过」）
  - 服务端 `create` **重新做全量校验**，不信任前端 —— 比原计划的「plan 哈希比对」更可靠：即使前端被篡改，缺 exe/acf 仍返回 400 `no_exe`
  - 原计划的「jobId 异步轮询进度条」**未实现**：`register` 模式是毫秒级操作，同步返回即可；等 S3 的 `copy`/`cache`（13GB 级）落地时再补异步任务
- 实测（2026-11-30，v7152）：入口出现 ✓ / 4 步渲染 ✓ / `Zzz` 预演正确报「目录缺 exe、缺 acf」✓ / 未通过时下一步被拦 ✓ / 注册表仍 11 台无残留 ✓

---

## 4. 新增流程（后端执行细节）

### 4.1 校验（任何写入之前）

| 校验 | 规则 |
|---|---|
| abbr | 2~4 位字母/数字，全局唯一（含 `enabled=false`） |
| 目录 | `D:\ARK Server\Servers\<abbr>` 不存在，或存在但满足 `register` 模式 |
| 端口 | 三个端口各自唯一（本服内不重复 + 注册表全表不重复 + 本机 TCP/UDP 占用探测） |
| 磁盘 | 目标盘剩余 ≥ 需求 × 1.2（需求按来源模式估算：copy/cache ≈ 13GB，register ≈ 0） |
| 参数 | 复用 `_srv_argv_validate()`（含 RCON 端口全表冲突检查） |
| 缓存 | `mode=cache` 时要求 `_upd_cache_status().hasContent` |
| 源服 | `mode=copy` 时要求源服 exe 存在且 acf buildId 可读 |

### 4.2 执行步骤（幂等 + 可回滚）

| 步 | 动作 | 失败处理 |
|---|---|---|
| 1 | 建目录骨架：`steamapps/`、`ShooterGame/Saved/{SavedArks,Config/WindowsServer,Logs}` | 记录已建目录，回滚时删除空目录 |
| 2 | 文件来源落地（见 §4.3） | 回滚：删除本次新建的文件/目录（只删本任务清单内的） |
| 3 | 克隆 acf：从 cache 源 acf 或源服 acf 复制到 `steamapps/appmanifest_2430930.acf`，再按 `_upd_apply_acf_from_src` 同款逻辑改写 buildid/manifest/size | 回滚：删除 acf |
| 4 | 写注册表：append 条目（原子写 + 备份 + 读回自检，沿用 `_srv_argv_apply` 的写盘与回滚策略） | 回滚：还原备份文件 |
| 5 | 热重载：`_srv_list_reload()` + `_arkbk.set_servers()` + 清前端缓存版本号 | 回滚：再次重载（注册表已还原） |
| 6 | MOD：`_mods_profile_sync/_mods_lib_sync/_mods_argv_sync`（`_mods_lib_sync` 传 `src_srv`=源服） | 记 warning，不阻塞创建（可重试） |
| 7 | 插件：按当前 `_asa_pkg_cur()` 分发 `ArkApi` + 必需插件；生成 SOK 默认 `config.json` | 记 warning，不阻塞 |
| 8 | ini（可选）：从模板服复制 `GameUserSettings.ini` / `Game.ini` | 记 warning |
| 9 | 自检：`_srv_argv_render(abbr)` 必须 ok；`_upd_server_status(abbr)` 可读；`_arkbk` 清单包含；`/api/servers` 包含 | 失败 ⇒ 自动回滚步骤 1~5 |

> **幂等**：重复执行同一 abbr 时，若注册表已存在且参数一致 ⇒ 返回 `already=true`；参数不一致 ⇒ 拒绝（要求先走「规则」浮窗或归档重建）。

### 4.3 文件来源三模式

| 模式 | 做法 | 适用 |
|---|---|---|
| `copy` | 从源服整目录复制，**跳过** `UPDATE_SKIP_DIRS`（`Saved/Config/Logs/ConfigBackups/Profile/Cache/steamapps/steamcmd/dumps`）+ 额外跳过 `SavedArks`；包含 `ShooterGame/Binaries/Win64`（含 ArkApi）、`ShooterGame/Content` | 已有同版本服、缓存未就绪、全新从未下载 |
| `cache` | 用 `_upd_walk()` 从 `D:\Cache` 逐文件复制（size+mtime 判据，可断点续跑）+ 步骤 3 写 acf | 缓存已就绪（推荐，最省时间且版本必然一致） |
| `register` | 不建文件，仅校验 `ShooterGame/Binaries/Win64/<exe>` + `steamapps/appmanifest_2430930.acf` 存在，然后写注册表 | 目录已由其他途径部署好 |
| `auto` | 目标为空/不存在 ⇒ 缓存就绪用 `cache`，否则 `copy`（源服默认取版本最新的服）；目标已有 exe+acf ⇒ `register`；目标有部分文件 ⇒ **拒绝**并报告 | 默认 |

**复制红线**：
- 绝不复制 `SavedArks`（存档）、`Logs`、`dumps`、`steamcmd`、`Cache`
- `Config` 默认不复制（可选 ini 模板单独处理）
- `steamapps` 不整目录复制（只克隆并改写 acf）
- 复制进度写入任务表，前端 2s 轮询；中断后重跑按 size/mtime 续传

### 4.4 端口自动分配

现有编排规律（11 台实测，见附录 A）：
- game：`7775 + 2n`（Bob=0、Isl=1 … Gen=10）
- query：`27010 + 2n`（Bob 特例 27016）
- rcon：`32319 + n`

分配算法：`next = max(已用) + 步长`，然后三重校验；跳过被占用值，直到找到合法组合。**不按顺序重排现有服**（只增不改）。

### 4.5 权限与审计

- 全部写操作：`_role_level >= 3`（主宰者），沿用 `_srvctl_guard`
- 审计：`_admin_log('SRV_CREATE abbr=... mode=... ports=... actor=...')`；注册表备份保留 10 份（沿用 `_srv_argv_backup_keep`）
- 危险动作二次确认：`confirm='CREATE'`；归档需 `confirm='ARCHIVE'`

---

## 5. 首次实操：新增第 12 台服（功能上线后的标准流程）

### 5.1 前置检查（只读）

- [ ] 目标盘剩余空间 ≥ 20GB（`Get-PSDrive D`）
- [ ] 更新缓存就绪：面板「更新」浮窗缓存卡显示有 buildId（或选择 `copy` 模式跳过）
- [ ] 目标端口段无占用：`Test-NetConnection 127.0.0.1 -Port 32330`（应失败）；UDP 端口用脚本绑定测试
- [ ] 新服 abbr 未出现在 `/api/servers` 与 `srv_registry.json`
- [ ] **网络四层体检（见 §11）**：`GET /api/net/check?server=<abbr>` 的 L1~L3 通过，L4 给出人工实测提示

### 5.2 面板操作（功能上线后）

1. 工具行「建服」（原「新建服务器」）
2. 填：abbr=`Vul`、中文名=`火山`、地图=`Volcano_WP`、会话名默认
3. 端口页确认自动分配（7797 / 27032 / 32330）→ flags 默认
4. 来源页选 `auto` → 查看预演（应提示 `cache`，复制约 13GB / 预计 6~12 分钟）
5. 执行 → 进度到 100% → 结果页逐项核对验收清单（§5.4）
6. 点「去启动」→ 等 `Full Startup` + `advertising for join`（约 30s）

### 5.3 手工等价步骤（UI 不可用时的兜底）

> 仅用于紧急场景；正常必须走向导。手工操作必须按此顺序，跳步会导致口径分裂。

1. 复制模板服目录（跳过 `Saved` 等，见 §4.3）：`robocopy D:\ARK Server\Servers\Isl D:\ARK Server\Servers\Vul /E /XD Saved Config Logs steamapps Cache dumps`
2. 复制并改写 acf：`copy D:\ARK Server\Servers\Isl\steamapps\appmanifest_2430930.acf D:\ARK Server\Servers\Vul\steamapps\`
3. 用「规则」浮窗无法给不存在的服写参数 ⇒ 直接用 `_srv_argv_apply` 同款脚本向注册表 append 条目（建议先用 `/api/servers/plan` 拿渲染好的 template；S2 上线前可手工构造）
4. 热重载清单：`POST /api/servers/reload`（仅主宰者）⇒ `SERVERS`/`SERVER_THEMES`/备份清单/`/api/servers` 同步出现 `Vul`（无需重启后端）
5. MOD 对齐：面板「插件/MOD」浮窗执行一次全服对齐
6. 启动并验收（§5.4）

### 5.4 验收清单（逐项实测）

- [ ] `/api/servers` 含新服，`/api/srvctl/state` 初始 `Stopped`
- [ ] `/api/servers/diff` 仍 `zeroDiff` 或差异仅为预期新增项
- [ ] 启动后 60s 内 `status=Running`、`pid` 非空、`rcon=true`
- [ ] `ShooterGame.log` 出现 `Full Startup` 与 `advertising for join`
- [ ] `/api/update/status` 新服 `same=true`（与缓存一致）
- [ ] 备份浮窗出现新服；`_arkbk` 能列出新服（当前 11 台含 Bob，加新服后为 12 台）
- [ ] 「规则」浮窗能读/写新服启动参数（写后 `_srv_argv_diff` 0 缺失 0 多余）
- [ ] MOD 对齐后 `library.json` 含策略内全部 MOD，起服日志无 `Missing module`
- [ ] 前端下拉/卡片/统计数正确（原 11 台显示为 12 台）
- [ ] `/api/mem_status/<name>` 与新服相关状态可读（如 `track_dino_status`）
- [ ] 重启后端后新服仍在（持久化）；`srv_registry.json` 备份新增 1 份且格式符合 indent=1 / LF / 无 BOM / 末尾无换行
- [ ] 确认是否需要把新服加入 `CRAFTING_COST_SERVERS`（需插件侧已部署该命令）

### 5.5 回滚

1. 面板「服务器」→ 选中 →「归档」（`confirm='ARCHIVE'`）
2. 归档动作：停服（若在跑）→ 注册表 `enabled=false` → 目录改名 `Vul_archive_<ts>` → 热重载 → 前端消失
3. 确认无需保留后，手工删除归档目录与注册表条目
4. 若注册表写入失败：自动还原备份（`_srv_argv_apply` 同款自检）；必要时手工 `copy` 回最新备份

---

## 6. 实施阶段（S1~S5）

| 阶段 | 内容 | 风险 | 验收 | 回滚 | 状态 |
|---|---|---|---|---|---|
| **S1 统一事实源** | `_srv_list_reload()` 从注册表构建 `SERVERS`；`_srv_themes_build()`；`ark_backup.set_servers()`；`GET /api/servers`；`GET /api/servers/diff`；`POST /api/servers/reload` | 中（327 行引用面） | ✅ `GET /api/servers` 11 台；`GET /api/servers/diff` → `zeroDiff=true`；11 台全部接口行为不变 | 开关 `SRV_LIST_SRC`：**默认 `registry`（带安全阀：缺任一内置服自动回落常量）**；置 `const` 一键回退改造前 | ✅ **已完成（v7150，2026-11-30 上线）** |
| **S2 创建 API**（不建文件） | `/api/servers/plan` + `/api/servers/create`（仅 register 模式）+ `/api/servers/archive` + `_net_check()` / `/api/net/check`（§11） | 中 | 用一台**临时目录**模拟注册 → 起服 → 归档；现有 11 台零影响；网络体检 L1~L3 正确 | 删除注册表条目 + 还原备份 | ✅ **已完成（v7151，2026-11-30 上线，反向验证 7 项通过）** |
| **S3 文件来源** | `copy` / `cache` 两模式 + acf 克隆改写 + 磁盘预检 + 断点续跑 | 中高（大文件） | 复制完成自检：文件数/字节数与源一致；`_upd_make_plan` 对新服 `add=0` | 删除新建目录（只删本任务清单） | ⏳ 待实施 |
| **S4 前端向导** | 入口按钮 + 4 步向导 + 结果页 + 预演拦截（服务端复校为权威） | 低 | 手机端可用；误关可重入；预演未通过不可执行 | 移除入口（后端 API 保留） | ✅ **已完成（v7152，2026-11-30 上线，浏览器实测通过）** |
| **S5 首台实操** | 按 §5 新增第 12 台；用 `GET /api/servers?format=js` 刷新前端兜底常量；更新文档 | 中 | §5.4 全绿 | §5.5 | ⏳ 待实施 |

> 阶段顺序理由：**先统一口径再开放创建**。若先做创建，每建一台都是在加深 7 份口径的分裂。
> S1（v7150）、S2（v7151）、S4（v7152）均已于 2026-11-30 落地并线上验证。当前「新增一台服」已可**全程走面板**（register 模式）；
> 余下只有 S3（`copy`/`cache` 大文件分发，13GB 级）与 S5（首台实操）。

---

## 7. 明确不做（避免重复造轮子）

| 项 | 理由 |
|---|---|
| SteamCMD 全量下载安装新服 | 首版用 `cache`（本地已有 12GB 缓存）或 `copy`；手册保留 `steamcmd +force_install_dir` 命令作兜底 |
| ASM 式 Mods 浏览器 / 云端账号 / Auth | 与新增服务器无关 |
| 定时重启 / 崩溃拉起 / 清龙定时器 | 用户口径（2026-11-28）不使用，不复刻 |
| 真删除服务器 | 只归档；删除是手工动作（数据无价） |
| 跨机器部署 | 仅本机 `D:\ARK Server`；多机属另一需求 |
| 自动刷新前端兜底常量 | `LB_FALLBACK_SERVERS` 现为 `GET /api/servers?format=js` 的生成物，需手工跑一次；不为此加构建步骤（首屏优先 `/api/servers`，兜底只在后端完全不可达时生效） |

---

## 8. 风险与回滚

| 风险 | 概率 | 应对 |
|---|---|---|
| `SERVERS` 动态化引发未知引用点行为变化 | 中 | ✅ 已缓解：安全阀（缺任一内置服即回落常量）+ `SRV_LIST_SRC=const` 一键回退 + `GET /api/servers/diff` 零差异确认 |
| 注册表出现拼写垃圾条目 ⇒ 混入全量枚举（幽灵服） | 低 | ⏳ 待实施：派生时校验 abbr 格式（2~4 位字母数字）与 rconPort 范围 |
| 端口冲突（尤其 UDP game/query） | 低 | 三重校验（表内唯一 + TCP 探测 + UDP 绑定测试） |
| 复制半截导致「目录存在但不可用」 | 中 | size/mtime 断点续跑；自检失败自动回滚；`auto` 遇部分文件直接拒绝 |
| 磁盘写满 | 低 | 预演强校验剩余空间 ≥ 需求 × 1.2 |
| 新服 MOD 未对齐 ⇒ 起服反复下载 | 中 | 创建第 6 步强制跑 `_mods_*`，自检 `library.json` 四项全对 |
| 注册表写坏 | 低 | 原子写 + 备份 10 份 + 读回自检失败自动还原（沿用现有策略） |
| 前端缓存仍显示旧 11 台 | 低 | ✅ 已缓解：`/api/servers` 带版本号；前端 localStorage 快照随拉取刷新；部署走 `LB_VERSION` 递增 + CF purge |
| 新服未部署 CraftingCost 命令却进入 `CRAFTING_COST_SERVERS` | 低 | 该集合保持**手工白名单**，不随派生自动扩张；新增服需人工确认后再加 |

---

## 9. 验收（功能级）

**S1（口径统一）— ✅ 2026-11-30 已通过**
- [x] `GET /api/servers` 返回 11 台，`src=registry`
- [x] `GET /api/servers/diff` → `zeroDiff=true`、`diffs=[]`
- [x] `GET /api/themes` 11 台，外观零变化
- [x] `/api/mem_status/refresh_tamed_status` 200 且 `/api/states/sensor.*` 200（双通）
- [x] `/api/status/Isl` 仍返回 port=32320（查端口接口未被抢）
- [x] 前端 v20261130-7145 浏览器实测：11 台、零 console 报错、状态面板全部运行中

**S2~S5（创建动作）— ⏳ 待实施**
- [x] `POST /api/servers/plan` 预演（v7151 上线；虚构 Zzz 正确报「目录缺可执行文件」+ 端口自动分配 7797/27032/32330）
- [x] `POST /api/servers/create` 缺 confirm → 400 `need_confirm`；目录不存在 → 400 `no_exe`（v7151）
- [x] `POST /api/servers/archive` 缺 confirm → 400；不存在 → 404；**在跑 → 409 `running`（pid=63108）**（v7151）
- [x] 反向验证后注册表零改动（11→11，`zeroDiff=true`）
- [ ] 从面板完成一次「新建 → 启动 → 验收 → 归档」全流程，全程不手工改代码（待 S4 前端）
- [ ] 新建一台后，以下位置自动出现且一致：前端下拉/卡片、`/api/servers`、`/api/srvctl/state`、`/api/update/status`、备份浮窗、规则浮窗
- [ ] 现有 11 台的所有接口行为与改造前一致（`diff` 零差异 + 抽查 5 个接口）
- [ ] 预演输出与实际执行结果一致（端口/目录/来源/文件量误差 < 1%）
- [ ] 归档后所有位置消失，且目录数据保留
- [ ] 后端重启后状态保持（持久化）
- [ ] 权限：非主宰者看不到入口、调 API 返回 403
- [ ] **网络体检（§11）**：新服 `GET /api/net/check?server=X` 的 L1~L3 通过；全服 `/api/net/check/all` 11 台 < 3 秒

---

## 10. 复核出的优化点（待决策）

> 2026-11-30 复核（S1 上线后）新增，均为「不紧急但值得做」的加固项。

| # | 优化点 | 现状 | 建议做法 | 收益 | 风险 |
|---|---|---|---|---|---|
| 1 | **派生缺格式校验（防幽灵服）** | `_srv_list_build()` 接受任何带 `rconPort` 的 key，注册表若有拼错条目（如 `Isll`）会变成「服」并混进更新的全量遍历、备份枚举 | 加 `abbr` 正则 `^[A-Za-z0-9]{2,4}$` + `rconPort` 范围 1024~65535 校验，不合法则跳过并记 warning | 防止错误注册导致全服操作扫到不存在的服 | 低（只加校验，不改正常路径） |
| 2 | **前端兜底常量无自动同步** | `LB_FALLBACK_SERVERS` 是 `GET /api/servers?format=js` 的生成物，新增服后需手工跑一次；否则首次访问且后端不可达时会少一台 | 方案 A：新增服后由 `/api/servers/reload` 的响应带上提醒；方案 B：前端启动时比对 localStorage 与兜底常量，不一致仅打日志（不覆盖） | 消除「离线首屏少一台」的隐患 | 低 |
| 3 | **`CRAFTING_COST_SERVERS` 不随派生扩张** | 新服加入 `SERVERS` 后不会自动获得 CraftingCost 查询能力 | 保持现状（业务白名单正确语义），仅在创建向导/文档里显式提示「如需该能力请先部署插件命令再加白名单」 | 避免误调用不存在的插件命令 | 无（文档层） |
| 4 | **`/api/servers/diff` 可长期保留为健康检查** | 原设计为「迁移期用，S1 验收后废弃」 | 建议保留：每次 `/api/servers/reload` 后自动跑一次 diff，差异写入 `_admin_log`（不作为阻断） | 注册表被误改时能第一时间发现 | 无（只记日志） |
| 5 | **网络可达性自动检查（§11）** | 新增服时只能靠人工测端口；无防火墙/映射体检 | 后端 `_net_check()` 四层检查：L1 配置 / L2 端口监听 / L3 防火墙规则 / L4 间接证据；`GET /api/net/check` + `/api/net/check/all` | 新服上线前就能发现「防火墙没放行」，避免玩家连不上却查不出原因 | 低（只读查询 + 只生成修复命令不自动执行） |

---

## 11. 网络可达性自动检查（防火墙 + 端口映射）

> 2026-11-30 补充（用户口径：检查服务器防火墙放行、端口映射，看能否自动化）。

### 11.1 结论速览：能自动化到什么程度

| 检查项 | 自动化级别 | 判据 | 可靠度 |
|---|---|---|---|
| 端口配置一致性 | ✅ 全自动 | 注册表内 `port`/`queryPort`/`rconPort` 唯一 + 范围合法 + 与内置服不冲突 | 高 |
| UDP 端口监听 | ✅ 全自动 | `Get-NetUDPEndpoint` 中存在该端口，且 `OwningProcess` 属于该服进程 | 高 |
| TCP RCON 监听 | ✅ 全自动 | `Get-NetTCPConnection -State Listen` 匹配 `rconPort` | 高 |
| **防火墙放行** | ✅ **全自动（只读）** | `netsh advfirewall firewall show rule name=all dir=in` 解析：① UDP 端口规则（`localport` 含 `port`/`queryPort`）入站且 Enabled/Allow；② 程序规则 `AsaApiLoader.exe` / `ArkAscendedServer.exe` 入站 Allow | 中高（"规则存在"≠"必然生效"） |
| **端口映射（路由器 NAT）** | ⚠️ **无法直接读取** | 无标准协议/API 可查各家路由器 NAT 表 | — |
| 公网可达性（端到端） | ⚠️ 间接证据 | ① 日志 `advertising for join`（EOS 注册成功）② 历史玩家连接记录 ③ 可选 Hairpin UDP 探测 | 中 |

**一句话结论**：**防火墙 100% 可自动检查；端口映射无法从本机直接读，只能做「间接证据链 + 一次人工外部实测」。**

### 11.2 为什么端口映射不能直接查（实测依据）

| 依据 | 实测结果 |
|---|---|
| ASA 的 `port`(7775) 与 `queryPort`(27010) 均为 **UDP** | 代码 `_srv_state()` 已注明「game/query 是 UDP，不能用 TCP 探测判活」 |
| UDP 无连接，超时无法区分「服务未响应」与「包被防火墙丢弃」 | 本机 → `192.168.199.3:27010` 发 A2S_INFO：**3 秒超时**；同机 TCP `32320` **立即可达** ⇒ ASA 不响应标准 A2S，UDP 探测不可作判据 |
| 外部端口检测服务不可依赖 | 本机访问 BattleMetrics API 实测 `SSL: UNEXPECTED_EOF`（网络不可达）；且其 UDP 检测本身不覆盖 ASA 协议 |
| 路由器 NAT 表无统一读取方式 | 各厂商 UI/API 不同，且多数家用路由不开放 API |

### 11.3 四层检查设计

| 层 | 检查内容 | 执行位置 | 全自动 | 失败含义 |
|---|---|---|---|---|
| **L1 配置** | 端口唯一性 / 范围 / 与内置服冲突 | 后端（读注册表） | 是 | 配置错，必然连不上 |
| **L2 监听** | UDP `port`+`queryPort`、TCP `rconPort` 是否真的在监听且 PID 属于该服 | 后端（`Get-NetUDPEndpoint` / `Get-NetTCPConnection`） | 是 | 服务器没起 / 参数写错 / 端口被占 |
| **L3 防火墙** | UDP 端口规则 + 程序规则（入站 Allow） | 后端（`netsh advfirewall`） | 是 | 局域网可能通、公网一定连不上 |
| **L4 公网** | EOS 注册日志 + 历史玩家连接 + 可选 Hairpin | 后端（读日志/`_online.json`） | 部分 | 只能提示"需人工外部实测" |

### 11.4 后端实现要点

**新增函数**：`_net_check(server)` → 复用 `_srv_state()` 的进程信息 + 注册表端口。

```python
def _net_check(server):
    """四层网络体检（只读）。返回 {ok, server, ports, layers:{...}, verdict, actions[]}"""
    # L1：注册表端口与自己/与其他服比对（含 _SRV_PORT_MIN/MAX 范围校验）
    # L2：netstat -ano 一次快照（UDP/TCP 都在内，20s 缓存）
    # L3：netsh advfirewall firewall show rule name=all dir=in **verbose**（一次快照，60s 缓存）
    #     ⚠️ 必须 verbose 且只认「无程序限制」规则 —— 见下方判据陷阱
    # L4：读 ShooterGame.log 尾部 200KB 的 'advertising for join' + 玩家连接记录
```

**⚠️ L3 判据陷阱（实现时实测踩坑，务必遵守）**：

| 现象 | 根因 | 正确做法 |
|---|---|---|
| 本机没跑 ASA，L3 却报「全部已放行」 | 初版只按 `Protocol=UDP + LocalPort=Any + Allow + In` 判定；而 **程序入站规则**同样显示 `LocalPort=Any`，且其中存在 `Program: System` 的宽泛规则（本机 1 条即覆盖全部端口） | 必须用 `verbose` 拿 `Program` 字段，**只认 `Program` 为空 / `Any` / `NotRequired`** 的规则；带具体程序（含 `System`）的一律跳过并计数 `skippedProgramRules` |
| 规则条数与实际不符（name 为空） | 非 verbose 输出部分字段被省略 | 用 verbose；name 仅作展示，缺失不影响判据 |

**返回契约**：

```json
{
  "ok": true,
  "server": "Vul",
  "ports": {"port": 7797, "queryPort": 27032, "rconPort": 32330},
  "layers": {
    "L1": {"ok": true, "conflicts": []},
    "L2": {"ok": true, "udp": {"7797": true, "27032": true}, "tcp": {"32330": true}, "note": ""},
    "L3": {"ok": false, "rules": 1812, "skippedProgramRules": 460,
           "covered": [], "missing": [7797, 27032],
           "hitRules": [], "note": "缺 UDP 入站放行 ⇒ 局域网可能通、公网一定连不上"},
    "L4": {"ok": null, "evidence": ["log: advertising for join（EOS 注册成功）"],
           "note": "端口映射无法从本机直接检测（UDP 无连接 + 无路由器 API）；请用手机 4G 实测一次"}
  },
  "verdict": "warn",
  "actions": [
    "netsh advfirewall firewall add rule name=\"ASA-Vul-udp-7797\" dir=in action=allow protocol=UDP localport=7797",
    "netsh advfirewall firewall add rule name=\"ASA-Vul-udp-27032\" dir=in action=allow protocol=UDP localport=27032"
  ],
  "warnings": ["verdict=warn（详见各层 note）"]
}
```

**自动修复边界（红线）**：
- 只**生成** `netsh ... add rule` 命令，**不自动执行**（改防火墙属高危，必须主宰者手动确认）
- 前端提供「复制命令」按钮，不提供「一键执行」

**新增 API**：

| 路由 | 方法 | 作用 | 权限 |
|---|---|---|---|
| `/api/net/check?server=X` | GET | 单服四层体检 | 登录用户 |
| `/api/net/check/all` | GET | 全服巡检（L1~L3 并发；L4 只读历史） | 登录用户 |

### 11.5 与「新增服务器」流程的集成

| 环节 | 集成点 |
|---|---|
| 预演 `/api/servers/plan` | 增加 `network` 字段：预计端口 + 当前是否被占（L1）+ 防火墙是否需要新增规则（L3 预判） |
| 执行 `/api/servers/create` | 步骤 9 自检追加 `_net_check` 的 L1~L3；L3 失败只记 warning（映射需人工），并把修复命令写进结果页 |
| 前端向导结果页 | 显示四层结果（绿/黄/红）+ 「复制防火墙修复命令」+ 「人工实测提示」 |

### 11.6 全服巡检（用户口径：新增服检查 + 全服巡检）

- 面板「服务器」浮窗增加「网络体检」按钮 → 调 `/api/net/check/all`
- 结果按服展示四层状态；L2/L3 失败在该服卡片打红点
- 建议加进「启动后自动体检」：服务器进入 `Running` 后 60s 自动跑一次 L2~L4，结果写 `_admin_log`（不告警刷屏）

### 11.7 验收

- [ ] 新服创建后 `/api/net/check?server=X` L1~L3 结果正确
- [ ] 故意删除一条防火墙 UDP 规则 → L3 报 `ok:false` 且 `actions` 给出正确命令
- [ ] 停服后 L2 变 `ok:false`
- [ ] 全服 11 台巡检耗时 < 3 秒（L1~L3；L4 只读文件）
- [ ] 非管理员运行后端时 L3 降级为 `unknown` 而非报错崩溃

### 11.8 已知局限（必须写在文档里，避免误判）

1. **端口映射只能间接判断** —— 最终仍需一次「手机 4G（非家宽 WiFi）实测能否搜到并连接」
2. **防火墙"规则存在"≠"生效"** —— 若存在 Block 规则且优先级更高，仍会被拦；L3 只能给出「有/无 Allow 规则」
3. **`Get-NetFirewallPortFilter` 需管理员权限**（实测 `Access denied`）⇒ 实现必须用 `netsh`（普通用户可只读）
4. **程序规则 ≠ 端口放行**（实测踩坑）—— 程序入站规则也显示 `LocalPort=Any`，含 `Program: System` 的宽泛规则会覆盖所有端口 ⇒ 必须用 `verbose` 并只认「无程序限制」规则，否则 L3 恒真（假阳性）
5. **ASA 不响应标准 A2S** ⇒ 不能用 A2S 查询作 UDP 端口判据
6. 后端与游戏服必须**同机**才能查本机防火墙；若未来拆分，L2/L3 需改为远程执行
7. **性能**：`netsh ... verbose` 约 800KB / 0.7s、`netstat -ano` 约 50KB / 0.3s ⇒ 必须**一次快照 + 缓存**（实测 11 台巡检 7ms）；若逐服调用会变成 8 秒级慢接口

---

## 附录 A · 现有 11 台端口编排（实测快照）

| abbr | map | game | query | rcon | 备注 |
|---|---|---|---|---|---|
| Bob | `BobsMissions_WP` | 7775 | 27016 | 32319 | MOD 1005639 |
| Isl | `TheIsland_WP` | 7777 | 27010 | 32320 | 多 `-ignoredupeditems` |
| Sco | `ScorchedEarth_WP` | 7779 | 27012 | 32321 | |
| Cen | `TheCenter_WP` | 7781 | 27014 | 32322 | |
| Abe | `Aberration_WP` | 7783 | 27018 | 32323 | |
| Ext | `Extinction_WP` | 7785 | 27022 | 32324 | |
| Ast | `Astraeos_WP` | 7787 | 27020 | 32325 | |
| Rag | `Ragnarok_WP` | 7789 | 27024 | 32326 | |
| Val | `Valguero_WP` | 7791 | 27026 | 32327 | |
| Los | `LostColony_WP` | 7793 | 27028 | 32328 | |
| Gen | `Genesis_WP` | 7795 | 27030 | 32329 | |

公共参数：`clusterid=9102`、`-ClusterDirOverride="D:\ARK Server"`、`culture=zh`、`platform=PC`、`maxPlayers=70`、`-usestore`、`-BackupTransferPlayerDatas`、`-NoBattlEye`、`-NoTransferFromFiltering`
数据来源：`tmp/_argv3_out.txt`（2026-11-28 注册表渲染快照）

下一组可用（第 12 台默认）：game `7797` / query `27032` / rcon `32330`

---

## 附录 B · 单服目录结构与纳管点

```
D:\ARK Server\Servers\<abbr>\
├─ steamapps\appmanifest_2430930.acf        ← 更新分发判据（buildid/manifest）
└─ ShooterGame\
   ├─ Binaries\Win64\
   │  ├─ AsaApiLoader.exe / ArkAscendedServer.exe   ← useDll 决定起哪个
   │  ├─ ArkApi\AsaApi.dll + Cache\...              ← 插件框架
   │  ├─ ArkApi\Plugins\{Permissions,ServerOpsKitAPI}\  ← 必需插件
   │  ├─ _disabled_plugins\
   │  └─ ShooterGame\ModsUserData\<gid>\library.json ← MOD 安装记录（CFCore 判据）
   ├─ Content\                              ← 本体资源 / Mods
   └─ Saved\
      ├─ SavedArks\<Map>\<Map>.ark          ← 存档（复制时禁止带入）
      ├─ Config\WindowsServer\GameUserSettings.ini / Game.ini
      └─ Logs\ShooterGame.log               ← 状态源阶段判据
```

集群目录：`D:\ARK Server\clusters\9102`（`-ClusterDirOverride="D:\ARK Server"` + `-clusterid=9102`）

---

## 附录 C · 关键函数/常量索引（按名字检索，行号会漂移）

| 名字 | 用途 |
|---|---|
| `SERVERS` / `SERVER_THEMES` | 后端清单与展示（✅ v7150 起由注册表派生） |
| `_srv_list_build()` / `_srv_themes_build()` / `_srv_list_reload()` / `_srv_registry_raw()` | ✅ v7150 清单派生（含安全阀） |
| `SRV_LIST_SRC` / `_SERVERS_CONST` / `_SERVER_THEMES_CONST` | ✅ v7150 派生开关与内置兜底 |
| `_srv_registry()` / `SRV_REGISTRY_FILE` | 注册表读取（唯一事实源路径） |
| `_srv_argv_render()` / `_srv_argv_build_template()` / `_srv_argv_validate()` | 参数渲染/基座/校验 |
| `_srv_argv_apply()` / `_srv_argv_backup_keep()` | 注册表写入与备份 |
| `_srv_argv_fields()` | 规则浮窗字段读取 |
| `_srv_direct_plan/start/stop` | 自建起停 |
| `_srv_state()` / `_srv_procs_by_port_map_ex()` | 状态源 |
| `_upd_cache_status()` / `_upd_make_plan()` / `_upd_walk()` / `_upd_apply_acf_from_src()` | 更新缓存与分发 |
| `_mods_profile_sync/_mods_lib_sync/_mods_argv_sync/_mods_policy` | MOD 三件套 |
| `_asa_pkg_*` / `API_REQUIRED_PLUGINS` | 插件分发 |
| `ark_backup._ALL_SERVERS` / `set_servers()` | 备份清单（✅ v7150 由后端注入） |
| `_startq_loop` | 启动队列 |
| `mem_status()` / `STATUS_MEM` | 状态缓存写入（✅ v7150 key 去 `sensor.` 前缀） |
| `lbLoadThemes()` / `lbFetchMemStatus()` / `LB_FALLBACK_SERVERS` | 前端清单与状态轮询（✅ v7150 含自动回落） |
| `lbRuleCfgOpen()` | 规则浮窗（向导可复用其骨架） |

---

## 附录 D · 术语

| 术语 | 含义 |
|---|---|
| 注册表 | `srv_registry.json`，唯一事实源 |
| 派生清单 | 由注册表在启动/热重载时构建的 `SERVERS` 与 `/api/servers` |
| `enabled` | 是否参与枚举；false = 归档停用 |
| 预演（plan） | 只读生成创建计划，不写任何文件 |
| 归档（archive） | 停用 + 目录改名，不删数据 |
| `mode=copy/cache/register` | 新服文件来源三模式，见 §4.3 |

---

## 附录 E · v7150 实施记录（2026-11-30 · S1「统一事实源」+ HA 清理，已上线）

### E.1 代码改动（已完成并部署）

| 项 | 改动 | 验证 |
|---|---|---|
| 注册表 = 唯一事实源 | `SERVERS` / `SERVER_THEMES` 改由 `srv_registry.json` 派生（`_srv_list_build` / `_srv_themes_build` / `_srv_list_reload`） | ✅ 10 场景等价测试全通过 |
| 安全阀 | 派生结果缺任一内置服 ⇒ 自动回落内置常量；`SRV_LIST_SRC=const` 一键回退 | ✅ 场景 1/3/6 通过 |
| 备份清单 | `ark_backup.set_servers()` 由后端注入（原 10 台漏 Bob，派生后自动补全） | ✅ 线上 11 台含 Bob |
| 新 API | `GET /api/servers`（含 `format=js`）、`GET /api/servers/diff`、`POST /api/servers/reload`（仅主宰者） | ✅ 线上实测通过 |
| 状态接口规范路径 | 新增 `/api/mem_status/<name>`（`/api/status/` 已被「查端口」占用，不可复用）；旧 `/api/states/sensor.*` 标记 DEPRECATED 保留兼容 | ✅ 双通 |
| 状态缓存 key | `mem_status()` 写入去掉 `sensor.` 前缀；两处读取均兼容新旧 key | ✅ 读写点核对一致 |
| 前端清单 | `lbLoadThemes()` 优先 `/api/servers`，失败回落 `/api/themes`；轮询走 `lbFetchMemStatus()`（404 自动回落旧路径） | ✅ 浏览器实测 |
| HA 架构收口 | `LB_ARCH` 恒 `new`（39 处判断点全部收口）；`LB_ASA/LB_STATUS/LB_API/LB_MAP_BASE/LB_MAP_EXT/DINO_JSON` 去三元 | ✅ 线上确认 |
| HA token 链删除 | `lbHaToken` / `lbAppToken` / `lbParentToken` / `lbHaTokenRefresh` 四函数整体删除（110 行）；`hassTokens` 相关归零 | ✅ 线上 `typeof === 'undefined'` |
| HA 服务常量删除 | `LB.SVC_*`（6 个 `/api/services/script/*`）删除 | ✅ 无引用 |
| HA sensor 别名删除 | 后端 `/api/states/sensor.asa_server_themes` + `/api/services/script/asa_server_themes` 别名删除 | ✅ |
| HA 脚本归档 | `asa_server_monitor_reliable.py`（110KB，无代码引用）→ `归档/` | ✅ |
| 明文凭据清除 | 前端 `DINO_DATA` 中的 NAS 内嵌凭据已删（`DINO_DATA=''` + 3 个死函数入口守卫） | ✅ 检索归零 |
| 注释/文案 | `apps.yaml`、`HA API`、`HA sensor`、`/local/asa-data`、`AppDaemon` 等措辞清理；README §8 重写 | ✅ 检索归零（`LB_ARCH` 变量名保留） |

### E.2 生产部署与验证结果（✅ 全部通过）

**后端**（`\\SERVER\dino_backend`，备份 `.bak_20261130_155842`，一次重启，9 秒恢复）

| 验证项 | 结果 |
|---|---|
| `/api/servers` | 200，11 台，`src=registry` |
| `/api/servers/diff` | 200，`zeroDiff=true`，`diffs=[]` |
| `/api/themes` | 200，11 台 |
| `/api/mem_status/refresh_tamed_status` | 200（新路径） |
| `/api/states/sensor.refresh_tamed_status` | 200（旧路径兼容） |
| `/api/status/Isl` | 200，`port=32320`（查端口接口未被抢） |
| `/api/srvctl/status` | 200，11 台 |

**前端**（CF Pages，`v20261130-7144` → `v20261130-7145`，Version ID `7ac867ab-cf6f-46b5-8883-42bab20a4b7e`）

- terser 打包 `app_core.js` 4480371 → 2197006 B（-51.0%）；key globals 5/5 通过
- 浏览器实测：11 台服务器、`lbHaTokenRefresh` 已不存在、`lbFetchMemStatus` 存在、`LB_MEM_STATUS_NEW=true`、`DINO_DATA=''`、**console 零报错**、状态面板 11 台全部「运行中」、生物列表正常

### E.3 回滚

| 层 | 做法 |
|---|---|
| 后端一键降级 | 设环境变量 `SRV_LIST_SRC=const` 重启 ⇒ 清单回到改造前硬编码 |
| 后端文件回滚 | `\\SERVER\dino_backend\dino_backend.py.bak_20261130_155842`、`ark_backup.py.bak_20261130_155842` 覆盖后调一次 restart |
| 前端回滚 | CF Pages 回滚到 Version ID `7ac867ab-cf6f-46b5-8883-42bab20a4b7e` 之前的版本（或 `wrangler rollback`） |
| 本地回滚 | `bak/app_core.js_backup_20261130_153442.js`、`bak/dino_backend.py_backup_20261130_153442.py`、`bak/ark_backup.py_backup_20261130_153442.py` |

### E.4 部署踩坑（下次避免）

- 后端重启 token 的 raw 段必须是 **两段** `user|exp`（签名覆盖 `user|exp|pwdtag` 三段）。`tmp\_v6754_deploy.py` 用了三段 raw 是**错的**；以 `tmp\_deploy_backend_v2.py` 的写法为准。
- 状态缓存**不能**用 `/api/status/<name>`：该前缀已被「按缩写查 RCON 端口」占用。

### E.4 遗留（不在本次范围）

- `RCON_PASSWORD` 默认值仍硬编码在 `dino_backend.py`（活功能必需，改动风险高，建议后续迁到 `server_config.json`）
- `/api/states/sensor.*` 旧路由保留为 DEPRECATED（旧页面缓存兼容），下个版本删除
- 旧 NAS ini 导入模块（`refreshFiles` / `deleteGroup` / `loadFileMeta`）为不可达死代码，已加守卫，待后续整段清理
