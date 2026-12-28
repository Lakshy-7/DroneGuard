import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from '../store/auth'
import MainLayout, { NAV } from '../layouts/MainLayout'
import Login from '../pages/Login'
import Overview from '../pages/Overview'
import LiveCameras from '../pages/LiveCameras'
import Detections from '../pages/Detections'
import Drones from '../pages/Drones'
import DroneMap from '../pages/DroneMap'
import Alerts from '../pages/Alerts'
import Incidents from '../pages/Incidents'
import IncidentDetail from '../pages/IncidentDetail'
import Analytics from '../pages/Analytics'
import Cameras from '../pages/Cameras'
import Users from '../pages/Users'
import Settings from '../pages/Settings'
import AuditLogs from '../pages/AuditLogs'

const PAGES = { '/': Overview, '/live': LiveCameras, '/detections': Detections, '/drones': Drones, '/map': DroneMap,
  '/alerts': Alerts, '/incidents': Incidents, '/analytics': Analytics, '/cameras': Cameras, '/users': Users,
  '/settings': Settings, '/audit': AuditLogs }

export default function AppRoutes() {
  const user = useAuth((s) => s.user)
  if (!user) return <Routes><Route path="*" element={<Login />} /></Routes>
  return (
    <Routes>
      <Route element={<MainLayout />}>
        {NAV.filter((n) => !n[3] || n[3].includes(user.role)).map(([path]) => {
          const Page = PAGES[path]
          return <Route key={path} path={path} element={<Page />} />
        })}
        <Route path="/incidents/:id" element={<IncidentDetail />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
