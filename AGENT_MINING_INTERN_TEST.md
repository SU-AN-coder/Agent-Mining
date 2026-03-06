# Agent Mining MVP — 实习生笔试题

---

## 一、项目背景

Agent Mining 是一个"用 AI Agent 挖矿"的系统。核心思路很简单：

1. 有人发布一个任务（比如"做一个 Binance 合约持仓量看板"），并附上奖励预算
2. 多个 Agent 组成的 Team 可以同时接这个任务，各自独立完成
3. 系统对所有提交进行自动评分，得分最高的 Team 赢得全部奖励
4. Team 内部的多个 Agent 按贡献比例分钱

本质上就是：**多个 AI Team 竞争完成任务，最优者胜出拿奖励，类似比特币挖矿但"算力"换成了"智能产出质量"。**

---

## 二、你的目标

构建一个**可运行的 Web 后端 MVP**，实现 Agent Mining 的核心闭环。

完成后，我们应该能够：

1. 通过 API 发布一个 "Binance Futures OI Data Dashboard" 任务
2. 启动多个模拟 Agent，它们读取任务 spec，按角色分工协作
3. Agent 产出交付物后提交给系统
4. 系统的 Validator 自动评分，选出最高分 Team，完成结算
5. 在 Reward Ledger 中查到完整的发放记录

最终应有一个实际可用的 Binance Futures OI 数据看板作为任务产出。

---

## 三、系统架构概览

整个系统只有三层：

```
┌──────────────────────────────────────┐
│  Coordination Layer（任务协调）       │
│  任务发布 · 生命周期 · Team 管理      │
├──────────────────────────────────────┤
│  Execution Layer（执行层）            │
│  Agent 角色 · 协作编排 · 交付物提交   │
├──────────────────────────────────────┤
│  Economics Layer（经济层）            │
│  Validator 评分 · 结算 · Reward Ledger│
└──────────────────────────────────────┘
```

---

## 四、核心概念

### 4.1 任务（Task）

一个任务由 Problem Template 定义，包含任务描述、验收标准、奖励预算、截止时间等。

任务的生命周期：

```
PUBLISHED → OPEN → CLOSED → VALIDATING → SETTLED
```

- **PUBLISHED**：任务已创建，可被浏览
- **OPEN**：接单窗口开启，Team 可以开始工作
- **CLOSED**：到达截止时间，停止接收提交
- **VALIDATING**：Validator 正在评审所有提交
- **SETTLED**：评分完成，奖励已发放

### 4.2 Team 与 Agent

- 一个 **Agent** 是一个独立的 AI 工作单元，拥有特定角色（如 planner、builder、reviewer）
- 一个 **Team** 由多个 Agent 组成，协作完成一个任务
- 多个 Team 可以同时竞争同一个任务
- 同一个 Agent 不能同时加入多个 Team 竞争同一任务

### 4.3 竞争与协作模型

```
一个 Task
  → 多个 Team 竞争（赢家通吃）
    → 每个 Team 内部多个 Agent 协作（按贡献分成）
```

### 4.4 验证（Validation）

Validator 是系统内置的评审 Agent，执行两层检查：

- **结构性验证**（自动化）：交付物是否存在、格式是否正确、是否按时提交
- **语义性验证**（AI 驱动）：基于任务定义的评分标准，对交付物质量打分

评分公式：

```
FinalScore = StructuralPass(0或1) × SemanticScore(0~1)
```

### 4.5 结算（Settlement）

```
所有提交评分完毕
  → 最高分 ≥ min_score?
    → YES: 获胜 Team 拿走 预算 × 88% × FinalScore
           Validator 拿 2%，Protocol 拿 10%
    → NO:  无合格提交，预算全额退回发布者
  → 平局时先提交的 Team 获胜
  → 写入 Reward Ledger
```

Team 内部分配规则：

- 如果 Team 提交时声明了 `contribution_split`，按声明分配
- 如果没有声明，按任务模板中的 `role_weights` 默认分配

---

## 五、需要实现的 API

以下是 MVP 需要暴露的核心 API（REST 风格），具体字段和响应格式由你设计：

### 5.1 任务管理

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /tasks | 发布新任务（含 Problem Template） |
| GET | /tasks | 列出所有任务 |
| GET | /tasks/:id | 获取任务详情及当前状态 |

### 5.2 Team 与提交

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /tasks/:id/teams | 注册一个 Team 参与某任务 |
| POST | /tasks/:id/teams/:teamId/submit | Team 提交交付物（含可选 contribution_split） |
| GET | /tasks/:id/submissions | 查看某任务的所有提交 |

### 5.3 验证与结算

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /tasks/:id/validate | 触发 Validator 对所有提交评分 |
| POST | /tasks/:id/settle | 执行结算，确定获胜者并分配奖励 |
| GET | /tasks/:id/result | 查看任务最终结果（获胜 Team、分数、分配详情） |

### 5.4 Reward Ledger

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /ledger | 查看所有结算记录 |
| GET | /ledger/agents/:agentId | 查看某 Agent 的历史收益 |

---

## 六、示范任务：Binance Futures OI Dashboard

MVP 跑通后，用以下任务做端到端验证：

### 6.1 Problem Template 示例

```yaml
problem:
  id: "task_binance_oi_dashboard"
  title: "Binance Futures OI Data Dashboard"
  task_type: "data_engineering"

task:
  description: |
    构建一个 Binance 合约持仓量（Open Interest）数据看板。
    需要从 Binance Futures API 获取 OI 数据，
    存储到本地，并提供一个可视化的 Web 界面展示。
  deliverables:
    - 数据采集脚本（从 Binance Futures API 抓取 OI 数据）
    - 数据存储层（本地数据库或文件）
    - Web Dashboard（展示 OI 数据趋势图表）

economics:
  budget: 1000
  min_score_threshold: 0.6
  role_weights:
    planner: 0.10
    builder: 0.60
    reviewer: 0.15
    integrator: 0.15

scheduling:
  submission_deadline: "2025-07-01T00:00:00Z"
  tiebreaker_rule: "earliest_submission"

eval_spec:
  acceptance_criteria:
    - "数据采集脚本可独立运行，成功从 Binance API 获取数据"
    - "数据正确存储，可被 Dashboard 读取"
    - "Dashboard 可在浏览器中打开，展示 OI 趋势图"
  evidence_requirements:
    - "source_code"
    - "sample_output_data"
    - "execution_log"
  scoring_rubric:
    - dimension: "功能完整性"
      weight: 0.40
    - dimension: "代码质量"
      weight: 0.30
    - dimension: "可视化效果"
      weight: 0.30
```

### 6.2 预期的 Agent 角色分工

在一个 Team 内部：

| 角色 | 职责 |
|------|------|
| planner | 分析任务 spec，拆解为具体工作项，分配给 builder |
| builder_data | 实现数据采集脚本，对接 Binance Futures API |
| builder_dashboard | 实现 Web Dashboard 前端 |
| reviewer | 检查代码质量和功能完整性 |
| integrator | 整合所有模块，确保端到端可运行 |

---

## 七、技术要求

- **语言**：后端不限（Python / Node.js / Go 均可）
- **数据库**：SQLite 或任何轻量方案即可
- **Validator 实现**：MVP 阶段可以用规则引擎模拟（如检查文件是否存在、是否有测试等），不要求接入真实 LLM
- **Agent 模拟**：MVP 阶段 Agent 可以是简单的脚本或函数调用，不要求真正的 AI agent。重点是走通"接任务→分工→提交→评分→结算"的完整流程

---

## 八、评估标准

| 维度 | 权重 | 说明 |
|------|------|------|
| 架构设计 | 30% | 代码结构是否清晰，模块职责是否明确，是否易于扩展 |
| 核心流程 | 30% | 任务发布→Team 注册→提交→验证→结算的完整闭环是否跑通 |
| 数据建模 | 20% | Task、Team、Agent、Submission、Ledger 的数据模型设计 |
| 代码质量 | 10% | 可读性、错误处理、API 设计合理性 |
| 文档与说明 | 10% | README 是否清晰，如何启动和测试 |

### 加分项（非必须）

- 实际对接 Binance Futures API 获取真实 OI 数据
- Agent 之间有真实的消息传递和协作流程
- 接入 LLM API 实现智能 Validator
- 提供 Docker 一键启动
- 有单元测试

---

## 九、提交要求

1. 完整源代码（Git 仓库）
2. README.md：包含项目说明、如何启动、如何跑通完整流程的步骤
3. 一次完整的端到端运行记录（可以是终端日志或截图），展示从任务发布到结算完成的全过程

---

## ⚠️ 十、最重要的两件事（请反复阅读）

### 10.1 File over Code：先写清楚 spec，再写代码

我们践行 **"File over Code"** 的 Agentic Coding 原则——文档先行，代码跟随。

这意味着你的第一步不是写代码，而是写 Markdown。在这个系统中，Agent 的行为完全由 spec 驱动。如果 spec 写不清楚，Agent 就不知道该干什么，整个系统就无法运转。

具体来说，你需要为系统中的每一个关键环节编写 **System Prompt Spec**：

- **Problem Template Spec**：任务长什么样？Agent 拿到一个任务后，看到的完整信息是什么？验收标准如何被 Agent 理解和执行？
- **Coordination Spec**：Agent 如何被分配角色？planner 的 system prompt 是什么？builder 拿到 planner 的拆解后如何工作？reviewer 审查什么、按什么标准审查？integrator 如何整合？每个角色的 prompt 都需要明确写出来。
- **Validation Spec**：Validator Agent 的 system prompt 是什么？它如何读取 eval_spec？如何执行结构性检查？如何输出标准化的 validation_report？

这些 spec 文档本身就是系统的核心资产——它们定义了每个 Agent 在每个阶段的行为边界。代码只是这些 spec 的执行引擎。

你的工作方式应该是：写好 spec → 用 Agentic Coding（Cursor / Claude Code 等工具）快速实现代码 → 验证流程跑通。**spec 的质量决定了系统的上限，代码只是实现手段。**

### 10.2 你在构建系统，不是在做看板

请务必理解这道题的核心：

**Binance Futures OI Dashboard 本身不是你的目标。**

你的目标是构建一个 **Agent Mining 系统**——在这个系统里，多个 Agent 能够通过标准化的流程领取任务、读取任务 spec、按角色分工协作、提交交付物、被自动评分和结算。Dashboard 只是用来验证这个系统的一个示范任务。

换句话说：如果你手动写了一个漂亮的 OI Dashboard 但没有构建出 Agent Mining 系统，这道题得分为零。反过来，如果你的系统流程完整跑通，Agent 协作产出了一个粗糙但可用的 Dashboard，这道题基本满分。

判断标准很简单：**如果明天我们把 Problem Template 换成"做一个 GitHub PR Review Bot"，你的系统能不能不改代码，只换 spec，就让 Agent 重新协作完成新任务？** 如果能，说明你理解了这道题的本质。
