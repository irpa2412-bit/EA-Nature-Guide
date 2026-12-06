export type CommonNameRecord = {
  name?: string | null;
  language?: string | null;
  source?: string | null;
  source_url?: string | null;
  licence?: string | null;
  primary?: boolean;
  descriptive?: boolean;
  manual?: boolean;
};
export type CommonNameSpecies = {
  primary_english_name?: string | null;
  primary_swahili_name?: string | null;
  names?: CommonNameRecord[] | null;
};
function normalizedLanguage(value: unknown): string | null {
  const base=String(value ?? '').trim().toLowerCase().replaceAll('_','-').split('-')[0];
  if (!base || base === 'und' || base === 'unknown') return null;
  if (base === 'eng') return 'en';
  if (base === 'swa') return 'sw';
  return /^[a-z]{2,3}$/.test(base) ? base : null;
}
function entries(species: CommonNameSpecies): CommonNameRecord[] {
  return (species.names ?? []).filter((entry): entry is CommonNameRecord =>
    Boolean(entry && typeof entry.name === 'string' && entry.name.trim() &&
      normalizedLanguage(entry.language) !== null &&
      (typeof entry.source === 'string' && entry.source.trim() &&
      typeof entry.source_url === 'string' && /^https:\/\//i.test(entry.source_url) &&
      typeof entry.licence === 'string' && ['CC0','CC-BY','CC-BY-4.0','CC-BY-SA','CC-BY-SA-4.0','CC-BY-3.0','CC-BY-SA-3.0','Public Domain'].includes(entry.licence.trim()))),
  );
}
export function displayCommonName(record: CommonNameRecord): string {
  const value=record.name?.trim() ?? '';
  return record.descriptive ? value.replace(/\s+\([^()]*\)$/, '').trim() : value;
}
export function verifiedCommonNames(species: CommonNameSpecies): { en: string; sw: string } {
  const rows=entries(species);
  const choose=(language:'en'|'sw')=>{
    const row=rows.find(x=>normalizedLanguage(x.language)===language&&x.primary)
      ?? rows.find(x=>normalizedLanguage(x.language)===language);
    return row ? displayCommonName(row) : '';
  };
  return {en:choose('en'),sw:choose('sw')};
}
export function hasVerifiedCommonName(species: CommonNameSpecies): boolean { return entries(species).length>0; }
export function primaryCommonName(species: CommonNameSpecies, preferred:'en'|'sw'='en'): string {
  const names=verifiedCommonNames(species);
  return names[preferred] || names[preferred==='en'?'sw':'en'] || (entries(species)[0] ? displayCommonName(entries(species)[0]) : '');
}
export function commonNamePair(species: CommonNameSpecies): string {
  const names=verifiedCommonNames(species);
  if(names.en&&names.sw&&names.en!==names.sw)return names.en+' · '+names.sw;
  return names.en||names.sw||(entries(species)[0] ? displayCommonName(entries(species)[0]) : '');
}
export function verifiedCommonNameSearchFields(species: CommonNameSpecies): string[] {
  return [...new Set(entries(species).flatMap(x=>[x.name?.trim(),displayCommonName(x)]).filter((x):x is string=>Boolean(x)))];
}
