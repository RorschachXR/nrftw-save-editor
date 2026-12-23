import fs from 'node:fs'
import http from 'node:http'
import os from 'node:os'
import path from 'node:path'
import type { IncomingMessage, ServerResponse } from 'node:http'
import type { Plugin } from 'vite'

const LIVE_BRIDGE_PORT = Number(process.env.NRFTW_LIVE_PORT || 5174)

function proxyToLiveBridge(req: IncomingMessage, res: ServerResponse, subPath: string, body: Buffer | null) {
  let settled = false
  const finishJson = (status: number, payload: unknown) => {
    if (settled || res.writableEnded || res.headersSent) return
    settled = true
    sendJson(res, status, payload)
  }

  const options: http.RequestOptions = {
    hostname: '127.0.0.1',
    port: LIVE_BRIDGE_PORT,
    path: subPath,
    method: req.method ?? 'GET',
    timeout: 6500,
    headers: {
      'Accept': 'application/json',
      ...(body ? { 'Content-Type': 'application/json; charset=utf-8', 'Content-Length': String(body.byteLength) } : {}),
    },
  }

  const proxyReq = http.request(options, (proxyRes) => {
    const chunks: Buffer[] = []
    proxyRes.on('data', (c: Buffer) => chunks.push(c))
    proxyRes.on('end', () => {
      if (settled || res.writableEnded || res.headersSent) return
      settled = true
      const payload = Buffer.concat(chunks)
      res.statusCode = proxyRes.statusCode ?? 200
      res.setHeader('Content-Type', 'application/json; charset=utf-8')
      res.setHeader('Cache-Control', 'no-store')
      res.end(payload)
    })
  })

  proxyReq.on('timeout', () => {
    proxyReq.destroy()
    if (subPath.startsWith('/status')) {
      finishJson(200, { connected: false, ok: false, canGiveItem: false, reason: 'bridge_timeout' })
    } else {
      finishJson(504, { ok: false, message: '游戏桥接插件响应超时' })
    }
  })

  proxyReq.on('error', () => {
    if (subPath.startsWith('/status')) {
      finishJson(200, { connected: false, ok: false, canGiveItem: false, reason: 'bridge_offline' })
    } else {
      finishJson(503, { ok: false, message: '未连接到游戏桥接插件（NRFTWLiveBridge）' })
    }
  })

  if (body) proxyReq.write(body)
  proxyReq.end()
}

export interface LocalSaveEntry {
  id: string
  fileName: string
  relativePath: string
  fullPath: string
  folder: string
  kind: 'character' | 'realm' | 'other'
  steamId: string | null
  isBackup: boolean
  size: number
  mtimeMs: number
}

function getDefaultSaveDir(): string {
  if (process.env.NRFTW_SAVE_DIR) {
    return path.resolve(process.env.NRFTW_SAVE_DIR)
  }
  const home = os.homedir()
  if (process.platform === 'win32') {
    return path.join(home, 'AppData', 'LocalLow', 'Moon Studios', 'NoRestForTheWicked', 'DataStore')
  }
  return path.join(home, '.local', 'share', 'NoRestForTheWicked', 'DataStore')
}

function resolveBaseDir(customDir: string | null): string {
  if (customDir && customDir.trim()) {
    return path.resolve(customDir.trim())
  }
  return getDefaultSaveDir()
}

function isInsideDir(baseDir: string, targetPath: string): boolean {
  const rel = path.relative(baseDir, targetPath)
  return rel !== '' && !rel.startsWith('..') && !path.isAbsolute(rel)
}

function classifySave(fileName: string): {
  kind: 'character' | 'realm' | 'other'
  steamId: string | null
  isBackup: boolean
} {
  const isBackup = /\.cerimal\.bak\d*$/i.test(fileName) || /\.editor-bak-/i.test(fileName)
  const charMatch = /^(\d+)_Character_/i.exec(fileName)
  if (charMatch) {
    return { kind: 'character', steamId: charMatch[1], isBackup }
  }
  const realmMatch = /^(\d+)_Realm_/i.exec(fileName)
  if (realmMatch) {
    return { kind: 'realm', steamId: realmMatch[1], isBackup }
  }
  if (/character/i.test(fileName)) {
    return { kind: 'character', steamId: null, isBackup }
  }
  if (/realm/i.test(fileName)) {
    return { kind: 'realm', steamId: null, isBackup }
  }
  return { kind: 'other', steamId: null, isBackup }
}

function scanSaves(baseDir: string, includeBackups: boolean): LocalSaveEntry[] {
  const results: LocalSaveEntry[] = []
  if (!fs.existsSync(baseDir)) return results

  function walk(dir: string, depth: number) {
    if (depth > 3) return
    let entries: fs.Dirent[]
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true })
    } catch {
      return
    }
    for (const entry of entries) {
      const fullPath = path.join(dir, entry.name)
      if (entry.isDirectory()) {
        // Skip our own backup folder unless backups requested
        if (entry.name === 'editor-backups' && !includeBackups) continue
        walk(fullPath, depth + 1)
        continue
      }
      if (!entry.isFile()) continue
      const isCerimal = /\.cerimal$/i.test(entry.name)
      const isBak = /\.cerimal\.bak\d*$/i.test(entry.name) || /\.cerimal\.editor-bak-/i.test(entry.name)
      if (!isCerimal && !(includeBackups && isBak)) continue

      let stat: fs.Stats
      try {
        stat = fs.statSync(fullPath)
      } catch {
        continue
      }

      const relativePath = path.relative(baseDir, fullPath).replaceAll('\\', '/')
      const folder = path.dirname(relativePath) === '.' ? '' : path.dirname(relativePath)
      const { kind, steamId, isBackup } = classifySave(entry.name)
      results.push({
        id: `${baseDir}:${relativePath}`,
        fileName: entry.name,
        relativePath,
        fullPath,
        folder,
        kind,
        steamId,
        isBackup,
        size: stat.size,
        mtimeMs: stat.mtimeMs,
      })
    }
  }

  walk(baseDir, 0)
  results.sort((a, b) => {
    if (a.isBackup !== b.isBackup) return a.isBackup ? 1 : -1
    if (b.mtimeMs !== a.mtimeMs) return b.mtimeMs - a.mtimeMs
    return a.fileName.localeCompare(b.fileName)
  })
  return results
}

function formatTimestamp(): string {
  const d = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`
}

function sendJson(res: ServerResponse, status: number, payload: unknown) {
  if (res.writableEnded || res.headersSent) return
  const body = JSON.stringify(payload)
  res.statusCode = status
  res.setHeader('Content-Type', 'application/json; charset=utf-8')
  res.setHeader('Cache-Control', 'no-store')
  res.end(body)
}

function readRequestBody(req: IncomingMessage): Promise<Buffer> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = []
    req.on('data', (chunk: Buffer) => chunks.push(chunk))
    req.on('end', () => resolve(Buffer.concat(chunks)))
    req.on('error', reject)
  })
}

function createMiddleware() {
  return async (req: IncomingMessage, res: ServerResponse, next: () => void) => {
    const rawUrl = req.url ?? ''
    if (rawUrl.startsWith('/api/live/')) {
      const subPath = rawUrl.slice('/api/live'.length) || '/status'
      const body = req.method === 'POST' ? await readRequestBody(req) : null
      proxyToLiveBridge(req, res, subPath, body)
      return
    }
    if (!rawUrl.startsWith('/api/local-saves')) {
      next()
      return
    }

    const url = new URL(rawUrl, 'http://127.0.0.1')
    const pathname = url.pathname

    try {
      if (pathname === '/api/local-saves' && req.method === 'GET') {
        const customDir = url.searchParams.get('dir')
        const includeBackups = url.searchParams.get('includeBackups') === '1'
        const baseDir = resolveBaseDir(customDir)
        const exists = fs.existsSync(baseDir)
        const saves = exists ? scanSaves(baseDir, includeBackups) : []
        sendJson(res, 200, {
          available: true,
          baseDir,
          defaultDir: getDefaultSaveDir(),
          exists,
          saves,
        })
        return
      }

      if (pathname === '/api/local-saves/read' && req.method === 'GET') {
        const customDir = url.searchParams.get('dir')
        const relPath = url.searchParams.get('path') ?? ''
        const baseDir = resolveBaseDir(customDir)
        const targetPath = path.resolve(baseDir, relPath)
        if (!relPath || !isInsideDir(baseDir, targetPath)) {
          sendJson(res, 400, { error: 'Invalid save path' })
          return
        }
        if (!fs.existsSync(targetPath) || !fs.statSync(targetPath).isFile()) {
          sendJson(res, 404, { error: 'Save file not found' })
          return
        }
        const buf = fs.readFileSync(targetPath)
        res.statusCode = 200
        res.setHeader('Content-Type', 'application/octet-stream')
        res.setHeader('Cache-Control', 'no-store')
        res.setHeader('Content-Length', String(buf.byteLength))
        res.end(buf)
        return
      }

      if (pathname === '/api/local-saves/write' && req.method === 'POST') {
        const customDir = url.searchParams.get('dir')
        const relPath = url.searchParams.get('path') ?? ''
        const baseDir = resolveBaseDir(customDir)
        const targetPath = path.resolve(baseDir, relPath)
        if (!relPath || !isInsideDir(baseDir, targetPath)) {
          sendJson(res, 400, { error: 'Invalid save path' })
          return
        }
        if (!/\.cerimal$/i.test(targetPath)) {
          sendJson(res, 400, { error: 'Only .cerimal files can be overwritten' })
          return
        }
        if (!fs.existsSync(targetPath) || !fs.statSync(targetPath).isFile()) {
          sendJson(res, 404, { error: 'Target save file does not exist' })
          return
        }

        const data = await readRequestBody(req)
        if (data.byteLength < 16) {
          sendJson(res, 400, { error: 'Payload too small to be a valid .cerimal save' })
          return
        }

        // Create timestamped backup inside editor-backups/ beside the save file
        const saveDir = path.dirname(targetPath)
        const backupDir = path.join(saveDir, 'editor-backups')
        fs.mkdirSync(backupDir, { recursive: true })
        const backupName = `${path.basename(targetPath)}.editor-bak-${formatTimestamp()}`
        const backupPath = path.join(backupDir, backupName)
        fs.copyFileSync(targetPath, backupPath)

        // Atomic write via temp file
        const tmpPath = `${targetPath}.tmp-${process.pid}-${Date.now()}`
        fs.writeFileSync(tmpPath, data)
        fs.renameSync(tmpPath, targetPath)

        sendJson(res, 200, {
          ok: true,
          backupName,
          backupPath,
          savedPath: targetPath,
          size: data.byteLength,
        })
        return
      }

      sendJson(res, 404, { error: 'Not found' })
    } catch (err) {
      sendJson(res, 500, {
        error: err instanceof Error ? err.message : String(err),
      })
    }
  }
}

export function localSavesPlugin(): Plugin {
  const middleware = createMiddleware()
  return {
    name: 'nrftw-local-saves',
    configureServer(server) {
      server.middlewares.use(middleware)
    },
    configurePreviewServer(server) {
      server.middlewares.use(middleware)
    },
  }
}
