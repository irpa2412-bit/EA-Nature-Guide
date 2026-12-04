export type CommonNameRecord = {
  name?: string | null;
  language?: string | null;
  source?: string | null;
  source_url?: string | null;
  licence?: string | null;
  primary?: boolean;
  descriptive?: boolean;
};
export type CommonNameSpecies = {
  primary_english_name?: string | null;
  primary_swahili_name?: string | null;
  names?: CommonNameRecord[] | null;
};
function normalizedLanguage(value: unknown): string | null {\n  const base=String(value ?? '').trim().toLowerCase().replaceAll('_','-').split('-')[0];\n  if (!base || base === 'und' || base === 'unknown') return null;\n  if (base === 'eng') return 'en';\n  if (base === 'swa') return 'sw';\n  return /^[a-z]{2,3}$/.test(base) ? base : null;\n}\nfunction entries(species: CommonNameSpecies): CommonNameRecord[] {
  return (species.names ?? []).filter((entry): entry is CommonNameRecord =>
    Boolean(entry && typeof entry.name === 'string' && entry.name.trim() &&
      normalizedLanguage(entry.language) !== null &&
      typeof entry.source === 'string' && entry.source.trim() &&
      typeof entry.source_url === 'string' && /^https:\/\//i.test(entry.source_url)),
  );
}
export function verifiedCommonNames(species: CommonNameSpecies): { en: string; sw: string } {
  const rows=entries(species);
  const choose=(language:'en'|'sw')=>rows.find(x=>normalizedLanguage(x.language)===language&&x.primary)?.name?.trim()
    ?? rows.find(x=>normalizedLanguage(x.language)===language)?.name?.trim() ?? '';
  return {en:choose('en'),sw:choose('sw')};
}
export function hasVerifiedCommonName(species: CommonNameSpecies): boolean { return entries(species).length>0; }
export function primaryCommonName(species: CommonNameSpecies, preferred:'en'|'sw'='en'): string {
  const names=verifiedCommonNames(species);
  return names[preferred] || names[preferred==='en'?'sw':'en'] || entries(species)[0]?.name?.trim() || '';
}
export function commonNamePair(species: CommonNameSpecies): string {
  const names=verifiedCommonNames(species);
  if(names.en&&names.sw&&names.en!==names.sw)return names.en+' · '+names.sw;
  return names.en||names.sw||entries(species)[0]?.name?.trim()||'';
}
export function verifiedCommonNameSearchFields(species: CommonNameSpecies): string[] {
  return [...new Set(entries(species).map(x=>x.name?.trim()).filter((x):x is string=>Boolean(x)))];
}
