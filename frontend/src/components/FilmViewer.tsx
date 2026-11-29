import { useRef, useState } from 'react'
import { Layers, ScanLine } from 'lucide-react'
import wrist from '../assets/plates/wrist-ap.webp'
import elbow from '../assets/plates/elbow-ap.webp'
import ankle from '../assets/plates/ankle-mortise.webp'
import hip from '../assets/plates/hip-lateral.webp'
import knee from '../assets/plates/knee-lateral.webp'
import shoulder from '../assets/plates/shoulder-ap.webp'
import wristEdge from '../assets/plate-edges/wrist-ap.webp'
import elbowEdge from '../assets/plate-edges/elbow-ap.webp'
import ankleEdge from '../assets/plate-edges/ankle-mortise.webp'
import hipEdge from '../assets/plate-edges/hip-lateral.webp'
import kneeEdge from '../assets/plate-edges/knee-lateral.webp'
import shoulderEdge from '../assets/plate-edges/shoulder-ap.webp'
const plates = [
  {
    name: 'Wrist',
    img: wrist,
    edge: wristEdge,
    region: 'Upper limb',
    note: 'The radius and ulna meet the small carpal bones at the wrist.',
  },
  {
    name: 'Elbow',
    img: elbow,
    edge: elbowEdge,
    region: 'Upper limb',
    note: 'The humerus meets the radius and ulna at the elbow joint.',
  },
  {
    name: 'Ankle',
    img: ankle,
    edge: ankleEdge,
    region: 'Lower limb',
    note: 'The lower ends of the tibia and fibula sit on either side of the talus.',
  },
  {
    name: 'Hip',
    img: hip,
    edge: hipEdge,
    region: 'Pelvis',
    note: 'The rounded head of the femur fits inside the socket of the pelvis.',
  },
  {
    name: 'Knee',
    img: knee,
    edge: kneeEdge,
    region: 'Lower limb',
    note: 'The femur, tibia and kneecap meet at the knee.',
  },
  {
    name: 'Shoulder',
    img: shoulder,
    edge: shoulderEdge,
    region: 'Upper limb',
    note: 'The upper end of the humerus meets a shallow socket in the shoulder blade.',
  },
]
export default function FilmViewer({ extended = false }: { extended?: boolean }) {
  const [edge, setEdge] = useState(false)
  const [index, setIndex] = useState(0),
    root = useRef<HTMLElement>(null),
    plate = plates[index],
    number = String(index + 1).padStart(2, '0')
  const select = (i: number) => {
    setIndex(i)
    root.current?.dispatchEvent(new Event('veyra:plate', { bubbles: true }))
  }
  return (
    <figure className="film" ref={root} aria-label="Interactive teaching film viewer">
      <div className="film-top">
        <span>
          <i className="lamp" /> Teaching film viewer
        </span>
        <button
          type="button"
          className="film-mode"
          aria-pressed={edge}
          title="Toggle an illustrative edge rendering, not a finding"
          onClick={() => {
            setEdge(!edge)
            root.current?.dispatchEvent(new Event('veyra:plate', { bubbles: true }))
          }}
        >
          <Layers size={14} aria-hidden="true" /> Edge view
        </button>
      </div>
      <div className="film-plot">
        <div className="plot-grid" aria-hidden="true" />
        <div className="film-ruler" aria-hidden="true" />
        <span className="register r1" aria-hidden="true" />
        <span className="register r2" aria-hidden="true" />
        <img
          src={edge ? plate.edge : plate.img}
          width="582"
          height="780"
          fetchPriority={extended ? 'auto' : 'high'}
          alt={`${plate.name} ${edge ? 'edge rendering of teaching illustration' : 'teaching illustration'}`}
          className={'film-image plate-' + index + (edge ? ' is-edge' : '')}
        />
        <div className="film-sweep" aria-hidden="true" />
        <span className="plot-label" aria-hidden="true">
          FIG. {number}
        </span>
        <span className="plot-cross" aria-hidden="true">
          +
        </span>
      </div>
      <figcaption>
        <div className="film-caption">
          <div aria-live="polite" aria-atomic="true">
            <span className="micro">{plate.region} / anatomy</span>
            <strong>
              {plate.name}
              {edge && <small className="edge-tag">Edge rendering</small>}
            </strong>
          </div>
          <span className="illustration">
            <ScanLine size={15} aria-hidden="true" /> Illustration only
          </span>
        </div>
        <div className="film-controls" role="group" aria-label="Select teaching plate">
          {plates.slice(0, extended ? 6 : 3).map((p, i) => (
            <button type="button" key={p.name} aria-pressed={i === index} onClick={() => select(i)}>
              <span aria-hidden="true">0{i + 1}</span> {p.name}
            </button>
          ))}
        </div>
        {extended && (
          <p className="film-note">
            {plate.note} This teaching plate is not a patient scan or model finding.
          </p>
        )}
      </figcaption>
    </figure>
  )
}
