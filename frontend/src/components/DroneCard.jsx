import { Box, LinearProgress, Paper, Stack, Typography } from '@mui/material'
import { SimChip, StatusChip } from './common'

export default function DroneCard({ drone, selected, onClick, children }) {
  const battery = drone.battery_level ?? 0
  return (
    <Paper onClick={onClick} sx={{ p: 1.5, cursor: onClick ? 'pointer' : 'default',
      borderColor: selected ? 'primary.main' : 'divider' }}>
      <Stack direction="row" justifyContent="space-between" alignItems="center" spacing={1}>
        <Typography fontWeight={700}>{drone.name} <Typography component="span" variant="caption">{drone.drone_code}</Typography></Typography>
        <Stack direction="row" spacing={0.5}>{drone.simulated && <SimChip />}<StatusChip value={drone.status} /></Stack>
      </Stack>
      <Typography variant="body2" color="text.secondary">
        {drone.flight_state} · alt {drone.altitude?.toFixed(1)} m · hdg {drone.heading?.toFixed(0)}° · {drone.speed?.toFixed(1)} m/s
      </Typography>
      <Typography variant="body2" color="text.secondary">GPS {drone.latitude?.toFixed(6)}, {drone.longitude?.toFixed(6)}</Typography>
      <Box mt={1}>
        <Typography variant="caption">Battery {battery.toFixed(0)}%</Typography>
        <LinearProgress variant="determinate" value={battery} color={battery < 20 ? 'error' : battery < 40 ? 'warning' : 'success'} />
      </Box>
      {children}
    </Paper>
  )
}
