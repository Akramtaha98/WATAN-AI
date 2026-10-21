// Optional regeneration: node scripts/build-brand-assets.mjs /path/to/sharp
// Generated PNG/ICO assets are committed; normal builds need no native renderer.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
const require=createRequire(import.meta.url);
const sharp=require(process.argv[2] || 'sharp');
const base=new URL('../frontend/public/',import.meta.url);
const svg=await readFile(new URL('watan-icon.svg',base));
for (const [name,size] of [['favicon-32.png',32],['apple-touch-icon.png',180],['watan-icon-192.png',192],['watan-icon-512.png',512]]) {
  await sharp(svg,{density:384}).resize(size,size).png().toFile(new URL(name,base).pathname);
}
const png=await readFile(new URL('favicon-32.png',base));
const header=Buffer.alloc(22);header.writeUInt16LE(1,2);header.writeUInt16LE(1,4);header[6]=32;header[7]=32;header.writeUInt16LE(1,10);header.writeUInt16LE(32,12);header.writeUInt32LE(png.length,14);header.writeUInt32LE(22,18);
await writeFile(new URL('favicon.ico',base),Buffer.concat([header,png]));
console.log('WATAN brand PNG and ICO assets generated');
