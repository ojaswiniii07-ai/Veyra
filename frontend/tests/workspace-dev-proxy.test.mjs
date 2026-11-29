// node --test frontend/tests/workspace-dev-proxy.test.mjs — disposable loopback ports; no study data.
import assert from 'node:assert/strict'
import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { createServer as httpServer, request } from 'node:http'
import { Socket } from 'node:net'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { createServer as viteServer } from 'vite'

const frontend = fileURLToPath(new URL('../', import.meta.url))
const doc = { headers: { Accept: 'text/html', 'Sec-Fetch-Mode': 'navigate' } }
// Unlike fetch(), an HTTP client can send the browser's real navigation headers without rewriting them.
function get(url, { headers, method = 'GET', body } = {}) {
  return new Promise((resolve, reject) => {
    const req = request(url, { method, headers, signal: AbortSignal.timeout(4000) }, (response) => {
      const chunks = []
      response.on('data', (chunk) => chunks.push(chunk))
      response.on('error', reject)
      response.on('end', () =>
        resolve(
          new Response(Buffer.concat(chunks), {
            status: response.statusCode,
            headers: response.headers,
          }),
        ),
      )
    })
    req.on('error', reject).end(body)
  })
}

test('workspace dev entry and API transport', { timeout: 20000 }, async (t) => {
  // Never use a shell override, the developer's .env files, or their running API in this test.
  for (const key of ['VEYRA_DEV_API_PORT', 'VEYRA_DEV_ENTRY']) {
    const old = process.env[key]
    delete process.env[key]
    t.after(() => {
      if (old !== undefined) process.env[key] = old
    })
  }
  const tmp = await mkdtemp(join(tmpdir(), 'veyra-dev-proxy-'))
  t.after(() => rm(tmp, { recursive: true, force: true }))
  const requests = []
  const api = httpServer((req, res) => {
    requests.push({
      method: req.method,
      path: req.url,
      host: req.headers.host,
      origin: req.headers.origin,
    })
    const [status, body] =
      req.url === '/api/v1/session'
        ? [200, { mode: 'local' }]
        : req.url === '/api/v1/analyze/history'
          ? [200, []]
          : req.url === '/api/v1/analyze'
            ? [503, { detail: 'Fixture model unavailable' }]
            : [401, { detail: 'Fixture access denied' }]
    res.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' })
    res.end(JSON.stringify(body))
  })
  await new Promise((resolve) => api.listen(0, '127.0.0.1', resolve))
  const stopAPI = () =>
    new Promise((resolve, reject) => {
      if (!api.listening) return resolve()
      api.close((error) => (error ? reject(error) : resolve()))
      api.closeAllConnections()
    })
  t.after(stopAPI)
  const port = api.address().port

  async function withVite(entry, run) {
    await writeFile(
      join(tmp, '.env.test.local'),
      `VEYRA_DEV_API_PORT=${port}\nVEYRA_DEV_ENTRY=${entry}\n`,
    )
    const vite = await viteServer({
      root: frontend,
      configFile: join(frontend, 'vite.config.ts'),
      mode: 'test',
      envDir: tmp,
      cacheDir: join(tmp, `cache-${entry}`),
      logLevel: 'silent',
      server: { host: '127.0.0.1', port: 0, strictPort: true, hmr: false },
      optimizeDeps: { noDiscovery: true, include: [] },
    })
    try {
      await vite.listen()
      await run(`http://127.0.0.1:${vite.httpServer.address().port}`)
    } finally {
      await vite.close()
    }
  }

  await t.test(
    'a permitted Vite keeps HMR, the configured port and real upstream statuses',
    async () => {
      await withVite('auto', async (origin) => {
        const page = await get(`${origin}/clinical`, doc)
        assert.equal(page.status, 200)
        assert.match(await page.text(), /\/@vite\/client/)
        const session = await get(`${origin}/api/v1/session`, { headers: { Origin: origin } })
        assert.equal(session.status, 200)
        assert.deepEqual(await session.json(), { mode: 'local' })
        assert.deepEqual(requests.at(-1), {
          method: 'GET',
          path: '/api/v1/session',
          host: new URL(origin).host,
          origin,
        })
        assert.deepEqual(await (await get(`${origin}/api/v1/analyze/history`)).json(), [])
        assert.equal((await get(`${origin}/api/v1/private`)).status, 401)
        const upload = await get(`${origin}/api/v1/analyze`, {
          method: 'POST',
          body: 'disposable-fixture',
        })
        assert.equal(upload.status, 503)
        assert.deepEqual(await upload.json(), { detail: 'Fixture model unavailable' })
        assert.equal(requests.filter((req) => req.method === 'POST').length, 1)
      })
    },
  )

  await t.test(
    'integrated mode navigates known documents only; no queries, fetches or POST redirects',
    async () => {
      await withVite('integrated', async (origin) => {
        const page = await get(`${origin}/clinical?fixture=not-forwarded`, doc)
        assert.equal(page.status, 302)
        assert.equal(page.headers.get('Location'), `http://127.0.0.1:${port}/clinical`)
        assert.equal(page.headers.get('Cache-Control'), 'no-store')
        assert.equal(page.headers.get('Referrer-Policy'), 'no-referrer')
        const fetchPage = await get(`${origin}/clinical`, {
          headers: { Accept: 'text/html', 'Sec-Fetch-Mode': 'same-origin' },
        })
        assert.notEqual(fetchPage.status, 302)
        assert.notEqual((await get(`${origin}/clinical`, { ...doc, method: 'POST' })).status, 302)
        assert.equal((await get(`${origin}/api/v1/session`, doc)).status, 200)
        assert.equal(
          (await get(`${origin}/api/v1/analyze`, { ...doc, method: 'POST' })).status,
          503,
        )
      })
    },
  )

  await t.test(
    'an actual proxy connect EPERM switches only document navigation on first visit',
    async (t) => {
      const connect = Socket.prototype.connect
      let denials = 0
      // Reproduce the restricted process without needing host privileges or changing any OS policy.
      // Only the socket to this test's own backend is affected; requests to the Vite listener are real.
      t.mock.method(Socket.prototype, 'connect', function (...args) {
        const options = Array.isArray(args[0]) ? args[0][0] : args[0]
        if (options?.host === '127.0.0.1' && Number(options.port) === port) {
          denials++
          this.connecting = true // HTTP must await connect rather than writing to an uninitialized socket.
          queueMicrotask(() =>
            this.destroy(
              Object.assign(new Error('fixture'), { syscall: 'connect', code: 'EPERM' }),
            ),
          )
          return this
        }
        return Reflect.apply(connect, this, args)
      })
      const before = requests.length
      await withVite('auto', async (origin) => {
        const page = await get(`${origin}/clinical`, doc)
        assert.equal(page.status, 302)
        assert.equal(page.headers.get('Location'), `http://127.0.0.1:${port}/clinical`)
        assert.equal((await get(`${origin}/`, doc)).status, 302)
        assert.equal(denials, 1) // one port, one permission check, never a retry loop
        const session = await get(`${origin}/api/v1/session`, doc)
        assert.equal(session.status, 502)
        assert.match((await session.json()).detail, /not permitted to connect/)
        assert.equal(requests.length, before) // no alternate relay or fabricated session
      })
    },
  )

  await t.test(
    'a stopped API remains a genuine, actionable 502; uploads are never retried',
    async () => {
      await stopAPI()
      await withVite('auto', async (origin) => {
        assert.equal((await get(`${origin}/clinical`, doc)).status, 200) // refusal is not a sandbox denial
        const read = await get(`${origin}/api/v1/analyze/history`)
        assert.equal(read.status, 502)
        assert.equal(read.headers.get('Cache-Control'), 'no-store')
        assert.match((await read.json()).detail, new RegExp(`PORT=${port} ./bin/veyra-local`))
        const write = await get(`${origin}/api/v1/analyze`, { method: 'POST' })
        assert.equal(write.status, 502)
        assert.match((await write.json()).detail, /Check recent reports before submitting again/)
      })
    },
  )
})
