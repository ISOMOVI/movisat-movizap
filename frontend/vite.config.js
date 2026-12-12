/* ============================================================================
   Build do painel.
   ----------------------------------------------------------------------------
   O destino é `frontend/dist`, que é exatamente onde `movizap/main.py` procura
   (`RAIZ / "frontend" / "dist"`) para montar /assets e servir o index. Mudar
   um dos dois sem o outro derruba o painel sem derrubar a API — o pior tipo de
   quebra, porque o serviço continua `active`.
   ============================================================================ */
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    // O painel é interno e servido pela própria API: sourcemap ajuda a depurar
    // um erro relatado pelo atendente e não vaza nada que já não esteja no bundle.
    sourcemap: true,
    chunkSizeWarningLimit: 700,
  },
  // ⚠️ Os testes vivem em `*.teste.js`, em português como o resto do projeto.
  // O padrao do Vitest e `*.test.js`/`*.spec.js` -- sem este `include`, ele
  // roda ZERO teste e sai com sucesso, que e a pior forma de passar.
  test: {
    include: ["src/**/*.teste.js"],
    environment: "node",
    // 🆕 11/12 (auditoria da demora da suíte, pedida por ele): `threads` em vez
    // do padrão `forks`. 📏 A VPS tem 2 núcleos e o padrão sobe um PROCESSO novo
    // por arquivo de teste (131 arquivos, 118 com jsdom): medido em 24
    // arquivos, 53,7 s no padrão contra 34,7 s em threads, com os mesmos 329
    // testes passando. ⚠️ O ISOLAMENTO POR ARQUIVO CONTINUA (`isolate` segue
    // ligado): sem ele a rodada cai para 12,6 s e 171 testes reprovam, porque
    // os testes contam com o ambiente limpo a cada arquivo.
    pool: "threads",
  },
  server: {
    // Só para `npm run dev`. Em produção quem serve é o FastAPI.
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8008', changeOrigin: false },
    },
  },
})
