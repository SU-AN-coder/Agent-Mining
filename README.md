# Agent Mining MVP

一个"用 AI Agent 挖矿"的系统 —— 多个 AI Team 竞争完成任务，最优者胜出拿奖励。

## 系统架构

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

## 项目结构

```
├── specs/                          # 核心 Spec 文档（File over Code）
│   ├── problem_template_spec.md    # 任务模板规范
│   ├── coordination_spec.md        # Agent 协作与角色 Prompt 规范
│   └── validation_spec.md          # 验证与结算规范
├── src/
│   ├── main.py                     # FastAPI 入口
│   ├── config.py                   # 配置
│   ├── database.py                 # SQLAlchemy + SQLite
│   ├── models/                     # ORM 数据模型
│   ├── schemas/                    # Pydantic 请求/响应 Schema
│   ├── routers/                    # API 路由
│   ├── services/                   # 业务逻辑层
│   ├── agents/                     # Agent 模拟实现
│   └── validator/                  # Validator（结构检查 + LLM 评分）
├── templates/                      # Problem Template YAML
│   └── binance_oi_dashboard.yaml
├── demo/                           # 端到端演示脚本
│   └── run_e2e.py
├── tests/                          # 单元测试
│   └── test_core.py
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## 快速启动

### 方式一：本地运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动服务
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

# 3. 运行端到端演示（新终端）
python demo/run_e2e.py
```

### 方式二：Docker 一键启动

```bash
# 仅启动 API 服务
docker compose up --build agent-mining

# 一键跑完整闭环（启动服务 + 自动执行 E2E + 输出日志）
docker compose up --build --abort-on-container-exit e2e

# 若仅启动了 API 服务，可手动跑 E2E
docker compose run --rm -e BASE_URL=http://agent-mining:8000 e2e
```

说明：SQLite 数据库写入 `./data/agent_mining.db`，容器重建后数据仍保留。

### 配置 LLM Validator（可选）

设置环境变量以启用 LLM 语义评分：

```bash
export OPENAI_API_KEY="your-api-key"
export OPENAI_BASE_URL="https://api.openai.com/v1"  # 或其他兼容接口
export OPENAI_MODEL="gpt-4o-mini"
```

如未配置，系统自动降级为规则引擎评分。

## API 端点

启动后访问 http://localhost:8000/docs 查看完整 Swagger 文档。

### 任务管理
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /tasks | 发布新任务（状态为 PUBLISHED） |
| GET | /tasks | 列出所有任务 |
| GET | /tasks/:id | 获取任务详情 |
| POST | /tasks/:id/open | 开放任务（PUBLISHED→OPEN） |
| POST | /tasks/:id/close | 关闭任务（OPEN→CLOSED） |

### Team 与提交
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /tasks/:id/teams | 注册 Team |
| POST | /tasks/:id/teams/:teamId/submit | 提交交付物 |
| GET | /tasks/:id/submissions | 查看所有提交 |

### 验证与结算
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /tasks/:id/validate | 触发 Validator 评分 |
| POST | /tasks/:id/settle | 执行结算 |
| GET | /tasks/:id/result | 查看最终结果 |

### Reward Ledger
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /ledger | 查看所有结算记录 |
| GET | /ledger/agents/:agentId | 查看 Agent 收益 |

### Dashboard
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /dashboard | OI 数据看板 |
| GET | /tasks/:id/dashboard | 任务交付物可视化看板 |
| GET | /api/oi-data | OI 数据 API |

## 端到端流程

运行 `python demo/run_e2e.py` 将自动执行以下完整流程：

1. **发布任务** — POST /tasks（Binance Futures OI Dashboard，状态 PUBLISHED）
2. **开放任务** — POST /tasks/:id/open（PUBLISHED→OPEN，允许注册和提交）
3. **注册两个 Team** — POST /tasks/:id/teams（Team Alpha & Team Beta, 模拟竞争）
4. **Agent 协作** — 每个 Team 内部执行 Planner → Builder_Data + Builder_Dashboard → Reviewer → Integrator 流水线
5. **提交交付物** — POST /tasks/:id/teams/:teamId/submit
6. **关闭任务** — POST /tasks/:id/close（OPEN→CLOSED）
7. **Validator 评分** — POST /tasks/:id/validate（结构性检查 + 语义性评分）
8. **结算** — POST /tasks/:id/settle（选出获胜 Team, 分配奖励）
9. **查看 Ledger** — GET /ledger（完整的奖励发放记录）

## Binance Futures OI Dashboard

系统的示范任务产出。启动服务后访问 http://localhost:8000/dashboard：

- 实时从 Binance Futures API 获取 Open Interest 数据
- 支持 BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, XRPUSDT
- Chart.js 趋势折线图
- 币种筛选与数据刷新

## 运行测试

```bash
python -m pytest tests/ -v
```

## 技术栈

- **后端**: Python + FastAPI + SQLAlchemy + SQLite
- **Validator**: 规则引擎 + OpenAI LLM API（可选）
- **Dashboard**: HTML + Chart.js
- **数据源**: Binance Futures API（公开端点，无需 API Key）
- **容器化**: Docker + docker-compose

## 设计亮点

### File over Code
三份核心 Spec 文档（`specs/`）定义了系统的所有行为边界。代码只是 Spec 的执行引擎。

### 可替换性
更换 Problem Template（如换成 "GitHub PR Review Bot"），无需修改任何代码，系统即可支持新任务。Agent 的 System Prompt 是通用的，不包含特定任务关键字。

### 经济模型
严格实现了完整的结算公式：Winner 88% × Score, Validator 2%, Protocol 10%。支持 contribution_split 声明式分配和 role_weights 默认分配两种模式。

### 安全与一致性补强
- **提交截止硬约束**：在提交入口直接校验 `submission_deadline`，超时提交会被拒绝（HTTP 400），而不是先接收后在验证阶段再判失败。
- **Reviewer 分数防伪造**：验证阶段的 `reviewer_score` 由服务端重新计算，不信任客户端在 `deliverables` 中携带的 `reviewer_report` 分值。
- **可审计评分来源**：ValidationReport 的 `semantic_details` 中包含 `reviewer_source = "server_recomputed"`，便于追踪分数来源。
