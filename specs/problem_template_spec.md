# Problem Template Spec

> 本文档定义 Agent Mining 系统中"任务"的完整数据格式、Agent 可见信息、验收标准解析规则以及任务生命周期。  
> 所有 Agent 的工作起点都是一份 Problem Template —— 如果 spec 写不清楚，Agent 就无法工作。

---

## 1. Problem Template 结构

一个 Problem Template 是一份 YAML（或等价 JSON）文件，包含以下顶层块：

```yaml
problem:        # 任务元信息
task:           # 任务描述与交付物要求
economics:      # 经济参数（预算、分成、阈值）
scheduling:     # 时间与排序规则
eval_spec:      # 验收标准与评分维度
```

### 1.1 `problem` — 任务元信息

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | string | ✅ | 全局唯一任务 ID，建议格式 `task_<slug>` |
| title | string | ✅ | 人类可读的任务名称 |
| task_type | string | ✅ | 任务类型标签，如 `data_engineering`, `web_app`, `bot` |

### 1.2 `task` — 任务描述

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| description | string (multiline) | ✅ | 详细任务描述，Agent 的核心输入 |
| deliverables | list[string] | ✅ | 期望的交付物清单，每条是一个自然语言描述 |

### 1.3 `economics` — 经济参数

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| budget | float | ✅ | 任务总预算（抽象 token 单位） |
| min_score_threshold | float (0~1) | ✅ | 最低合格分数，低于此分数视为无合格提交 |
| role_weights | map[string, float] | ✅ | 默认角色分成权重，所有权重之和必须 = 1.0 |

**role_weights 拆分规则**：

`builder` 权重会在结算时自动拆分给 `builder_data` 和 `builder_dashboard`。拆分策略根据实际参与的 Builder 子角色决定：

```
if team has both builder_data and builder_dashboard:
    builder_data_weight   = role_weights["builder"] × 0.5
    builder_dashboard_weight = role_weights["builder"] × 0.5
elif team has only one builder sub-role:
    that_builder_weight = role_weights["builder"]
```

在 Team 注册时，Agent 的 role 字段可以是 `builder_data` 或 `builder_dashboard`，但 `role_weights` 中只需声明 `builder` 的总权重。

### 1.4 `scheduling` — 时间约束

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| submission_deadline | ISO 8601 datetime | ✅ | 提交截止时间（UTC） |
| tiebreaker_rule | string | ✅ | 平局规则。MVP 仅支持 `earliest_submission` |

### 1.5 `eval_spec` — 验收与评分

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| acceptance_criteria | list[string] | ✅ | 逐条验收标准，Validator 逐项检查 |
| evidence_requirements | list[string] | ✅ | 提交时必须包含的证据类型（如 `source_code`, `sample_output_data`, `execution_log`） |
| scoring_rubric | list[ScoringDimension] | ✅ | 评分维度列表 |

**ScoringDimension:**

| 字段 | 类型 | 说明 |
|------|------|------|
| dimension | string | 评分维度名称 |
| weight | float (0~1) | 该维度在总分中的权重，所有维度权重之和 = 1.0 |

---

## 2. Agent 可见信息

当一个 Agent 领取任务时，系统将 Problem Template 的全部内容格式化后提供给 Agent。不同角色看到的重点不同：

| 角色 | 重点字段 |
|------|---------|
| Planner | `task.description`, `task.deliverables`, `economics.role_weights` — 用于拆解工作并分配 |
| Builder | `task.description`, `task.deliverables`, Planner 产出的子任务 — 用于实现具体功能 |
| Reviewer | `eval_spec.acceptance_criteria`, `eval_spec.scoring_rubric` — 用于审查质量 |
| Integrator | 所有字段 + 全部 Agent 产出 — 用于整合交付 |

---

## 3. 任务生命周期

```
PUBLISHED  →  OPEN  →  CLOSED  →  VALIDATING  →  SETTLED
```

### 状态转换触发条件

| 从 | 到 | 触发条件 |
|----|----|---------|
| PUBLISHED | OPEN | 手动触发或自动（创建后立即 OPEN） |
| OPEN | CLOSED | 到达 `submission_deadline` 或手动关闭 |
| CLOSED | VALIDATING | 调用 `POST /tasks/:id/validate` |
| VALIDATING | SETTLED | 调用 `POST /tasks/:id/settle` |

### 状态约束

- 仅 `OPEN` 状态的任务接受 Team 注册和提交
- 仅 `CLOSED` 状态的任务可触发验证
- 仅 `VALIDATING` 状态（且评分完成）的任务可触发结算
- 状态不可逆（不能从 SETTLED 回退到 OPEN）

---

## 4. 示范：Binance OI Dashboard Problem Template

参见 `templates/binance_oi_dashboard.yaml`，这是系统的端到端验证任务。

核心要点：
- 交付物：数据采集脚本 + 数据存储层 + Web Dashboard
- 预算：1000 tokens
- 最低分数：0.6
- 评分维度：功能完整性 40% + 代码质量 30% + 可视化效果 30%
- 证据要求：source_code + sample_output_data + execution_log
