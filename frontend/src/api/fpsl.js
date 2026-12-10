/* ============================================================================
   🆕 09/12/2026 — o caminho das telas migradas do FPSL (Financeiro,
   Contratual, Cadastro).

   Toda tela migrada fala com `/api/fpsl/<caminho>`, onde <caminho> é o MESMO
   que o HTML do FPSL usava depois de `/painel/api/` (ex.: o HTML chamava
   `/painel/api/car/clientes?competencia=...`; a tela Vue chama
   `fpsl.get('car/clientes?competencia=...')`). O backend do MoviZap confere a
   tela e repassa ao FPSL pela ponte, com o nome de quem age
   (`movizap/ponte_painel_fpsl.py`).

   🚨 O FPSL continua DONO do dado e da regra: a tela não recalcula nada que o
   servidor já devolve pronto.
   ============================================================================ */
import { api, enviarFormulario, pedirBlob } from './cliente.js'

const BASE = '/api/fpsl/'
const url = (caminho) => BASE + String(caminho).replace(/^\/+/, '').replace(/^painel\/api\//, '')

export const fpsl = {
  get: (caminho) => api.get(url(caminho)),
  post: (caminho, corpo) => api.post(url(caminho), corpo),
  put: (caminho, corpo) => api.put(url(caminho), corpo),
  del: (caminho) => api.del(url(caminho)),
  /* Envio com arquivo (multipart): só a Movimentação usa. */
  enviar: (caminho, formulario) => enviarFormulario(url(caminho), formulario),
  /* Baixa um arquivo (CSV, PDF) e entrega ao navegador com o nome dado. */
  async baixar(caminho, nome) {
    const blob = await pedirBlob(url(caminho))
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = nome || 'arquivo'
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(a.href), 1000)
  },
}

export const caminhoDaPonte = url
