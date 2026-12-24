import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../..', import.meta.url))

export const compose = (args: string[], env: Record<string, string> = {}) =>
  execFileSync('docker', ['compose', ...args], { cwd: root, stdio: 'pipe', env: { ...process.env, ...env } })
