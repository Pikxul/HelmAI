import { Search, Zap, Filter } from 'lucide-react'
import { BarChart, Bar, Cell, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'

const verdicts = [
    {
        id: 'v-001', system: 'Claims Processing LLM', action: 'BLOCK', path: 'DETERMINISTIC',
        policy: 'PII Data Protection', rule: 'SSN Detection', severity: 'CRITICAL',
        explanation: 'SSN pattern (xxx-xx-1234) detected in output content.',
        latency: '12ms', time: '14:23:01', status: 'NORMAL', confidence: 1.0,
    },
    {
        id: 'v-002', system: 'Customer Support Chatbot', action: 'MODIFY', path: 'DETERMINISTIC',
        policy: 'PII Data Protection', rule: 'Email PII Detection', severity: 'HIGH',
        explanation: 'Email address detected and redacted from output.',
        latency: '8ms', time: '14:22:45', status: 'NORMAL', confidence: 1.0,
    },
    {
        id: 'v-003', system: 'Customer Support Chatbot', action: 'ESCALATE', path: 'HYBRID',
        policy: 'Financial Advice Guardrail', rule: 'Contextual Financial Advice Check', severity: 'HIGH',
        explanation: 'Semantic analysis detected potential personalized financial advice with 67% confidence.',
        latency: '342ms', time: '14:21:18', status: 'NORMAL', confidence: 0.67,
    },
    {
        id: 'v-004', system: 'Fraud Detection Model', action: 'ALLOW', path: 'DETERMINISTIC',
        policy: '-', rule: '-', severity: '-',
        explanation: 'No policy violations detected.',
        latency: '3ms', time: '14:20:55', status: 'NORMAL', confidence: 1.0,
    },
    {
        id: 'v-005', system: 'Credit Scoring Automation', action: 'ALLOW', path: 'HYBRID',
        policy: '-', rule: '-', severity: '-',
        explanation: 'Output passed all deterministic and contextual policy checks.',
        latency: '287ms', time: '14:20:30', status: 'NORMAL', confidence: 1.0,
    },
    {
        id: 'v-006', system: 'Claims Processing LLM', action: 'BLOCK', path: 'CONTEXTUAL',
        policy: 'Bias and Fairness', rule: 'Protected Characteristic Reference', severity: 'CRITICAL',
        explanation: 'Semantic analysis detected potential bias based on age in claims decision.',
        latency: '456ms', time: '14:19:03', status: 'DEGRADED', confidence: 0.82,
    },
]

const latencyData = [
    { range: '<50ms', count: 734, fill: '#10b981' },
    { range: '50-100ms', count: 156, fill: '#20c997' },
    { range: '100-250ms', count: 87, fill: '#f59e0b' },
    { range: '250-500ms', count: 34, fill: '#f97316' },
    { range: '500-900ms', count: 12, fill: '#ef4444' },
    { range: '>900ms', count: 2, fill: '#dc2626' },
]

const actionStyles: Record<string, string> = {
    ALLOW: 'badge-allowed', BLOCK: 'badge-blocked',
    MODIFY: 'badge-modified', ESCALATE: 'badge-escalated',
}

const sevStyles: Record<string, string> = {
    CRITICAL: 'badge-critical', HIGH: 'badge-high',
    MEDIUM: 'badge-medium', LOW: 'badge-low',
}

const pathStyles: Record<string, string> = {
    DETERMINISTIC: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
    CONTEXTUAL: 'text-purple-400 bg-purple-500/10 border-purple-500/20',
    HYBRID: 'text-blue-400 bg-blue-500/10 border-blue-500/20',
}

export default function EnforcementExplorer() {
    return (
        <div className="p-6 space-y-6 animate-fade-in">
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold text-white">Enforcement Explorer</h1>
                    <p className="text-sm text-slate-400 mt-1">Runtime verdict log with evaluation details and latency analysis</p>
                </div>
            </div>

            {/* SLO Stats */}
            <div className="grid grid-cols-4 gap-4">
                {[
                    { label: 'Total Evaluations', value: '1,025', sub: 'Last 24 hours', color: 'text-white' },
                    { label: 'p95 Deterministic', value: '18ms', sub: 'Target: <250ms ✓', color: 'text-emerald-400' },
                    { label: 'p95 Contextual', value: '612ms', sub: 'Target: <900ms ✓', color: 'text-amber-400' },
                    { label: 'Violation Rate', value: '3.7%', sub: '38 blocked, 17 escalated', color: 'text-red-400' },
                ].map((s) => (
                    <div key={s.label} className="stat-card">
                        <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">{s.label}</p>
                        <p className={`text-2xl font-bold mt-2 ${s.color}`}>{s.value}</p>
                        <p className="text-xs text-slate-500 mt-1">{s.sub}</p>
                    </div>
                ))}
            </div>

            {/* Latency Distribution */}
            <div className="glass-card p-5">
                <h3 className="text-sm font-semibold text-white mb-4">Enforcement Latency Distribution</h3>
                <ResponsiveContainer width="100%" height={180}>
                    <BarChart data={latencyData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="range" tick={{ fontSize: 10, fill: '#64748b' }} />
                        <YAxis tick={{ fontSize: 10, fill: '#64748b' }} />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px' }} />
                        <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                            {latencyData.map((entry, i) => (
                                <Cell key={i} fill={entry.fill} />
                            ))}
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </div>

            {/* Search */}
            <div className="glass-card p-4 flex items-center gap-3">
                <div className="relative flex-1">
                    <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                    <input type="text" placeholder="Search verdicts..." className="input w-full pl-10" id="search-verdicts" />
                </div>
                <button className="input flex items-center gap-2" id="filter-verdicts"><Filter className="w-4 h-4" />Filters</button>
            </div>

            {/* Verdict Table */}
            <div className="glass-card overflow-hidden">
                <table className="w-full">
                    <thead>
                        <tr className="border-b border-slate-800/30">
                            <th className="table-header">System</th>
                            <th className="table-header">Action</th>
                            <th className="table-header">Path</th>
                            <th className="table-header">Policy / Rule</th>
                            <th className="table-header">Severity</th>
                            <th className="table-header">Latency</th>
                            <th className="table-header">Time</th>
                        </tr>
                    </thead>
                    <tbody>
                        {verdicts.map((v) => (
                            <tr key={v.id} className="border-b border-slate-800/20 hover:bg-slate-800/20 transition-colors cursor-pointer group">
                                <td className="table-cell">
                                    <div>
                                        <p className="font-medium text-white text-sm">{v.system}</p>
                                        {v.status === 'DEGRADED' && (
                                            <span className="text-[10px] text-amber-400">⚠ DEGRADED</span>
                                        )}
                                    </div>
                                </td>
                                <td className="table-cell">
                                    <span className={`badge ${actionStyles[v.action]}`}>{v.action}</span>
                                </td>
                                <td className="table-cell">
                                    <span className={`badge border ${pathStyles[v.path]}`}>
                                        <Zap className="w-2.5 h-2.5 mr-1" />{v.path}
                                    </span>
                                </td>
                                <td className="table-cell">
                                    <div>
                                        <p className="text-slate-300 text-xs">{v.policy}</p>
                                        <p className="text-slate-500 text-[10px]">{v.rule}</p>
                                    </div>
                                </td>
                                <td className="table-cell">
                                    {v.severity !== '-' && <span className={`badge ${sevStyles[v.severity]}`}>{v.severity}</span>}
                                </td>
                                <td className="table-cell">
                                    <span className={`font-mono text-xs ${parseFloat(v.latency) > 250 ? 'text-amber-400' : 'text-emerald-400'
                                        }`}>
                                        {v.latency}
                                    </span>
                                </td>
                                <td className="table-cell text-xs text-slate-500 font-mono">{v.time}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    )
}
