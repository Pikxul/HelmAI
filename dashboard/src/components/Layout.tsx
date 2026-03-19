import { Outlet, NavLink } from 'react-router-dom'
import {
    LayoutDashboard,
    Cpu,
    ScrollText,
    Shield,
    BarChart3,
    AlertTriangle,
    Settings,
    ChevronRight,
    Zap,
} from 'lucide-react'

const navigation = [
    { to: '/', icon: LayoutDashboard, label: 'Control Tower' },
    { to: '/registry', icon: Cpu, label: 'AI Registry' },
    { to: '/policies', icon: ScrollText, label: 'Policy Manager' },
    { to: '/enforcement', icon: Shield, label: 'Enforcement' },
    { to: '/risk', icon: BarChart3, label: 'Risk Analytics' },
    { to: '/incidents', icon: AlertTriangle, label: 'Incidents' },
]

export default function Layout() {
    return (
        <div className="flex h-screen overflow-hidden bg-slate-950">
            {/* Sidebar */}
            <aside className="w-64 flex-shrink-0 border-r border-slate-800/80 bg-slate-950/95 flex flex-col">
                {/* Logo */}
                <div className="p-5 border-b border-slate-800/50">
                    <div className="flex items-center gap-3">
                        <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-brand-400 to-brand-600 flex items-center justify-center shadow-lg shadow-brand-500/20">
                            <Zap className="w-5 h-5 text-white" />
                        </div>
                        <div>
                            <h1 className="text-lg font-bold text-white tracking-tight">HelmAI</h1>
                            <p className="text-[10px] font-medium text-slate-500 uppercase tracking-widest">Governance Platform</p>
                        </div>
                    </div>
                </div>

                {/* Navigation */}
                <nav className="flex-1 p-3 space-y-0.5 overflow-y-auto">
                    {navigation.map((item) => (
                        <NavLink
                            key={item.to}
                            to={item.to}
                            end={item.to === '/'}
                            className={({ isActive }) =>
                                `nav-link ${isActive ? 'nav-link-active' : ''}`
                            }
                        >
                            <item.icon className="w-4.5 h-4.5 flex-shrink-0" />
                            <span>{item.label}</span>
                            <ChevronRight className="w-3.5 h-3.5 ml-auto opacity-0 group-hover:opacity-50 transition-opacity" />
                        </NavLink>
                    ))}
                </nav>

                {/* Footer */}
                <div className="p-4 border-t border-slate-800/50">
                    <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-gradient-to-br from-slate-600 to-slate-700 flex items-center justify-center text-xs font-bold text-white">
                            HA
                        </div>
                        <div className="flex-1 min-w-0">
                            <p className="text-sm font-medium text-white truncate">Admin</p>
                            <p className="text-xs text-slate-500 truncate">SUPER_ADMIN</p>
                        </div>
                        <Settings className="w-4 h-4 text-slate-500 hover:text-slate-300 cursor-pointer transition-colors" />
                    </div>
                </div>
            </aside>

            {/* Main Content */}
            <main className="flex-1 overflow-y-auto">
                <Outlet />
            </main>
        </div>
    )
}
