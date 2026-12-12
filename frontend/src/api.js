import axios from 'axios'

const BASE_URL = import.meta.env.VITE_API_URL || '/api'

const api = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
})

export const getCurrentAQI = async () => {
  const res = await api.get('/current')
  return res.data
}

export const getHistory = async (days = 7) => {
  const res = await api.get(`/history?days=${days}`)
  return res.data
}

export const getForecast = async (hours = 72) => {
  const res = await api.get(`/forecast?hours=${hours}`)
  return res.data
}

export const getMetrics = async () => {
  const res = await api.get('/metrics')
  return res.data
}

export const refreshData = async () => {
  const res = await api.get('/refresh')
  return res.data
}

// AQI color and category helper (mirrors backend)
export const getAQIInfo = (aqi) => {
  if (aqi === null || aqi === undefined) return { category: 'Unknown', color: '#94a3b8', textColor: '#1e293b', bgColor: '#94a3b820', icon: '❓' }
  const v = Math.round(aqi)
  if (v <= 50) return { category: 'Good', color: '#00E400', textColor: '#000', bgColor: '#00E40020', icon: '😊' }
  if (v <= 100) return { category: 'Moderate', color: '#FFFF00', textColor: '#000', bgColor: '#FFFF0020', icon: '😐' }
  if (v <= 150) return { category: 'Unhealthy for Sensitive Groups', color: '#FF7E00', textColor: '#fff', bgColor: '#FF7E0020', icon: '😷' }
  if (v <= 200) return { category: 'Unhealthy', color: '#FF0000', textColor: '#fff', bgColor: '#FF000020', icon: '🚨' }
  if (v <= 300) return { category: 'Very Unhealthy', color: '#8F3F97', textColor: '#fff', bgColor: '#8F3F9720', icon: '☠️' }
  return { category: 'Hazardous', color: '#7E0023', textColor: '#fff', bgColor: '#7E002320', icon: '☣️' }
}

export default api
