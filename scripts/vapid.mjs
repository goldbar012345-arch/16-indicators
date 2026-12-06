// 通知用の鍵（VAPID）を、サービスアカウントの秘密鍵から毎回同じものに作る。秘密を1つ（FIREBASE_SA）登録するだけで済むように
import crypto from "node:crypto";
const b64u = b => Buffer.from(b).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
export function vapidFrom(saText) {
  const sa = JSON.parse(saText);
  const d = crypto.createHash("sha256").update("t16-vapid:" + sa.private_key).digest();
  const ecdh = crypto.createECDH("prime256v1"); ecdh.setPrivateKey(d);
  return { publicKey: b64u(ecdh.getPublicKey()), privateKey: b64u(d), sa };
}
if (import.meta.url === `file://${process.argv[1]}`) {
  const s = process.env.FIREBASE_SA;
  if (!s) { console.error("FIREBASE_SA なし"); process.exit(0); }
  process.stdout.write(JSON.stringify({ k: vapidFrom(s).publicKey }));
}
