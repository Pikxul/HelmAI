import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import ControlTower from './pages/ControlTower'
import AIRegistry from './pages/AIRegistry'
import PolicyManager from './pages/PolicyManager'
import EnforcementExplorer from './pages/EnforcementExplorer'
import RiskAnalytics from './pages/RiskAnalytics'
import IncidentLog from './pages/IncidentLog'

export default function App() {
    return (
        <Routes>
            <Route path="/" element={<Layout />}>
                <Route index element={<ControlTower />} />
                <Route path="registry" element={<AIRegistry />} />
                <Route path="policies" element={<PolicyManager />} />
                <Route path="enforcement" element={<EnforcementExplorer />} />
                <Route path="risk" element={<RiskAnalytics />} />
                <Route path="incidents" element={<IncidentLog />} />
            </Route>
        </Routes>
    )
}
