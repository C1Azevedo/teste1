// ============================================================================
// CONFIGURAÇÃO DO CAR MAPA  —  único arquivo que você precisa editar.
//
// Troque API_URL_PRODUCAO pela URL do seu backend no Render (sem barra no final),
// por exemplo: "https://car-mapa-api.onrender.com"
// ============================================================================
window.CAR_MAPA_CONFIG = {
  API_URL_PRODUCAO: "https://SEU-BACKEND.onrender.com", // <-- TROQUE AQUI

  // Ao abrir a página em localhost/127.0.0.1 usa-se a API local (uvicorn na porta 8000)
  API_URL_LOCAL: "http://127.0.0.1:8000",

  // Tempo máximo de espera por uma consulta (ms). Maior que o cold start do Render gratuito.
  TIMEOUT_MS: 90000,
};
