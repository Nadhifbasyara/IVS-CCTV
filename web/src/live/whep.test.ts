import { afterEach, expect, test, vi } from 'vitest'
import { connectWhep } from './whep'

class FakePeer extends EventTarget {
  iceGatheringState = 'complete'
  localDescription = { sdp: 'offer' }
  closed = false
  addTransceiver() {
    return { receiver: {} }
  }
  async createOffer() {
    return {}
  }
  async setLocalDescription() {}
  async setRemoteDescription() {
    this.dispatchEvent(Object.assign(new Event('track'), { streams: ['stream'] }))
  }
  close() {
    this.closed = true
  }
}

const ticket = { whep_url: 'http://x', token: 't' }

afterEach(() => vi.unstubAllGlobals())

function setup(status = 201) {
  const peers: FakePeer[] = []
  vi.stubGlobal('RTCPeerConnection', class extends FakePeer {
    constructor() {
      super()
      peers.push(this)
    }
  })
  let respond = () => {}
  const waiting = new Promise<void>((resolve) => (respond = resolve))
  vi.stubGlobal('fetch', async () => {
    await waiting
    return new Response('answer', { status })
  })
  return { peers, respond, video: { srcObject: null } as unknown as HTMLVideoElement }
}

test('koneksi yang dibatalkan tidak menimpa video', async () => {
  const { peers, respond, video } = setup()
  const abort = new AbortController()
  const result = connectWhep(ticket, video, abort.signal)
  abort.abort()
  respond()
  await expect(result).rejects.toThrow()
  expect(video.srcObject).toBeNull()
  expect(peers[0].closed).toBe(true)
})

test('jawaban selain 201 ditolak dan koneksi ditutup', async () => {
  const { peers, respond, video } = setup(404)
  respond()
  await expect(connectWhep(ticket, video)).rejects.toThrow('Video tidak bisa dibuka')
  expect(peers[0].closed).toBe(true)
})

test('video tersambung', async () => {
  const { respond, video } = setup()
  respond()
  await connectWhep(ticket, video)
  expect(video.srcObject).toBe('stream')
})
