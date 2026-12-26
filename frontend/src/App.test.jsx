import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import App from './App.jsx'

const reply = (extra = {}) => ({
  answer: 'The minimum deposit is ₹1,000 [1].', status: 'answered', mode: 'llm', confidence: 'high',
  warnings: [],
  sources: [{ number: 1, document: 'sample_1.pdf', page: 1, section: '1', section_title: 'Fixed Deposit Tenures',
              category: 'fixed_deposits_wealth', policy_reference: null, effective_date: 'October 1, 2026',
              snippet: 'minimum deposit of ₹1,000', url: '/api/documents/sample_1.pdf#page=1' }],
  ...extra,
})
const ok = (body) => Promise.resolve({ ok: true, json: () => Promise.resolve(body) })
const type = async (text) => {
  await userEvent.type(screen.getByLabelText('Your question'), text)
  await userEvent.click(screen.getByRole('button', { name: 'Send' }))
}

describe('App (server replies are stubbed)', () => {
  it('sends a message and shows the answer with its source', async () => {
    const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(() => ok(reply()))
    render(<App />)
    await type('Minimum FD?')
    expect(await screen.findByText(/minimum deposit is ₹1,000/)).toBeInTheDocument()
    expect(screen.getByText(/sample_1.pdf, page 1/)).toBeInTheDocument()
    expect(JSON.parse(fetch.mock.calls[0][1].body).question).toBe('Minimum FD?')
  })

  it('shows a loading state while waiting', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(() => new Promise(() => {}))
    render(<App />)
    await type('Minimum FD?')
    expect(screen.getByRole('status')).toHaveTextContent('Searching')
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()
  })

  it('shows an error and can retry', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockImplementationOnce(() => Promise.reject(new Error('offline')))
      .mockImplementation(() => ok(reply()))
    render(<App />)
    await type('Minimum FD?')
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not reach the server')
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText(/minimum deposit is ₹1,000/)).toBeInTheDocument()
    expect(screen.getAllByText('Minimum FD?')).toHaveLength(1)
  })

  it('offers follow-ups in the same conversation, and reset clears the chat', async () => {
    const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(() => ok(reply()))
    render(<App />)
    await type('Minimum FD?')
    await userEvent.click(await screen.findByRole('button', { name: 'What about senior citizens?' }))
    const ids = fetch.mock.calls.map((call) => JSON.parse(call[1].body).conversation_id)
    expect(ids[0]).toBe(ids[1])
    await userEvent.click(screen.getByRole('button', { name: 'New chat' }))
    expect(screen.getByText('Hello! How can I help you?')).toBeInTheDocument()
  })
})
