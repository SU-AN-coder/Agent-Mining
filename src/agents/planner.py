"""Planner Agent – analyzes task spec and creates work breakdown."""
from typing import Any, Dict

from src.agents.base_agent import BaseAgent


class PlannerAgent(BaseAgent):
    """Reads the task spec and produces a structured work breakdown."""

    def __init__(self, agent_id: str = "planner_001", name: str = "Planner Alpha"):
        super().__init__(agent_id, name, role="planner")

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        task_desc = input_data.get("description", "")
        deliverables = input_data.get("deliverables", [])
        eval_spec = input_data.get("eval_spec", {})

        plan = {
            "task_analysis": (
                f"任务要求构建数据看板系统。核心交付物包括：{', '.join(deliverables)}。"
                f"评分维度侧重功能完整性(40%)和代码/可视化质量(各30%)。"
            ),
            "subtasks": [
                {
                    "id": "subtask_data_collection",
                    "assigned_to": "builder_data",
                    "title": "实现数据采集脚本",
                    "description": (
                        "编写 Python 脚本，从 Binance Futures API 获取 Open Interest 数据。"
                        "支持多币种(BTCUSDT, ETHUSDT等)，存储到 SQLite 或 JSON。"
                    ),
                    "expected_output": "可运行的采集脚本 + 示例数据 + 执行日志",
                    "acceptance_criteria": [
                        "脚本可独立运行",
                        "成功从 Binance API 获取数据",
                        "数据正确存储可被读取",
                    ],
                    "priority": "high",
                    "dependencies": [],
                },
                {
                    "id": "subtask_dashboard",
                    "assigned_to": "builder_dashboard",
                    "title": "实现 Web Dashboard",
                    "description": (
                        "创建一个 HTML + Chart.js 的 Web 页面，展示 OI 数据趋势图。"
                        "支持多币种选择，展示时间序列折线图。"
                    ),
                    "expected_output": "可在浏览器中打开的 Dashboard 页面",
                    "acceptance_criteria": [
                        "Dashboard 可在浏览器中打开",
                        "展示 OI 趋势折线图",
                        "界面有标题、图例、坐标轴标签",
                    ],
                    "priority": "high",
                    "dependencies": ["subtask_data_collection"],
                },
            ],
            "integration_notes": (
                "数据采集模块输出 JSON/SQLite 格式的 OI 数据，"
                "Dashboard 读取该数据并通过 Chart.js 渲染趋势图。"
                "需确保数据格式接口一致。"
            ),
        }

        # Send messages to builders
        self.send_message("builder_data_001", "task_assignment", plan["subtasks"][0])
        self.send_message("builder_dashboard_001", "task_assignment", plan["subtasks"][1])

        return plan
