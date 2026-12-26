import { useEffect, useRef, useState } from 'react'
import Message from './components/Message.jsx'
import { askQuestion, newConversationId, resetConversation } from './services/api.js'
import { CATEGORIES } from './suggestions.js'

export default function App() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [category, setCategory] = useState('fixed_deposits_wealth')
  const [conversationId, setConversationId] = useState(newConversationId)
  const active = useRef(conversationId)
  const end = useRef(null)

  useEffect(() => {
    end.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' })
  }, [messages, loading, error])

  async function send(text, isRetry = false) {
    const question = text.trim()
    if (!question || loading) return
    const id = conversationId
    setInput('')
    setError(null)
    setLoading(true)
    if (!isRetry) setMessages((list) => [...list, { role: 'user', text: question }])
    try {
      const data = await askQuestion(question, id)
      if (active.current !== id) return // the chat was reset while waiting
      setMessages((list) => [...list, { role: 'bot', data }])
    } catch (problem) {
      if (active.current === id) setError({ text: problem.message, question })
    } finally {
      if (active.current === id) setLoading(false)
    }
  }

  function reset() {
    resetConversation(conversationId)
    const id = newConversationId()
    active.current = id
    setConversationId(id)
    setMessages([])
    setInput('')
    setError(null)
    setLoading(false)
  }

  const last = messages.at(-1)
  const lastCategory = last?.role === 'bot' ? last.data.sources[0]?.category : null

  return (
    <div className="app">
      <header>
        <div>
          <h1>FinBase AI Customer Support Assistant</h1>
          <p>Answers from FinBase policy documents, with sources</p>
        </div>
        <button type="button" onClick={reset} disabled={!messages.length && !loading}>New chat</button>
      </header>

      <main aria-live="polite">
        {!messages.length && (
          <section className="welcome">
            <h2>Hello! How can I help you?</h2>
            <p>Ask about deposits, UPI, cards, savings, loans or KYC.</p>
            <div className="chips" role="group" aria-label="Categories">
              {Object.entries(CATEGORIES).map(([key, item]) => (
                <button type="button" key={key} className={key === category ? 'on' : ''}
                        aria-pressed={key === category} onClick={() => setCategory(key)}>
                  {item.label}
                </button>
              ))}
            </div>
            <div className="suggestions">
              {CATEGORIES[category].questions.map((q) => (
                <button type="button" key={q} onClick={() => send(q)}>{q}</button>
              ))}
            </div>
          </section>
        )}

        {messages.map((message, index) => <Message key={index} message={message} />)}

        {loading && <div className="bubble bot loading" role="status">Searching the knowledge base…</div>}

        {error && (
          <div className="error" role="alert">
            <span>{error.text}</span>
            <button type="button" onClick={() => send(error.question, true)}>Try again</button>
          </div>
        )}

        {!loading && lastCategory && CATEGORIES[lastCategory] && (
          <div className="follow-ups">
            {CATEGORIES[lastCategory].followUps.map((q) => (
              <button type="button" key={q} onClick={() => send(q)}>{q}</button>
            ))}
          </div>
        )}
        <div ref={end} />
      </main>

      <form onSubmit={(event) => { event.preventDefault(); send(input) }}>
        <input value={input} onChange={(event) => setInput(event.target.value)} maxLength={500}
               placeholder="Type your question" aria-label="Your question" />
        <button type="submit" disabled={loading || !input.trim()}>Send</button>
      </form>
      <footer>Demo project on sample documents. Confirm important decisions with FinBase support.</footer>
    </div>
  )
}
