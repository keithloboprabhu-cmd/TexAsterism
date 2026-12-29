// The data as the file holds it, for tests that count again without the site's own code.
import { readFileSync } from 'node:fs';
globalThis.document ||= { documentElement: {} };
globalThis.window ||= globalThis;
export const read = n => JSON.parse(readFileSync(new URL(`../../site/data/${n}.json`, import.meta.url)));
globalThis.fetch = async u => ({ ok: true, json: async () => read(String(u).replace(/^data\/|\.json.*$/g, '')) });
export const core = read('core');
export const table = k => core[k].rows.map(r => Object.fromEntries(core[k].cols.map((c, i) => [c, r[i]])));
export const as_of = core.meta.as_of;
