import { API_URL } from '../services/api.js'

export default function Sources({ sources }) {
  if (!sources?.length) return null
  return (
    <div className="sources">
      <h3>Sources</h3>
      {sources.map((source) => (
        <details key={source.number}>
          <summary>
            [{source.number}] {source.document}, page {source.page}: {source.section_title}
          </summary>
          <p className="meta">
            {source.section.startsWith('FAQ') ? source.section : `Section ${source.section}`}
            {source.policy_reference && ` · ${source.policy_reference}`} · Effective {source.effective_date}
          </p>
          <blockquote>{source.snippet}</blockquote>
          <a href={`${API_URL}${source.url}`} target="_blank" rel="noreferrer">
            Open PDF at page {source.page}
          </a>
        </details>
      ))}
    </div>
  )
}
