const ubicacion = globalThis.location;
const entornoLocal = !ubicacion
  || ['localhost', '127.0.0.1', '[::1]'].includes(ubicacion.hostname);

export const API_BASE_URL = `${entornoLocal ? 'http://localhost:8001' : ubicacion.origin}/api/v1`;
export const AUTH_LOGIN_URL = `${API_BASE_URL}/auth/login`;
export const AUTH_PERFIL_URL = `${API_BASE_URL}/auth/perfil`;
