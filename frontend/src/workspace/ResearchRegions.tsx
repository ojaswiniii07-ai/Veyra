import { useEffect, useRef, useState } from 'react'
import { labeledPng, paintRegions, saveBlob } from './regionGeometry'
import type { RegionBox } from './regionGeometry'

type Props = { original: File | null; boxes: RegionBox[]; reportId: string; notices: string[] }

function LocalRegionImage({ original, boxes, reportId, notices }: Props & { original: File }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [rendered, setRendered] = useState<{ file: File; boxes: RegionBox[]; ok: boolean } | null>(
    null,
  )
  const [exportError, setExportError] = useState(false)
  const result = rendered?.file === original && rendered.boxes === boxes ? rendered : null
  useEffect(() => {
    const target = canvas.current
    if (!target) return
    let current = true
    async function draw(target: HTMLCanvasElement) {
      let bitmap: ImageBitmap | undefined
      try {
        // Match the server's EXIF-oriented native raster without loading an image URL.
        bitmap = await createImageBitmap(original, { imageOrientation: 'from-image' })
        if (!current) return
        paintRegions(target, bitmap, boxes)
        setRendered({ file: original, boxes, ok: true })
      } catch {
        if (current) setRendered({ file: original, boxes, ok: false })
      } finally {
        bitmap?.close()
      }
    }
    void draw(target)
    return () => {
      current = false
      target.width = target.height = 0 // release the local pixels, even when decode is still pending
    }
  }, [original, boxes])

  async function exportBoxes() {
    const target = canvas.current
    if (!result?.ok || !target || target.hidden) return
    try {
      const png = await labeledPng(target, notices)
      if (canvas.current === target && !target.hidden && target.isConnected)
        saveBlob(png, `veyra-research-estimates-${reportId}.png`)
    } catch {
      if (canvas.current === target) setExportError(true)
    }
  }
  const count = `${boxes.length} ${boxes.length === 1 ? 'region' : 'regions'}`
  return (
    <>
      <figure>
        <canvas
          ref={canvas}
          id="region-preview"
          hidden={!result?.ok}
          role="img"
          aria-label={`Submitted image with ${count} outlined by the model`}
          aria-describedby="region-status"
        />
        <figcaption id="region-status" aria-live="polite">
          {!result
            ? 'Preparing the submitted image on this device…'
            : result.ok
              ? boxes.length > 0
                ? `Amber outlines show ${count} where the model responded (weak saliency). These are rough estimates, not verified fracture locations.`
                : 'No fracture region was flagged for this result; showing the submitted image with no location marked.'
              : 'The submitted image could not be displayed on this device. No regions are shown.'}
        </figcaption>
      </figure>
      {result?.ok && (
        <button type="button" className="btn btn-outline" onClick={exportBoxes}>
          Download image with estimated boxes
        </button>
      )}
      {exportError && <p role="alert">Could not export the research illustration.</p>}
    </>
  )
}

export default function ResearchRegions(props: Props) {
  const { boxes, original } = props
  return (
    <section className="research-regions" aria-labelledby="regions-title">
      <h3 id="regions-title">Estimated regions on the submitted image</h3>
      {!original ? (
        <p id="region-status">
          {!boxes.length
            ? 'No usable region estimate was returned for this result. No location is marked.'
            : 'The original image is not available in a reopened report. Saved estimates are not drawn on a different image.'}
        </p>
      ) : (
        <LocalRegionImage {...props} original={original} />
      )}
    </section>
  )
}
