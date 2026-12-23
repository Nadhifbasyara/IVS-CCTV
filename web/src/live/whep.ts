const MEDIAMTX_URL = 'http://localhost:8889'

export const whepUrl = (camera: string) => `${MEDIAMTX_URL}/${encodeURIComponent(camera)}/whep`

const ICE_GATHERING_LIMIT_MS = 1000

function iceGathered(pc: RTCPeerConnection): Promise<void> {
  if (pc.iceGatheringState === 'complete') return Promise.resolve()
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, ICE_GATHERING_LIMIT_MS)
    pc.addEventListener('icegatheringstatechange', () => {
      if (pc.iceGatheringState !== 'complete') return
      clearTimeout(timer)
      resolve()
    })
  })
}

/**
 * Membuka video live dari MediaMTX. Pemanggil bertugas menutup koneksinya.
 * Setelah `signal` dibatalkan, koneksi ditutup dan `video` tidak lagi diubah.
 */
export async function connectWhep(
  url: string,
  video: HTMLVideoElement,
  signal?: AbortSignal,
): Promise<RTCPeerConnection> {
  const pc = new RTCPeerConnection()
  try {
    pc.addTransceiver('video', { direction: 'recvonly' })
    pc.addEventListener('track', (event) => {
      if (signal?.aborted) return
      video.srcObject = event.streams[0] ?? new MediaStream([event.track])
    })
    await pc.setLocalDescription(await pc.createOffer())
    await iceGathered(pc)

    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/sdp' },
      body: pc.localDescription!.sdp,
      signal,
    })
    if (response.status !== 201) throw new Error('Video tidak bisa dibuka')
    await pc.setRemoteDescription({ type: 'answer', sdp: await response.text() })
    signal?.throwIfAborted()
    return pc
  } catch (error) {
    pc.close()
    throw error
  }
}
