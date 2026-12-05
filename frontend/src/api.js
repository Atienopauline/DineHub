const API = 'http://127.0.0.1:8000/api'
export function getToken(){ return localStorage.getItem('dinehub_token') }
export async function api(path, options={}) {
  const headers = {'Content-Type':'application/json', ...(options.headers||{})}
  if (getToken()) headers.Authorization = `Token ${getToken()}`
  const response = await fetch(`${API}${path}`, {...options, headers})
  const data = await response.json().catch(()=>({}))
  if (!response.ok) throw new Error(data.detail || 'Something went wrong')
  return data
}
