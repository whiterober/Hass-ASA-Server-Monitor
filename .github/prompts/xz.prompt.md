# CONTEXT MODE: CONTINUED SESSION

历史摘要：
# ASA / ASM / MOD 关键事实（2026-11-27~28）

- **ASM 位置**：`D:\ASADedicatedManager\ASADedicatedManager.exe`（WPF/.NET4.8 桌面程序，无自启项）；设置目录 `AppData\Roaming\ASADedicatedManager\`（config.json / profils.json / logs/）；API 配置在其 `config.json`：`ListeningUrl=http://+:5050/`、`Port=5050`。
- **ASM API = 进程内 HttpListener(5050)**，公网 `asa.whiterober.com`（openresty 反代）；`taskkill /IM ASADedicatedManager.exe /F`（不带 `/T`）必停 API，无独立进程。
- `AutoStartApi=True` 已正确落盘到 `AppData\Local\...\1.0.0.0\user.config`，但 ASM 启动**不执行**（errors.log 无报错）⇒ 重启后**必须人工点「启动 API」**。
- **ASM 的 MOD 清单只在 ASM 启动时构建**：改 `Profile/modInfos.json`、`serverProfil.json:CustomCommand` 全无效（`-mods=`/自定义参数被白名单剔除；加假 MOD 9999999 重启前后都不进 `-mods`）。
- **唯一正确顺序**：分发（写盘）→ 重启 ASM → 点「启动 API」→ 开服。
- **现状**：11 台全 Running，全部 `LoadGameMods with 1 mods`；普通 10 台 `-mods=927083`，Bob `1005639`（ClubARK 无 PrimalGameData override 属正常）。
- **代码**：后端 v6927（`/api/asm/ctl`、`/api/asm/restart` 与 `/status`、`/api/srvctl/direct`、`/api/health.asaApi`、`_asa_api_watch_loop`）；前端 v20261127-6928（`lbAsaApiTick` API 失联弹窗、`lbAsmRrWatch` 编排轮询、MOD 分发固定 `resetAsm:true`）。
- **部署**：后端 `tmp\_deploy_be.py <tag>` + `tmp\_restart_be.py`；前端 `tmp\_deploy_cf.py`（静默 ≤6 分钟属正常，勿中途 kill）。
- **已知异常**：ASM 偶发 WPF 跨线程错误（stop/start 失败、状态卡 Running）⇒ 界面手动停一次可恢复。
- **待办**：Discord webhook 未配置（API 告警仅写日志）；换 MOD 自动流程待实战验证。


当前任务：
🟢 待命 — 首回合用户输入仅用于标识会话任务名，**不执行任何操作**。任何情况下（包括用户给出了执行指令的情况）仅输出精简表格摘要，最小化 token 消耗。禁止 askQuestions、禁止读文件、禁止任何工具调用。

约束：
- 不要扩展历史
- 只基于 summary 回答
- 不要扫描整个项目
- 直接给结果
- 不调用任何工具
