// サイトの index.html から判定エンジン（T16）を取り出して Node で使う
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
export function loadT16() {
  const html = fs.readFileSync(path.join(ROOT, "site", "index.html"), "utf8");
  const m = html.match(/<script>\n\/\* tech16 計算エンジン[\s\S]*?<\/script>/);
  if (!m) throw new Error("engine not found");
  globalThis.window = globalThis.window || {};
  globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  return new Function(m[0].replace(/<\/?script>/g, "") + "\nreturn T16;")();
}
export function dec(a) {
  if (!a || Array.isArray(a)) return a || [];
  const out = [], t = a.t, p = a.p, v = a.v, vs = a.vs || 1, k = a.k || 10; let tt = 0, pc = 0;
  for (let i = 0; i < t.length; i++) {
    tt += t[i]; const c = pc + p[i * 4], o = pc + p[i * 4 + 1], h = Math.max(o, c) + p[i * 4 + 2], l = Math.min(o, c) - p[i * 4 + 3];
    out.push([tt * 60, o / k, h / k, l / k, c / k, v[i] * vs]); pc = c;
  }
  return out;
}
export const toBars = rows => rows.map(r => ({ d: new Date((r[0] + 9 * 3600) * 1000).toISOString().slice(0, 10), o: r[1], h: r[2], l: r[3], c: r[4], v: r[5] || 0 }));
export { ROOT };
