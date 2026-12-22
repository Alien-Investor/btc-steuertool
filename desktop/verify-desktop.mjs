// verify-desktop.mjs — prüft die ECHTE Desktop-Hülle (main.js + preload.js) mit dem gepinnten Electron.
// Läuft außerhalb des Flatpaks mit --no-sandbox (die Chromium-Sandbox braucht hier den Flatpak-Käfig); geprüft wird die Hülle,
// nicht der Käfig — Netz/Dateisystem des Käfigs prüft die Endkontrolle von build-desktop.sh.
// Das Prüfprogramm test/harness.cjs läuft IN der Hülle (keine Fernsteuerung). Reports müssen byte-gleich zur CLI sein.
// Voraussetzung: einmal build-desktop.sh (lädt das Electron-Archiv in den Cache).    Aufruf: node desktop/verify-desktop.mjs
import { spawn, execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, rmSync, cpSync, writeFileSync, existsSync, readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';
const D=path.dirname(new URL(import.meta.url).pathname), ROOT=path.dirname(D), B=path.join(D,'build');
const BUILD_SH=readFileSync(path.join(D,'build-desktop.sh'),'utf8');
// genau eine Zuweisung je Variable: bash nähme bei zweien die letzte, ein match die erste (Release-Audit v1.5 R1 a-A7)
const one=re=>{ const m=[...BUILD_SH.matchAll(re)]; return m.length===1?m[0][1]:undefined; };
const EL_VER=one(/^EL_VER="([0-9]+\.[0-9]+\.[0-9]+)"$/gm), EL_SHA=one(/^EL_SHA="([0-9a-f]{64})"/gm);
// jede Form zählt: eingerückt, export/readonly/declare, += (Release-Audit R2-2 H-1)
if((BUILD_SH.match(/^\s*(export\s+|readonly\s+|declare\s+\S*\s*|local\s+)?EL_(VER|SHA)\+?=/gm)||[]).length!==2){ console.error('FEHLER: EL_VER/EL_SHA nicht genau einmal in desktop/build-desktop.sh'); process.exit(2); }
if(!EL_VER||!EL_SHA){ console.error('FEHLER: EL_VER/EL_SHA nicht in desktop/build-desktop.sh gefunden'); process.exit(2); }
const ZIP=path.join(process.env.HOME,'.cache/btc-steuertool-desktop',`electron-v${EL_VER}-linux-x64.zip`);
const EL_DIR=path.join(B,'test-electron'), APP=path.join(B,'test-app'), EL=path.join(EL_DIR,'electron');
const TMP=path.join(B,'test-home'), REF=path.join(B,'test-ref');
let ok=0, bad=0; const t=(c,m,info)=>{ if(c){ ok++; console.log('  ✓',m,info!==undefined&&info!==null?JSON.stringify(info):''); } else { bad++; console.log('  ✗',m,info!==undefined&&info!==null?JSON.stringify(info):''); } };
if(!existsSync(ZIP)){ console.error('FEHLER: '+ZIP+' fehlt — erst desktop/build-desktop.sh'); process.exit(2); }
// Geprüft wird der gepinnte Archiv-Hash wie in build-desktop.sh — sonst liefe die Prüfung gegen ein beliebiges Archiv dieses Namens
const ZIP_BYTES=readFileSync(ZIP);   // genau diese Bytes werden unten entpackt (v1.7), nicht der Stand des Caches Sekunden später
{ const h=createHash('sha256').update(ZIP_BYTES).digest('hex');
  if(h!==EL_SHA){ console.error('FEHLER: Hash von '+ZIP+' ist '+h+', gepinnt '+EL_SHA); process.exit(2); } }

// Aufbau: web/dist frisch, unveränderte Hülle + Prüfprogramm, Electron aus dem gepinnten Archiv (ohne Fuses — sonst kein fremder Einstieg)
execFileSync(path.join(ROOT,'web','build.sh'),{stdio:'ignore'});
const elVer=()=>{ try{ return readFileSync(path.join(EL_DIR,'version'),'utf8').trim(); }catch(_){ return ''; } };
// Bei JEDEM Lauf frisch aus dem geprüften Archiv: ein vorhandenes test-electron/ mit passender version-Datei konnte ein beliebiges Programm
// sein, das 44.7.2 meldet (Release-Audit v1.5 R1 a-A1)
rmSync(EL_DIR,{recursive:true,force:true}); mkdirSync(EL_DIR,{recursive:true}); writeFileSync(EL_DIR+'.zip',ZIP_BYTES); execFileSync('/usr/bin/unzip',['-q',EL_DIR+'.zip','-d',EL_DIR]); rmSync(EL_DIR+'.zip');
if(elVer()!==EL_VER){ console.error('FEHLER: entpackte Engine ist '+elVer()+', erwartet '+EL_VER); process.exit(2); }
rmSync(APP,{recursive:true,force:true}); mkdirSync(APP,{recursive:true});
for(const f of ['main.js','preload.js','atomic.js','icon.png']) cpSync(path.join(D,f),path.join(APP,f));
cpSync(path.join(D,'test','harness.cjs'),path.join(APP,'harness.cjs')); cpSync(path.join(ROOT,'web','dist'),path.join(APP,'www'),{recursive:true});
writeFileSync(path.join(APP,'package.json'),JSON.stringify({name:'btc-steuertool',productName:'BTC Steuertool',version:'0.0.0-test',main:'harness.cjs',private:true}));
rmSync(TMP,{recursive:true,force:true}); mkdirSync(TMP,{recursive:true});
const ENV={...process.env, XDG_DATA_HOME:path.join(TMP,'data'), XDG_CONFIG_HOME:path.join(TMP,'config'), ST_OUT:TMP, ST_EL_VER:EL_VER};

// CLI-Referenz: dieselben Beispieldaten, --all --nachweis --csv
rmSync(REF,{recursive:true,force:true}); cpSync(path.join(ROOT,'examples'),path.join(REF,'examples'),{recursive:true});
rmSync(path.join(REF,'examples','reports'),{recursive:true,force:true});
execFileSync('python3',[path.join(ROOT,'src','main.py'),'--all','--nachweis','--csv','--data-dir',path.join(REF,'examples')],{stdio:'ignore'});

// Jeder Schritt in eigener Prozessgruppe (v1.6, Querfund Alien Pass v1.23 H-4): beim Zeitlimit traf SIGKILL nur den Hauptprozess, Chromium-Kinder
// (Zygote, GPU, Renderer) konnten weiterlaufen und spätere Schritte stören. Nach jedem Schritt wird die Gruppe geprüft und geräumt; ein Rest zählt
// als Fehler. Bei Strg+C/TERM/HUP werden alle noch offenen Gruppen beendet.
const gruppe=pg=>{ const r=[]; for(const p of readdirSync('/proc')){ if(!/^\d+$/.test(p)) continue;
  try{ const s=readFileSync('/proc/'+p+'/stat','utf8'), f=s.slice(s.lastIndexOf(')')+2).split(' '); if(f[0]!=='Z'&&+f[2]===pg) r.push(+p); }catch(_){} } return r; };
const offen=new Set();
const raeumen=pg=>{ const n=gruppe(pg).length; try{ process.kill(-pg,'SIGCONT'); process.kill(-pg,'SIGKILL'); }catch(_){} offen.delete(pg); return n; };
for(const s of ['SIGINT','SIGTERM','SIGHUP']) process.on(s,()=>{ for(const pg of offen) raeumen(pg); process.exit(130); });
function spawnGruppe(cmd,args,opts,timeout){ return new Promise(res=>{
  const t0=Date.now(), pr=spawn(cmd,args,{...opts,detached:true}); offen.add(pr.pid);
  let out='', err=''; pr.stdout.on('data',d=>out+=d); pr.stderr.on('data',d=>err+=d);
  const kill=setTimeout(()=>{ try{ process.kill(-pr.pid,'SIGKILL'); }catch(_){} },timeout);
  pr.on('exit',(code,sig)=>{ clearTimeout(kill); if(sig) err+='\nSIGNAL '+sig;
    // eine Sekunde Zeit für das normale Ende der Kinder, dann gilt jeder verbliebene Prozess der Gruppe als Rest
    setTimeout(()=>{ const rest=raeumen(pr.pid); if(rest) err+='\nRESTE '+rest; res({code,out,err,ms:Date.now()-t0}); },1000); });
}); }
async function run(step,extra=[],opts={}){
  const r=await spawnGruppe(EL,['--no-sandbox',...extra,APP],{env:{...ENV,ST_STEP:step,...(opts.env||{})}},opts.timeout||180000);
  return {...r, rs:r.out.split('\n').filter(l=>l.startsWith('R ')).map(l=>JSON.parse(l.slice(2)))}; }
// Ein Schritt zählt nur mit Endmarke „Schritt vollständig“ und ohne Signal/Zeitlimit — ein stilles vorzeitiges Ende bliebe sonst grün
// (Querfund Alien Notes v1.7 A-4, Alien Pass v1.18 C P1-a)
const report=r=>{ if(/SIGNAL/.test(r.err)) t(false,'Schritt abgebrochen (Signal/Zeitlimit)',{ms:r.ms});
  if(/\nRESTE /.test(r.err)) t(false,'Prozesse des Schritts liefen nach dem Ende weiter (geräumt)',r.err.match(/\nRESTE (\d+)/)[1]);
  if(!r.rs.length) t(false,'keine Ergebnisse (Exit '+r.code+')',r.err.split('\n').filter(l=>/error|Error|FATAL|SIGNAL/.test(l)).slice(0,5)); r.rs.forEach(x=>t(x.ok,x.name,x.info));
  if(r.rs.length&&!r.rs.some(x=>x.name==='Schritt vollständig')) t(false,'Schritt ohne Endmarke — Prüfprogramm vorzeitig beendet',{ms:r.ms}); };

console.log('[1] Härtung, Weiche, Rechenkern, Links, Speichern');
{ const r=await run('handbuch'); report(r); }   // Scrollbalken, Mausrad und Markieren in Handbuch und Bug-Dialog (v1.7)
{ const r=await run('fresh'); report(r);
  // Die version-Datei des Archivs reicht nicht: die laufende Hülle selbst muss die gepinnte Engine melden
  const ev=r.rs.find(x=>x.name==='Engine-Version');
  t(!!ev&&ev.info===EL_VER,'laufende Hülle meldet Electron '+EL_VER,ev?ev.info:'keine Angabe'); }
console.log('[2] Reports byte-gleich zur CLI (--all --nachweis --csv)');
{ const f=path.join(TMP,'reports.json');
  if(!existsSync(f)) t(false,'keine Reports aus [1]');
  else { const rep=JSON.parse(readFileSync(f,'utf8')), refDir=path.join(REF,'examples','reports');
    const n=s=>s.replace(/\r\n/g,'\n').replace(/\n+$/,'');
    const refs=readdirSync(refDir);
    t(refs.length>0&&refs.every(x=>x in rep),'alle '+refs.length+' CLI-Reports vorhanden',refs.filter(x=>!(x in rep)));
    t(Object.keys(rep).every(x=>refs.includes(x)),'keine zusätzlichen Reports',Object.keys(rep).filter(x=>!refs.includes(x)));
    const diff=refs.filter(x=>x in rep&&n(readFileSync(path.join(refDir,x),'utf8'))!==n(rep[x]));
    t(diff.length===0,'Inhalte identisch',diff); } }
console.log('[3] Volle Platte (ulimit, atomic.js einzeln — Chromium selbst stürzt unter ulimit ab)');
{ // eigenes Zeitlimit (v1.6): vorher konnte dieser Schritt ewig hängen
  const r=await spawnGruppe('bash',['-c','trap "" XFSZ; ulimit -f 64; exec node "$0" "$1"',path.join(D,'test','atomic-test.cjs'),path.join(TMP,'atomic')],{},60000);
  report({...r, rs:r.out.split('\n').filter(l=>l.startsWith('R ')).map(l=>JSON.parse(l.slice(2)))}); }
console.log('[4] Nur eine Instanz');
const first=run('hold',[],{env:{ST_HOLD:'9000'}}); await new Promise(r=>setTimeout(r,3500));
const second=await run('hold',[],{env:{ST_HOLD:'1000'},timeout:15000});
const rest=r=>/\nRESTE /.test(r.err);
t(second.rs.length===0&&second.ms<8000&&!rest(second),'zweite Instanz beendet sich sofort ohne Fenster (ohne Reste)',{ms:second.ms,rs:second.rs.length});
const f1=await first; t(f1.rs.some(x=>x.name==='läuft')&&!rest(f1),'erste Instanz lief weiter (ohne Reste)');
console.log('[5] Fernsteuerung verweigert');
for(const sw of ['--remote-debugging-port=9339','--remote-debugging-pipe']){
  const r=await run('hold',[sw],{timeout:15000}); t(r.code===1&&r.rs.length===0&&!rest(r),sw+' → Abbruch mit Exit 1 (ohne Reste)',{code:r.code,rs:r.rs.length}); }

console.log(`\n${ok} OK, ${bad} Fehler`);
process.exit(bad?1:0);
