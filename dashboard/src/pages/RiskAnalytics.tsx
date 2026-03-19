import { TrendingUp, TrendingDown, Minus, RefreshCw } from 'lucide-react'
import {
    RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis,
    ResponsiveContainer, AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
} from 'recharts'

const systemRisks = [
    {
        name: 'Claims Processing LLM', score: 62.8, level: 'HIGH',
        trend: 'STABLE', change: -1.2, multiplier: 1.2,
        factors: [
            { name: 'Data Class.', score: 85 }, { name: 'Regulatory', score: 90 },
            { name: 'Incidents', score: 45 }, { name: 'Severity', score: 60 },
            { name: 'Drift', score: 30 }, { name: 'Deploy', score: 80 },
            { name: 'Audit', score: 40 }, { name: 'Coverage', score: 70 },
        ],
    },
    {
        name: 'Fraud Detection Model', score: 55.5, level: 'MEDIUM',
        trend: 'FALLING', change: -8.3, multiplier: 1.0,
        factors: [
            { name: 'Data Class.', score: 95 }, { name: 'Regulatory', score: 95 },
            { name: 'Incidents', score: 20 }, { name: 'Severity', score: 35 },
            { name: 'Drift', score: 55 }, { name: 'Deploy', score: 90 },
            { name: 'Audit', score: 25 }, { name: 'Coverage', score: 85 },
        ],
    },
    {
        name: 'Customer Support Chatbot', score: 72.3, level: 'HIGH',
        trend: 'RISING', change: 12.1, multiplier: 1.5,
        factors: [
            { name: 'Data Class.', score: 50 }, { name: 'Regulatory', score: 40 },
            { name: 'Incidents', score: 65 }, { name: 'Severity', score: 55 },
            { name: 'Drift', score: 20 }, { name: 'Deploy', score: 80 },
            { name: 'Audit', score: 60 }, { name: 'Coverage', score: 45 },
        ],
    },
    {
        name: 'Credit Scoring Automation', score: 58.0, level: 'MEDIUM',
        trend: 'STABLE', change: 0.5, multiplier: 1.0,
        factors: [
            { name: 'Data Class.', score: 95 }, { name: 'Regulatory', score: 100 },
            { name: 'Incidents', score: 30 }, { name: 'Severity', score: 40 },
            { name: 'Drift', score: 15 }, { name: 'Deploy', score: 90 },
            { name: 'Audit', score: 20 }, { name: 'Coverage', score: 90 },
        ],
    },
]

const trendData = Array.from({ length: 30 }, (_, i) => ({
    day: i + 1,
    score: Math.max(30, Math.min(70, 52 + Math.sin(i / 4) * 8 + (Math.random() - 0.5) * 6)),
}))

const levelColors: Record<string, string> = {
    CRITICAL: '#ef4444', HIGH: '#f97316', MEDIUM: '#f59e0b', LOW: '#10b981',
}
const levelBadge: Record<string, string> = {
    CRITICAL: 'badge-critical', HIGH: 'badge-high', MEDIUM: 'badge-medium', LOW: 'badge-low',
}

const TrendIcon = ({ trend }: { trend: string }) => {
    if (trend === 'RISING') return <TrendingUp className="w-3.5 h-3.5 text-red-400" />
    if (trend === 'FALLING') return <TrendingDown className="w-3.5 h-3.5 text-emerald-400" />
    return <Minus className="w-3.5 h-3.5 text-slate-400" />
}

export default function RiskAnalytics() {
    return (
        <div className="p-6 space-y-6 animate-fade-in">
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold text-white">Risk Analytics</h1>
                    <p className="text-sm text-slate-400 mt-1">
                        Dynamic risk scoring with time-decay and trend detection
                    </p>
                </div>
                <button className="btn-primary" id="recalculate-btn">
                    <RefreshCw className="w-4 h-4" /> Recalculate
                </button>
            </div>

            {/* KPIs */}
            <div className="grid grid-cols-4 gap-4">
                {[
                    { label: 'Enterprise Risk', value: '52.4', color: 'text-amber-400', sub: 'MEDIUM' },
                    { label: 'Critical Systems', value: '0', color: 'text-emerald-400', sub: 'None above 80' },
                    { label: 'Rising Risks', value: '1', color: 'text-red-400', sub: 'Customer Chatbot' },
                    { label: 'Avg Multiplier', value: '1.14x', color: 'text-purple-400', sub: 'Repeat violations' },
                ].map((s) => (
                    <div key={s.label} className="stat-card">
                        <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">{s.label}</p>
                        <p className={`text-2xl font-bold mt-2 ${s.color}`}>{s.value}</p>
                        <p className="text-xs text-slate-500 mt-1">{s.sub}</p>
                    </div>
                ))}
            </div>

            {/* Trend Chart */}
            <div className="glass-card p-5">
                <h3 className="text-sm font-semibold text-white mb-4">Enterprise Risk (30-Day)</h3>
                <ResponsiveContainer width="100%" height={200}>
                    <AreaChart data={trendData}>
                        <defs>
                            <linearGradient id="rg" x1="0" y1="0" x2="0" y2="1">
                                <stop offset="0%" stopColor="#f59e0b" stopOpacity={0.3} />
                                <stop offset="100%" stopColor="#f59e0b" stopOpacity={0} />
                            </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="day" tick={{ fontSize: 10, fill: '#64748b' }} />
                        <YAxis tick={{ fontSize: 10, fill: '#64748b' }} domain={[0, 100]} />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', border: '1px solid #334155', borderRadius: '8px', fontSize: '12px' }} />
                        <Area type="monotone" dataKey="score" stroke="#f59e0b" strokeWidth={2} fill="url(#rg)" />
                    </AreaChart>
                </ResponsiveContainer>
            </div>

            {/* Per-System Cards */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {systemRisks.map((sys, i) => (
                    <div key={i} className="glass-card-hover p-5 animate-slide-up" style={{ animationDelay: `${i * 50}ms` }}>
                        <div className="flex items-start justify-between mb-4">
                            <div>
                                <h3 className="text-sm font-semibold text-white">{sys.name}</h3>
                                <div className="flex items-center gap-2 mt-1">
                                    <span className={`badge ${levelBadge[sys.level]}`}>{sys.level}</span>
                                    <span className="flex items-center gap-1 text-xs text-slate-400">
                                        <TrendIcon trend={sys.trend} />
                                        {sys.change > 0 ? '+' : ''}{sys.change}%
                                    </span>
                                    {sys.multiplier > 1 && (
                                        <span className="text-[10px] text-purple-400 bg-purple-500/10 px-1.5 py-0.5 rounded border border-purple-500/20">
                                            {sys.multiplier}x penalty
                                        </span>
                                    )}
                                </div>
                            </div>
                            <div className="text-right">
                                <p className="text-2xl font-bold" style={{ color: levelColors[sys.level] }}>{sys.score}</p>
                                <p className="text-[10px] text-slate-500">/ 100</p>
                            </div>
                        </div>
                        <div className="h-2 bg-slate-800 rounded-full overflow-hidden mb-4">
                            <div className="h-full rounded-full transition-all duration-700"
                                style={{ width: `${sys.score}%`, backgroundColor: levelColors[sys.level] }} />
                        </div>
                        <ResponsiveContainer width="100%" height={200}>
                            <RadarChart data={sys.factors}>
                                <PolarGrid stroke="#1e293b" />
                                <PolarAngleAxis dataKey="name" tick={{ fontSize: 9, fill: '#64748b' }} />
                                <PolarRadiusAxis tick={{ fontSize: 8, fill: '#475569' }} domain={[0, 100]} />
                                <Radar dataKey="score" stroke={levelColors[sys.level]}
                                    fill={levelColors[sys.level]} fillOpacity={0.15} strokeWidth={2} />
                            </RadarChart>
                        </ResponsiveContainer>
                    </div>
                ))}
            </div>
        </div>
    )
}
