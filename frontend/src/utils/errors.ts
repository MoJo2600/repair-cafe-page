/**
 * Best-effort message from API errors (ApiError body, Error, or unknown).
 * Validation errors ("Validation failed") include the field details from the
 * backend, e.g. "Validation failed (email: value is not a valid email address)".
 */
export function errorMessage(err: unknown, fallback: string): string {
  const maybe = err as { body?: { error?: string; details?: unknown }; message?: string } | null
  const message = maybe?.body?.error || maybe?.message || fallback
  const details = maybe?.body?.details
  if (Array.isArray(details) && details.length > 0) {
    return `${message} (${details.join('; ')})`
  }
  return message
}
