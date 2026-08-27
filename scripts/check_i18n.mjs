// Verify every i18n key the UI asks for actually resolves, by running the real
// i18n.js rather than reimplementing its lookup.
//
// This exists because the composite screen shipped rendering raw key names
// ("composite.assets.title") in both languages for several builds. lookup()
// walks a nested dictionary by splitting on ".", while the keys added for that
// screen were flat top-level entries containing dots, so every one of them fell
// through to t()'s "return the key" fallback. Checking the dictionaries alone
// would not have caught it, and neither would reimplementing the lookup in the
// test - only the real function tells the truth.
//
//   node scripts/check_i18n.mjs [dictDir]
//
// dictDir defaults to the repo's desktop/static/i18n. Pass a packaged bundle's
// i18n directory to check what actually ships rather than what is on disk here.
//
// Exits non-zero if any key used in the source fails to resolve.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, extname } from "node:path";
import { pathToFileURL } from "node:url";

const LANGS = ["vi", "en"];
const DICT_DIR = process.argv[2] || "desktop/static/i18n";
const SRC_DIRS = ["frontend/src", "desktop/static"];
const SRC_EXT = new Set([".svelte", ".js", ".html", ".ts"]);

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    // next/ is build output (same keys, already counted); i18n.js is the
    // lookup machinery itself and only mentions keys in comments.
    if (p.includes("next") || name === "node_modules" || name === "i18n.js") continue;
    const st = statSync(p);
    if (st.isDirectory()) walk(p, out);
    else if (SRC_EXT.has(extname(name))) out.push(p);
  }
  return out;
}

const keys = new Set();
for (const dir of SRC_DIRS) {
  for (const file of walk(dir)) {
    const text = readFileSync(file, "utf8");
    // (?<![\w$]) so post("...") and similar do not read as t("...").
    for (const m of text.matchAll(/(?<![\w$])t\(\s*"([^"]+)"/g)) keys.add(m[1]);
    for (const m of text.matchAll(/data-i18n="([^"]+)"/g)) keys.add(m[1]);
    for (const m of text.matchAll(/data-i18n-placeholder="([^"]+)"/g)) keys.add(m[1]);
  }
}

globalThis.localStorage = {
  _v: {}, getItem(k) { return this._v[k] ?? null; }, setItem(k, v) { this._v[k] = v; },
};
globalThis.document = {
  documentElement: { setAttribute() {}, lang: "" }, querySelectorAll: () => [],
};

let failures = 0;
for (const lang of LANGS) {
  const dict = readFileSync(join(DICT_DIR, `${lang}.json`), "utf8");
  globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => JSON.parse(dict) });
  // Fresh module per language so the cached dict is replaced.
  const mod = await import(`${pathToFileURL(join(DICT_DIR, "i18n.js")).href}?lang=${lang}`);
  await mod.loadLang(lang);

  const missing = [...keys].filter((k) => mod.t(k) === k).sort();
  console.log(`${lang}: ${keys.size - missing.length}/${keys.size} keys resolve`);
  for (const k of missing.slice(0, 40)) console.log(`   MISSING  ${k}`);
  if (missing.length > 40) console.log(`   ... and ${missing.length - 40} more`);
  failures += missing.length;
}
process.exit(failures ? 1 : 0);
