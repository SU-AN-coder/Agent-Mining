# Agent Mining MVP E2E 运行记录

## 记录目的
本记录用于证明系统已完成一次完整端到端闭环：
`任务发布 -> 任务开放 -> Team 注册 -> Agent 协作 -> 提交 -> 验证 -> 结算 -> Ledger 入账 -> 最终结果查询`。

## 运行时间
- 日期: 2026-03-07
- 环境: Windows + PowerShell + Python venv

## 启动与执行命令
```powershell
# 1) 使用独立数据库启动服务（避免影响已有数据）
$env:DATABASE_URL='sqlite:///C:/Users/28119/Desktop/AGENT_MINING_INTERN_TEST/agent_mining_e2e_record.db'
c:/Users/28119/Desktop/AGENT_MINING_INTERN_TEST/.venv/Scripts/python.exe -m uvicorn src.main:app --host 127.0.0.1 --port 8001

# 2) 执行 E2E 脚本（完整流程）
$env:BASE_URL='http://127.0.0.1:8001'
c:/Users/28119/Desktop/AGENT_MINING_INTERN_TEST/.venv/Scripts/python.exe demo/run_e2e.py
```

## 完整终端日志
> 下方为本次成功执行的完整输出（与 `logs/e2e_run_20260307.txt` 一致）。

```text
======================================================================
  STEP: 1/9 -- Publish Task
======================================================================
Creating Binance Futures OI Dashboard task...
Task created: task_binance_oi_dashboard | Status: PUBLISHED

======================================================================
  STEP: 1.5/9 -- Open Task
======================================================================
Transitioning PUBLISHED -> OPEN...
Task opened: status = OPEN

======================================================================
  STEP: 2/9 -- Register Teams
======================================================================
Registering Team Alpha and Team Beta...
Team A registered: team_13025e54 with 5 agents
Team B registered: team_32af15d3 with 5 agents

======================================================================
  STEP: 3/9 -- Run Agent Pipelines
======================================================================
Executing collaboration pipeline for both teams...

--- Team Alpha Pipeline ---
Team Alpha: 3 source files produced

--- Team Beta Pipeline ---
Team Beta: 3 source files produced

======================================================================
  STEP: 4/9 -- Submit Deliverables
======================================================================
Both teams submit their work...
Team A submitted: sub_84c93892
Team B submitted: sub_eb37a369

======================================================================
  STEP: 5/9 -- View Submissions
======================================================================
Listing all submissions...
  sub_84c93892 | Team: team_13025e54 | At: 2026-03-07T07:47:06.926405
  sub_eb37a369 | Team: team_32af15d3 | At: 2026-03-07T07:47:07.965326

======================================================================
  STEP: 5.5/9 -- Close Task
======================================================================
Transitioning OPEN -> CLOSED to enable validation...
Task closed: status = CLOSED

======================================================================
  STEP: 6/9 -- Validate
======================================================================
Running Validator on all submissions...
  Team team_13025e54: structural=PASS | semantic=0.870 | final=0.870 | method=rule_engine+reviewer
  Team team_32af15d3: structural=PASS | semantic=0.870 | final=0.870 | method=rule_engine+reviewer

======================================================================
  STEP: 7/9 -- Settle
======================================================================
Executing settlement...
  Winner: team_13025e54
  Winner Score: 0.87

  Reward Distribution:
              agent_planner_a |         planner | $   76.5600 | team_reward
         agent_builder_data_a |    builder_data | $  229.6800 | team_reward
         agent_builder_dash_a | builder_dashboard | $  229.6800 | team_reward
             agent_reviewer_a |        reviewer | $  114.8400 | team_reward
           agent_integrator_a |      integrator | $  114.8400 | team_reward
                    validator |       validator | $   20.0000 | validator_fee
                     protocol |        protocol | $  100.0000 | protocol_fee

======================================================================
  STEP: 8/9 -- Reward Ledger
======================================================================
Checking Reward Ledger...
  Total ledger entries: 7
    rl_60bd9e08 | Agent:      agent_planner_a | $   76.5600 | team_reward
    rl_0fd33888 | Agent: agent_builder_data_a | $  229.6800 | team_reward
    rl_5373bae8 | Agent: agent_builder_dash_a | $  229.6800 | team_reward
    rl_cb392f1e | Agent:     agent_reviewer_a | $  114.8400 | team_reward
    rl_47ecf21c | Agent:   agent_integrator_a | $  114.8400 | team_reward
    rl_327652a9 | Agent:            validator | $   20.0000 | validator_fee
    rl_faf1f025 | Agent:             protocol | $  100.0000 | protocol_fee

  Individual Earnings (Winner Team):
               Planner A: $76.5600
          Builder Data A: $229.6800
     Builder Dashboard A: $229.6800
              Reviewer A: $114.8400
            Integrator A: $114.8400

======================================================================
  STEP: 9/9 -- Final Result
======================================================================
Fetching final task result...
{
  "task_id": "task_binance_oi_dashboard",
  "status": "SETTLED",
  "winner_team_id": "team_13025e54",
  "winner_score": 0.87,
  "all_scores": [
    {
      "team_id": "team_13025e54",
      "submission_id": "sub_84c93892",
      "final_score": 0.87,
      "semantic_score": 0.87,
      "structural_pass": true,
      "submitted_at": "2026-03-07T07:47:06.926405"
    },
    {
      "team_id": "team_32af15d3",
      "submission_id": "sub_eb37a369",
      "final_score": 0.87,
      "semantic_score": 0.87,
      "structural_pass": true,
      "submitted_at": "2026-03-07T07:47:07.965326"
    }
  ],
  "reward_distribution": [
    {
      "agent_id": "agent_planner_a",
      "team_id": "team_13025e54",
      "role": "planner",
      "amount": 76.56,
      "type": "team_reward"
    },
    {
      "agent_id": "agent_builder_data_a",
      "team_id": "team_13025e54",
      "role": "builder_data",
      "amount": 229.68,
      "type": "team_reward"
    },
    {
      "agent_id": "agent_builder_dash_a",
      "team_id": "team_13025e54",
      "role": "builder_dashboard",
      "amount": 229.68,
      "type": "team_reward"
    },
    {
      "agent_id": "agent_reviewer_a",
      "team_id": "team_13025e54",
      "role": "reviewer",
      "amount": 114.84,
      "type": "team_reward"
    },
    {
      "agent_id": "agent_integrator_a",
      "team_id": "team_13025e54",
      "role": "integrator",
      "amount": 114.84,
      "type": "team_reward"
    },
    {
      "agent_id": "validator",
      "team_id": null,
      "role": "validator",
      "amount": 20.0,
      "type": "validator_fee"
    },
    {
      "agent_id": "protocol",
      "team_id": null,
      "role": "protocol",
      "amount": 100.0,
      "type": "protocol_fee"
    }
  ]
}

======================================================================
  END-TO-END DEMO COMPLETED SUCCESSFULLY
  Dashboard available at: http://127.0.0.1:8001/dashboard
  API docs at: http://127.0.0.1:8001/docs
======================================================================
```

## 附件文件
- 终端全量日志: `logs/e2e_run_20260307.txt`
- 本文档: `E2E_RUN_RECORD.md`

## 服务端访问日志（补充证据）
```text
INFO:     127.0.0.1:52975 - "GET /docs HTTP/1.1" 200 OK
INFO:     127.0.0.1:50412 - "POST /tasks HTTP/1.1" 201 Created
INFO:     127.0.0.1:50414 - "POST /tasks/task_binance_oi_dashboard/open HTTP/1.1" 200 OK
INFO:     127.0.0.1:51999 - "POST /tasks/task_binance_oi_dashboard/teams HTTP/1.1" 201 Created
INFO:     127.0.0.1:52001 - "POST /tasks/task_binance_oi_dashboard/teams HTTP/1.1" 201 Created
INFO:     127.0.0.1:52017 - "POST /tasks/task_binance_oi_dashboard/teams/team_13025e54/submit HTTP/1.1" 201 Created
INFO:     127.0.0.1:52020 - "POST /tasks/task_binance_oi_dashboard/teams/team_32af15d3/submit HTTP/1.1" 201 Created
INFO:     127.0.0.1:52022 - "GET /tasks/task_binance_oi_dashboard/submissions HTTP/1.1" 200 OK
INFO:     127.0.0.1:52024 - "POST /tasks/task_binance_oi_dashboard/close HTTP/1.1" 200 OK
INFO:     127.0.0.1:52026 - "POST /tasks/task_binance_oi_dashboard/validate HTTP/1.1" 200 OK
INFO:     127.0.0.1:52028 - "POST /tasks/task_binance_oi_dashboard/settle HTTP/1.1" 200 OK
INFO:     127.0.0.1:52030 - "GET /ledger HTTP/1.1" 200 OK
INFO:     127.0.0.1:52032 - "GET /ledger/agents/agent_planner_a HTTP/1.1" 200 OK
INFO:     127.0.0.1:52034 - "GET /ledger/agents/agent_builder_data_a HTTP/1.1" 200 OK
INFO:     127.0.0.1:52036 - "GET /ledger/agents/agent_builder_dash_a HTTP/1.1" 200 OK
INFO:     127.0.0.1:52038 - "GET /ledger/agents/agent_reviewer_a HTTP/1.1" 200 OK
INFO:     127.0.0.1:52040 - "GET /ledger/agents/agent_integrator_a HTTP/1.1" 200 OK
INFO:     127.0.0.1:52042 - "GET /tasks/task_binance_oi_dashboard/result HTTP/1.1" 200 OK
```

## 相关wagger API调用截图

- ![alt text](image.png)
- ![alt text](image-1.png)
- ![alt text](image-2.png)
