严格按照 `%USERPROFILE%\.copilot\tools\report-flow.md` 的规则输出完整报告流程，每个步骤不可跳过。

> ⚙️ **执行本 prompt 前，必须先读 `report-flow.md` 顶部「⚙️ 开关区」的「当前值」行**（唯一事实源）。
> 本 prompt 中所有标注「仅 `TOKEN_SETTLE=on` 时」的项，一律以该行当前值为准；本 prompt 自身不定义、不缓存开关值。

## 自动生成流程待办（第一步，不可跳过）

`/bg` 调用时**立即**调用 `manage_todo_list`，任务待办（1-99）放在前置提醒之后、结论之前：

```json
[
  {"id": 101, "title": "▸ 前置提醒", "status": "not-started"},
  // + 任务 todo（1-99 号段）放在此处
  {"id": 102, "title": "▸ 结论", "status": "not-started"},
  {"id": 103, "title": "▸ 小白解释", "status": "not-started"},
  {"id": 104, "title": "▸ 写进度", "status": "not-started"},
  {"id": 105, "title": "▸ 模型输出", "status": "not-started"}
  // ⚙️ 下面 106/107 两项「仅 TOKEN_SETTLE=on 时」生成；off（默认）⇒ 不生成、不输出
  , {"id": 106, "title": "▸ 脚本输出", "status": "not-started"}
  , {"id": 107, "title": "▸ 结算监控", "status": "not-started"}
]
```

> 顺序：前置提醒 → 任务项 → 结论/小白/写进度/模型线（→ 脚本/结算，**仅 `on` 时**）。前置提醒始终最顶部。
> ⚙️ `TOKEN_SETTLE=off`（默认）⇒ **报告止于「▸ 模型输出」，待办只到 id=105**。

## 🚨 前置提醒 + 模型输出不可静默完成（强制・始终）

前置提醒（id=101）、模型输出（id=105）**不可仅标记 todo 完成**，必须实际输出：
- **前置提醒**：实际输出 `> 📋 ◉进 | 安 | 省(rX,rY,...)` 行（id=101 completed ≠ 已输出，必须显式打出这行文字）
- **模型输出**：实际计算并输出 `> 📋 ◉进 | 安 | 省(...) | ~¥X.XXX` 行

## 🚨 脚本输出 + 结算监控（仅 `TOKEN_SETTLE=on` 时，不可静默完成）

> ⚙️ **以 `report-flow.md` 开关区「当前值」为准**；`off`（默认）⇒ **本节整段跳过**：不生成 id=106/107、**不执行结算脚本**、不输出结算监控行，正文也不出现这两节字样。

- **脚本输出**：终端执行 `python c:\Users\white\.copilot\tools\_token_report.py end`
- **结算监控**：读取脚本输出，输出 `> **回合N** | 上下文 XK | 缓存 XX% | 本回合 ¥X.XXX | ✅ 正常`
- `N` 从脚本输出 `user=N` 取值，禁止猜测

> 禁止将上述各项当作纯 todo 勾选跳过。所有报告区块用 `> ` 引用块包裹，区块间用 `---` 分隔。