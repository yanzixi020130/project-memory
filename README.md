# project-memory

一个供 Codex 使用的单文件、跨会话项目记忆 Skill。

它在总项目根目录维护唯一的 `PROJECT_MEMORY.md`，集中保存当前上下文、
状态、版本、实验、决策、任务、产物和聊天交接。研发版、整理版、正式版
等目录只是同一项目的 scope；即使它们各自是独立 Git 仓库，也不会创建
各自的记忆文件。

## 核心特点

- 一个总项目只有一个项目记忆文件；
- 新聊天可以从当前状态和相关历史继续工作；
- Codex 在每次回复前自主判断是否出现值得持久保存的信息；
- 同一聊天只维护一个 session 记录，避免每轮重复追加；
- 支持决策、实验、版本、任务、问题、产物和交接记录；
- 支持多个并列的独立 Git 仓库，不假设总项目根目录属于 Git；
- 可确定性核验各仓库的分支、HEAD、工作区、remote 和 artifact 证据；
- 支持防重复实验、上下文预算提取、结构校验、审计和格式迁移；
- 不自动执行 Git push、pull、commit 或发布。

## 项目结构示例

```text
总项目/
├── PROJECT_MEMORY.md
├── 研发版本/       # 可为独立 Git 仓库
├── 整理版本/       # 可为独立 Git 仓库
├── 正式版本/       # 可为独立 Git 仓库
└── 其他项目文件/
```

`PROJECT_MEMORY.md` 位于这些目录之外，因此不会被子目录仓库的 Git
操作纳入。Skill 不修改各子仓库的 `.gitignore` 或 Git 配置。

## 环境

- Codex；
- 本地文件系统访问；
- Python 3.10+（用于确定性辅助脚本）。

辅助脚本仅使用 Python 标准库。

## 安装

### 使用 Skill Installer

仓库推送到 GitHub 后，在 Codex 中执行：

```text
$skill-installer 请从 https://github.com/<用户名>/project-memory 安装 project-memory
```

### 手动安装

将本仓库克隆或复制到个人 Skill 目录，使目录中直接包含 `SKILL.md`。
Codex 当前官方文档列出的个人 Skill 目录是：

```text
$HOME/.agents/skills/project-memory
```

如果 Skill 没有立即出现，重启 Codex。

### 开发时使用工作目录

可以把本仓库目录链接到个人 Skill 目录，方便本地修改后立即测试。
Windows 上可使用目录联接；具体命令应根据个人目录确认后执行。

## 初始化一个新项目

在总项目根目录或明确指定该目录后，对 Codex 说：

```text
$project-memory 初始化当前总项目，项目名称是“示例项目”。
```

Skill 会创建唯一的 `PROJECT_MEMORY.md`。它不会初始化 Git，也不会在子
项目中创建额外文件。

初始化命令必须显式接收总项目根目录。若父级已有唯一记忆则复用；若
根目录的任意后代已有记忆则拒绝并列出冲突。扫描不离开总根目录、
不跟随目录链接，也不会删除、覆盖或合并违规文件。

## 新聊天接手

```text
$project-memory 接手当前项目。本轮任务是：继续验证研发版本的新方案。
```

Skill 会核对当前状态、相关版本、子仓库、历史实验、阻塞和禁做项，
然后建立本次聊天的 session。

## 聊天中的自动记录

启用 Skill 后，Codex 在回复前把本轮分成：

```text
record / update_current_only / no_record / needs_confirmation
```

它只保存会影响未来工作的持久信息，并在回复末尾报告是否更新。

若希望在所有后续交流中强制检查，而不依赖隐式 Skill 匹配，可将
[`assets/global-agents-snippet.md`](assets/global-agents-snippet.md) 中的规则
手动加入个人全局 `AGENTS.md`。安装过程不会自动修改个人配置。

## 会话收尾

```text
$project-memory 收尾当前会话。
```

收尾会更新当前状态、未完成任务、阻塞、关联记录和下一聊天入口。

## 记录自己执行的 Git push

如果你在 Codex 外执行了 push，可在之后告诉 Codex：

```text
研发版本的 experiment/v8 分支已经 push，commit 是 abc1234。
```

发布、稳定基线、实验结果落盘或交接节点等 push 会形成持久记录；普通
同步通常只更新仓库状态。仅有本地 commit 时，Skill 不会声称已经 push。

## 辅助脚本

```powershell
python scripts/init_project_memory.py "D:\Projects\Example" --project-name "Example"
python scripts/validate_memory.py "D:\Projects\Example\PROJECT_MEMORY.md"
python scripts/extract_context.py "D:\Projects\Example\PROJECT_MEMORY.md" --scope SCOPE-RESEARCH --budget 12000
python scripts/audit_memory.py "D:\Projects\Example\PROJECT_MEMORY.md" --json
python scripts/verify_repository_state.py "D:\Projects\Example\PROJECT_MEMORY.md" --json
python scripts/migrate_memory.py "D:\Projects\Example\PROJECT_MEMORY.md" --to 1.0.0 --dry-run
```

`apply_memory_update.py` 用于已经准备好完整新文档时的原子替换和并发
检查。它要求调用方提供原文件 SHA-256 和稳定的 operation ID。

`verify_repository_state.py` 逐个进入 Repository Registry 中的仓库，读取
真实 top-level、分支或 detached HEAD、commit、staged/unstaged/untracked、
origin URL 和 upstream，并核验证据 SHA-256。它只做本地只读检查，不运行
fetch、pull 或 push；报告固定标明远程核验未执行。状态为 `current`、
`stale`、`missing` 或 `unverifiable`。详细字段见
[`repository-verification.md`](references/repository-verification.md)。

## 校验和测试

```powershell
python scripts/validate_memory.py assets/PROJECT_MEMORY.template.md --template
python -m unittest discover -s tests -v
```

Skill 本身还应使用 Codex `skill-creator` 附带的 `quick_validate.py` 校验。

## 版本

- Skill：`0.2.0`
- `PROJECT_MEMORY.md` schema：`1.0.0`

两者独立升级。安装新版 Skill 不会自动迁移已有项目记忆。

## License

[MIT](LICENSE)

