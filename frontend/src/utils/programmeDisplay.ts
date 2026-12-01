/** English-first display labels for imported university programme records.
 * The original institution/programme names are never changed in the database.
 * Hand-reviewed titles are limited to known examples. Unknown non-English titles
 * get an explicitly GENERIC English subject label plus the real official title;
 * that generic label must not be represented as a translation.
 */
export type ProgrammeDisplayLanguage = 'en' | 'original'

/** Use only where a separate fictional-data label is visible. */
export function withoutDemoSuffix(value: string): string {
  return value.replace(/\s*(?:—|–|-)?\s*(?:\[FICTIONAL DEMO\]|SYNTHETIC DEMO)\s*$/i, '').trim()
}

const englishTitles: Record<string, string> = {
  'Máster en Laboratorio Avanzado de Química': "Master's in Advanced Chemistry Laboratory",
  'Máster en Comunicación Social': "Master's in Social Communication",
  'Máster en Estudios sobre Mujeres, Feminismos y Género en Humanidades': "Master's in Women's Studies, Feminisms and Gender in the Humanities",
  'Máster en Historia del Arte y Cultura Visual': "Master's in Art History and Visual Culture",
  'Máster en Estudios Ingleses Avanzados': "Master's in Advanced English Studies",
  'Máster en Biotecnología Industrial y Agroalimentaria': "Master's in Industrial and Agri-Food Biotechnology",
  'Máster en Enseñanza de la Lengua y la Literatura Española Profesorado ELE': "Master's in Teaching Spanish Language and Literature (Spanish as a Foreign Language)",
  'Máster en Uso Sostenible de Recursos Naturales y Servicios Ecosistémicos': "Master's in Sustainable Use of Natural Resources and Ecosystem Services",
  'Máster en Mejora Genética de Plantas': "Master's in Plant Breeding",
  'Máster en Estudios Avanzados en Historia: el Mundo Mediterráneo Occidental': "Master's in Advanced Historical Studies: The Western Mediterranean",
  'SCIENCE POLITIQUE — M1 Action Publique et Stratégies France-International : M2 études stratégiques': "Political Science — M1 Public Action and France–International Strategies: M2 Strategic Studies",
  'SCIENCE POLITIQUE — M1 Action Publique et Stratégies France-International : M2 Politiques commerciales avec les pays émergents': "Political Science — M1 Public Action and France–International Strategies: M2 Trade Policies with Emerging Countries",
}

const enTitles = new Map(Object.entries(englishTitles).map(([key, value]) => [normalize(key), value]))
const universityAliases = new Map([
  [normalize('Universidad de Almería'), 'University of Almería'],
  [normalize('Université Sorbonne Paris Nord'), 'Sorbonne Paris Nord University'],
])

function normalize(value: string): string {
  return value.normalize('NFKC').trim().replace(/\s+/g, ' ').replace(/[—–]/g, '-').toLocaleLowerCase()
}

export function englishUniversityName(original?: string | null): string {
  if (!original) return 'University not identified'
  return universityAliases.get(normalize(original)) ?? original
}

export function englishCountry(code: string): string {
  const region = (code || '').trim().toUpperCase()
  if (!region) return 'Country unavailable'
  try { return new Intl.DisplayNames(['en'], { type: 'region' }).of(region) || region }
  catch { return region }
}

function englishSubject(field?: string | null): string | null {
  if (!field) return null
  const subjects: Record<string, string> = {
    'Ciencias': 'Science',
    'Artes y Humanidades': 'Arts and Humanities',
    'Ciencias Sociales y Jurídicas': 'Social Sciences and Law',
    'Ingeniería y Arquitectura': 'Engineering and Architecture',
    'Ciencias de la Salud': 'Health Sciences',
    'Droit, sciences politiques': 'Law and Political Science',
    'Sciences': 'Science',
  }
  return subjects[field.trim()] ?? (/^[\x20-\x7e]+$/.test(field) ? field : null)
}

function likelyNonEnglish(name: string): boolean {
  // This is only a conservative display hint, not language detection.
  return /^(máster|maestría|master universitario|licenciatura)\b/i.test(name)
    || /\b(études|sciences politiques|ingénierie|économie|développement|parcours|enseignement|langues et|droit des)\b/i.test(name)
    || /\b(enseñanza|estudios|recursos naturales|comunicación|mejora genética|biotecnología|historia del arte)\b/i.test(name)
}

export interface ProgrammeDisplayTitle {
  title: string
  official: string
  /** 'translated' = curated display translation; 'category' = general English field label, NOT translation. */
  kind: 'translated' | 'category' | 'official'
}

/** English is the default. All official titles remain visible for transparent evidence review. */
export function programmeDisplayTitle(
  officialName: string,
  academicField?: string | null,
  language: ProgrammeDisplayLanguage = 'en',
  degreeLevel: string = 'masters',
): ProgrammeDisplayTitle {
  const official = officialName?.trim() || 'Programme title unavailable'
  if (language === 'original') return { title: official, official, kind: 'official' }
  const translated = enTitles.get(normalize(official))
  if (translated) return { title: translated, official, kind: 'translated' }
  if (likelyNonEnglish(official)) {
    const subject = englishSubject(academicField)
    const category = degreeLevel === "phd" ? "PhD programme" : "Master’s programme"
    return {
      title: subject ? `${category} · ${subject}` : category,
      official,
      kind: 'category',
    }
  }
  return { title: official, official, kind: 'official' }
}

export function universityInitials(university?: string | null): string {
  const words = englishUniversityName(university).replace(/[^\p{L}\p{N} ]/gu, '').split(/\s+/).filter(Boolean)
  const substantial = words.filter((word) => !['of', 'de', 'the', 'da', 'des', 'la'].includes(word.toLowerCase()))
  return (substantial.length ? substantial : words).slice(0, 2).map((word) => word.slice(0, 1).toUpperCase()).join('') || 'U'
}
