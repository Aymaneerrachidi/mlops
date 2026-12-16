const configuredApi = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const localDemo = location.port === '5173' && ['localhost','127.0.0.1'].includes(location.hostname)
  && /^http:\/\/(?:192\.168\.[\d.]+|10\.[\d.]+|172\.(?:1[6-9]|2[0-9]|3[01])\.[\d.]+|localhost|127\.0\.0\.1):8000\/?$/.test(configuredApi)
export const backendUrl = (localDemo ? 'http://127.0.0.1:8000' : configuredApi)
