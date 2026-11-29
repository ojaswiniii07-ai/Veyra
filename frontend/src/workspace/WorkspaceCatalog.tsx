import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, messageOf } from '../api'
import type { CaseCard, Paper } from '../api'
import { Kicker } from '../components/Instrument'
function sourceLink(p: Paper) {
  try {
    if (p.doi && /^10\.\d{4,9}\/\S+$/i.test(p.doi))
      return 'https://doi.org/' + p.doi.split('/').map(encodeURIComponent).join('/')
    const u = new URL(p.source_url ?? '')
    return u.protocol === 'https:' && !u.username && !u.password ? u.href : null
  } catch {
    return null
  }
}
export default function WorkspaceCatalog({ kind }: { kind: 'cases' | 'papers' }) {
  const [page, setPage] = useState(1),
    [attempt, retry] = useState(0),
    [result, setResult] = useState<{ items: (CaseCard | Paper)[]; totalPages: number } | null>(
      null,
    ),
    [error, setError] = useState('')
  useEffect(() => {
    const c = new AbortController()
    const req =
      kind === 'cases'
        ? api.cases(c.signal).then((items) => ({ items, totalPages: 1 }))
        : api.papers(page, c.signal).then((r) => ({ items: r.items, totalPages: r.total_pages }))
    req
      .then((r) => {
        if (!c.signal.aborted) setResult(r)
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(messageOf(e))
      })
    return () => c.abort()
  }, [page, kind, attempt])
  const reload = (n: number) => {
    setResult(null)
    setError('')
    setPage(n)
    retry((v) => v + 1)
  }
  return (
    <section className="sheet catalog">
      <Kicker index="DB">Workspace catalog</Kicker>
      <h2>{kind === 'cases' ? 'Published educational cases' : 'Registered research references'}</h2>
      <p>
        {kind === 'cases'
          ? 'The latest 20 published, expert-approved case summaries. No private images or drafts are listed.'
          : 'Citations read from the reference database, newest first.'}
      </p>
      {error ? (
        <div className="state-note">
          <p role="alert">{error}</p>
          <div className="inline-actions">
            <button type="button" className="btn btn-outline" onClick={() => reload(page)}>
              Retry catalog
            </button>
            <Link className="inline-link" to="/signin">
              Check access
            </Link>
          </div>
        </div>
      ) : !result ? (
        <p role="status">Loading catalog…</p>
      ) : !result.items.length ? (
        <p className="empty-box">
          {kind === 'cases' ? 'No published cases yet.' : 'No references registered yet.'}
        </p>
      ) : (
        <>
          <ul className="catalog-list">
            {result.items.map((item) => {
              if ('anatomical_region' in item)
                return (
                  <li key={item.id}>
                    <details className="disclosure">
                      <summary>
                        {item.title} <span>{item.anatomical_region}</span>
                      </summary>
                      <p>{item.reviewed_case_description || 'No reviewed summary is available.'}</p>
                    </details>
                  </li>
                )
              const url = sourceLink(item)
              return (
                <li key={item.id}>
                  <h3>{item.title}</h3>
                  <p>
                    {[item.authors?.join(', '), item.journal, item.publication_year]
                      .filter(Boolean)
                      .join(' · ')}
                  </p>
                  {url && (
                    <a className="inline-link" target="_blank" rel="noopener noreferrer" href={url}>
                      Open publication ↗ <span className="sr-only">(new tab)</span>
                    </a>
                  )}
                </li>
              )
            })}
          </ul>
          {kind === 'papers' && result.totalPages > 1 && (
            <div className="pager">
              <button
                className="btn btn-outline"
                disabled={page === 1}
                onClick={() => reload(page - 1)}
              >
                Previous
              </button>
              <span>
                Page {page} of {result.totalPages}
              </span>
              <button
                className="btn btn-outline"
                disabled={page >= result.totalPages}
                onClick={() => reload(page + 1)}
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </section>
  )
}
