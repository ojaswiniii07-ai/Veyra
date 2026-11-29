import { connect } from 'node:net'
import { fileURLToPath } from 'node:url'
import { loadEnv } from 'vite'
import type { Plugin, ProxyOptions, ViteDevServer } from 'vite'

const frontend = fileURLToPath(new URL('.', import.meta.url))
const documents = new Set([
  '/',
  '/clinical',
  '/patient',
  '/academy',
  '/signin',
  '/about',
  '/ui',
  '/ui/',
  '/ui/checkpoint-example/',
])

const deniedConnect = (err: NodeJS.ErrnoException) =>
  err.syscall === 'connect' && (err.code === 'EPERM' || err.code === 'EACCES')

// Probe only the configured loopback socket, once per server. No HTTP, identity, data or port scan.
// A missing/slow API is not a permissions failure: leave Vite running with its usual retry path.
function connectDenied(port: number): Promise<boolean> {
  return new Promise((resolve) => {
    const socket = connect({ host: '127.0.0.1', port })
    const done = (denied: boolean) => {
      socket.destroy()
      resolve(denied)
    }
    socket.once('connect', () => done(false))
    socket.once('error', (err) => done(deniedConnect(err)))
    socket.setTimeout(500, () => done(false))
  })
}

export function workspaceDevProxy(): Plugin {
  let port: number
  let apiOrigin: string
  let entry: string
  let permissionDenied = false

  // In integrated mode Vite is only a local bookmark for the documented single-origin app.
  // Navigate a document; never relay a denied socket via a second process, redirect a fetch/upload,
  // copy credentials, append a caller-supplied query, or weaken any FastAPI origin/access checks.
  const installEntry = ({ middlewares }: Pick<ViteDevServer, 'middlewares'>) => {
    if (entry === 'vite') return
    let checked: Promise<boolean> | undefined
    middlewares.use(async (req, res, next) => {
      const path = req.url?.split('?', 1)[0] ?? ''
      if (
        !['HEAD', 'GET'].includes(req.method ?? '') ||
        !req.headers.accept?.includes('text/html') ||
        (req.headers['sec-fetch-mode'] && req.headers['sec-fetch-mode'] !== 'navigate') ||
        (req.headers['sec-fetch-dest'] && req.headers['sec-fetch-dest'] !== 'document') ||
        !/^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/i.test(req.headers.host ?? '') ||
        !documents.has(path)
      )
        return next()
      if (entry === 'auto' && !permissionDenied && !(await (checked ??= connectDenied(port))))
        return next()
      res
        .writeHead(302, {
          Location: `${apiOrigin}${path}`,
          'Cache-Control': 'no-store',
          'Referrer-Policy': 'no-referrer',
        })
        .end()
    })
  }

  return {
    name: 'veyra-workspace-proxy',
    apply: 'serve',
    config(config, { mode }) {
      // Frontend-only .env files, never the repository/backend .env or browser-exposed VITE_*.
      const env = loadEnv(mode, typeof config.envDir === 'string' ? config.envDir : frontend, [
        'VEYRA_DEV_API_PORT',
        'VEYRA_DEV_ENTRY',
      ])
      const raw = env.VEYRA_DEV_API_PORT ?? '8000'
      port = Number(raw)
      if (!/^\d{1,5}$/.test(raw) || port < 1 || port > 65535)
        throw new Error('VEYRA_DEV_API_PORT must be a loopback TCP port (1–65535).')
      entry = env.VEYRA_DEV_ENTRY ?? 'auto'
      if (!['auto', 'vite', 'integrated'].includes(entry))
        throw new Error('VEYRA_DEV_ENTRY must be auto (default), vite, or integrated.')
      apiOrigin = `http://127.0.0.1:${port}`

      const upstream: ProxyOptions = {
        target: apiOrigin,
        changeOrigin: false, // Keep the browser's Host/Origin for FastAPI's own checks.
        configure(proxy) {
          proxy.on('error', (err: NodeJS.ErrnoException, req, res) => {
            if (!('writeHead' in res) || res.headersSent || res.writableEnded || res.destroyed)
              return
            const denied = deniedConnect(err)
            if (denied) permissionDenied = true
            const detail =
              req.method === 'POST'
                ? 'The workspace connection was interrupted. Check recent reports before submitting again.'
                : denied
                  ? `This development server is not permitted to connect to the API. Open the integrated workspace at ${apiOrigin}/clinical.`
                  : `Could not reach the workspace API on port ${port}. Start PORT=${port} ./bin/veyra-local or set VEYRA_DEV_API_PORT to the running API port.`
            // Keep the genuine gateway error; successful and rejected backend responses are untouched.
            res.writeHead(502, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' })
            res.end(JSON.stringify({ detail }))
          })
        },
      }
      const proxy = Object.fromEntries(
        ['/api/', '/ui/', '/openapi.json', '/docs', '/redoc'].map((path) => [path, upstream]),
      )
      return { server: { proxy }, preview: { proxy } }
    },
    configureServer: installEntry,
    configurePreviewServer: installEntry,
  }
}
