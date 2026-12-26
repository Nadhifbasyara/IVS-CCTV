import { useEffect, useState } from 'react'
import { connectBoxes } from './boxes'
import { PeopleCounter, type Count } from './count'
import { isSample } from './sync'

const REFRESH_MS = 1000

/** Jumlah orang tanpa membuka videonya. Undefined sebelum hitungan pertama, null jika tidak terhitung. */
export function useCameraCount(cameraId: number): Count | null | undefined {
  const [count, setCount] = useState<Count | null>()
  useEffect(() => {
    const people = new PeopleCounter()
    let sample = false
    const disconnect = connectBoxes(cameraId, ({ boxes, source }) => {
      sample = isSample(source)
      people.add(performance.now(), boxes.length)
    })
    const timer = setInterval(() => {
      const value = people.value(performance.now())
      setCount(value === null ? null : { people: value, sample })
    }, REFRESH_MS)
    return () => {
      disconnect()
      clearInterval(timer)
    }
  }, [cameraId])
  return count
}
