import { Link } from 'react-router-dom'
import { Brand } from './Instrument'
export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="wrap">
        <div className="footer-grid">
          <div>
            <Brand />
            <p>
              Orthopaedic imaging research and education.
              <br />
              Not for diagnosis or patient care.
            </p>
          </div>
          <nav aria-label="Explore">
            <strong>Explore</strong>
            <Link to="/clinical">Research workspace</Link>
            <Link to="/academy">Academy</Link>
            <Link to="/patient">Patient guide</Link>
          </nav>
          <nav aria-label="Project information">
            <strong>Project</strong>
            <Link to="/about#research-use">Research limits</Link>
            <Link to="/about#data-handling">Data handling</Link>
            <a href="/openapi.json">API schema (JSON)</a>
          </nav>
        </div>
        <div className="footer-base">
          <span>Veyra · Voyager Coding Club, KCC ITM</span>
          <Link to="/about#credits">Built by Team Infinite Loop ↗</Link>
        </div>
      </div>
    </footer>
  )
}
