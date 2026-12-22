// Härtet das (regenerierbare) Capacitor-Projekt mobile/android idempotent. Läuft in build-apk.sh nach `npx cap sync`.
// Vorlage Alien Pass (patch-hardening.mjs), ohne dessen Passwort-Teile (Autofill, Biometrie, Zwischenablage).
//   1) Manifest: keine INTERNET-Berechtigung, allowBackup=false, dataExtractionRules (nichts sichern)
//   2) MainActivity: FLAG_SECURE, WebView-Einstellungen enger als Capacitor-Standard, CSP-Header auch für den Worker
//   3) Plugin SaveFile: Speichern über den Android-Speichern-Dialog (SAF ACTION_CREATE_DOCUMENT) — einzige Brücke zur Seite
//   (dazu 1a: keine verschlüsselte Bibliotheksliste für Google im Signing Block)
//   4) Plugin LinkGuard: keine Navigation; nur die feste Link-Liste und mailto an kontakt@ gehen nach außen
// Link-Liste und CSP kommen aus desktop/main.js (eine Quelle für Flatpak und APK).
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync } from 'node:fs';

const die = m => { console.error('FEHLER: ' + m + ' — Build abgebrochen!'); process.exit(1); };
const jstr = s => '"' + s.replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"';

// ── Quelle: desktop/main.js ──
const MAINJS = readFileSync('../desktop/main.js', 'utf8');
const linksSrc = (MAINJS.match(/const LINKS=new Set\(\[([\s\S]*?)\]\)/) || [])[1] || die('LINKS in desktop/main.js nicht gefunden');
const LINKS = [...linksSrc.matchAll(/'([^']+)'/g)].map(m => m[1]);
if (LINKS.length < 3 || !LINKS.every(u => u.startsWith('https://'))) die('Link-Liste aus desktop/main.js unplausibel');
const MAIL = (MAINJS.match(/const MAIL='([^']+)', MAIL_MAX=(\d+)/) || []);
if (!MAIL[1]) die('MAIL in desktop/main.js nicht gefunden');
const cspM = MAINJS.match(/const CSP="([^"]+)"\+\s*"([^"]+)";/);
if (!cspM) die('CSP in desktop/main.js nicht gefunden');
const CSP = cspM[1] + cspM[2];
if (!/connect-src 'self'/.test(CSP) || !/worker-src 'self'/.test(CSP)) die('CSP unplausibel');

// ── 1) Manifest ──
const MANIFEST = 'android/app/src/main/AndroidManifest.xml';
let m = readFileSync(MANIFEST, 'utf8');
m = m.replace(/android:allowBackup="true"/g, 'android:allowBackup="false"');
m = m.replace(/^\s*<uses-permission android:name="android\.permission\.INTERNET"\s*\/>\s*$/gm, '');
const XML_DIR = 'android/app/src/main/res/xml';
mkdirSync(XML_DIR, { recursive: true });
writeFileSync(XML_DIR + '/data_extraction_rules.xml', `<?xml version="1.0" encoding="utf-8"?>
<!-- BTC Steuertool: nichts sichern — weder Cloud-Backup noch Geraet-zu-Geraet-Transfer. Die App legt ohnehin keine Nutzerdaten ab. -->
<data-extraction-rules>
    <cloud-backup disableIfNoEncryptionCapabilities="true">
        <exclude domain="root"/><exclude domain="file"/><exclude domain="database"/><exclude domain="sharedpref"/><exclude domain="external"/>
    </cloud-backup>
    <device-transfer>
        <exclude domain="root"/><exclude domain="file"/><exclude domain="database"/><exclude domain="sharedpref"/><exclude domain="external"/>
    </device-transfer>
</data-extraction-rules>
`);
if (!/android:dataExtractionRules=/.test(m)) m = m.replace(/<application\b/, '<application android:dataExtractionRules="@xml/data_extraction_rules"');
writeFileSync(MANIFEST, m);
if (!/android:allowBackup="false"/.test(m) || /android\.permission\.INTERNET/.test(m) || !/android:dataExtractionRules="@xml\/data_extraction_rules"/.test(m))
  die('Manifest-Härtung unvollständig');
if (/<uses-permission/.test(m)) die('Quell-Manifest deklariert eine Berechtigung');

// ── 1a) Kein DEPENDENCY_INFO-Block (v1.7, Querfund Alien Notes run-13 #13): AGP legt sonst eine mit einem Google-Schlüssel verschlüsselte Liste der
//        Bibliotheken in den Signing Block, die niemand außer Google lesen kann. build-apk.sh prüft den Block der fertigen APK.
const GRADLE = 'android/app/build.gradle';
const DEPINFO = '    dependenciesInfo {\n        includeInApk = false\n        includeInBundle = false\n    }\n';
let g = readFileSync(GRADLE, 'utf8');
if (!g.includes(DEPINFO)) g = g.replace(/^android \{\n/m, () => 'android {\n' + DEPINFO);
writeFileSync(GRADLE, g);
if (g.split(DEPINFO).length !== 2 || (g.match(/dependenciesInfo|includeInApk|includeInBundle/g) || []).length !== 3) die('dependenciesInfo nicht genau einmal abgeschaltet');

// ── 1b) config.xml (von cap sync erzeugt): kein Live-Update-Basispfad. Ohne das könnte Seiten-JS über das Kernplugin
//        WebView (setServerBasePath + persistServerBasePath) einen anderen Ordner dauerhaft als App-Ursprung setzen (Audit run-1).
const CONFIG = 'android/app/src/main/res/xml/config.xml';
let cx = readFileSync(CONFIG, 'utf8');
if (!/name="DisableDeploy"/.test(cx)) cx = cx.replace('</widget>', '  <preference name="DisableDeploy" value="true" />\n</widget>');
writeFileSync(CONFIG, cx);
if (!/<preference name="DisableDeploy" value="true" \/>/.test(cx)) die('DisableDeploy fehlt in config.xml');

// ── 2–4) Java ──
const DIR = 'android/app/src/main/java/org/alieninvestor/steuertool';
mkdirSync(DIR, { recursive: true });

writeFileSync(DIR + '/MainActivity.java', `package org.alieninvestor.steuertool;

import android.os.Bundle;
import android.view.WindowManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.BridgeWebViewClient;
import java.util.HashMap;
import java.util.Map;

// Erzeugt von mobile/patch-hardening.mjs — nicht von Hand ändern.
public class MainActivity extends BridgeActivity {
    // Dieselbe CSP wie die Desktop-Hülle (desktop/main.js). Als Antwort-Header gilt sie auch für den Pyodide-Worker;
    // das Meta-Tag in index.html (mobile/build-www.sh) deckt die Seite schon vor dem Tausch des WebViewClient ab.
    static final String CSP = ${jstr(CSP)};

    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(SaveFilePlugin.class);
        registerPlugin(LinkGuardPlugin.class);
        super.onCreate(savedInstanceState);
        // Kein Screenshot/Screen-Recording, keine Vorschau in der App-Übersicht (Steuerzahlen, Bestände)
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        WebView wv = getBridge().getWebView();
        WebSettings s = wv.getSettings();
        s.setGeolocationEnabled(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setSupportMultipleWindows(false);
        s.setAllowFileAccess(false);          // Inhalte kommen nur vom App-eigenen Server (https://localhost), nie über file://
        s.setAllowContentAccess(false);       // kein content:// in der WebView
        getBridge().setWebViewClient(new BridgeWebViewClient(getBridge()) {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                // Capacitors Dateibrücke (/_capacitor_file_/, /_capacitor_content_/) liest beliebige App-Dateien — die GUI braucht sie nie
                String path = request.getUrl().getPath();
                if (path != null && (path.startsWith("/_capacitor_file_") || path.startsWith("/_capacitor_content_"))) {
                    return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", new HashMap<>(), new java.io.ByteArrayInputStream(new byte[0]));
                }
                WebResourceResponse r = super.shouldInterceptRequest(view, request);
                if (r != null) {
                    Map<String, String> h = new HashMap<>();
                    if (r.getResponseHeaders() != null) h.putAll(r.getResponseHeaders());
                    h.put("Content-Security-Policy", CSP);
                    h.put("X-Content-Type-Options", "nosniff");
                    r.setResponseHeaders(h);
                }
                return r;
            }
        });
    }
}
`);

writeFileSync(DIR + '/SaveFilePlugin.java', `package org.alieninvestor.steuertool;

import android.app.Activity;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.util.Base64;
import androidx.activity.result.ActivityResult;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.OutputStream;
import java.util.regex.Pattern;

/** Einzige Brücke zur Seite: save({name, data}) öffnet den Android-Speichern-Dialog (SAF) und schreibt die Bytes an den
 *  gewählten Ort. Gleiche Regeln wie saveFile der Desktop-Hülle: Name ^[\\w.-]{1,120}\\.(txt|csv|zip)$, höchstens 50 MB.
 *  Keine Berechtigung nötig — Android gibt nur für das eine gewählte Dokument Schreibzugriff. Erzeugt von mobile/patch-hardening.mjs.
 *  Die Bytes liegen während des Dialogs NUR im Feld pending, nie in der PluginCall: Capacitor schreibt die Optionen der letzten
 *  Activity-Call sonst beim Verdecken der App ins Instance-State-Bundle (2× als UTF-16) → TransactionTooLargeException ab ~190 KB
 *  (Audit run-1, R-1). saveInstanceState() liefert deshalb null, und jede Call wird nach dem Ergebnis freigegeben. */
@CapacitorPlugin(name = "SaveFile")
public class SaveFilePlugin extends Plugin {
    private static final Pattern NAME = Pattern.compile("^[\\\\w.-]{1,120}\\\\.(txt|csv|zip)$");
    private static final int MAX = 50 * 1024 * 1024;
    private byte[] pending = null;   // Bytes des offenen Speichern-Dialogs; höchstens einer gleichzeitig

    @PluginMethod
    public void save(PluginCall call) {
        if (pending != null) { call.reject("Es ist bereits ein Speichern-Dialog offen"); return; }
        String name = call.getString("name", "");
        String data = call.getString("data");
        if (name == null || !NAME.matcher(name).matches()) { call.reject("Ungültiger Dateiname"); return; }
        if (data == null || data.isEmpty() || data.length() > (MAX / 3 + 1) * 4) { call.reject("Datei zu groß oder leer"); return; }
        byte[] bytes;
        try { bytes = Base64.decode(data, Base64.DEFAULT); }
        catch (IllegalArgumentException e) { call.reject("Daten unlesbar"); return; }
        if (bytes.length == 0 || bytes.length > MAX) { call.reject("Datei zu groß oder leer"); return; }
        call.getData().remove("data");   // nichts Großes in der Call lassen (Instance-State, savedCalls)
        pending = bytes;
        String mime = name.endsWith(".zip") ? "application/zip" : name.endsWith(".csv") ? "text/csv" : "text/plain";
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType(mime);
        i.putExtra(Intent.EXTRA_TITLE, name);
        startActivityForResult(call, i, "onPicked");
    }

    // Nichts ins Bundle: nach einem Prozess-Neustart gäbe es die Bytes ohnehin nicht mehr
    @Override
    protected android.os.Bundle saveInstanceState() { return null; }

    // Vom Dialog angelegte, LEERE Datei wieder entfernen. Nur bei nachweislich 0 Byte: hat der Nutzer eine bestehende Datei zum
    // Ersetzen gewählt und das Schreiben scheiterte vor dem Kürzen, bleibt sie unangetastet.
    private void dropDocument(Uri uri) {
        try (Cursor c = getContext().getContentResolver().query(uri, new String[] { OpenableColumns.SIZE }, null, null, null)) {
            if (c == null || !c.moveToFirst() || c.isNull(0) || c.getLong(0) != 0) return;
        } catch (Exception e) { return; }
        try { android.provider.DocumentsContract.deleteDocument(getContext().getContentResolver(), uri); } catch (Exception ignored) { }
    }

    @ActivityCallback
    private void onPicked(PluginCall call, ActivityResult result) {
        byte[] bytes = pending;
        pending = null;
        Uri uri = (result.getResultCode() == Activity.RESULT_OK && result.getData() != null) ? result.getData().getData() : null;
        if (call == null || bytes == null) {   // App wurde während des Dialogs neu gestartet — Bytes sind weg
            if (uri != null) dropDocument(uri);
            if (call != null) { call.reject("Speichern abgebrochen — bitte erneut speichern"); getBridge().releaseCall(call); }
            return;
        }
        try {
            JSObject ret = new JSObject();
            if (uri == null) { ret.put("saved", false); call.resolve(ret); return; }   // abgebrochen
            try (OutputStream os = getContext().getContentResolver().openOutputStream(uri, "wt")) {
                if (os == null) throw new java.io.IOException("kein Ziel");
                os.write(bytes);
            } catch (Exception e) { dropDocument(uri); call.reject("Speichern fehlgeschlagen: " + e.getMessage()); return; }
            String shown = call.getString("name");
            try (Cursor c = getContext().getContentResolver().query(uri, new String[] { OpenableColumns.DISPLAY_NAME }, null, null, null)) {
                if (c != null && c.moveToFirst() && c.getString(0) != null) shown = c.getString(0);
            } catch (Exception ignored) { }
            ret.put("saved", true);
            ret.put("name", shown);
            call.resolve(ret);
        } finally {
            getBridge().releaseCall(call);
        }
    }
}
`);

const linksJava = LINKS.map(u => '        ' + jstr(u)).join(',\n');
writeFileSync(DIR + '/LinkGuardPlugin.java', `package org.alieninvestor.steuertool;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import com.getcapacitor.Plugin;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/** Keine Navigation weg von der App. Capacitor fragt vor jedem Seitenwechsel die Plugins (Bridge.launchIntent) — hier endet jeder:
 *  die eigene Seite (https://localhost) lädt normal, Links der festen Liste (aus desktop/main.js) und ein mailto an die feste Adresse
 *  mit höchstens subject/body gehen an Browser bzw. Mailprogramm, alles andere wird verworfen. Erzeugt von mobile/patch-hardening.mjs. */
@CapacitorPlugin(name = "LinkGuard")
public class LinkGuardPlugin extends Plugin {
    private static final Set<String> LINKS = new HashSet<>(Arrays.asList(
${linksJava}
    ));
    private static final String MAIL = ${jstr(MAIL[1])};
    private static final int MAIL_MAX = ${MAIL[2]};

    static String norm(Uri u) {   // wie new URL(u).href: leerer Pfad → "/"
        String p = u.getEncodedPath();
        String s = u.getScheme() + "://" + u.getEncodedAuthority() + (p == null || p.isEmpty() ? "/" : p);
        if (u.getEncodedQuery() != null) s += "?" + u.getEncodedQuery();
        if (u.getEncodedFragment() != null) s += "#" + u.getEncodedFragment();
        return s;
    }

    static boolean mailOk(Uri u) {
        String s = u.toString();
        if (s.length() > MAIL_MAX) return false;
        String ssp = u.getEncodedSchemeSpecificPart();
        if (ssp == null || u.getEncodedFragment() != null) return false;   // wie desktop/main.js: kein #-Fragment
        int q = ssp.indexOf('?');
        String addr = Uri.decode(q < 0 ? ssp : ssp.substring(0, q)).toLowerCase(Locale.ROOT);
        if (!MAIL.equals(addr)) return false;
        if (q >= 0) for (String kv : ssp.substring(q + 1).split("&")) {
            if (kv.isEmpty()) continue;
            String k = Uri.decode(kv.split("=", 2)[0]);
            if (!k.equals("subject") && !k.equals("body")) return false;
        }
        return true;
    }

    @Override
    public Boolean shouldOverrideLoad(Uri url) {
        String scheme = url.getScheme() == null ? "" : url.getScheme();
        if (scheme.equals("https") && "localhost".equals(url.getHost()) && url.getPort() == -1) return null;   // eigene Seite
        Intent i = null;
        if (scheme.equals("mailto") && mailOk(url)) i = new Intent(Intent.ACTION_SENDTO, url);
        else if (scheme.equals("https") && LINKS.contains(norm(url))) {
            i = new Intent(Intent.ACTION_VIEW, url);
            i.addCategory(Intent.CATEGORY_BROWSABLE);
        }
        if (i != null) {
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            try { getContext().startActivity(i); } catch (ActivityNotFoundException ignored) { }
        }
        return true;   // nie in der App-WebView öffnen
    }
}
`);

// Invarianten
const main = readFileSync(DIR + '/MainActivity.java', 'utf8');
// Zeilenanfang statt includes (v1.6, Querfund Alien Pass v1.23 nb-1): ein auskommentiertes „// registerPlugin(…)“ bestand die Prüfung sonst
if (!/^\s+getWindow\(\)\.addFlags\(WindowManager\.LayoutParams\.FLAG_SECURE\);$/m.test(main) || !/^\s+registerPlugin\(SaveFilePlugin\.class\);$/m.test(main)
    || !/^\s+registerPlugin\(LinkGuardPlugin\.class\);$/m.test(main))
  die('MainActivity unvollständig');
// Genau die drei eigenen Java-Dateien im ganzen Quellbaum (v1.6, Pass nb-1): eine weitere Klasse — auch unter einem anderen Paket, das die
// Bytecode-Endkontrolle (apk-bytecode.sh, nur org.alieninvestor.steuertool.*) nicht sähe — stoppt hier; kein rohes CR (versteckte Zeilen)
const SRC = 'android/app/src/main/java';
const walk = d => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(d + '/' + e.name) : [d + '/' + e.name]);
const javaFiles = walk(SRC).sort();
const javaSoll = ['LinkGuardPlugin.java', 'MainActivity.java', 'SaveFilePlugin.java'].map(f => DIR + '/' + f);
if (JSON.stringify(javaFiles) !== JSON.stringify(javaSoll)) die('Java-Quellen ≠ MainActivity/SaveFilePlugin/LinkGuardPlugin: ' + javaFiles.join(', '));
for (const f of javaFiles) if (readFileSync(f, 'utf8').includes('\r')) die('rohes CR in ' + f);
// Capacitor-Konfiguration als exakte Schlüsselmenge (v1.6, Pass r2d-2), wortgleich zur Endkontrolle (apk-bytecode.sh, jq): webContentsDebuggingEnabled
// (WebView samt Steuerdaten über adb inspizierbar), loggingBehavior, server.url/plugins … liefen sonst durch
{
  const CFGF = 'android/app/src/main/assets/capacitor.config.json';
  let cfg; try { cfg = JSON.parse(readFileSync(CFGF, 'utf8')); } catch { die(CFGF + ' fehlt oder ist kein JSON'); }
  const obj = o => o !== null && typeof o === 'object' && !Array.isArray(o);
  const nur = (o, erlaubt) => Object.keys(o).every(k => erlaubt.includes(k));
  const cfgOk = obj(cfg) && obj(cfg.android) && nur(cfg, ['appId', 'appName', 'webDir', 'android', 'loggingBehavior'])
    && nur(cfg.android, ['allowMixedContent', 'webContentsDebuggingEnabled', 'loggingBehavior']) && cfg.appId === 'org.alieninvestor.steuertool'
    && cfg.webDir === 'www' && typeof cfg.appName === 'string' && cfg.appName !== '' && cfg.android.allowMixedContent === false
    && (!('webContentsDebuggingEnabled' in cfg.android) || cfg.android.webContentsDebuggingEnabled === false)
    && [cfg, cfg.android].every(o => !('loggingBehavior' in o) || o.loggingBehavior === 'none');
  if (!cfgOk) die('Capacitor-Konfiguration ≠ erlaubte Schlüsselmenge (webContentsDebuggingEnabled/loggingBehavior/server …)');
}
if (!main.includes('setAllowContentAccess(false)') || !main.includes('"/_capacitor_file_"')) die('MainActivity-Härtung unvollständig');
const sf = readFileSync(DIR + '/SaveFilePlugin.java', 'utf8');
if (!sf.includes('call.getData().remove("data")') || !sf.includes('saveInstanceState() { return null; }') || !sf.includes('getBridge().releaseCall(call)'))
  die('SaveFilePlugin hält die Daten wieder in der PluginCall (Instance-State-Absturz, Audit R-1)');
console.log(`Gehärtet: Manifest (keine Berechtigung, kein Backup), FLAG_SECURE, CSP-Header, SaveFile, LinkGuard (${LINKS.length} Links + mailto ${MAIL[1]}).`);
