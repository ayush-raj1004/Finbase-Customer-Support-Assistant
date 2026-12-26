export const API_URL = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

export async function askQuestion(question, conversationId) {
  let response
  try {
    response = await fetch(`${API_URL}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, conversation_id: conversationId }),
      signal: AbortSignal.timeout(60000),
    })
  } catch {
    throw new Error('Could not reach the server. Check your connection and try again.')
  }
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(typeof body.detail === 'string' ? body.detail : 'The request could not be processed.')
  }
  return body
}

export function resetConversation(conversationId) {
  return fetch(`${API_URL}/api/conversations/${conversationId}`, { method: 'DELETE' }).catch(() => {})
}

export const newConversationId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
