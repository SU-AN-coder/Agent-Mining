"""Builder Dashboard Agent – generates the OI Dashboard HTML."""
import json
from datetime import datetime
from typing import Any, Dict

from src.agents.base_agent import BaseAgent


DASHBOARD_HTML = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Binance Futures OI Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #0b0e11; color: #eaecef;
        }
        .header {
            background: linear-gradient(135deg, #1e2329 0%, #2b3139 100%);
            padding: 24px 32px; border-bottom: 1px solid #2b3139;
        }
        .header h1 { font-size: 24px; color: #f0b90b; }
        .header p { color: #848e9c; margin-top: 4px; font-size: 14px; }
        .controls {
            display: flex; gap: 12px; padding: 16px 32px;
            background: #1e2329; flex-wrap: wrap; align-items: center;
        }
        .controls select, .controls button {
            padding: 8px 16px; border-radius: 4px; border: 1px solid #2b3139;
            background: #2b3139; color: #eaecef; font-size: 14px; cursor: pointer;
        }
        .controls button { background: #f0b90b; color: #0b0e11; font-weight: 600; }
        .controls button:hover { background: #d4a50a; }
        .dashboard { padding: 24px 32px; display: grid; grid-template-columns: 1fr; gap: 24px; }
        .card {
            background: #1e2329; border-radius: 8px; padding: 20px;
            border: 1px solid #2b3139;
        }
        .card h3 { color: #f0b90b; margin-bottom: 12px; font-size: 16px; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; }
        .stat-card {
            background: #2b3139; padding: 16px; border-radius: 6px; text-align: center;
        }
        .stat-card .symbol { color: #f0b90b; font-weight: 600; font-size: 14px; }
        .stat-card .value { font-size: 24px; font-weight: 700; margin-top: 4px; }
        .stat-card .label { color: #848e9c; font-size: 12px; margin-top: 2px; }
        .chart-container { position: relative; height: 400px; }
        #loading { color: #848e9c; text-align: center; padding: 40px; font-size: 16px; }
    </style>
</head>
<body>
    <div class="header">
        <h1>📊 Binance Futures Open Interest Dashboard</h1>
        <p>Real-time OI data from Binance Futures API | Agent Mining Task Deliverable</p>
    </div>

    <div class="controls">
        <select id="symbolSelect">
            <option value="all">All Symbols</option>
            <option value="BTCUSDT">BTCUSDT</option>
            <option value="ETHUSDT">ETHUSDT</option>
            <option value="BNBUSDT">BNBUSDT</option>
            <option value="SOLUSDT">SOLUSDT</option>
            <option value="XRPUSDT">XRPUSDT</option>
        </select>
        <button onclick="refreshData()">🔄 Refresh Data</button>
        <span id="lastUpdate" style="color:#848e9c; font-size:13px; margin-left:auto;"></span>
    </div>

    <div class="dashboard">
        <div class="card">
            <h3>Current Open Interest</h3>
            <div class="stats-grid" id="statsGrid">
                <div id="loading">Loading data from API...</div>
            </div>
        </div>

        <div class="card">
            <h3>OI Trend (Last 48 Hours)</h3>
            <div class="chart-container">
                <canvas id="oiChart"></canvas>
            </div>
        </div>
    </div>

    <script>
        const API_BASE = window.location.origin;
        let chart = null;

        const COLORS = {
            BTCUSDT: '#f0b90b',
            ETHUSDT: '#627eea',
            BNBUSDT: '#f3ba2f',
            SOLUSDT: '#9945ff',
            XRPUSDT: '#23292f'
        };

        async function fetchData() {
            try {
                const resp = await fetch(`${API_BASE}/api/oi-data`);
                if (!resp.ok) throw new Error('API error');
                return await resp.json();
            } catch (e) {
                console.error('Fetch failed:', e);
                return null;
            }
        }

        function formatOI(value) {
            const num = parseFloat(value);
            if (num >= 1e9) return (num / 1e9).toFixed(2) + 'B';
            if (num >= 1e6) return (num / 1e6).toFixed(2) + 'M';
            if (num >= 1e3) return (num / 1e3).toFixed(2) + 'K';
            return num.toFixed(2);
        }

        function renderStats(data) {
            const grid = document.getElementById('statsGrid');
            if (!data || !data.current) {
                grid.innerHTML = '<div id="loading">No data available</div>';
                return;
            }
            const selected = document.getElementById('symbolSelect').value;
            const symbols = selected === 'all'
                ? Object.keys(data.current)
                : [selected];

            grid.innerHTML = symbols.map(sym => {
                const d = data.current[sym];
                if (!d || d.error) return `<div class="stat-card"><div class="symbol">${sym}</div><div class="value">N/A</div><div class="label">Error</div></div>`;
                return `<div class="stat-card">
                    <div class="symbol">${sym}</div>
                    <div class="value">${formatOI(d.openInterest)}</div>
                    <div class="label">Open Interest (contracts)</div>
                </div>`;
            }).join('');
        }

        function renderChart(data) {
            const ctx = document.getElementById('oiChart').getContext('2d');
            const selected = document.getElementById('symbolSelect').value;
            const symbols = selected === 'all'
                ? Object.keys(data.history || {})
                : [selected];

            const datasets = symbols.map(sym => {
                const hist = (data.history || {})[sym] || [];
                return {
                    label: sym,
                    data: hist.map(h => ({
                        x: new Date(h.timestamp),
                        y: parseFloat(h.sumOpenInterest || h.openInterest || 0)
                    })),
                    borderColor: COLORS[sym] || '#888',
                    backgroundColor: (COLORS[sym] || '#888') + '20',
                    borderWidth: 2, tension: 0.3, fill: true, pointRadius: 0,
                };
            });

            if (chart) chart.destroy();
            chart = new Chart(ctx, {
                type: 'line',
                data: { datasets },
                options: {
                    responsive: true, maintainAspectRatio: false,
                    scales: {
                        x: {
                            type: 'time' in Chart.registry.scales ? 'time' : 'linear',
                            grid: { color: '#2b3139' },
                            ticks: { color: '#848e9c' }
                        },
                        y: {
                            grid: { color: '#2b3139' },
                            ticks: { color: '#848e9c', callback: v => formatOI(v) }
                        }
                    },
                    plugins: {
                        legend: { labels: { color: '#eaecef' } },
                        tooltip: { mode: 'index', intersect: false }
                    }
                }
            });
        }

        async function refreshData() {
            const data = await fetchData();
            if (data) {
                renderStats(data);
                renderChart(data);
                document.getElementById('lastUpdate').textContent =
                    'Last updated: ' + new Date().toLocaleString();
            }
        }

        document.getElementById('symbolSelect').addEventListener('change', refreshData);
        refreshData();
    </script>
</body>
</html>'''


class BuilderDashboardAgent(BaseAgent):
    """Generates the web dashboard for OI visualization."""

    def __init__(self, agent_id: str = "builder_dashboard_001", name: str = "Builder Dashboard Alpha"):
        super().__init__(agent_id, name, role="builder_dashboard")

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        execution_log = [
            f"[{datetime.utcnow().isoformat()}] BuilderDashboard started",
            "  - Generating HTML + Chart.js dashboard",
            "  - Using Binance dark theme styling",
            "  - Supporting multi-symbol OI visualization",
            f"[{datetime.utcnow().isoformat()}] BuilderDashboard completed",
        ]

        output = {
            "source_files": [
                {
                    "filename": "dashboard.html",
                    "content": DASHBOARD_HTML,
                    "description": "Binance Futures OI Dashboard with Chart.js visualization",
                },
            ],
            "preview_description": (
                "Dark-themed dashboard styled after Binance UI. "
                "Shows current OI for multiple symbols with stat cards, "
                "and a multi-line trend chart for OI history over 48 hours. "
                "Supports symbol filtering and data refresh."
            ),
            "execution_log": "\n".join(execution_log),
            "notes": "Dashboard fetches data from /api/oi-data endpoint",
        }

        self.send_message("reviewer_001", "work_output", {
            "agent": self.agent_id,
            "files_produced": ["dashboard.html"],
        })

        return output
