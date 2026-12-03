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

function normalizedLanguage(value: unknown): 'en' | 'sw' | null {
  const language = String(value ?? '').trim().toLowerCase();
  if (language === 'en' || language === 'eng') return 'en';
  if (language === 'sw' || language === 'swa') return 'sw';
  return null;
}

export function verifiedCommonNames(species: CommonNameSpecies): { en: string; sw: string } {
  const verified = (species.names ?? []).filter((entry): entry is CommonNameRecord =>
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
  const choose = (language: 'en' | 'sw', legacy: string | null | undefined) => {
    const rows = verified.filter(entry => normalizedLanguage(entry.language) === language);
    const primary = rows.find(entry => entry.primary === true);
    const selected = primary ?? rows[0];
    // A denormalized primary field is accepted only when backed by the same
    // independently sourced and licensed name record.
    if (legacy && selected && selected.name?.trim() === legacy.trim()) return legacy.trim();
    return selected?.name?.trim() ?? '';
  };
  return {
    en: choose('en', species.primary_english_name),
    sw: choose('sw', species.primary_swahili_name),
  };
}

export function hasVerifiedCommonName(species: CommonNameSpecies): boolean {
  const names = verifiedCommonNames(species);
  return Boolean(names.en || names.sw);
}

export function primaryCommonName(species: CommonNameSpecies, preferred: 'en' | 'sw' = 'en'): string {
  const names = verifiedCommonNames(species);
  return names[preferred] || names[preferred === 'en' ? 'sw' : 'en'] || '';
}

export function commonNamePair(species: CommonNameSpecies): string {
  const names = verifiedCommonNames(species);
  return names.en && names.sw && names.en !== names.sw
    ? names.en + ' · ' + names.sw
    : names.en || names.sw;
}

export function verifiedCommonNameSearchFields(species: CommonNameSpecies): string[] {
  const names = verifiedCommonNames(species);
  return [names.en, names.sw].filter(Boolean);
}
