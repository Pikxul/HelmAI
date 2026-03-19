import { ScrollText, Plus, ChevronRight, CheckCircle2, XCircle, Pause, FileEdit } from 'lucide-react'

const policies = [
    {
        name: 'PII Data Protection Policy',
        description: 'Prevents AI systems from outputting personally identifiable information',
        intent: 'No AI system should include SSN, credit card numbers, or personal addresses in any output.',
        status: 'ACTIVE',
        version: 3,
        rulesCount: 3,
        scope: { departments: ['Insurance Operations', 'Customer Experience', 'Lending'], risk: ['CRITICAL', 'HIGH'] },
        lastUpdated: '2 days ago',
        createdBy: 'Compliance Team',
        violations30d: 18,
    },
    {
        name: 'Financial Advice Guardrail',
        description: 'Prevents AI from providing specific financial advice or investment promises',
        intent: 'AI systems must not provide investment recommendations or guarantee returns.',
        status: 'ACTIVE',
        version: 2,
        rulesCount: 2,
        scope: { departments: ['Customer Experience', 'Lending'], risk: ['CRITICAL', 'HIGH', 'MEDIUM'] },
        lastUpdated: '5 days ago',
        createdBy: 'Risk Management',
        violations30d: 7,
    },
    {
        name: 'Bias and Fairness Policy',
        description: 'Ensures AI outputs do not contain discriminatory content',
        intent: 'AI systems must not discriminate based on protected characteristics.',
        status: 'ACTIVE',
        version: 1,
        rulesCount: 1,
        scope: { departments: [], risk: ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'] },
        lastUpdated: '1 week ago',
        createdBy: 'Ethics Board',
        violations30d: 2,
    },
    {
        name: 'Regulatory Disclosure Policy',
        description: 'Ensures AI-generated communications include required regulatory disclosures',
        intent: 'All customer-facing AI outputs must include appropriate regulatory disclaimers.',
        status: 'DRAFT',
        version: 1,
        rulesCount: 0,
        scope: { departments: ['Customer Experience'], risk: ['HIGH', 'MEDIUM'] },
        lastUpdated: '3 days ago',
        createdBy: 'Legal Team',
        violations30d: 0,
    },
]

const statusConfig: Record<string, { icon: React.ComponentType<{ className?: string }>, style: string, label: string }> = {
    ACTIVE: { icon: CheckCircle2, style: 'text-emerald-400', label: 'Active' },
    DRAFT: { icon: FileEdit, style: 'text-amber-400', label: 'Draft' },
    SUSPENDED: { icon: Pause, style: 'text-red-400', label: 'Suspended' },
    ARCHIVED: { icon: XCircle, style: 'text-slate-500', label: 'Archived' },
}

export default function PolicyManager() {
    return (
        <div className="p-6 space-y-6 animate-fade-in">
            {/* Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold text-white">Policy Manager</h1>
                    <p className="text-sm text-slate-400 mt-1">Governance policy lifecycle — create, version, compile, and enforce</p>
                </div>
                <button className="btn-primary" id="create-policy-btn">
                    <Plus className="w-4 h-4" />
                    Create Policy
                </button>
            </div>

            {/* Policy Stats */}
            <div className="grid grid-cols-4 gap-4">
                {[
                    { label: 'Active Policies', value: '3', color: 'text-brand-400' },
                    { label: 'Total Rules', value: '6', color: 'text-blue-400' },
                    { label: 'Violations (30d)', value: '27', color: 'text-red-400' },
                    { label: 'Policy Coverage', value: '78%', color: 'text-amber-400' },
                ].map((stat) => (
                    <div key={stat.label} className="stat-card text-center">
                        <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">{stat.label}</p>
                        <p className={`text-2xl font-bold mt-2 ${stat.color}`}>{stat.value}</p>
                    </div>
                ))}
            </div>

            {/* Policy Cards */}
            <div className="space-y-3">
                {policies.map((pol, i) => {
                    const StatusIcon = statusConfig[pol.status]?.icon || CheckCircle2
                    const statusStyle = statusConfig[pol.status]?.style || 'text-slate-400'

                    return (
                        <div key={i} className="glass-card-hover p-5 cursor-pointer group animate-slide-up" style={{ animationDelay: `${i * 60}ms` }}>
                            <div className="flex items-start justify-between">
                                <div className="flex-1">
                                    <div className="flex items-center gap-3">
                                        <ScrollText className={`w-5 h-5 ${statusStyle} flex-shrink-0`} />
                                        <h3 className="text-base font-semibold text-white">{pol.name}</h3>
                                        <span className={`flex items-center gap-1 text-xs ${statusStyle}`}>
                                            <StatusIcon className="w-3.5 h-3.5" />
                                            {statusConfig[pol.status]?.label}
                                        </span>
                                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-500">
                                            v{pol.version}
                                        </span>
                                    </div>
                                    <p className="text-sm text-slate-400 mt-2 ml-8">{pol.description}</p>

                                    <div className="ml-8 mt-3 p-3 rounded-lg bg-slate-800/40 border border-slate-700/30">
                                        <p className="text-xs text-slate-500 uppercase tracking-wider mb-1">Natural Language Intent</p>
                                        <p className="text-sm text-slate-300 italic">"{pol.intent}"</p>
                                    </div>

                                    <div className="flex items-center gap-6 mt-3 ml-8 text-xs text-slate-500">
                                        <span>{pol.rulesCount} rules</span>
                                        <span>•</span>
                                        <span>Updated {pol.lastUpdated}</span>
                                        <span>•</span>
                                        <span>By {pol.createdBy}</span>
                                        {pol.violations30d > 0 && (
                                            <>
                                                <span>•</span>
                                                <span className="text-red-400">{pol.violations30d} violations (30d)</span>
                                            </>
                                        )}
                                    </div>

                                    {pol.scope.departments.length > 0 && (
                                        <div className="flex gap-1.5 mt-2 ml-8">
                                            {pol.scope.departments.map((d) => (
                                                <span key={d} className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/15">
                                                    {d}
                                                </span>
                                            ))}
                                        </div>
                                    )}
                                </div>
                                <ChevronRight className="w-4 h-4 text-slate-600 group-hover:text-slate-300 transition-colors flex-shrink-0" />
                            </div>
                        </div>
                    )
                })}
            </div>
        </div>
    )
}
