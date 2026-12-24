/** Meniru browser yang tidak memberikan nomor RTP pada tiap frame. */
export function hideRtpTimestamp() {
  const original = HTMLVideoElement.prototype.requestVideoFrameCallback
  HTMLVideoElement.prototype.requestVideoFrameCallback = function (callback) {
    return original.call(this, (now, metadata) => callback(now, { ...metadata, rtpTimestamp: undefined }))
  }
}
