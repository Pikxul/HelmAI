import { Search, Filter, Plus, ExternalLink } from 'lucide-react'

const systems = [
    {
        name: 'Claims Processing LLM',
        type: 'LLM',
        department: 'Insurance Operations',
        status: 'ACTIVE',
        risk: 'HIGH',
        enforcement: 'STRICT',
        provider: 'Google Gemini',
        regulations: ['SOX', 'GDPR', 'HIPAA'],
        dataClass: 'CONFIDENTIAL',
    },
    {
        name: 'Fraud Detection Model',
        type: 'ML_MODEL',
        department: 'Financial Risk',
        status: 'ACTIVE',
        risk: 'CRITICAL',
        enforcement: 'STRICT',
        provider: 'Internal',
        regulations: ['SOX', 'PCI-DSS', 'GDPR'],
        dataClass: 'RESTRICTED',
    },
    {
        name: 'Customer Support Chatbot',
        type: 'GENERATIVE',
        department: 'Customer Experience',
        status: 'ACTIVE',
        risk: 'MEDIUM',
        enforcement: 'BALANCED',
        provider: 'Google Gemini',
        regulations: ['GDPR'],
        dataClass: 'INTERNAL',
    },
    {
        name: 'Credit Scoring Automation',
        type: 'DECISION_AUTOMATION',
        department: 'Lending',
        status: 'ACTIVE',
        risk: 'CRITICAL',
        enforcement: 'STRICT',
        provider: 'Internal',
        regulations: ['ECOA', 'FCRA', 'SOX'],
        dataClass: 'RESTRICTED',
    },
    {
        name: 'Document Summarizer',
        type: 'LLM',
        department: 'Compliance',
        status: 'UNDER_REVIEW',
        risk: 'LOW',
        enforcement: 'OBSERVE',
        provider: 'Google Gemini',
        regulations: [],
        dataClass: 'INTERNAL',
    },
]

const riskStyles: Record<string, string> = {
    CRITICAL: 'badge-critical',
    HIGH: 'badge-high',
    MEDIUM: 'badge-medium',
    LOW: 'badge-low',
}

const statusStyles: Record<string, string> = {
    ACTIVE: 'badge-active',
    INACTIVE: 'badge-inactive',
    UNDER_REVIEW: 'bg-amber-500/15 text-amber-400 border border-amber-500/20',
    DECOMMISSIONED: 'bg-slate-600/15 text-slate-500 border border-slate-600/20',
}

const enforcementStyles: Record<string, string> = {
    STRICT: 'bg-red-500/10 text-red-400 border border-red-500/20',
    BALANCED: 'bg-blue-500/10 text-blue-400 border border-blue-500/20',
    OBSERVE: 'bg-slate-500/10 text-slate-400 border border-slate-500/20',
}

const typeIcons: Record<string, string> = {
    LLM: '🧠',
    ML_MODEL: '📊',
    GENERATIVE: '✨',
    DECISION_AUTOMATION: '⚡',
}

export default function AIRegistry() {
    return (
        <div className="p-6 space-y-6 animate-fade-in">
            {/* Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold text-white">AI System Registry</h1>
                    <p className="text-sm text-slate-400 mt-1">Enterprise-wide AI system inventory and governance enrollment</p>
                </div>
                <button className="btn-primary" id="register-system-btn">
                    <Plus className="w-4 h-4" />
                    Register System
                </button>
            </div>

            {/* Filters */}
            <div className="glass-card p-4 flex items-center gap-3">
                <div className="relative flex-1">
                    <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                    <input
                        type="text"
                        placeholder="Search AI systems..."
                        className="input w-full pl-10"
                        id="search-systems"
                    />
                </div>
                <button className="input flex items-center gap-2" id="filter-btn">
                    <Filter className="w-4 h-4" />
                    Filters
                </button>
            </div>

            {/* System Cards */}
            <div className="space-y-3">
                {systems.map((sys, i) => (
                    <div key={i} className="glass-card-hover p-5 animate-slide-up" style={{ animationDelay: `${i * 50}ms` }}>
                        <div className="flex items-start justify-between">
                            <div className="flex items-start gap-4">
                                <div className="w-11 h-11 rounded-lg bg-slate-800 flex items-center justify-center text-xl flex-shrink-0">
                                    {typeIcons[sys.type] || '🤖'}
                                </div>
                                <div>
                                    <div className="flex items-center gap-3">
                                        <h3 className="text-base font-semibold text-white">{sys.name}</h3>
                                        <span className={`badge ${statusStyles[sys.status]}`}>{sys.status}</span>
                                    </div>
                                    <div className="flex items-center gap-4 mt-2 text-xs text-slate-400">
                                        <span>{sys.department}</span>
                                        <span>•</span>
                                        <span>{sys.type.replace('_', ' ')}</span>
                                        <span>•</span>
                                        <span>{sys.provider}</span>
                                        <span>•</span>
                                        <span>Data: {sys.dataClass}</span>
                                    </div>
                                    {sys.regulations.length > 0 && (
                                        <div className="flex items-center gap-1.5 mt-2">
                                            {sys.regulations.map((r) => (
                                                <span key={r} className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700/50">
                                                    {r}
                                                </span>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            </div>
                            <div className="flex items-center gap-2">
                                <span className={`badge ${riskStyles[sys.risk]}`}>{sys.risk} RISK</span>
                                <span className={`badge ${enforcementStyles[sys.enforcement]}`}>{sys.enforcement}</span>
                                <ExternalLink className="w-4 h-4 text-slate-600 hover:text-slate-300 cursor-pointer ml-2 transition-colors" />
                            </div>
                        </div>
                    </div>
                ))}
            </div>
        </div>
    )
}
