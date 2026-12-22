// zip-leser.mjs — eigener ZIP-Leser der Endkontrolle (v1.7, Querfund #10 aus Ausgaben-Tracker run-3; Vorlage Sachwert-Tresor v3.13 patch-hardening.mjs).
// APK und Beispiel-ZIP lesen mobile/build-apk.sh, mobile/apk-bytecode.sh, desktop/build-desktop.sh und make-release.sh (Fassung AUS DEM TAG) NUR hierüber
// (Aufruf: zip_lesen in release-quellen.sh), nie mit unzip und nie mit Python zipfile: beide nehmen den UTF-8-Namen aus dem Zusatzfeld 0x7075, Android,
// aapt und apksigner den Rohnamen. Eine präparierte APK zeigte der Prüfung sonst das Original, dem Gerät etwas anderes.
// readZip wortgleich aus der Vorlage (bei einer Änderung dort hier nachziehen). Ablehnregeln: kein Zusatzfeld und kein Kommentar im Central Directory,
// Local Header = CD (Name, Methode, Flags, CRC, Größen), Flags nur Bit 11, Methode 0/8, kein ZIP64, nicht mehrteilig, Namen [A-Za-z0-9._-/] ohne //, ./, ../,
// führenden / und Ordner-Einträge, keine doppelten Namen, lückenlos in CD-Reihenfolge ab 0 bis zum Signing Block, lokales Zusatzfeld nur Null-Füllung
// (Ausrichtung), Länge, CRC und Deflate-Verbrauch jedes Eintrags. Die veröffentlichte v1.6 besteht unverändert (548 Einträge, gemessen 22.12.2026).
//   --zip-liste <zip>            Rohnamen in Dateireihenfolge
//   --zip-summen <zip>           „sha256  Name“ je Eintrag, nach Namen sortiert (Bytefolge wie LC_ALL=C sort)
//   --zip-cat <zip> <name>       Inhalt eines Eintrags
//   --zip-dex <zip> <ordner>     classes*.dex der Wurzel in einen vorhandenen, leeren Ordner; gibt die Namen aus
//   --zip-assets <zip> <ordner>  ebenso alles unter assets/
//   --sig-block <apk>            IDs im APK Signing Block, je Zeile eine („kein“ ohne Block); Füllung nur aus Nullen, sonst Abbruch
// Braucht node ab 22.2 (zlib.crc32); jeder Fehler endet mit Exit 1.
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync } from 'node:fs';
import { inflateRawSync, crc32 } from 'node:zlib';
import { createHash } from 'node:crypto';

function readZip(apk) {
  const b = readFileSync(apk), e = b.length - 22, bad = (m) => { throw new Error(`ZIP-Aufbau: ${m}`); };
  if (e < 0 || b.readUInt32LE(e) !== 0x06054b50 || b.readUInt16LE(e + 20) !== 0) bad('EOCD nicht am Dateiende');
  const n = b.readUInt16LE(e + 10), cdSize = b.readUInt32LE(e + 12), cdOff = b.readUInt32LE(e + 16);
  if (b.readUInt16LE(e + 4) || b.readUInt16LE(e + 6) || b.readUInt16LE(e + 8) !== n || n === 0xffff || cdOff === 0xffffffff) bad('mehrteilig/ZIP64');
  if (cdOff + cdSize !== e) bad('Central Directory endet nicht an der EOCD');
  let dataEnd = cdOff;   // Ende der Einträge = Beginn des Signing Blocks (falls vorhanden), sonst des Central Directory
  if (cdOff >= 32 && b.toString('latin1', cdOff - 16, cdOff) === 'APK Sig Block 42') {
    const sz = Number(b.readBigUInt64LE(cdOff - 24)); dataEnd = cdOff - sz - 8;
    if (dataEnd < 0 || Number(b.readBigUInt64LE(dataEnd)) !== sz) bad('Kopf des Signing Blocks');
  }
  const entries = [], seen = new Set();
  let p = cdOff, next = 0;
  for (let i = 0; i < n; i++) {
    if (p + 46 > e || b.readUInt32LE(p) !== 0x02014b50) bad(`Central-Directory-Eintrag ${i}`);
    const flags = b.readUInt16LE(p + 8), meth = b.readUInt16LE(p + 10), crc = b.readUInt32LE(p + 16), csz = b.readUInt32LE(p + 20), usz = b.readUInt32LE(p + 24);
    const nl = b.readUInt16LE(p + 28), xl = b.readUInt16LE(p + 30), cl = b.readUInt16LE(p + 32), lho = b.readUInt32LE(p + 42);
    const name = b.toString('latin1', p + 46, p + 46 + nl);
    if (xl || cl) bad(`Zusatzfeld/Kommentar im Central Directory (${name})`);
    if (flags & ~0x0800) bad(`Flags ${flags} (${name}; verschlüsselt, Data Descriptor …)`);   // nur Bit 11 (UTF-8-Name) erlaubt — Namen sind ohnehin ASCII
    if (meth !== 0 && meth !== 8) bad(`Methode ${meth} (${name})`);
    if (!/^[A-Za-z0-9._-]+(\/[A-Za-z0-9._-]+)*$/.test(name) || /(^|\/)\.{1,2}(\/|$)/.test(name)) bad(`Eintragsname nicht eindeutig lesbar oder Ordner-Eintrag (${JSON.stringify(name)})`);
    const key = name.replace(/\/$/, '');
    if (seen.has(key)) bad(`Eintragsname doppelt (${name})`);
    seen.add(key);
    if (lho + 30 > cdOff || b.readUInt32LE(lho) !== 0x04034b50) bad(`Local Header (${name})`);
    const lnl = b.readUInt16LE(lho + 26), lxl = b.readUInt16LE(lho + 28), start = lho + 30 + lnl + lxl;
    if (b.toString('latin1', lho + 30, lho + 30 + lnl) !== name || b.readUInt16LE(lho + 8) !== meth || b.readUInt16LE(lho + 6) !== flags
      || b.readUInt32LE(lho + 14) !== crc || b.readUInt32LE(lho + 18) !== csz || b.readUInt32LE(lho + 22) !== usz) bad(`Local Header ≠ Central Directory (${name})`);
    if (b.subarray(lho + 30 + lnl, start).some((x) => x !== 0)) bad(`lokales Zusatzfeld ist nicht nur Null-Füllung (${name})`);
    if (lho !== next) bad(`Eintrag nicht lückenlos in CD-Reihenfolge (${name})`);
    next = start + csz;
    if (next > dataEnd) bad(`Daten im Signing Block oder Central Directory (${name})`);
    entries.push({ name, meth, crc, csz, usz, start });
    p += 46 + nl;
  }
  if (p !== cdOff + cdSize) bad('Länge des Central Directory');
  if (next !== dataEnd) bad('Lücke zwischen dem letzten Eintrag und dem Signing Block');
  const data = (en) => {
    const raw = b.subarray(en.start, en.start + en.csz);
    let out = raw;
    if (en.meth === 8) { const r = inflateRawSync(raw, { info: true }); out = r.buffer;
      if (r.engine.bytesWritten !== en.csz) throw new Error(`ZIP-Aufbau: Deflate-Strom von ${en.name} verbraucht nicht genau ${en.csz} Bytes`); }
    if (out.length !== en.usz || (crc32(out) >>> 0) !== en.crc) throw new Error(`ZIP-Aufbau: Inhalt von ${en.name} (Länge/CRC)`);
    return out;
  };
  const inhalt = entries.map((en) => data(en));   // JEDEN Eintrag sofort prüfen (Länge, CRC, Deflate-Verbrauch), nicht erst beim Lesen
  return { names: entries.map((x) => x.name), get: (name) => { const i = entries.findIndex((x) => x.name === name); return i < 0 ? null : inhalt[i]; } };
}
// APK Signing Block, wortgleich aus der Vorlage: IDs in Dateireihenfolge, Längen und Ende müssen aufgehen
function sigBlock(apk) {
  const b = readFileSync(apk), e = b.length - 22;
  if (e < 0 || b.readUInt32LE(e) !== 0x06054b50 || b.readUInt16LE(e + 20) !== 0) throw new Error('EOCD nicht am Dateiende');
  const cd = b.readUInt32LE(e + 16);
  if (cd > e) throw new Error('Central Directory hinter der EOCD');
  if (cd < 32 || b.toString('latin1', cd - 16, cd) !== 'APK Sig Block 42') return ['kein'];
  const sz = Number(b.readBigUInt64LE(cd - 24)), st = cd - sz - 8;
  if (st < 0 || Number(b.readBigUInt64LE(st)) !== sz) throw new Error('Kopf des Signing Blocks');
  const ids = [];
  let p = st + 8;
  while (p < cd - 24) {
    const len = Number(b.readBigUInt64LE(p));
    if (len < 4 || p + 8 + len > cd - 24) throw new Error('Paar im Signing Block');
    const id = b.readUInt32LE(p + 8).toString(16).padStart(8, '0');
    if (id === '42726577' && (b.subarray(p + 12, p + 8 + len).some((x) => x !== 0) || (sz + 8) % 4096 !== 0)) throw new Error('Füllung des Signing Blocks nicht nur Nullen bzw. nicht auf 4096 gerundet');
    ids.push(id); p += 8 + len;
  }
  if (p !== cd - 24) throw new Error('Ende des Signing Blocks');
  return ids;
}
const MODUS = process.argv[2] || '';
const a = process.argv.slice(3), leer = (d) => { if (!existsSync(d) || readdirSync(d).length) throw new Error(`Zielordner fehlt oder ist nicht leer: ${d}`); };
try {
  if (MODUS === '--zip-liste' && a.length === 1) process.stdout.write(readZip(a[0]).names.join('\n') + '\n');
  else if (MODUS === '--zip-summen' && a.length === 1) {   // „sha256  Name“ je Eintrag, nach Namen sortiert (Bytefolge wie LC_ALL=C sort)
    const z = readZip(a[0]);
    process.stdout.write([...z.names].sort((x, y) => (x < y ? -1 : x > y ? 1 : 0)).map((nm) => createHash('sha256').update(z.get(nm)).digest('hex') + '  ' + nm).join('\n') + '\n');
  } else if (MODUS === '--zip-cat' && a.length === 2) {
    const d = readZip(a[0]).get(a[1]); if (!d) throw new Error(`Eintrag fehlt: ${a[1]}`); process.stdout.write(d);
  } else if ((MODUS === '--zip-dex' || MODUS === '--zip-assets') && a.length === 2) {   // dex der Wurzel bzw. alles unter assets/ in einen leeren Ordner
    const z = readZip(a[0]), re = MODUS === '--zip-dex' ? /^classes\d*\.dex$/ : /^assets\//, out = [];
    leer(a[1]);
    for (const nm of z.names.filter((x) => re.test(x))) { const f = a[1] + '/' + nm; mkdirSync(f.slice(0, f.lastIndexOf('/')), { recursive: true }); writeFileSync(f, z.get(nm), { flag: 'wx' }); out.push(nm); }
    process.stdout.write(out.sort().join('\n') + (out.length ? '\n' : ''));
  } else if (MODUS === '--sig-block' && a.length === 1) { readZip(a[0]); process.stdout.write(sigBlock(a[0]).join('\n') + '\n');
  } else throw new Error(`unbekannter Prüfmodus oder falsche Argumente: ${process.argv.slice(2).join(' ')}`);
} catch (err) { process.stderr.write(`FEHLER: ${err.message}\n`); process.exit(1); }
