// 受付の窓口。Discordでボタンが押されると、Discordがここを呼ぶ。1つずつ聞いて、その場で返事をする
//   はじめに：言葉のボタン → 名前を書く → 合っているか → 公開か非公開か → 専用の部屋を作る
//   専用の部屋：名前の変更、公開と非公開の切りかえ、質問、言葉
// 登録した内容は、部屋の説明（トピック）に書いておく。bot.py が、それを読んで名簿を作る
import cfg from '../config.json' with { type: 'json' };
import srv from '../server.json' with { type: 'json' };
import { T } from './texts.js';

const MARK = 'VRChat: ', SEP = ' ・ ', GOLD = 0xd9a441, RED = 0xc8321e, DAY = 86400, CAT = 'VIP ROOMS';
const VIEW = 1 << 10, MEMBER = VIEW | 1 << 11 | 1 << 14 | 1 << 15 | 1 << 16, BOT = MEMBER | 1 << 6;
const SAY = 4, EDIT = 7, MODAL = 9, HID = 64;
const now = () => Math.floor(Date.now() / 1000), sleep = ms => new Promise(r => setTimeout(r, ms));

// ---- 部屋の説明に入れてある登録内容 ----
export const topic = r => MARK + r.name + SEP + (r.show ? '👑 ON' : '👑 OFF') + SEP + r.state + SEP + `<t:${r.when}:d>` + SEP + r.lang;
export function untopic(s) {
  const p = (s || '').startsWith(MARK) ? s.slice(MARK.length).split(SEP) : [];
  if (p.length < 5) return null;
  const [show, state, when, lang] = p.slice(-4);
  return { name: p.slice(0, -4).join(SEP), show: show === '👑 ON', state, when: +when.replace(/\D/g, ''), lang: T[lang] ? lang : 'en' };
}
// ---- 名前 ----
export function clean(s) {
  s = (s || '').normalize('NFC').trim();
  return [...s].length >= 2 && s.length <= 40 && !/[\r\n]|https?:\/\/|<[@#:]/.test(s) ? s : '';
}
const LOOK = Object.fromEntries([...'＠＃＄％＆＝＋⁄＼;˸‚？ǃ＂≺≻․＾｛｝［］（）｜∗！，．：；／＇＊～'].map((c, i) => [c, [..."@#$%&=+/\\;:,?!\"<>.^{}[]()|*!,.:;/'*~"][i]]));
const canon = s => [...s.normalize('NFC')].map(c => LOOK[c] || c).join('').replace(/[A-Z]/g, c => c.toLowerCase()).trim();
const esc = s => s.replace(/([\\_*~`|>#[\]()\-.])/g, '\\$1');

// ---- Discord ----
class Slow extends Error {}
async function api(env, method, path, body) {
  for (let n = 0; ; n++) {
    const r = await fetch((env.DISCORD_API || 'https://discord.com/api/v10') + path, { method, body: body && JSON.stringify(body),
      headers: { ...(path.startsWith('/webhooks/') ? {} : { Authorization: 'Bot ' + env.DISCORD_TOKEN }), 'Content-Type': 'application/json', 'User-Agent': 'DiscordBot (https://github.com/sigenmai/ten-seconds-vip, 2)' } });
    if (r.status === 429) {
      const w = (await r.json()).retry_after || 1;
      if (w > 4 || n > 1) throw new Slow(`${method} ${path.split('?')[0]} ${w}`);
      await sleep(w * 1000 + 100);
    } else if (r.status >= 500 && n < 2) await sleep(400);
    else if (!r.ok) throw new Error(`${method} ${path.startsWith('/webhooks/') ? '/webhooks' : path} → ${r.status} ${(await r.text()).slice(0, 200)}`);
    else return r.status === 204 ? null : r.json();
  }
}
const hex = s => new Uint8Array(s.match(/../g).map(x => parseInt(x, 16)));
async function real(req, body, env) {   // Discord からの呼び出しだと、署名で確かめる
  const sig = req.headers.get('x-signature-ed25519'), t = req.headers.get('x-signature-timestamp');
  if (!/^[0-9a-f]{128}$/i.test(sig || '') || !t || Math.abs(now() - t) > 300) return false;
  const k = await crypto.subtle.importKey('raw', hex(env.PUBLIC_KEY || cfg.public_key), { name: 'Ed25519' }, false, ['verify']);
  return crypto.subtle.verify({ name: 'Ed25519' }, k, hex(sig), new TextEncoder().encode(t + body));
}

// ---- 部品 ----
const fill = (s, v) => s.replace(/\{(\w+)\}/g, (_, k) => v[k] ?? '');
const box = ([title, text], v = {}, color = GOLD) => ({ title: fill(title, v), description: fill(text, v), color });
const btn = (id, label, style = 2, emoji) => ({ type: 2, style, custom_id: id, label, ...(emoji ? { emoji: { name: emoji } } : {}) });
const row = (...b) => ({ type: 1, components: b });
const say = (type, embeds, components = [], hidden = true) => ({ type, data: { content: '', embeds, components, allowed_mentions: { parse: [] }, ...(type === SAY && hidden ? { flags: HID } : {}) } });
const ask = (id, [title, label, hint], input) => ({ type: MODAL, data: { custom_id: id, title, components: [{ type: 18, label, description: hint, component: { type: 4, custom_id: 'v', style: 1, required: true, ...input } }] } });
const typed = i => { const c = i.data.components?.[0]; return (c?.component || c?.components?.[0])?.value || ''; };
const shop = l => cfg.shops.map(s => s.url ? `[${s.name}](${s.url})` : s.name).join({ ja: ' か ', en: ' or ', zh: ' 或 ' }[l]);
const who = m => m.nick || m.user.global_name || m.user.username;
const vipOf = m => m.roles.map(r => srv.vip_roles[r]).filter(Boolean);
const start = (l, name = '') => ask('nm:' + l, T[l].modal, { min_length: 2, max_length: 40, ...(name ? { value: name } : {}) });

export function card(l, r) {
  const t = T[l];
  return { content: '', embeds: [{ ...box(t.card), fields: [{ name: t.f[0], value: esc(r.name) }, { name: t.f[1], value: r.show ? t.shown : t.hidden, inline: true }, { name: t.f[2], value: r.state.startsWith('VIP OFF') ? t.off2 : t.ok, inline: true }] }],
    components: [row(btn('rn:' + l, t.rename, 2, '✏️'), btn('rb:' + l, t.toggle, 2, '👑'), btn('rq:' + l, t.ask, 1, '💬')), row(btn('rl:' + l, t.menu, 2, '🌐'))] };
}

// ---- 登録の仕上げ：専用の部屋を作る ----
async function finish(i, env, l, name, show) {
  const t = T[l], id = i.member.user.id, back = b => api(env, 'PATCH', `/webhooks/${cfg.app}/${i.token}/messages/@original`, b);
  try {
    const all = await api(env, 'GET', `/guilds/${cfg.guild}/channels`), mine = c => c.permission_overwrites?.some(o => o.type === 1 && o.id === id);
    let c = all.find(c => c.type === 0 && untopic(c.topic) && mine(c)), old = c && untopic(c.topic), r = { name, show, state: 'VIP NEW', when: now(), lang: l };
    if (c) {   // 前に登録したことがある人。部屋はそのまま使う
      const age = now() - old.when, same = canon(old.name) === canon(name);
      if (!same && age > 3600 && age < DAY * 7) r = { ...old, lang: l, show };
      else if (same) r.when = old.when;
      r.state = old.state;
      await api(env, 'PATCH', `/channels/${c.id}`, { topic: topic(r) });
    } else {
      const n = {};
      for (const x of all) n[x.parent_id] = (n[x.parent_id] || 0) + 1;
      const deny = { id: cfg.guild, type: 0, allow: '0', deny: '' + VIEW }, bot = { id: srv.bot_role, type: 0, allow: '' + BOT, deny: '0' }, cats = all.filter(x => x.type === 4 && x.name.toUpperCase().startsWith(CAT));
      const cat = cats.find(x => (n[x.id] || 0) < 50) || await api(env, 'POST', `/guilds/${cfg.guild}/channels`, { name: CAT + (cats.length ? ' ' + (cats.length + 1) : ''), type: 4, permission_overwrites: [deny, bot] });
      c = await api(env, 'POST', `/guilds/${cfg.guild}/channels`, { name: '🔑｜' + (i.member.user.username.toLowerCase().replace(/[^\p{L}\p{N}_-]/gu, '').slice(0, 60) || 'member'), type: 0, parent_id: cat.id, topic: topic(r), permission_overwrites: [deny, { id, type: 1, allow: '' + MEMBER, deny: '0' }, bot] });
    }
    await api(env, 'POST', `/channels/${c.id}/messages`, { ...card(l, r), content: `<@${id}>`, allowed_mentions: { users: [id] } });
    await back({ content: '', embeds: [box(t.done, { room: c.id })], components: [] });
    await log(env, `✏ **${esc(who(i.member))}** が登録しました（${vipOf(i.member).map(x => cfg.source[x] || x).join('・')}）：${esc(r.name)}　支援者の板 ${r.show ? '公開' : '非公開'} → <#${c.id}>`);
    await patrol(env).catch(e => console.log('patrol', e.message));   // すぐ名簿に入れる
    await sleep(env.FAST ? 0 : 7000);   // 「はじめに」は、部屋のある人には見えなくなる。読み終わるまで少し待つ
    await api(env, 'PUT', `/guilds/${cfg.guild}/members/${id}/roles/${srv.has_room}`);
  } catch (e) {
    console.log('finish', e.message);
    await back({ content: '', embeds: [box(e instanceof Slow ? t.slow : t.fail, {}, RED)], components: [row(btn('go:' + l, t.retry, 1))] }).catch(() => {});
    if (!(e instanceof Slow)) await log(env, `⚠ **${esc(who(i.member))}** の登録がうまくいきませんでした：${e.message.slice(0, 300)}`).catch(() => {});
  }
}
// 名簿を作る見回り（GitHub の bot.py）を呼ぶ。15分ごとと、登録や名前の変更があったとき。鍵（GITHUB_KEY）がなければ、なにもしない
export async function patrol(env) {
  if (!env.GITHUB_KEY) return 0;
  const r = await fetch((env.GITHUB_API || 'https://api.github.com') + '/repos/sigenmai/ten-seconds-vip/actions/workflows/vip.yml/dispatches', { method: 'POST', body: JSON.stringify({ ref: 'main', inputs: { tick: 'true' } }),
    headers: { Authorization: 'Bearer ' + env.GITHUB_KEY, Accept: 'application/vnd.github+json', 'Content-Type': 'application/json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'ten-seconds-vip' } });
  if (!r.ok) console.log('patrol', r.status, (await r.text()).slice(0, 200));
  if ([401, 403, 404].includes(r.status)) {   // 鍵の期限が切れたか、まちがっている。持ち主に、1日に1回だけ知らせる
    const m = await api(env, 'GET', `/channels/${srv.log}/messages?limit=50`);
    if (!m.some(x => x.content.startsWith(DEAD) && Date.now() - Date.parse(x.timestamp) < 864e5)) await log(env, `${DEAD}（${r.status}）。新しい会員がワールドに反映されるまで、数時間かかることがあります。Claudeに「見回りの鍵を作り直したい」と伝えてください。`, true);
  }
  return r.status;
}
const DEAD = '⚠ 見回りの鍵（GITHUB_KEY）が使えません';
const log = (env, content, ping = false) => api(env, 'POST', `/channels/${srv.log}/messages`, { content: content.slice(0, 1900), allowed_mentions: { users: ping ? [srv.owner] : [] } });

// ---- ボタンと入力 ----
async function handle(i, env, ctx) {
  const [k, l0, a, ...rest] = i.data.custom_id.split(':'), l = T[l0] ? l0 : 'en', t = T[l], hidden = !!((i.message?.flags || 0) & HID), put = hidden ? EDIT : SAY;
  if (i.guild_id !== cfg.guild || !i.member) return say(SAY, [box(t.fail, {}, RED)]);
  if ('go nm ok pb'.split(' ').includes(k)) {   // 「はじめに」での登録
    if (!vipOf(i.member).length) return say(put, [box(t.novip, { shop: shop(l) }, RED)], [row(btn('go:' + l, t.retry, 1))]);
    if (k === 'go') return start(l);
    if (k === 'nm') {
      const name = clean(typed(i));
      return name ? say(put, [box(t.check, { name: esc(name) })], [row(btn(`ok:${l}:${name}`, t.yes, 3), btn('go:' + l, t.no))]) : say(put, [box(t.bad, {}, RED)], [row(btn('go:' + l, t.again, 1))]);
    }
    if (k === 'ok') { const name = clean([a, ...rest].join(':')); return say(EDIT, [box(t.board, { name: esc(name) })], [row(btn(`pb:${l}:1:${name}`, t.on, 1, '👑'), btn(`pb:${l}:0:${name}`, t.off, 2, '🔒'))]); }
    ctx.waitUntil(finish(i, env, l, clean(rest.join(':')), a === '1'));
    return say(EDIT, [box(t.work)]);
  }
  // 専用の部屋。本人か、代わりに直す持ち主だけが使える
  const c = await api(env, 'GET', `/channels/${i.channel_id}`), r = untopic(c.topic), id = c.permission_overwrites?.find(o => o.type === 1)?.id, boss = i.member.user.id === srv.owner;
  if (!r || (i.member.user.id !== id && !boss)) return say(SAY, [box(t.fail, {}, RED)]);
  const save = async (d, what) => { Object.assign(r, d); try { await api(env, 'PATCH', `/channels/${c.id}`, { topic: topic(r) }); } catch (e) { if (e instanceof Slow) return say(SAY, [box(t.slow, {}, RED)]); throw e; } if (what) ctx.waitUntil(Promise.all([log(env, `✏ <#${c.id}> ${what}`).catch(() => {}), patrol(env).catch(() => {})])); return { type: EDIT, data: card(r.lang, r) }; };
  if (k === 'rq') return ask('qm:' + l, t.q, { style: 2, min_length: 2, max_length: 1000 });
  if (k === 'qm') {
    const q = typed(i).trim();
    ctx.waitUntil(log(env, `<@${srv.owner}>\n💬 **${esc(who(i.member))}** からの質問 → <#${c.id}>\n>>> ${q.slice(0, 1500)}`, true));
    return say(SAY, [box([t.q[0], q.split('\n').map(x => '> ' + x).join('\n') + '\n\n' + t.sent])], [], false);
  }
  if (k === 'rl') return say(EDIT, [box(t.pick)], [row(...Object.keys(T).map(x => btn('ls:' + x, T[x].lang, x === l ? 1 : 2)))]);
  if (k === 'ls') { r.lang = l; ctx.waitUntil(api(env, 'PATCH', `/channels/${c.id}`, { topic: topic(r) }).catch(() => {})); return { type: EDIT, data: card(l, r) }; }
  if (r.state.startsWith('VIP OFF') && !boss) return say(SAY, [box(t.ended, {}, RED)]);
  if (k === 'rb') return save({ show: !r.show }, `支援者の板を${r.show ? '非公開' : '公開'}に変えました`);
  const age = now() - r.when;
  if (k === 'rn') return !boss && age > 3600 && age < DAY * 7 ? say(SAY, [box(t.wait, { t: r.when + DAY * 7 }, RED)]) : { ...ask('rm:' + l, t.modal, { min_length: 2, max_length: 40, value: r.name }) };
  if (k === 'rm') {
    const name = clean(typed(i)), was = r.name;
    if (!name) return say(SAY, [box(t.bad, {}, RED)]);
    if (canon(name) !== canon(was) && !boss && age > 3600 && age < DAY * 7) return say(SAY, [box(t.wait, { t: r.when + DAY * 7 }, RED)]);
    return save({ name, when: canon(name) === canon(was) ? r.when : now() }, `名前を変えました：${esc(was)} → ${esc(name)}`);
  }
  return say(SAY, [box(t.fail, {}, RED)]);
}

export default {
  async fetch(req, env, ctx) {
    if (req.method !== 'POST') return new Response('TEN SECONDS VIP');
    const body = await req.text();
    if (!await real(req, body, env)) return new Response('bad signature', { status: 401 });
    const i = JSON.parse(body);
    let out = { type: 1 };
    if (i.type !== 1) try { out = await handle(i, env, ctx); } catch (e) {
      console.log('handle', e.message);
      const l = i.data?.custom_id?.split(':')[1];
      out = say(SAY, [box((T[l] || T.en).fail, {}, RED)]);
    }
    return Response.json(out);
  },
  async scheduled(ev, env, ctx) { ctx.waitUntil(patrol(env)); },
};
