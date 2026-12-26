import Sources from './Sources.jsx'

export default function Message({ message }) {
  if (message.role === 'user') return <div className="bubble user">{message.text}</div>
  const data = message.data
  return (
    <div className={`bubble bot ${data.status === 'not_found' ? 'missing' : ''}`}>
      {data.warnings.map((warning) => (
        <p className="warning" key={warning}>{warning}</p>
      ))}
      <p className="answer">{data.answer}</p>
      {data.status === 'answered' && (
        <p className="badges">
          <span>{data.mode === 'llm' ? 'AI answer' : 'Policy excerpts'}</span>
          {data.confidence && <span>Match: {data.confidence}</span>}
        </p>
      )}
      <Sources sources={data.sources} />
    </div>
  )
}
