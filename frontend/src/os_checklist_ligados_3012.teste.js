/* 30/12/2026 — dele: "linkar os itens de OS interno e checklist interno do movizap". O número da OS no Checklist interno
   abre a OS (`/operacional/os?os=N`), e a seção Checklist interno da OS leva à Lista já filtrada (`/operacional/checklist?ver=N`). */
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const fonte = (c) => readFileSync(new URL('./' + c, import.meta.url), 'utf8')

describe('Ordem de serviço — abre a OS pedida no endereço', () => {
  const s = fonte('telas/operacional/OrdemDeServico.vue')
  it('lê `?os=` ao entrar e quando o endereço muda, e só aceita dígitos', () => {
    expect(s).toContain("import { useRoute } from 'vue-router'")
    expect(s).toContain('abrirDaRota(rota.query.os)')
    expect(s).toContain('watch(() => rota.query.os, abrirDaRota)')
    const m = s.match(/function abrirDaRota\(v\) \{ if \((\/.+?\/)\.test\(String\(v \|\| ''\)\)\) abrir\(Number\(v\)\) \}/)
    expect(m).not.toBeNull()
    const re = new RegExp(m[1].slice(1, -1))
    for (const bom of ['1', '17165', '1234567']) expect(re.test(bom)).toBe(true)
    for (const ruim of ['', 'nova', '17165x', '1 2', '12345678', '-1', '1.5']) expect(re.test(ruim)).toBe(false)
  })
  it('abre na aba "A OS" com o número como número', () => {
    expect(s).toContain("function abrir(n) { numero.value = n; aba.value = 'os' }")
    expect(s).toContain('<OsFicha v-else-if="aba === \'os\'" :numero="numero"')
  })
})

describe('Checklist interno — o número da OS leva à OS', () => {
  const s = fonte('telas/operacional/ChecklistInterno.vue')
  const alvo = ":to=\"{ path: '/operacional/os', query: { os: "
  it('nos quatro lugares em que a OS aparece: lista, checklist do DataScope aberto, respostas e resposta aberta', () => {
    expect(s.split(alvo).length - 1).toBe(4)
    for (const quem of ['x.numero_os', 'abertaDs.numero_os', 'r.numero_os', 'aberta.resposta.numero_os']) expect(s).toContain(alvo + quem + ' } }"')
  })
  it('só vira caminho para quem tem a tela da OS; os outros veem o número como antes', () => {
    expect(s).toContain("const veOS = computed(() => codigosPermitidos.value.has('OPE_1.1'))")
    expect(s).toContain('<RouterLink v-if="veOS" ')
    expect(s).toContain('<template v-else>{{ x.numero_os }}</template>')
    expect(s).toContain("<span v-else-if=\"x.os_digitada\" class=\"os__fraco\">{{ x.os_digitada }} (sem OS)</span>")
  })
  it('número só digitado (sem OS ligada) não vira caminho', () => {
    expect(s).toContain('<RouterLink v-if="abertaDs.numero_os && veOS"')
    expect(s).toContain("abertaDs.os_digitada + ' (sem OS com esse número)'")
    expect(s).toContain('v-if="veOS && ehNumeroDeOS(r.numero_os)"')
  })
  it('`?ver=N` abre a Lista com os checklists daquela OS em qualquer data, sem tirar o `?os=` do checklist técnico', () => {
    expect(s).toMatch(/if \(rota\.query\.os\) \{[\s\S]*await trocar\('tecnico'\); await carregarOS\(\)\s*\} else if \(ehNumeroDeOS\(rota\.query\.ver\)\) \{/)
    expect(s).toContain("Object.assign(fl, FL_VAZIO, { de: '', ate: '', os: String(rota.query.ver) }); await buscarLista()")
    expect(s).toMatch(/onMounted[\s\S]*\} else dominiosDaLista\(\)/)
  })
})

describe('A OS — da seção Checklist interno para a lista de checklists', () => {
  const s = fonte('telas/operacional/OsFicha.vue')
  it('aparece quando a OS tem checklist e a pessoa tem a tela do Checklist interno', () => {
    expect(s).toContain("const veChecklist = computed(() => codigosPermitidos.value.has('OPE_3.1'))")
    expect(s).toContain("<p v-else-if=\"veChecklist\" class=\"os__nota\"><RouterLink :to=\"{ path: '/operacional/checklist', query: { ver: props.numero } }\">Abrir na lista de checklists</RouterLink></p>")
    expect(s).toContain('class="os__fraco os__nota">Nenhuma resposta recebida para esta OS.</p>')
  })
})
