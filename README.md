# project-memory

让同一项目的多个 Codex 聊天共享简短记忆。切换窗口后能接着做，减少重复
读取、整份重写和记录流程。Python 3.10+，仅使用标准库，无 API、向量服务
或后台模型调用。

## 使用

安装或更新本 skill 后，在需要共享记忆的项目里说：

> $project-memory 为当前项目启用共享记忆。

它在指定的总项目根目录建立 `.project-memory.sqlite3`，并向项目
`AGENTS.md`（已有 `AGENTS.override.md` 时使用后者）追加一小段规则。
建议从总项目根目录启动。若直接从子目录或独立仓库启动，先确认已加载总根规则。
启用前已经打开的聊天，发送：

> $project-memory 接入当前项目的共享记忆，然后继续。

仅为明确要求启用的项目初始化。只用 Markdown 的项目沿用原约定。
个人偏好、普通换聊天和无关问答不触发此流程。多个 Git worktree 或不同
位置的副本默认不共用存储；需要共享时明确使用同一个 `--root`。
本工具面向同一台机器上的本地项目目录。

## 存什么

- `project`：项目目标、硬约束和当前共同方向。
- `decision/<topic>`、`fact/<topic>`：已确认的决定、结果、重要路径。
- `thread/<chat-id>` 只留未完交接或阻塞，复用同一条。完成并核实结果后，可归档自己的过期待办。

每条尽量用一句话、约 120 字符写清，保留必要约束，硬上限仍为 1000 字符。
保存前先找已有主题，更新现状。完成的结论只记一处，不再复制到聊天进度。
常规答复、状态轮询、反复重试、训练中间指标和重复测试不写入。长任务只在
关键里程碑或需要交接时记录。详细日志留在项目文件里，记忆引用路径。
不保存聊天全文或秘密信息。

共享的是**已保存的摘要**。本工具不在后台读取所有聊天历史；尚未保存的
对话、强行中断前未落盘的工作不会自动出现。闲置窗口没有实时推送，
在下一轮实质工作开始时读取变化。

## 为什么开销低

- 新窗口用 `brief` 接手，默认整次最多 2000 个 JSON 字符，最多两条聊天交接。
  优先覆盖项目约束、近期决定、事实与交接。项目条目在前，其他入选记录按版本从新到旧。
  如果旧待办与较新结果冲突，先核实现状。
- 已知主题可直接用 `brief "临牌"`。按键名或正文做字面子串匹配，保留项目条目。
  `omitted` 是符合条件但未展示的条数。只显示完整条目。换主题或担心遗漏约束时，
  按需 `search` 和 `get`，不能把简报当作完整清单。
- 无变化只返回很短的空结果，不重复输出记忆。
- `read` 保留原有完整读取能力，默认每页最多 4000 字符。两种预算都以字符计。
- 仅写变化条目，不让模型重新生成完整文件。
- SQLite 事务串行提交并发写入；同一条目使用版本检查。
- 旧版本留在数据库，默认不读，必要时才搜索。

简报只影响读取选择，不自动清理历史。归档保留旧版本，数据库文件不会因此缩小。

## 命令

`<skill>` 是安装目录，`<project>` 是共享项目根目录：

```text
python "<skill>/scripts/memory.py" --root "<project>" init
python "<skill>/scripts/memory.py" --root "<project>" brief
python "<skill>/scripts/memory.py" --root "<project>" brief "临牌"
python "<skill>/scripts/memory.py" --root "<project>" read
python "<skill>/scripts/memory.py" --root "<project>" read --since 12
python "<skill>/scripts/memory.py" --root "<project>" get project
python "<skill>/scripts/memory.py" --root "<project>" put project --expect 0 --text "目标和硬约束"
python "<skill>/scripts/memory.py" --root "<project>" search "登录"
python "<skill>/scripts/memory.py" --root "<project>" search "旧方案" --history
python "<skill>/scripts/memory.py" --root "<project>" get decision/storage --revision 3
python "<skill>/scripts/memory.py" --root "<project>" forget thread/finished --expect 7
```

没有 `--root` 的读写命令从当前目录向上查找。初始化必须显式提供根目录。
`put` 支持 `--text`、`--file` 或 UTF-8 `--stdin`；PowerShell 复杂文本优先
用 UTF-8 文件。`--expect` 是**该条目**当前版本，新条目用 0。

`brief` 的 `through` 标记快照时点，只用于后续 `read --since N` 增量同步。
若要核对所有当前条目，从 `read --since 0` 开始。遇到 `more` 时从 `through` 继续。
读写游标按总项目分别保存。写入的
`revision` 不能用作读取游标，否则可能跳过其他窗口的更新。各条目独立
提交；冲突返回当前内容、退出码 3；正常错误退出码 2。

数据库在本地；临时 journal 由 SQLite 管理。备份时停止写入，或使用
SQLite backup API。无需将二进制记忆提交 Git。重建数据库或切换项目后，
重新用 `brief` 接手，需要全量读取时游标重置为 0。

## 安装与验证

将本仓库作为 `project-memory` skill 安装到 Codex 个人技能目录，或更新
现有安装。测试覆盖接手、增量读取、多进程并发、冲突、分页和历史检索：

```text
python -m unittest discover -s tests -v
```

## 版本

0.4.0 沿用 0.3.0 的 SQLite 存储和全量读取接口，不迁移、不覆盖旧 `PROJECT_MEMORY.md`。
旧版脚本、references 和测试保留供参考，新入口不加载它们。
MIT License.
