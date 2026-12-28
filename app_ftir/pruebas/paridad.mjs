// Lado JavaScript de la prueba de paridad: ejecuta core.js del dashboard sobre los mismos datos.
// Lo llama pruebas/prueba_paridad.py con dos argumentos: la ruta de core.js y la carpeta de trabajo.
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const [coreRuta, carpeta] = process.argv.slice(2);
const core = await import(pathToFileURL(coreRuta).href);
const entrada = JSON.parse(readFileSync(carpeta + '/entrada.json', 'utf8'));
const x = entrada.x, Y = entrada.Y;

const salida = {};
for (const caso of entrada.casos) {
  let ctx = null;
  if (caso.bloques.some(b => b.type === 'vapor')) {
    ctx = { vapor: core.vaporFit(x, Y.map(r => Float64Array.from(r))) };
  }
  const pre = core.preprocessBlocks(x, Y.map(r => Float64Array.from(r)), caso.bloques, ctx);
  const X = pre.X.map(r => Array.from(r));
  const P = core.pca(X);
  const st = core.pcaOutlierStats(P, 3, 0.05);
  const Z = P.scores.map(r => Array.from(r).slice(0, 3));
  // Criterio por grupo: se le pide al propio core.js, no a una copia del cálculo escrita aquí.
  const sel = (caso.grupos || []).map(g => ({ grupo: g }));
  let pdist = null, pcorr = null, saltados = null;
  if (sel.length === X.length) {
    const raw = core.rawQuality(Float64Array.from(x), Y.map(r => Float64Array.from(r)));
    const base = { sel, X, raw };
    const crit = { t2: false, q: false, lof: false, amax: false, noise: false,
                   gDist: true, gCorr: true, gC: caso.gc ?? 3.5, gMin: caso.gmin ?? 5,
                   groupCols: ['grupo'], k: 3, kAuto: false, alpha: 0.05, autoscale: false };
    const ev = core.evaluateOutliers(base, X.map((_, i) => i), crit, null);
    pdist = Array.from(ev.info.pdist); pcorr = Array.from(ev.info.pcorr);
    saltados = ev.info.skippedGroups;
  }

  salida[caso.nombre] = {
    pdist, pcorr, saltados,
    n_puntos: pre.x.length,
    x_primero: pre.x[0], x_ultimo: pre.x[pre.x.length - 1],
    X: X,
    evr: Array.from(P.evr).slice(0, 5),
    t2: Array.from(st.t2), q: Array.from(st.q), t2lim: st.t2lim, qlim: st.qlim,
    lof: Array.from(core.lof(Z, 5)),
  };
}
writeFileSync(carpeta + '/salida_js.json', JSON.stringify(salida));
console.log('casos: ' + Object.keys(salida).join(', '));
