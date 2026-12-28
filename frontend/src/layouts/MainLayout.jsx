import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { Alert, AppBar, Box, Chip, Drawer, IconButton, List, ListItemButton, ListItemIcon, ListItemText, Toolbar, Tooltip, Typography } from '@mui/material'
import DashboardIcon from '@mui/icons-material/Dashboard'
import VideocamIcon from '@mui/icons-material/Videocam'
import CenterFocusStrongIcon from '@mui/icons-material/CenterFocusStrong'
import FlightIcon from '@mui/icons-material/Flight'
import MapIcon from '@mui/icons-material/Map'
import NotificationsActiveIcon from '@mui/icons-material/NotificationsActive'
import AssignmentIcon from '@mui/icons-material/Assignment'
import BarChartIcon from '@mui/icons-material/BarChart'
import SettingsInputAntennaIcon from '@mui/icons-material/SettingsInputAntenna'
import GroupIcon from '@mui/icons-material/Group'
import SettingsIcon from '@mui/icons-material/Settings'
import HistoryIcon from '@mui/icons-material/History'
import ShieldIcon from '@mui/icons-material/Shield'
import MenuIcon from '@mui/icons-material/Menu'
import LogoutIcon from '@mui/icons-material/Logout'
import { useAuth } from '../store/auth'
import api from '../services/api'
import { connectLive, disconnectLive, useLive } from '../services/live'

export const NAV = [
  ['/', 'Overview', 'Dashboard'], ['/live', 'Live Cameras', 'Videocam'],
  ['/detections', 'AI Detection', 'CenterFocusStrong', ['ADMIN', 'OPERATOR']], ['/drones', 'Drones', 'Flight'],
  ['/map', 'Drone Map', 'Map'], ['/alerts', 'Alerts', 'NotificationsActive'], ['/incidents', 'Incidents', 'Assignment'],
  ['/analytics', 'Analytics & Reports', 'BarChart'], ['/cameras', 'Camera Management', 'SettingsInputAntenna', ['ADMIN']],
  ['/users', 'Users', 'Group', ['ADMIN']], ['/settings', 'Settings & Security', 'Settings'],
  ['/audit', 'Audit Logs', 'History', ['ADMIN']],
]
const ICONS = { Dashboard: DashboardIcon, Videocam: VideocamIcon, CenterFocusStrong: CenterFocusStrongIcon, Flight: FlightIcon, Map: MapIcon, NotificationsActive: NotificationsActiveIcon, Assignment: AssignmentIcon, BarChart: BarChartIcon, SettingsInputAntenna: SettingsInputAntennaIcon, Group: GroupIcon, Settings: SettingsIcon, History: HistoryIcon }
const WIDTH = 232

export default function MainLayout() {
  const { user, clear } = useAuth()
  const connected = useLive((s) => s.connected)
  const [open, setOpen] = useState(false)
  const location = useLocation()
  useEffect(() => { connectLive(); return disconnectLive }, [])
  useEffect(() => setOpen(false), [location.pathname])

  const logout = async () => {
    await api.post('/auth/logout').catch(() => {})
    clear()
  }

  const menu = (
    <Box>
      <Toolbar><ShieldIcon color="primary" /><Typography ml={1} fontWeight={800}>DroneGuard</Typography></Toolbar>
      <List dense>
        {NAV.filter((n) => !n[3] || n[3].includes(user.role)).map(([to, text, icon]) => {
          const Icon = ICONS[icon]
          return (
            <ListItemButton key={to} component={NavLink} to={to} end={to === '/'}
              sx={{ '&.active': { color: 'primary.main', bgcolor: 'action.selected' } }}>
              <ListItemIcon sx={{ color: 'inherit', minWidth: 36 }}><Icon fontSize="small" /></ListItemIcon>
              <ListItemText primary={text} />
            </ListItemButton>
          )
        })}
      </List>
    </Box>
  )

  return (
    <Box sx={{ display: 'flex' }}>
      <AppBar position="fixed" color="default" elevation={0} sx={{ width: { md: `calc(100% - ${WIDTH}px)` }, bgcolor: 'background.paper' }}>
        <Toolbar sx={{ gap: 1 }}>
          <IconButton sx={{ display: { md: 'none' } }} onClick={() => setOpen(true)} aria-label="menu"><MenuIcon /></IconButton>
          <Box flex={1} />
          <Chip size="small" color={connected ? 'success' : 'warning'} variant="outlined" label={connected ? 'Live updates' : 'Reconnecting…'} />
          <Typography variant="body2" sx={{ display: { xs: 'none', sm: 'block' } }}>{user.username} · {user.role}</Typography>
          <Tooltip title="Sign out"><IconButton onClick={logout} aria-label="sign out"><LogoutIcon /></IconButton></Tooltip>
        </Toolbar>
      </AppBar>
      <Drawer variant="temporary" open={open} onClose={() => setOpen(false)} sx={{ display: { md: 'none' }, '& .MuiDrawer-paper': { width: WIDTH } }}>{menu}</Drawer>
      <Drawer variant="permanent" sx={{ display: { xs: 'none', md: 'block' }, width: WIDTH, flexShrink: 0, '& .MuiDrawer-paper': { width: WIDTH } }}>{menu}</Drawer>
      <Box component="main" sx={{ flex: 1, minWidth: 0, p: { xs: 1.5, md: 3 } }}>
        <Toolbar />
        {user.must_change_password && (
          <Alert severity="warning" sx={{ mb: 2 }} action={<NavLink to="/settings" style={{ color: 'inherit' }}>Change now</NavLink>}>
            You are using a temporary or demo password. Change it before real use.
          </Alert>
        )}
        <Outlet />
      </Box>
    </Box>
  )
}
