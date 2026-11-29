import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Search, ArrowRight } from 'lucide-react'
import { PageHead, Kicker } from '../components/Instrument'
import FilmViewer from '../components/FilmViewer'
import WorkspaceCatalog from '../workspace/WorkspaceCatalog'
const tabs = [
  ['cases', 'Case library'],
  ['library', 'Condition library'],
  ['research', 'References'],
  ['quiz', 'Knowledge quiz'],
]
const conditions = [
  [
    'Distal radius fracture',
    'Wrist',
    'A break near the wrist end of the radius, one of the two forearm bones.',
  ],
  [
    'Femoral neck fracture',
    'Hip',
    'A break in the narrow part of the thigh bone just below its rounded head.',
  ],
  ['Tibial shaft fracture', 'Lower leg', 'A break along the long middle portion of the shin bone.'],
  [
    'Clavicle fracture',
    'Shoulder',
    'A break in the collarbone, which connects the breastbone and shoulder blade.',
  ],
  [
    'Ankle fracture',
    'Ankle',
    'A break involving one or more of the bones that form the ankle joint.',
  ],
  [
    'Humerus fracture',
    'Upper arm',
    'A break in the upper arm bone, between the shoulder and the elbow.',
  ],
]
const questions = [
  {
    q: 'Which two forearm bones meet the wrist?',
    opts: ['Radius and ulna', 'Femur and tibia', 'Clavicle and scapula'],
    answer: 0,
    why: 'The radius and ulna are the two bones of the forearm.',
  },
  {
    q: 'In a radiology report, what is the impression?',
    opts: [
      'The image file format',
      'A summary of the main observations',
      'A list of patient identifiers',
    ],
    answer: 1,
    why: 'The impression summarizes what the radiologist thinks the findings may mean.',
  },
  {
    q: 'What does a negative research-model flag establish?',
    opts: [
      'No follow-up is ever needed',
      'An injury is ruled out',
      'Only that the model did not flag the image',
    ],
    answer: 2,
    why: 'A research model can miss injuries. It cannot replace clinical interpretation.',
  },
]
function Quiz() {
  const [step, setStep] = useState(0),
    [picked, pick] = useState<number | null>(null),
    [checked, check] = useState(false),
    [score, setScore] = useState(0)
  const q = questions[step]
  function reset() {
    setStep(0)
    pick(null)
    check(false)
    setScore(0)
  }
  return (
    <section className="sheet quiz">
      <Kicker index="04">Self check · not saved</Kicker>
      {q ? (
        <>
          <p className="subtle">
            Question {step + 1} of {questions.length}
          </p>
          <fieldset>
            <legend>{q.q}</legend>
            {q.opts.map((o, i) => (
              <label className="option" key={o}>
                <input
                  type="radio"
                  name="quiz"
                  checked={picked === i}
                  onChange={() => pick(i)}
                  disabled={checked}
                />
                {o}
              </label>
            ))}
          </fieldset>
          {checked ? (
            <>
              <p role="status" className="feedback">
                <strong>{picked === q.answer ? 'Correct.' : 'Not quite.'}</strong> {q.why}
              </p>
              <button
                className="btn btn-deep"
                onClick={() => {
                  setStep(step + 1)
                  pick(null)
                  check(false)
                }}
              >
                {step === questions.length - 1 ? 'See result' : 'Next question'}{' '}
                <ArrowRight size={16} aria-hidden="true" />
              </button>
            </>
          ) : (
            <button
              className="btn btn-deep"
              disabled={picked === null}
              onClick={() => {
                if (picked === q.answer) setScore(score + 1)
                check(true)
              }}
            >
              Check answer
            </button>
          )}
        </>
      ) : (
        <>
          <h2>Quiz complete.</h2>
          <p role="status">
            You answered {score} of {questions.length} questions correctly.
          </p>
          <button className="btn btn-deep" onClick={reset}>
            Try again
          </button>
        </>
      )}
    </section>
  )
}
function Library() {
  const [query, setQuery] = useState(''),
    rows = conditions.filter((c) =>
      c.slice(0, 2).join(' ').toLowerCase().includes(query.trim().toLowerCase()),
    )
  return (
    <section className="sheet">
      <Kicker index="02">Field glossary</Kicker>
      <h2>Condition library</h2>
      <label htmlFor="conditions">Search by condition or region</label>
      <div className="searchbox">
        <Search size={18} aria-hidden="true" />
        <input
          id="conditions"
          type="search"
          placeholder="Try wrist or tibia"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>
      <p className="subtle" role="status">
        {rows.length
          ? `${rows.length} ${rows.length === 1 ? 'entry' : 'entries'}`
          : 'No matching conditions.'}
      </p>
      {rows.length ? (
        rows.map(([n, r, d]) => (
          <details className="disclosure" key={n}>
            <summary>
              {n} <span>{r}</span>
            </summary>
            <p>{d}</p>
          </details>
        ))
      ) : (
        <button className="btn btn-outline" onClick={() => setQuery('')}>
          Clear search
        </button>
      )}
    </section>
  )
}
export default function Academy() {
  const [params, setParams] = useSearchParams(),
    tab = tabs.some(([id]) => id === params.get('view')) ? params.get('view') : 'cases'
  return (
    <>
      <PageHead
        code="V / 02"
        label="Academy"
        title="The anatomy atlas."
        description="Browse teaching plates, learn report language, and explore the cases and papers registered in this workspace."
      />
      <div className="paper">
        <div className="wrap page-body">
          <div className="switcher" role="group" aria-label="Academy sections">
            {tabs.map(([id, name], i) => (
              <button
                key={id}
                aria-pressed={tab === id}
                onClick={() => {
                  const next = new URLSearchParams(params)
                  if (id === 'cases') next.delete('view')
                  else next.set('view', id)
                  setParams(next, { preventScrollReset: true })
                }}
              >
                <span className="micro" aria-hidden="true">
                  0{i + 1}
                </span>
                {name}
              </button>
            ))}
          </div>
          {tab === 'cases' && (
            <div className="academy-grid">
              <section className="atlas-panel">
                <Kicker index="ATLAS / 06">Teaching collection</Kicker>
                <h2>Illustrated views</h2>
                <p>
                  Switch plates to explore a region. These illustrations are separate from the case
                  database.
                </p>
                <FilmViewer extended />
              </section>
              <WorkspaceCatalog key="cases" kind="cases" />
            </div>
          )}
          {tab === 'library' && <Library />}
          {tab === 'research' && <WorkspaceCatalog key="papers" kind="papers" />}
          {tab === 'quiz' && <Quiz />}
        </div>
      </div>
    </>
  )
}
