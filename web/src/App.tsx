import { LivePlayer } from './live/LivePlayer'

export default function App() {
  const camera = new URLSearchParams(location.search).get('camera') ?? 'marker'
  return (
    <main>
      <LivePlayer key={camera} camera={camera} />
    </main>
  )
}
