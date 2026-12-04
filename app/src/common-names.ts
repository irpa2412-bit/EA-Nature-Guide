export type CommonNameRecord = {
  name?: string | null;
  language?: string | null;
  source?: string | null;
  source_url?: string | null;
  licence?: string | null;
  primary?: boolean;
};

export type CommonNameSpecies = {
  primary_english_name?: string | null;
  primary_swahili_name?: string | null;
  names?: CommonNameRecord[] | null;
};

const ALLOWED_NAME_LICENCES = new Set([
  'CC0', 'CC0-1.0', 'CC-BY-4.0', 'CC-BY-SA-4.0',
]);

function normalizedLanguage(value: unknown): string | null {
  const language = String(value ?? '').trim().toLowerCase().replaceAll('_', '-');
  const base = language.split('-')[0];
  if (!base || base === 'und' || base === 'unknown') return null;
  if (base === 'eng') return 'en';
  if (base === 'swa') return 'sw';
  return /^[a-z]{2,3}$/.test(base) ? base : null;
}

function verifiedNameEntries(species: CommonNameSpecies): CommonNameRecord[] {
  return (species.names ?? []).filter((entry): entry is CommonNameRecord =>
    Boolean(
      entry &&
      typeof entry.name === 'string' &&
      entry.name.trim() &&
      normalizedLanguage(entry.language) &&
      typeof entry.source === 'string' &&
      entry.source.trim() &&
      typeof entry.source_url === 'string' &&
      /^https:\/\//i.test(entry.source_url) &&
      ALLOWED_NAME_LICENCES.has(String(entry.licence ?? '').trim()),
    ),
  );
}

export function verifiedCommonNames(species: CommonNameSpecies): { en: string; sw: string } {
  const verified = verifiedNameEntries(species);
  const choose = (language: 'en' | 'sw') => {
    const rows = verified.filter(entry => normalizedLanguage(entry.language) === language);
    const primary = rows.find(entry => entry.primary === true);
    const selected = primary ?? rows[0];
    return selected?.name?.trim() ?? '';
  };
  return { en: choose('en'), sw: choose('sw') };
}

export function hasVerifiedCommonName(species: CommonNameSpecies): boolean {
  return verifiedNameEntries(species).length > 0;
}

export function primaryCommonName(species: CommonNameSpecies, preferred: 'en' | 'sw' = 'en'): string {
  const names = verifiedCommonNames(species);
  if (names[preferred] || names[preferred === 'en' ? 'sw' : 'en']) {
    return names[preferred] || names[preferred === 'en' ? 'sw' : 'en'];
  }
  return verifiedNameEntries(species)[0]?.name?.trim() ?? '';
}

export function commonNamePair(species: CommonNameSpecies): string {
  const names = verifiedCommonNames(species);
  if (names.en && names.sw && names.en !== names.sw) return names.en + ' · ' + names.sw;
  return names.en || names.sw || verifiedNameEntries(species)[0]?.name?.trim() || '';
}

export function verifiedCommonNameSearchFields(species: CommonNameSpecies): string[] {
  return [...new Set(verifiedNameEntries(species).map(entry => entry.name?.trim()).filter((name): name is string => Boolean(name)))];
}
