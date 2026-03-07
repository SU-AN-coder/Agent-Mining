"""Builder Dashboard Agent – generates visualization deliverables.

Spec-driven: reads the subtask from Planner and produces an appropriate
web dashboard.  Domain-specific templates are selected at runtime.
"""
import json
from datetime import datetime
from typing import Any, Dict, List

from src.agents.base_agent import BaseAgent
from src.config import utcnow


# ---------------------------------------------------------------------------
# Dashboard templates — keyed by domain.  Register new templates here.
# ---------------------------------------------------------------------------

_BINANCE_DASHBOARD_HTML = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Binance Futures OI Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0b0e11; color: #eaecef; }
        .header { background: linear-gradient(135deg, #1e2329 0%, #2b3139 100%); padding: 24px 32px; border-bottom: 1px solid #2b3139; }
        .header h1 { font-size: 24px; color: #f0b90b; }
        .header p { color: #848e9c; margin-top: 4px; font-size: 14px; }
        .controls { display: flex; gap: 12px; padding: 16px 32px; background: #1e2329; flex-wrap: wrap; align-items: center; }
        .controls select, .controls button { padding: 8px 16px; border-radius: 4px; border: 1px solid #2b3139; background: #2b3139; color: #eaecef; font-size: 14px; cursor: pointer; }
        .controls button { background: #f0b90b; color: #0b0e11; font-weight: 600; }
        .controls button:hover { background: #d4a50a; }
        .dashboard { padding: 24px 32px; display: grid; grid-template-columns: 1fr; gap: 24px; }
        .card { background: #1e2329; border-radius: 8px; padding: 20px; border: 1px solid #2b3139; }
        .card h3 { color: #f0b90b; margin-bottom: 12px; font-size: 16px; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; }
        .stat-card { background: #2b3139; padding: 16px; border-radius: 6px; text-align: center; }
        .stat-card .symbol { color: #f0b90b; font-weight: 600; font-size: 14px; }
        .stat-card .value { font-size: 24px; font-weight: 700; margin-top: 4px; }
        .stat-card .label { color: #848e9c; font-size: 12px; margin-top: 2px; }
        .chart-container { position: relative; height: 400px; }
        #loading { color: #848e9c; text-align: center; padding: 40px; font-size: 16px; }
    </style>
</head>
<body>
    <div class="header"><h1>Binance Futures Open Interest Dashboard</h1><p>Real-time OI data | Agent Mining Task Deliverable</p></div>
    <div class="controls">
        <select id="symbolSelect"><option value="all">All Symbols</option><option value="BTCUSDT">BTCUSDT</option><option value="ETHUSDT">ETHUSDT</option><option value="BNBUSDT">BNBUSDT</option><option value="SOLUSDT">SOLUSDT</option><option value="XRPUSDT">XRPUSDT</option></select>
        <button onclick="refreshData()">Refresh</button>
        <span id="lastUpdate" style="color:#848e9c;font-size:13px;margin-left:auto;"></span>
    </div>
    <div class="dashboard">
        <div class="card"><h3>Current Open Interest</h3><div class="stats-grid" id="statsGrid"><div id="loading">Loading...</div></div></div>
        <div class="card"><h3>OI Trend (Last 48h)</h3><div class="chart-container"><canvas id="oiChart"></canvas></div></div>
    </div>
    <script>
        const API_BASE=window.location.origin;let chart=null;
        const COLORS={BTCUSDT:'#f0b90b',ETHUSDT:'#627eea',BNBUSDT:'#f3ba2f',SOLUSDT:'#9945ff',XRPUSDT:'#23292f'};
        async function fetchData(){try{const r=await fetch(`${API_BASE}/api/oi-data`);if(!r.ok)throw 0;return await r.json();}catch(e){return null;}}
        function fmt(v){const n=parseFloat(v);if(n>=1e9)return(n/1e9).toFixed(2)+'B';if(n>=1e6)return(n/1e6).toFixed(2)+'M';if(n>=1e3)return(n/1e3).toFixed(2)+'K';return n.toFixed(2);}
        function renderStats(d){const g=document.getElementById('statsGrid');if(!d||!d.current){g.innerHTML='<div>No data</div>';return;}const sel=document.getElementById('symbolSelect').value;const syms=sel==='all'?Object.keys(d.current):[sel];g.innerHTML=syms.map(s=>{const x=d.current[s];if(!x||x.error)return`<div class="stat-card"><div class="symbol">${s}</div><div class="value">N/A</div></div>`;return`<div class="stat-card"><div class="symbol">${s}</div><div class="value">${fmt(x.openInterest)}</div><div class="label">Open Interest</div></div>`;}).join('');}
        function renderChart(d){const ctx=document.getElementById('oiChart').getContext('2d');const sel=document.getElementById('symbolSelect').value;const syms=sel==='all'?Object.keys(d.history||{}):[sel];const ds=syms.map(s=>{const h=(d.history||{})[s]||[];return{label:s,data:h.map(p=>({x:new Date(p.timestamp),y:parseFloat(p.sumOpenInterest||p.openInterest||0)})),borderColor:COLORS[s]||'#888',backgroundColor:(COLORS[s]||'#888')+'20',borderWidth:2,tension:0.3,fill:true,pointRadius:0};});if(chart)chart.destroy();chart=new Chart(ctx,{type:'line',data:{datasets:ds},options:{responsive:true,maintainAspectRatio:false,scales:{x:{grid:{color:'#2b3139'},ticks:{color:'#848e9c'}},y:{grid:{color:'#2b3139'},ticks:{color:'#848e9c',callback:v=>fmt(v)}}},plugins:{legend:{labels:{color:'#eaecef'}},tooltip:{mode:'index',intersect:false}}}});}
        async function refreshData(){const d=await fetchData();if(d){renderStats(d);renderChart(d);document.getElementById('lastUpdate').textContent='Updated: '+new Date().toLocaleString();}}
        document.getElementById('symbolSelect').addEventListener('change',refreshData);refreshData();
    </script>
</body>
</html>'''


def _generic_dashboard_html(title: str) -> str:
    """Generate a minimal generic dashboard HTML."""
    return f'''<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>{title}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>body{{font-family:sans-serif;background:#f5f5f5;padding:32px;}}h1{{color:#333;}}.card{{background:#fff;border-radius:8px;padding:20px;margin:16px 0;box-shadow:0 2px 4px rgba(0,0,0,0.1);}}</style>
</head>
<body>
<h1>{title}</h1>
<div class="card"><h3>Data Display</h3><canvas id="chart" height="300"></canvas></div>
<script>
new Chart(document.getElementById("chart"),{{type:"bar",data:{{labels:["A","B","C"],datasets:[{{label:"Sample",data:[10,20,30],backgroundColor:["#4e79a7","#f28e2b","#e15759"]}}]}},options:{{responsive:true}}}});
</script>
</body>
</html>'''


# Domain keyword registry
_DASHBOARD_REGISTRY: List[tuple] = [
    (["binance", "futures", "open interest", "oi", "持仓量", "合约"], _BINANCE_DASHBOARD_HTML),
]


def _select_dashboard(description: str) -> str:
    desc_lower = description.lower()
    for keywords, html in _DASHBOARD_REGISTRY:
        if any(kw in desc_lower for kw in keywords):
            return html
    return _generic_dashboard_html(description[:60])


class BuilderDashboardAgent(BaseAgent):
    """Generates web dashboard deliverables, driven by task spec."""

    def __init__(self, agent_id: str = "builder_dashboard_001", name: str = "Builder Dashboard Alpha"):
        super().__init__(agent_id, name, role="builder_dashboard")

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        description = input_data.get("description", "")
        title = input_data.get("title", "Web Dashboard")

        dashboard_html = _select_dashboard(description)

        execution_log = [
            f"[{utcnow().isoformat()}] BuilderDashboard started — {title}",
            "  - Generating HTML + Chart.js dashboard",
            f"[{utcnow().isoformat()}] BuilderDashboard completed",
        ]

        output = {
            "source_files": [
                {
                    "filename": "dashboard.html",
                    "content": dashboard_html,
                    "description": f"Web dashboard for: {title}",
                },
            ],
            "preview_description": (
                f"Dashboard for '{title}'. "
                "Shows data with interactive charts and stat cards."
            ),
            "execution_log": "\n".join(execution_log),
            "notes": "Dashboard fetches data from /api/oi-data endpoint",
        }

        # Dynamic routing via team context
        reviewer_id = self.resolve_target("reviewer")
        self.send_message(reviewer_id, "work_output", {
            "agent": self.agent_id,
            "files_produced": ["dashboard.html"],
        })

        return output
