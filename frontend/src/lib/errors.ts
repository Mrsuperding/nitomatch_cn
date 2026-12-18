/** Errors in words for the user.
 *
 * The engine and the server say what went wrong in English, in their own words (a Python message, "500
 * Internal Server Error"). The causes the app knows are said in the language of the interface, with what to do
 * next; the others are shown as they came. `raw` keeps the original text when it was replaced. */

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status = 0,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

type Translate = (key: string, values?: Record<string, unknown>) => string

export function explain(e: unknown, t: Translate): { text: string; raw: string | null } {
  const err = e as { message?: string; status?: number } | null
  const msg = err?.message ?? String(e)
  const status = err?.status ?? 0
  if (/every player is visible/i.test(msg)) return { text: t('errors.noPlayers'), raw: msg }
  if (/job not found/i.test(msg)) return { text: t('errors.notFound'), raw: msg }
  if (/cannot (open|read)|not a video/i.test(msg)) return { text: t('errors.video'), raw: msg }
  if (status >= 500 || /\b50\d (Internal Server Error|Bad Gateway|Service Unavailable|Gateway Timeout)/i.test(msg))
    return { text: t('errors.server', { status: status || msg.slice(0, 3) }), raw: msg }
  return { text: msg, raw: null }
}
