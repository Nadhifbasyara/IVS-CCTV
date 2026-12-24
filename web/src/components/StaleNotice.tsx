const clock = new Intl.DateTimeFormat('id-ID', { hour: '2-digit', minute: '2-digit' })

export function StaleNotice({ since }: { since: Date }) {
  return (
    <p className="notice notice-error" role="status">
      Status kamera tidak bisa diperbarui sejak {clock.format(since)}
    </p>
  )
}
