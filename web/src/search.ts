import type { CaseIndexItem } from './types.ts'

/** Normaliza texto para búsqueda insensible a mayúsculas y tildes, conservando guiones ASCII (p. ej. sentinel-1, 2026-08). */
export function normalizeSearch(text: string): string {
  return text
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[·,;/()[\]—–]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

const TECHNIQUE_ALIASES: Record<string, string> = {
  insar: 'insar interferometria interferometry movimiento deformacion',
  backscatter: 'backscatter retrodispersion superficie antes despues',
}

/** Construye el texto indexable de un incidente combinando metadatos de index.json y textos de interfaz. */
export function buildCaseSearchText(c: CaseIndexItem, extra = ''): string {
  const parts = [
    c.id,
    c.title,
    c.kind,
    c.event,
    c.region === 'world' ? 'world mundo internacional' : 'es espana spain',
    c.country_code ?? '',
    c.country?.es ?? '',
    c.country?.en ?? '',
    c.admin_area ?? '',
    ...(c.keywords ?? []),
    c.technique ? (TECHNIQUE_ALIASES[c.technique] ?? c.technique) : '',
    ...(c.sensors ?? []),
    extra,
  ]
  return normalizeSearch(parts.join(' '))
}

/** Filtra incidentes exigiendo que todos los términos buscados aparezcan en el caso. */
export function filterCases(
  cases: readonly CaseIndexItem[],
  query: string,
  extraOf?: (c: CaseIndexItem) => string,
): CaseIndexItem[] {
  const q = normalizeSearch(query)
  if (!q) return [...cases]
  const tokens = q.split(' ').filter(Boolean)
  return cases.filter((c) => {
    const haystack = buildCaseSearchText(c, extraOf?.(c) ?? '')
    return tokens.every((tok) => haystack.includes(tok))
  })
}
