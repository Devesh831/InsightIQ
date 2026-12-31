const baseUrl = (import.meta.env.VITE_API_URL as string | undefined) || 'http://127.0.0.1:8000'

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, init)
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`
    try { detail = (await response.json()).detail || detail } catch { /* use status text */ }
    throw new Error(detail)
  }
  return response.json() as Promise<T>
}
