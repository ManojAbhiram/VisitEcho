export async function api(path, { body, token, signal, ...options } = {}) {
  const form = body instanceof FormData
  const response = await fetch('/api' + path, {
    method: body === undefined ? 'GET' : 'POST',
    cache: 'no-store',
    headers: {
      ...(body !== undefined && !form ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
    },
    body: body === undefined || form ? body : JSON.stringify(body),
    signal,
    ...options,
  })
  if (response.ok) return response.json()
  const problem = await response.json().catch(() => ({}))
  const error = new Error(typeof problem.detail === 'string' ? problem.detail : 'The request could not be completed.')
  error.status = response.status
  error.next = problem.next_action
  throw error
}

export function message(error) {
  return [error.message, typeof error.next === 'string' ? error.next : ''].filter(Boolean).join(' ')
}

export function linkFor(url) {
  return new URL(url, window.location.origin).href
}
