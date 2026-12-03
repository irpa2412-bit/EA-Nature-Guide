export function normalizeSearch(value:string):string {
  return value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLocaleLowerCase();
}
export function matchesSearch(query:string,fields:string[]):boolean {
  const q=normalizeSearch(query.trim());
  return !q || normalizeSearch(fields.join(' ')).includes(q);
}
