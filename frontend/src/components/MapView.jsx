import { useEffect } from 'react'
import L from 'leaflet'
import { CircleMarker, MapContainer, Marker, Polyline, Popup, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import { Box } from '@mui/material'

const droneIcon = (heading) => L.divIcon({
  className: '',
  iconSize: [28, 28],
  iconAnchor: [14, 14],
  html: `<div style="transform:rotate(${Number(heading) || 0}deg);font-size:26px;line-height:28px;text-align:center;color:#e8b84a;text-shadow:0 0 4px #000">▲</div>`,
})

function Recenter({ center }) {
  const map = useMap()
  useEffect(() => { if (center) map.panTo(center) }, [center?.[0], center?.[1]]) // eslint-disable-line
  return null
}

function Clicks({ onClick }) {
  useMapEvents({ click: (e) => onClick?.(e.latlng) })
  return null
}

export default function MapView({ drones = [], cameras = [], trail = [], follow, onMapClick, height = 340 }) {
  const first = drones[0] || cameras.find((c) => c.location_lat != null)
  const center = first ? [first.latitude ?? first.location_lat, first.longitude ?? first.location_lng] : [32.571, 75.121]
  return (
    <Box sx={{ height, borderRadius: 2, overflow: 'hidden', '& .leaflet-container': { height: '100%' } }}>
      <MapContainer center={center} zoom={16}>
        <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {cameras.filter((c) => c.location_lat != null && c.location_lng != null).map((c) => (
          <CircleMarker key={c.id} center={[c.location_lat, c.location_lng]} radius={7}
            pathOptions={{ color: c.status === 'online' ? '#3ecf8e' : '#8aa0c8' }}>
            <Popup>{c.name}<br />Status: {c.status}</Popup>
          </CircleMarker>
        ))}
        {trail.length > 1 && <Polyline positions={trail} pathOptions={{ color: '#4f9cf9' }} />}
        {drones.map((d) => (
          <Marker key={d.id} position={[d.latitude, d.longitude]} icon={droneIcon(d.heading)}>
            <Popup>{d.name}{d.simulated ? ' (SIMULATED)' : ''}<br />{d.altitude?.toFixed(1)} m · {d.battery_level?.toFixed(0)}% · {d.status}</Popup>
          </Marker>
        ))}
        <Recenter center={follow} />
        <Clicks onClick={onMapClick} />
      </MapContainer>
    </Box>
  )
}
