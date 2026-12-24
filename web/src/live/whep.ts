const ICE_GATHERING_LIMIT_MS = 1000

// Video ditahan sebentar supaya kotak sempat tiba sebelum frame-nya tampil.
const VIDEO_BUFFER_MS = 400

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

/** Jawaban `POST /api/cameras/{id}/live`. Tiketnya berlaku 60 detik. */
export type LiveTicket = { whep_url: string; token: string }

/**
 * Membuka video live dari MediaMTX. Pemanggil bertugas menutup koneksinya.
 * Setelah `signal` dibatalkan, koneksi ditutup dan `video` tidak lagi diubah.
 */
export async function connectWhep(
  { whep_url: url, token }: LiveTicket,
  video: HTMLVideoElement,
  signal?: AbortSignal,
): Promise<RTCPeerConnection> {
  const pc = new RTCPeerConnection()
  try {
    const { receiver } = pc.addTransceiver('video', { direction: 'recvonly' })
    if ('jitterBufferTarget' in receiver) receiver.jitterBufferTarget = VIDEO_BUFFER_MS
    pc.addEventListener('track', (event) => {
      if (signal?.aborted) return
      video.srcObject = event.streams[0] ?? new MediaStream([event.track])
    })
    await pc.setLocalDescription(await pc.createOffer())
    await iceGathered(pc)

    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/sdp', Authorization: `Bearer ${token}` },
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
