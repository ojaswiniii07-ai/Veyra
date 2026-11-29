import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { KeyRound } from 'lucide-react'
import { api, messageOf } from '../api'
import { ActionLink, Kicker, PageHead } from '../components/Instrument'
export default function SignIn() {
  const [access, setAccess] = useState<Awaited<ReturnType<typeof api.session>> | null>(null),
    [error, setError] = useState(''),
    [round, retry] = useState(0)
  useEffect(() => {
    const c = new AbortController()
    api
      .session(c.signal)
      .then((v) => {
        if (!c.signal.aborted) setAccess(v)
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(messageOf(e))
      })
    return () => c.abort()
  }, [round])
  const operator = access && ['doctor', 'radiologist', 'admin'].includes(access.role)
  return (
    <>
      <PageHead
        code="V / 04"
        label="Access station"
        title="Workspace access."
        description="See which session the server recognizes. Veyra does not request a password here or allow this browser to assign a role."
      />
      <div className="paper">
        <div className="wrap reading-grid">
          <aside>
            <Kicker index="ACCESS">Session verification</Kicker>
            <p className="aside-note">
              Use the private local launcher or your organization’s authenticated gateway to
              establish access.
            </p>
          </aside>
          <section className="sheet access-card">
            <KeyRound size={28} aria-hidden="true" />
            <h2>Current session</h2>
            <p role="status" className={error ? 'state-note' : 'status-copy'}>
              {access
                ? `${access.mode === 'local' ? 'Private local development session' : 'Authenticated workspace session'} · ${access.role}`
                : error || 'Checking this session…'}
            </p>
            {access && !operator && (
              <p>This role can browse educational resources but cannot submit research images.</p>
            )}
            <div className="inline-actions">
              {operator && <ActionLink to="/clinical">Open research workspace</ActionLink>}
              <button
                className="btn btn-outline"
                onClick={() => {
                  setError('')
                  setAccess(null)
                  retry((n) => n + 1)
                }}
                disabled={!access && !error}
              >
                Recheck session
              </button>
            </div>
            <Link className="inline-link" to="/academy">
              Browse the academy
            </Link>
          </section>
        </div>
      </div>
    </>
  )
}
