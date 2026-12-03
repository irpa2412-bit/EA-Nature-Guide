import { readFile, writeFile } from 'node:fs/promises';
import { Resvg } from '@resvg/resvg-js';
const source=await readFile(new URL('../public/icon-512.svg',import.meta.url),'utf8');
for (const [name,size] of [['icon-192.png',192],['icon-512.png',512],['maskable-512.png',512],['apple-touch-icon.png',180]]) {
  const png=new Resvg(source,{fitTo:{mode:'width',value:size},background:'#244b37'}).render().asPng();
  await writeFile(new URL('../public/'+name,import.meta.url),png);
}
