import { Link } from 'react-router-dom'
import { ArrowDown, ArrowUpRight, ScanLine, BookOpen, MessagesSquare } from 'lucide-react'
import { ActionLink, Kicker } from '../components/Instrument'
import FilmViewer from '../components/FilmViewer'
const modules = [
  {
    n: '01',
    icon: ScanLine,
    title: 'Research workspace',
    to: '/clinical',
    desc: 'Check the model, submit an authorized image and reopen a saved research report.',
  },
  {
    n: '02',
    icon: BookOpen,
    title: 'Academy',
    to: '/academy',
    desc: 'Explore anatomical plates, published cases and the workspace’s reference library.',
  },
  {
    n: '03',
    icon: MessagesSquare,
    title: 'Patient guide',
    to: '/patient',
    desc: 'Understand report language and prepare questions for the clinician who ordered your scan.',
  },
]
export default function Landing() {
  return (
    <>
      <section className="hero">
        <div className="wrap hero-grid">
          <div className="hero-copy">
            <div data-arrive>
              <Kicker index="V / 01">Orthopaedic imaging lab</Kicker>
            </div>
            <h1 data-arrive>
              See beneath
              <br />
              <em>the surface.</em>
            </h1>
            <p className="hero-lede" data-arrive>
              A research workspace for reading bone images, exploring anatomy and returning to the
              evidence behind a report.
            </p>
            <div className="button-row" data-arrive>
              <ActionLink to="/clinical">Open workspace</ActionLink>
              <a className="text-on-dark" href="#field-index">
                Explore the atlas <ArrowDown size={15} aria-hidden="true" />
              </a>
            </div>
            <p className="hero-foot">
              <span aria-hidden="true" className="crossmark">
                ✳
              </span>{' '}
              Research & education only. Not a diagnostic tool.
            </p>
          </div>
          <FilmViewer />
        </div>
      </section>
      <section id="field-index" tabIndex={-1} className="paper">
        <div className="wrap field-index">
          <Kicker index="INDEX / 01–03">Field directory</Kicker>
          <h2>
            Choose your <em>workspace.</em>
          </h2>
          <div className="trace" data-trace aria-hidden="true" />
          <div className="module-grid">
            {modules.map(({ n, icon: Icon, title, to, desc }) => (
              <Link key={n} to={to} className="module">
                <div className="module-top">
                  <span className="micro">STATION / {n}</span>
                  <Icon size={22} strokeWidth={1.5} aria-hidden="true" />
                </div>
                <h3>
                  {title} <ArrowUpRight size={21} aria-hidden="true" />
                </h3>
                <p>{desc}</p>
              </Link>
            ))}
          </div>
        </div>
      </section>
      <section className="wrap protocol">
        <div>
          <Kicker index="02">Research protocol</Kicker>
          <h2>
            From image
            <br />
            to <em>record.</em>
          </h2>
          <Link className="text-on-dark" to="/about#data-handling">
            How data is handled <ArrowUpRight size={16} aria-hidden="true" />
          </Link>
        </div>
        <ol>
          {[
            [
              'Authorize',
              'Remove identifying text and metadata, then confirm permission to store the image.',
            ],
            [
              'Analyze',
              'An approved model is required. If it is unavailable, the workspace explains why and does not invent a finding.',
            ],
            [
              'Reopen',
              'The image is stored privately and the report is saved in the database. Opening the report does not rerun inference.',
            ],
          ].map(([name, text], i) => (
            <li key={name}>
              <span className="micro">0{i + 1}</span>
              <div>
                <h3>{name}</h3>
                <p>{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </>
  )
}
