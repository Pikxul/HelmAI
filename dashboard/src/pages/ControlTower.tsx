import {
    Shield,
    AlertTriangle,
    Cpu,
    TrendingUp,
    TrendingDown,
    Activity,
    ShieldAlert,
    Eye,
    Clock,
    BarChart3,
} from 'lucide-react'
import {
    AreaChart, Area, BarChart, Bar, PieChart, Pie, Cell,
    XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend,
} from 'recharts'

// ─── Mock data ────────────────────────────────────────────────
const riskTrend = Array.from({ length: 30 }, (_, i) => ({
    day: `Day ${i + 1}`,
    score: Math.max(20, Math.min(85, 52 + Math.sin(i / 3) * 15 + (Math.random() - 0.5) * 10)),
}))

const verdictDistribution = [
    { name: 'Allowed', value: 847, fill: '#10b981' },
    { name: 'Modified', value: 123, fill: '#3b82f6' },
    { name: 'Blocked', value: 38, fill: '#ef4444' },
    { name: 'Escalated', value: 17, fill: '#a855f7' },
]

const incidentsByDay = Array.from({ length: 14 }, (_, i) => ({
    day: `${14 - i}d ago`,
    critical: Math.floor(Math.random() * 3),
    high: Math.floor(Math.random() * 5),
    medium: Math.floor(Math.random() * 8),
    low: Math.floor(Math.random() * 4),
}))

const departmentRisk = [
    { dept: 'Financial Risk', score: 72, systems: 3 },
    { dept: 'Insurance Ops', score: 65, systems: 2 },
    { dept: 'Lending', score: 58, systems: 2 },
    { dept: 'Customer Exp', score: 51, systems: 3 },
    { dept: 'Compliance', score: 22, systems: 1 },
]

const recentVerdicts = [
    { id: 'v-1', system: 'Claims LLM', action: 'BLOCK', policy: 'PII Protection', time: '2m ago', severity: 'CRITICAL' },
    { id: 'v-2', system: 'Chatbot', action: 'MODIFY', policy: 'PII Protection', time: '8m ago', severity: 'HIGH' },
    { id: 'v-3', system: 'Credit Scoring', action: 'ALLOW', policy: '-', time: '12m ago', severity: '-' },
    { id: 'v-4', system: 'Chatbot', action: 'ESCALATE', policy: 'Financial Advice', time: '23m ago', severity: 'HIGH' },
    { id: 'v-5', system: 'Fraud Model', action: 'ALLOW', policy: '-', time: '31m ago', severity: '-' },
]

const actionStyles: Record<string, string> = {
    ALLOW: 'badge-allowed',
    BLOCK: 'badge-blocked',
    MODIFY: 'badge-modified',
    ESCALATE: 'badge-escalated',
}

const severityStyles: Record<string, string> = {
    CRITICAL: 'badge-critical',
    HIGH: 'badge-high',
    MEDIUM: 'badge-medium',
    LOW: 'badge-low',
}

export default function ControlTower() {
    return (
        <div className="p-6 space-y-6 animate-fade-in">
            {/* Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold text-white">Governance Control Tower</h1>
                    <p className="text-sm text-slate-400 mt-1">Enterprise AI risk posture and operational overview</p>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-500">
                    <Activity className="w-3.5 h-3.5 text-brand-400 animate-pulse" />
                    <span>Live — All systems monitored</span>
                </div>
            </div>

            {/* KPI Cards */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="stat-card" style={{ '--accent-color': '#20c997' } as React.CSSProperties}>
                    <div className="flex items-start justify-between">
                        <div>
                            <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">Active AI Systems</p>
                            <p className="text-3xl font-bold text-white mt-2">5</p>
                            <p className="text-xs text-brand-400 mt-1 flex items-center gap-1">
                                <TrendingUp className="w-3 h-3" /> 2 added this month
                            </p>
                        </div>
                        <div className="w-10 h-10 rounded-lg bg-brand-500/10 flex items-center justify-center">
                            <Cpu className="w-5 h-5 text-brand-400" />
                        </div>
                    </div>
                </div>

                <div className="stat-card" style={{ '--accent-color': '#ef4444' } as React.CSSProperties}>
                    <div className="flex items-start justify-between">
                        <div>
                            <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">Risk Score</p>
                            <p className="text-3xl font-bold text-white mt-2">52.4</p>
                            <p className="text-xs text-amber-400 mt-1 flex items-center gap-1">
                                <TrendingDown className="w-3 h-3" /> -1.2% vs last week
                            </p>
                        </div>
                        <div className="w-10 h-10 rounded-lg bg-amber-500/10 flex items-center justify-center">
                            <BarChart3 className="w-5 h-5 text-amber-400" />
                        </div>
                    </div>
                </div>

                <div className="stat-card" style={{ '--accent-color': '#a855f7' } as React.CSSProperties}>
                    <div className="flex items-start justify-between">
                        <div>
                            <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">Open Incidents</p>
                            <p className="text-3xl font-bold text-white mt-2">7</p>
                            <p className="text-xs text-red-400 mt-1 flex items-center gap-1">
                                <AlertTriangle className="w-3 h-3" /> 2 critical
                            </p>
                        </div>
                        <div className="w-10 h-10 rounded-lg bg-red-500/10 flex items-center justify-center">
                            <ShieldAlert className="w-5 h-5 text-red-400" />
                        </div>
                    </div>
                </div>

                <div className="stat-card" style={{ '--accent-color': '#3b82f6' } as React.CSSProperties}>
                    <div className="flex items-start justify-between">
                        <div>
                            <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">Enforcements (24h)</p>
                            <p className="text-3xl font-bold text-white mt-2">1,025</p>
                            <p className="text-xs text-emerald-400 mt-1 flex items-center gap-1">
                                <Eye className="w-3 h-3" /> 96.3% allowed
                            </p>
                        </div>
                        <div className="w-10 h-10 rounded-lg bg-blue-500/10 flex items-center justify-center">
                            <Shield className="w-5 h-5 text-blue-400" />
                        </div>
                    </div>
                </div>
            </div>

            {/* Charts Row 1 */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                {/* Risk Trend */}
                <div className="glass-card p-5 lg:col-span-2">
                    <h3 className="text-sm font-semibold text-white mb-4">Enterprise Risk Trend (30 days)</h3>
                    <ResponsiveContainer width="100%" height={240}>
                        <AreaChart data={riskTrend}>
                            <defs>
                                <linearGradient id="riskGrad" x1="0" y1="0" x2="0" y2="1">
                                    <stop offset="0%" stopColor="#20c997" stopOpacity={0.3} />
                                    <stop offset="100%" stopColor="#20c997" stopOpacity={0} />
                                </linearGradient>
                            </defs>
                            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                            <XAxis dataKey="day" tick={{ fontSize: 10, fill: '#64748b' }} interval={4} />
                            <YAxis tick={{ fontSize: 10, fill: '#64748b' }} domain={[0, 100]} />
                            <Tooltip
                                contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px' }}
                                labelStyle={{ color: '#94a3b8' }}
                            />
                            <Area type="monotone" dataKey="score" stroke="#20c997" strokeWidth={2} fill="url(#riskGrad)" />
                        </AreaChart>
                    </ResponsiveContainer>
                </div>

                {/* Verdict Distribution */}
                <div className="glass-card p-5">
                    <h3 className="text-sm font-semibold text-white mb-4">Verdict Distribution (24h)</h3>
                    <ResponsiveContainer width="100%" height={240}>
                        <PieChart>
                            <Pie
                                data={verdictDistribution}
                                cx="50%"
                                cy="50%"
                                innerRadius={55}
                                outerRadius={80}
                                paddingAngle={4}
                                dataKey="value"
                            >
                                {verdictDistribution.map((entry, i) => (
                                    <Cell key={i} fill={entry.fill} />
                                ))}
                            </Pie>
                            <Tooltip
                                contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px' }}
                            />
                            <Legend
                                wrapperStyle={{ fontSize: '11px' }}
                                formatter={(value: string) => <span className="text-slate-300">{value}</span>}
                            />
                        </PieChart>
                    </ResponsiveContainer>
                </div>
            </div>

            {/* Charts Row 2 */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                {/* Incidents by Day */}
                <div className="glass-card p-5 lg:col-span-2">
                    <h3 className="text-sm font-semibold text-white mb-4">Incidents by Severity (14 days)</h3>
                    <ResponsiveContainer width="100%" height={220}>
                        <BarChart data={incidentsByDay}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                            <XAxis dataKey="day" tick={{ fontSize: 10, fill: '#64748b' }} />
                            <YAxis tick={{ fontSize: 10, fill: '#64748b' }} />
                            <Tooltip
                                contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px' }}
                            />
                            <Bar dataKey="critical" stackId="a" fill="#ef4444" radius={[0, 0, 0, 0]} />
                            <Bar dataKey="high" stackId="a" fill="#f97316" />
                            <Bar dataKey="medium" stackId="a" fill="#f59e0b" />
                            <Bar dataKey="low" stackId="a" fill="#10b981" radius={[4, 4, 0, 0]} />
                        </BarChart>
                    </ResponsiveContainer>
                </div>

                {/* Department Risk */}
                <div className="glass-card p-5">
                    <h3 className="text-sm font-semibold text-white mb-4">Department Risk</h3>
                    <div className="space-y-3">
                        {departmentRisk.map((d) => (
                            <div key={d.dept}>
                                <div className="flex items-center justify-between mb-1">
                                    <span className="text-xs text-slate-400">{d.dept}</span>
                                    <span className="text-xs font-mono text-slate-300">{d.score}</span>
                                </div>
                                <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                                    <div
                                        className="h-full rounded-full transition-all duration-500"
                                        style={{
                                            width: `${d.score}%`,
                                            backgroundColor: d.score >= 70 ? '#ef4444' : d.score >= 50 ? '#f59e0b' : '#10b981',
                                        }}
                                    />
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            </div>

            {/* Recent Verdicts Table */}
            <div className="glass-card overflow-hidden">
                <div className="p-5 border-b border-slate-800/50 flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-white">Recent Enforcement Verdicts</h3>
                    <div className="flex items-center gap-1 text-xs text-slate-500">
                        <Clock className="w-3 h-3" /> Live feed
                    </div>
                </div>
                <table className="w-full">
                    <thead>
                        <tr className="border-b border-slate-800/30">
                            <th className="table-header">System</th>
                            <th className="table-header">Action</th>
                            <th className="table-header">Policy</th>
                            <th className="table-header">Severity</th>
                            <th className="table-header">Time</th>
                        </tr>
                    </thead>
                    <tbody>
                        {recentVerdicts.map((v) => (
                            <tr key={v.id} className="border-b border-slate-800/20 hover:bg-slate-800/20 transition-colors">
                                <td className="table-cell font-medium text-white">{v.system}</td>
                                <td className="table-cell">
                                    <span className={`badge ${actionStyles[v.action] || ''}`}>{v.action}</span>
                                </td>
                                <td className="table-cell text-slate-400">{v.policy}</td>
                                <td className="table-cell">
                                    {v.severity !== '-' && (
                                        <span className={`badge ${severityStyles[v.severity] || ''}`}>{v.severity}</span>
                                    )}
                                </td>
                                <td className="table-cell text-slate-500">{v.time}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    )
}
