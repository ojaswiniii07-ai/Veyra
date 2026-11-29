import type { Report } from '../api'

export type RegionBox = [number, number, number, number]

// The frozen predictor's relative_native_xyxy weak-saliency result is saved as
// {source: 'heatmap', box: [left, top, right, bottom]}. Do not guess another space,
// repair/clamp a box, or treat a historical detector/unspecified finding as one.
export function nativeHeatmapBoxes(p: Report['prediction']): RegionBox[] {
  if (p.decision !== 'fracture_suspected' || !Array.isArray(p.findings)) return []
  const boxes: RegionBox[] = []
  for (const f of p.findings) {
    if (f?.source !== 'heatmap' || !Array.isArray(f.box) || f.box.length !== 4) continue
    const [x0, y0, x1, y1] = f.box
    if ([x0, y0, x1, y1].every((v) => Number.isFinite(v) && v >= 0 && v <= 1) && x0 < x1 && y0 < y1)
      boxes.push([x0, y0, x1, y1])
  }
  return boxes
}

export function paintRegions(canvas: HTMLCanvasElement, pixels: ImageBitmap, boxes: RegionBox[]) {
  const { width, height } = pixels
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('Canvas unavailable')
  ctx.drawImage(pixels, 0, 0)
  ctx.beginPath()
  for (const [x0, y0, x1, y1] of boxes) {
    ctx.rect(x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height)
  }
  // The image and outlines share one native, EXIF-oriented pixel grid. CSS scales both.
  const line = Math.max(2, Math.round(Math.max(width, height) / 180))
  ctx.strokeStyle = '#172321'
  ctx.lineWidth = line * 1.6
  ctx.stroke()
  ctx.strokeStyle = '#f59e0b'
  ctx.lineWidth = line
  ctx.stroke()
}

export function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = name
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export async function labeledPng(preview: HTMLCanvasElement, notices: string[]) {
  // Export exactly the pixels/validated outlines visible in this view; put the
  // warnings above, never over, those pixels. No file re-selection or image fetch.
  const canvas = document.createElement('canvas')
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('Canvas unavailable')
  const lines = [...notices, 'Research estimates · not verified fracture locations']
  const size = Math.max(16, Math.ceil(preview.width / 55))
  const pad = Math.ceil(size / 2),
    step = size + pad,
    banner = lines.length * step + 2 * pad
  const font = `bold ${size}px sans-serif`
  ctx.font = font
  canvas.width = Math.max(
    preview.width,
    ...lines.map((s) => Math.ceil(ctx.measureText(s).width) + 2 * pad),
  )
  canvas.height = preview.height + banner
  ctx.fillStyle = '#102322'
  ctx.fillRect(0, 0, canvas.width, banner)
  ctx.fillStyle = '#fff'
  ctx.font = font
  ctx.textBaseline = 'top'
  lines.forEach((s, i) => ctx.fillText(s, pad, pad + i * step))
  ctx.drawImage(preview, Math.floor((canvas.width - preview.width) / 2), banner)
  const png = await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/png'))
  if (!png) throw new Error('PNG unavailable')
  return png
}
