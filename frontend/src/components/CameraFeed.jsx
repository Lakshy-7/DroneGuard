import { useEffect, useRef, useState } from 'react'
import { Box, Typography } from '@mui/material'
import api from '../services/api'

/** Shows real frames only. Without video it states why instead of showing a placeholder picture. */
export default function CameraFeed({ camera }) {
  if (camera.camera_type === 'webrtc') return <WhepPlayer url={camera.whep_url} />
  return <Mjpeg camera={camera} />
}

const Frame = ({ children }) => (
  <Box sx={{ aspectRatio: '16/9', bgcolor: '#050a16', display: 'flex', alignItems: 'center', justifyContent: 'center',
    borderRadius: 1, overflow: 'hidden', p: 0 }}>{children}</Box>
)
const Message = ({ text }) => <Typography color="text.secondary" variant="body2" textAlign="center" px={2}>{text}</Typography>

function Mjpeg({ camera }) {
  const [src, setSrc] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const online = camera.status === 'online'
  useEffect(() => {
    setSrc(null)
    if (!online) return undefined
    let cancelled = false
    api.post(`/cameras/${camera.id}/stream-ticket`).then(({ data }) => {
      if (!cancelled) setSrc(`/api/cameras/${camera.id}/stream?ticket=${data.ticket}`)
    }).catch(() => {})
    return () => { cancelled = true; setSrc(null) }
  }, [camera.id, online, attempt])
  return (
    <Frame>
      {online && src
        ? <img src={src} alt={camera.name} style={{ width: '100%', height: '100%', objectFit: 'contain' }}
            onError={() => setTimeout(() => setAttempt((a) => a + 1), 2000)} />
        : <Message text={`No video: ${camera.status}${camera.status_message ? ` — ${camera.status_message}` : ''}`} />}
    </Frame>
  )
}

/** WebRTC playback over the WHEP protocol (for example from a MediaMTX server). */
function WhepPlayer({ url }) {
  const video = useRef(null)
  const [state, setState] = useState('connecting')
  useEffect(() => {
    const pc = new RTCPeerConnection()
    pc.addTransceiver('video', { direction: 'recvonly' })
    pc.ontrack = (e) => { video.current.srcObject = e.streams[0] }
    pc.onconnectionstatechange = () => setState(pc.connectionState)
    ;(async () => {
      try {
        await pc.setLocalDescription(await pc.createOffer())
        await new Promise((resolve) => {
          if (pc.iceGatheringState === 'complete') resolve()
          else { pc.onicegatheringstatechange = () => pc.iceGatheringState === 'complete' && resolve(); setTimeout(resolve, 2000) }
        })
        const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/sdp' }, body: pc.localDescription.sdp })
        if (!res.ok) throw new Error(`server answered ${res.status}`)
        await pc.setRemoteDescription({ type: 'answer', sdp: await res.text() })
      } catch (e) { setState(`failed: ${e.message}`) }
    })()
    return () => pc.close()
  }, [url])
  return (
    <Box>
      <Frame><video ref={video} autoPlay muted playsInline style={{ width: '100%', height: '100%' }} /></Frame>
      <Typography variant="caption">WebRTC: {state}</Typography>
    </Box>
  )
}
