/* ============================================================================
   🆕 14/12/2026 — o caminho da tela Operacional (OPE_1.1): o FPSL INTERNO.

   A tela fala com `/api/fpsl-interno/<caminho>`; o backend do MoviZap confere
   a tela e repassa ao serviço do FPSL interno (`movizap/ponte_fpsl_interno.py`).
   🚨 Não é o FPSL atual: aquele segue em `api/fpsl.js` e não muda.
   ============================================================================ */
import { api, enviarFormulario, pedirBlob } from './cliente.js'

const BASE = '/api/fpsl-interno/'
const url = (caminho) => BASE + String(caminho).replace(/^\/+/, '')

export const interno = {
  get: (caminho) => api.get(url(caminho)),
  post: (caminho, corpo) => api.post(url(caminho), corpo),
  enviar: (caminho, formulario) => enviarFormulario(url(caminho), formulario),
  blob: (caminho) => pedirBlob(url(caminho)),
}
