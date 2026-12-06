// #2802: index.html's splash (download the Unreal version or play online) holds everything until "Spela online":
// bootstrap's own modules are imported only then (their static imports pull in the large config.js). The dynamic
// imports carry bootstrap's build stamp (`?v=`, set by tools/stamp.sh) like the static ones stamp.sh rewrites.
const stamp = new URL(import.meta.url).searchParams.get('v');
const load = name => { const url = new URL(name, import.meta.url); if (stamp) url.searchParams.set('v', stamp); return import(url.href); };
await window.__lundenSplash;
let modules;
try { modules = await Promise.all(['./welcome.js', './startup.js', './version.js', './startuprecovery.js'].map(load)); }
catch (error) { console.error('Startup failed', error); window.__lundenStartupRecovery?.fail(error); throw error; }
const [{ startWelcome }, { prepareStartup }, { BUILD }, { watchStartup, importWithRetry }] = modules;

// Loading steps (#1130): index.html's dependency-free `__lundenLoading` (bootstrap stays small; main.js uses loadingstep.js).
const step = (name, fraction) => { try { window.__lundenLoading?.step(name, fraction); } catch { /* cosmetic */ } };
startWelcome();
const start = await prepareStartup({status(text){step(text,0.04)}});
if(start){
  step('Hämtar programfilerna',0.06);
  const moduleURL = new URL('./main.js',import.meta.url);
  if(BUILD!=='dev') moduleURL.searchParams.set('v',BUILD);
  const recovery = watchStartup();
  // #1627: a failed import is retried (new URL, fresh version check) before the error view
  try { await importWithRetry(moduleURL.href, { recheck: () => prepareStartup({status(text){step(text,0.06)}}) }); }
  catch(error) { console.error('Startup failed', error); recovery.fail(error); }
}
