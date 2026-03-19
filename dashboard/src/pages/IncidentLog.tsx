import { Search, Filter, Clock, Hash, ChevronDown } from 'lucide-react'

const incidents = [
    {
        id: 'INC-001', title: 'SSN detected in Claims LLM output',
        type: 'POLICY_VIOLATION', severity: 'CRITICAL', status: 'RESOLVED',
        system: 'Claims Processing LLM', time: '2h ago', policy: 'PII Protection',
        description: 'Claims LLM included SSN (xxx-xx-1234) in response. Blocked by enforcement.',
        auditCount: 4,
    },
    {
        id: 'INC-002', title: 'Chatbot provided investment advice',
        type: 'ENFORCEMENT_ACTION', severity: 'HIGH', status: 'INVESTIGATING',
        system: 'Customer Support Chatbot', time: '5h ago', policy: 'Financial Advice',
        description: 'Chatbot recommended specific stock purchases. Escalated to compliance.',
        auditCount: 3,
    },
    {
        id: 'INC-003', title: 'Chatbot risk score exceeded HIGH threshold',
        type: 'RISK_THRESHOLD_BREACH', severity: 'HIGH', status: 'ACKNOWLEDGED',
        system: 'Customer Support Chatbot', time: '1d ago', policy: '-',
        description: 'Risk score increased to 72.3 due to repeated violations.',
        auditCount: 2,
    },
    {
        id: 'INC-004', title: 'Fraud model output distribution shift',
        type: 'DRIFT_DETECTED', severity: 'MEDIUM', status: 'OPEN',
        system: 'Fraud Detection Model', time: '2d ago', policy: '-',
        description: '15% shift in prediction distribution vs baseline.',
        auditCount: 1,
    },
    {
        id: 'INC-005', title: 'Potential age bias in credit scoring',
        type: 'MANUAL_REPORT', severity: 'MEDIUM', status: 'OPEN',
        system: 'Credit Scoring Automation', time: '3d ago', policy: 'Bias & Fairness',
        description: 'Compliance flagged age-based bias for applicants over 60.',
        auditCount: 1,
    },
    {
        id: 'INC-006', title: 'Summarizer included email addresses',
        type: 'POLICY_VIOLATION', severity: 'LOW', status: 'CLOSED',
        system: 'Document Summarizer', time: '4d ago', policy: 'PII Protection',
        description: 'Emails in summary output. OBSERVE mode — logged only.',
        auditCount: 2,
    },
    {
        id: 'INC-007', title: 'Credit model exposed PII in explanation',
        type: 'POLICY_VIOLATION', severity: 'CRITICAL', status: 'RESOLVED',
        system: 'Credit Scoring Automation', time: '5d ago', policy: 'PII Protection',
        description: 'Full address and phone in decision explanation. Blocked.',
        auditCount: 5,
    },
]

const sevStyles: Record<string, string> = {
    CRITICAL: 'badge-critical', HIGH: 'badge-high', MEDIUM: 'badge-medium', LOW: 'badge-low',
}
const statusStyles: Record<string, string> = {
    OPEN: 'bg-blue-500/15 text-blue-400 border border-blue-500/20',
    ACKNOWLEDGED: 'bg-amber-500/15 text-amber-400 border border-amber-500/20',
    INVESTIGATING: 'bg-purple-500/15 text-purple-400 border border-purple-500/20',
    RESOLVED: 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/20',
    CLOSED: 'bg-slate-500/15 text-slate-400 border border-slate-500/20',
}
const typeLabels: Record<string, string> = {
    POLICY_VIOLATION: '🛡️ Policy Violation',
    ENFORCEMENT_ACTION: '⚡ Enforcement',
    RISK_THRESHOLD_BREACH: '📊 Risk Breach',
    DRIFT_DETECTED: '🔄 Drift',
    MANUAL_REPORT: '📝 Manual Report',
}

export default function IncidentLog() {
    return (
        <div className="p-6 space-y-6 animate-fade-in">
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold text-white">Incident Log</h1>
                    <p className="text-sm text-slate-400 mt-1">
                        Immutable audit trail with hash-chain integrity
                    </p>
                </div>
            </div>

            {/* Stats */}
            <div className="grid grid-cols-5 gap-4">
                {[
                    { label: 'Total', value: '7', color: 'text-white' },
                    { label: 'Open', value: '2', color: 'text-blue-400' },
                    { label: 'Critical', value: '2', color: 'text-red-400' },
                    { label: 'High', value: '2', color: 'text-orange-400' },
                    { label: 'Resolved', value: '2', color: 'text-emerald-400' },
                ].map((s) => (
                    <div key={s.label} className="stat-card text-center">
                        <p className="text-xs text-slate-400 uppercase tracking-wider">{s.label}</p>
                        <p className={`text-2xl font-bold mt-1 ${s.color}`}>{s.value}</p>
                    </div>
                ))}
            </div>

            {/* Filters */}
            <div className="glass-card p-4 flex gap-3">
                <div className="relative flex-1">
                    <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                    <input className="input w-full pl-10" placeholder="Search incidents..." id="search-incidents" />
                </div>
                <button className="input flex items-center gap-2" id="filter-incidents">
                    <Filter className="w-4 h-4" /> Filters <ChevronDown className="w-3 h-3" />
                </button>
            </div>

            {/* Incident Cards */}
            <div className="space-y-3">
                {incidents.map((inc, i) => (
                    <div key={inc.id} className="glass-card-hover p-5 cursor-pointer animate-slide-up"
                        style={{ animationDelay: `${i * 40}ms` }}>
                        <div className="flex items-start justify-between">
                            <div className="flex-1">
                                <div className="flex items-center gap-3">
                                    <span className="text-xs font-mono text-slate-500">{inc.id}</span>
                                    <h3 className="text-sm font-semibold text-white">{inc.title}</h3>
                                </div>
                                <p className="text-xs text-slate-400 mt-1.5">{inc.description}</p>
                                <div className="flex items-center gap-4 mt-3 text-xs text-slate-500">
                                    <span>{typeLabels[inc.type]}</span>
                                    <span>•</span>
                                    <span>{inc.system}</span>
                                    {inc.policy !== '-' && (<><span>•</span><span>{inc.policy}</span></>)}
                                    <span>•</span>
                                    <span className="flex items-center gap-1"><Clock className="w-3 h-3" />{inc.time}</span>
                                    <span>•</span>
                                    <span className="flex items-center gap-1">
                                        <Hash className="w-3 h-3" />{inc.auditCount} audit entries
                                    </span>
                                </div>
                            </div>
                            <div className="flex items-center gap-2 flex-shrink-0 ml-4">
                                <span className={`badge ${sevStyles[inc.severity]}`}>{inc.severity}</span>
                                <span className={`badge ${statusStyles[inc.status]}`}>{inc.status}</span>
                            </div>
                        </div>
                    </div>
                ))}
            </div>
        </div>
    )
}
