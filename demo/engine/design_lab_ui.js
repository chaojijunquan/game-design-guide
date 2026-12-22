/* Interactive 6-tab UI controller & Canvas renderer for Game Design Lab (<40KB). */
(function (root) {
"use strict";
const SIM = root.DesignSim, RULES = root.DESIGN_RULES || {}, SAMPLE = root.DESIGN_SAMPLE_PLAYTEST || {}, TMPL = root.DESIGN_TEMPLATES || {};
const TABS = ["koster", "mda", "choices", "pacing", "economy", "bridge"], F = "'PingFang SC','Microsoft YaHei',sans-serif", M = "ui-monospace,Consolas,monospace";
const PR = {
koster: { flow: { preset: "flow", c30: 2, tw: 50, w: 18, inter: true, steps: 4 }, overload: { preset: "overload", c30: 5, tw: 45, w: 85, inter: false, steps: 1 }, grok: { preset: "grok", c30: 1.5, tw: 130, w: 15, inter: true, steps: 2 } },
mda: { aligned: { preset: "aligned", primary: ["Challenge", "Sensation"], secondary: ["Expression"], sep: false, cr: 4, em: 9, c1: false, c2: false, loops: true }, conflict: { preset: "conflict", primary: ["Challenge", "Submission", "Sensation"], secondary: ["Narrative"], sep: false, cr: 9, em: 7, c1: true, c2: false, loops: false } },
choices: { healthy: { preset: "healthy", picks: [38, 34, 28], wins: [56, 54, 51], tr: true, dom: false, ks: 4, fl: 1, syn: 5 }, dominant: { preset: "dominant", picks: [86, 8, 6], wins: [72, 34, 31], tr: false, dom: true, ks: 3, fl: 3, syn: 2 }, sponge: { preset: "sponge", picks: [36, 33, 31], wins: [50, 49, 48], tr: true, dom: false, ks: 1, fl: 6, syn: 1 } },
pacing: { sawtooth: { preset: "sawtooth", genre: "action", hook: 8, pres: 55, rel: 20, dead: 0, p: { novice: 10, mid: 24, skilled: 70, learner: 48 } }, burnout: { preset: "burnout", genre: "action", hook: 26, pres: 135, rel: 0, dead: 0, p: { novice: 2, mid: 4, skilled: 40, learner: 15 } }, deadwait: { preset: "deadwait", genre: "action", hook: 12, pres: 45, rel: 16, dead: 25, p: { novice: 12, mid: 28, skilled: 72, learner: 45 } } },
economy: { balanced: { preset: "balanced", seed: 42, runs: 200, turns: 30, src: 32, drn: 12, pos: 0, neg: 0.12, arb: false, dl: false }, snowball: { preset: "snowball", seed: 42, runs: 200, turns: 30, src: 36, drn: 8, pos: 0.14, neg: 0, arb: false, dl: false }, deadlock: { preset: "deadlock", seed: 42, runs: 200, turns: 30, src: 24, drn: 14, pos: 0, neg: 0, arb: false, dl: true }, arbitrage: { preset: "arbitrage", seed: 42, runs: 200, turns: 30, src: 26, drn: 14, pos: 0, neg: 0.12, arb: true, dl: false } }
};
const S = { tab: "koster", theme: "dark", record: false, koster: { ...PR.koster.flow }, mda: JSON.parse(JSON.stringify(PR.mda.aligned)), choices: JSON.parse(JSON.stringify(PR.choices.healthy)), pacing: JSON.parse(JSON.stringify(PR.pacing.sawtooth)), economy: { ...PR.economy.balanced }, bridge: { preset: "arena-low", cal: false, qBar: 4.0, custom: null, note: "" } };
const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const stLbl = (st) => ({ pass: "健康通过", fail: "红线阻断", warning: "需调优警告" }[st] || "未完整取证");
const pal = () => (S.theme === "light"
? { bg: "#ffffff", pn: "#eef1f8", gd: "#d5deee", ax: "#4b5b78", tx: "#151a2e", ac: "#0b7a94", pu: "#6441b8", g2: "#9a6300", ok: "#1c7c41", er: "#b3203a", wn: "#d48806", fl: "rgba(28,124,65,0.14)", af: "rgba(179,32,58,0.12)", bf: "rgba(154,99,0,0.12)", df: "rgba(11,122,148,0.18)" }
: { bg: "#101426", pn: "#19203a", gd: "#2a3458", ax: "#9eb2d4", tx: "#f3f6ff", ac: "#5ce1e6", pu: "#b794ff", g2: "#f5cc6a", ok: "#7ef29d", er: "#ff6b7a", wn: "#ffb454", fl: "rgba(126,242,157,0.14)", af: "rgba(255,107,122,0.14)", bf: "rgba(245,204,106,0.12)", df: "rgba(92,225,230,0.20)" });
const cvCtx = (id, w = 760, h = 320) => { const cv = document.getElementById(id); if (!cv) return null; const dpr = S.record ? 1 : Math.min(2, root.devicePixelRatio || 1); cv.width = w * dpr; cv.height = h * dpr; const c = cv.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0); return { c, w, h, P: pal() }; };
const path = (c, pts, col, lw = 2.6, d = []) => { c.beginPath(); pts.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); c.strokeStyle = col; c.lineWidth = lw; c.setLineDash(d); c.stroke(); c.setLineDash([]); };
const txt = (c, s, x, y, col, font, al = "left") => { c.fillStyle = col; c.font = font; c.textAlign = al; c.fillText(s, x, y); };
const rng = (id, l, v, mn, mx, st = 1, u = "") => `<div class="ctl"><div class="ctl-row"><label for="${id}">${l}</label><output>${v}${u}</output></div><input id="${id}" type="range" min="${mn}" max="${mx}" step="${st}" value="${v}"></div>`;
const chk = (id, l, on) => `<div class="ctl"><label><input id="${id}" type="checkbox"${on ? " checked" : ""}> ${l}</label></div>`;
const kpi = (l, v, s) => `<div class="kpi"><div class="k-lbl">${l}</div><div class="k-val mono">${v}</div><div class="k-sub">${s}</div></div>`;
const pBtn = (pre, on, l, cls = "") => `<button class="btn ${cls}${on ? " active" : ""}" data-pre="${pre}">${l}</button>`;
const stageBox = (t, st, bg, sub, id, ks) => `<div class="card"><div class="card-head"><h2>${t}</h2><span class="badge" data-status="${st}">${esc(bg)}</span></div><p class="card-sub">${sub}</p><div class="stage-canvas-wrap"><canvas id="${id}" class="lab-canvas"></canvas></div><div class="kpi-grid">${ks.map((x) => kpi(...x)).join("")}</div></div>`;
const evalMda = () => {
const m = S.mda, maps = [{ mechanic: "擦弹充能与脉冲反击", aesthetic: m.primary[0] || "Challenge", supports_target: true, conflicts_with: [] }, { mechanic: "波次三选一质变遗物", aesthetic: m.secondary[0] || m.primary[1] || "Expression", supports_target: true, conflicts_with: [] }];
if (m.c1) maps.push({ mechanic: "高压失误清档惩罚", aesthetic: "Challenge", supports_target: false, conflicts_with: ["Submission", "Discovery"] });
if (m.c2) maps.push({ mechanic: "强制 45s 体力等待锁", aesthetic: "Submission", supports_target: false, conflicts_with: ["Challenge", "Sensation"] });
return SIM.auditBrief({ title: "MDA", genre: "action", mda: { primary: m.primary, secondary: m.secondary, explicit_mode_separation: m.sep, mechanics_to_aesthetics: maps }, atomic_verbs: TMPL.brief?.atomic_verbs || [], concentric_loops: m.loops ? TMPL.brief?.concentric_loops : { micro_30s: { goal: "擦弹", action: "闪避", reward: "充能", feeds_next: "" } }, elegance: { core_rules_count: m.cr, emergent_interactions_count: m.em } }, RULES);
};
const evalChoices = () => {
const ch = S.choices, opts = [
{ id: "OPT-GRAZE", name: "擦弹雷环", pick_rate: ch.picks[0] / 100, win_rate: ch.wins[0] / 100, cost_or_risk: ch.tr ? "贴脸窄容错" : "", upside: "范围清杂", situational_edge: "弹幕波最强" },
{ id: "OPT-MINE", name: "冲刺残影雷", pick_rate: ch.picks[1] / 100, win_rate: ch.wins[1] / 100, cost_or_risk: ch.tr ? "滞后1.2s" : "", upside: "单体破防", situational_edge: "精英波最优", dominated_by: ch.dom ? "OPT-GRAZE" : "" },
{ id: "OPT-SHIELD", name: "折光护盾", pick_rate: ch.picks[2] / 100, win_rate: ch.wins[2] / 100, cost_or_risk: ch.tr ? "降脉冲频" : "", upside: "失误容错", situational_edge: "残血保底" }
];
const tot = Math.max(4, ch.ks + ch.fl + 1);
return SIM.auditChoices({ title: "Choices", genre: "action", decision_points: [{ id: "DP-01", name: "核心遗物三选一", options: opts }], upgrades: Array.from({ length: tot }, (_, i) => ({ id: `UP-0${i + 1}`, kind: i < ch.ks ? "keystone" : (i < ch.ks + ch.fl ? "stat_filler" : "utility"), alters_decision_space: i < ch.ks, synergy_targets: i < ch.syn && i + 1 < tot ? [`UP-0${i + 2}`] : [] })) }, RULES);
};
const buildTL = () => {
const p = S.pacing, segs = [], hE = Math.max(6, Math.min(45, p.hook + 4)); let t = hE;
segs.push({ start_s: 0, end_s: hE, phase: "hook", intensity: 36 });
for (let w = 0; w < 3; w++) {
segs.push({ start_s: t, end_s: t + p.pres, phase: w ? "peak" : "pressure", intensity: 56 + w * 14 }); t += p.pres;
if (p.rel > 0) { segs.push({ start_s: t, end_s: t + p.rel, phase: "relief", intensity: 22 }); t += p.rel; }
if (p.dead > 0) { segs.push({ start_s: t, end_s: t + p.dead, phase: "dead_wait", intensity: 10 }); t += p.dead; }
}
segs.push({ start_s: t, end_s: t + 50, phase: "boss", intensity: 94 }); t += 50;
if (p.rel > 0) { segs.push({ start_s: t, end_s: t + 10, phase: "relief", intensity: 28 }); t += 10; }
return { title: "Pacing", genre: p.genre, first_feedback_hook_s: p.hook, total_duration_s: t, segments: segs, personas: { novice: { win_rate: p.p.novice / 100 }, mid: { win_rate: p.p.mid / 100 }, skilled: { win_rate: p.p.skilled / 100 }, learner: { win_rate: p.p.learner / 100 } } };
};
const buildEco = () => {
const e = S.economy, fbs = [], convs = [{ id: "forge", from: "gold", to: "energy", cost: 15, output: 5, rate_limit: 1 }];
if (e.pos > 0) fbs.push({ id: "fb_pos", source_pool: "gold", target_node: "bounty", polarity: "positive", gain: e.pos, threshold: 40 });
if (e.neg > 0) fbs.push({ id: "fb_tax", source_pool: "gold", target_node: "sink", polarity: "negative", gain: e.neg, threshold: 70 }, { id: "fb_cat", source_pool: "energy", target_node: "graze", polarity: "negative", gain: -0.15, threshold: 35 });
if (e.arb) convs.push({ id: "sell", from: "energy", to: "gold", cost: 5, output: 24, rate_limit: 1 });
return { title: "Economy", genre: "action", seed: e.seed, turns: e.turns, runs: e.runs, pools: [{ id: "gold", initial: 50, min: 0, max: 600, critical_for_action: false }, { id: "energy", initial: 40, min: 0, max: 120, critical_for_action: true }], sources: [{ id: "bounty", to: "gold", rate: e.src, variance: 5 }, { id: "graze", to: "energy", rate: e.dl ? 7 : 16, variance: 3 }], drains: [{ id: "sink", from: "gold", rate: e.drn, variance: 3, required: false }, { id: "pulse", from: "energy", rate: e.dl ? 22 : 17, variance: 3, required: true }], converters: convs, feedback_edges: fbs };
};
const evalBridge = () => {
const b = S.bridge; let merged = null, metrics = null, findings = null, video = null, ds;
if (b.custom) { merged = { ...b.custom, calibrated: b.cal }; ds = SIM.inferDesignEvidenceFromPlaytest(merged, RULES); }
else if (b.preset === "healthy") { const ev = JSON.parse(JSON.stringify(TMPL.evidence || {})); ev.calibrated = b.cal; ev.human_playtesters = b.cal ? 5 : 0; ev.dimensions.F1.score = 4.9; ev.dimensions.F2.score = 4.8; ds = SIM.scoreDesign(ev, [], RULES); }
else { merged = { ...JSON.parse(JSON.stringify(SAMPLE.merged || {})), calibrated: b.cal }; metrics = SAMPLE.metrics; findings = SAMPLE.findings; video = SAMPLE.video; ds = SIM.inferDesignEvidenceFromPlaytest(merged, RULES); }
return { ds, rx: SIM.buildPrescriptions({ playtest_scores: merged, playtest_metrics: metrics, playtest_findings: findings, playtest_video: video, design_score: ds, quality_bar: b.qBar }, RULES) };
};
function drawKoster(res) {
const g = cvCtx("cv-koster"); if (!g) return;
const { c, w, h, P } = g, pl = 50, pr = 20, pt = 28, pb = 34, pw = w - pl - pr, ph = h - pt - pb, sx = (t) => pl + (t / 180) * pw, sy = (v) => pt + ph - (v / 100) * ph, pts = res.points;
c.fillStyle = P.bg; c.fillRect(0, 0, w, h); c.strokeStyle = P.gd; c.lineWidth = 1;
[0, 25, 50, 75, 100].forEach((v) => { path(c, [[pl, sy(v)], [pl + pw, sy(v)]], P.gd, 1); txt(c, v, pl - 8, sy(v) + 4, P.ax, `11px ${M}`, "right"); });
[0, 30, 60, 90, 120, 150, 180].forEach((t) => { path(c, [[sx(t), pt], [sx(t), pt + ph]], P.gd, 1); txt(c, `${t}s`, sx(t), pt + ph + 15, P.ax, `11px ${M}`, "center"); });
c.beginPath(); c.moveTo(sx(0), sy(100)); pts.forEach((p) => c.lineTo(sx(p.t), sy(p.hi))); c.lineTo(sx(180), sy(100)); c.closePath(); c.fillStyle = P.af; c.fill();
c.beginPath(); pts.forEach((p, i) => (i ? c.lineTo(sx(p.t), sy(p.hi)) : c.moveTo(sx(p.t), sy(p.hi)))); for (let i = pts.length - 1; i >= 0; i--) c.lineTo(sx(pts[i].t), sy(pts[i].lo)); c.closePath(); c.fillStyle = P.fl; c.fill();
c.beginPath(); pts.forEach((p, i) => (i ? c.lineTo(sx(p.t), sy(p.lo)) : c.moveTo(sx(p.t), sy(p.lo)))); c.lineTo(sx(180), sy(0)); c.lineTo(sx(0), sy(0)); c.closePath(); c.fillStyle = P.bf; c.fill();
path(c, pts.map((p) => [sx(p.t), sy(p.skill)]), P.ok, 2.4, [6, 4]);
path(c, pts.map((p) => [sx(p.t), sy(p.challenge)]), P.ac, 3);
pts.forEach((p) => { if (p.twist) { c.fillStyle = P.g2; c.beginPath(); c.arc(sx(p.t), sy(p.challenge), 4.5, 0, Math.PI * 2); c.fill(); } });
txt(c, "噪声焦虑区（DR-04）", pl + 10, pt + 18, P.er, `bold 12px ${F}`);
txt(c, "四步心流组块走廊", pl + pw * 0.42, sy(52), P.ok, `bold 12px ${F}`);
txt(c, "看穿无聊区（Grokking）", pl + pw - 150, pt + ph - 12, P.g2, `bold 12px ${F}`);
txt(c, "━ 挑战/认知负荷", pl, 18, P.ac, `12px ${F}`); txt(c, "┅ 组块掌握度", pl + 135, 18, P.ok, `12px ${F}`); txt(c, "● 变奏节点", pl + 250, 18, P.g2, `12px ${F}`);
}
function drawMda(res) {
const g = cvCtx("cv-mda"); if (!g) return;
const { c, w, h, P } = g; c.fillStyle = P.bg; c.fillRect(0, 0, w, h);
[{ x: 22, t: "M 机制层", s: "规则与动词", col: P.ac, it: [`核心规则: ${S.mda.cr}`, `涌现交互: ${S.mda.em}`, S.mda.c1 ? "× 清档强惩罚" : "✓ 擦弹即充能"] }, { x: 168, t: "D 动态层", s: "涌现策略", col: P.pu, it: [`优雅度: ${res.elegance_ratio ?? "—"}`, "贴脸风险回报", S.mda.c2 ? "× 45s 空等锁" : "✓ 节奏闭环"] }, { x: 314, t: "A 美学靶心", s: "情绪体验", col: res.redlines.length ? P.er : P.ok, it: [`主: ${res.mda_primary.join("+") || "无"}`, `副: ${res.mda_secondary.join("+") || "无"}`, `总数: ${res.mda_target_count} / 3`] }].forEach((b, i) => {
c.fillStyle = P.pn; c.strokeStyle = b.col; c.lineWidth = 2; c.beginPath(); c.roundRect(b.x, 36, 126, 240, 10); c.fill(); c.stroke();
txt(c, b.t, b.x + 63, 62, b.col, `bold 13.5px ${F}`, "center"); txt(c, b.s, b.x + 63, 80, P.ax, `11px ${F}`, "center");
b.it.forEach((t, ti) => txt(c, t, b.x + 63, 122 + ti * 46, t.startsWith("×") ? P.er : P.tx, `11.5px ${F}`, "center"));
if (i < 2) { path(c, [[b.x + 128, 140], [b.x + 144, 140]], P.ac, 2); path(c, [[b.x + 144, 180], [b.x + 128, 180]], P.g2, 2); }
});
txt(c, "建造方向：M → D → A", 22, 22, P.ax, `11.5px ${F}`); txt(c, "设计反推：A → D → M", 230, 22, P.g2, `11.5px ${F}`);
const cx = 602, cy = 166;
[{ r: 112, col: P.pu }, { r: 74, col: P.g2 }, { r: 40, col: P.ac }].forEach((rg) => { c.beginPath(); c.arc(cx, cy, rg.r, 0, Math.PI * 2); c.fillStyle = P.pn; c.fill(); c.lineWidth = 3; c.strokeStyle = S.mda.loops ? rg.col : P.er; c.setLineDash(S.mda.loops ? [] : [8, 5]); c.stroke(); c.setLineDash([]); });
txt(c, "30m 宏循环 · 横向目标", cx, cy - 86, P.pu, `bold 12px ${F}`, "center"); txt(c, "3m 中循环 · 波次构筑", cx, cy - 50, P.g2, `bold 12px ${F}`, "center");
txt(c, "30s 微循环", cx, cy + 4, P.ac, `bold 12px ${F}`, "center"); txt(c, S.mda.loops ? "同心循环咬合完整" : "⚠ 循环衔接断裂", cx, 304, S.mda.loops ? P.ok : P.er, `bold 12px ${F}`, "center");
}
function drawChoices(res) {
const g = cvCtx("cv-choices"); if (!g) return;
const { c, w, h, P } = g, dp = res.decision_audits[0] || {}, sh = dp.shares || [0.33, 0.33, 0.34], nm = ["擦弹雷环", "冲刺残影雷", "折光护盾"], cl = [P.ac, P.pu, P.g2], bx = 24, bw = 320, by = 48;
c.fillStyle = P.bg; c.fillRect(0, 0, w, h); txt(c, "选项选取分布（65% 预警 / 80% DR-02）", 22, 24, P.tx, `bold 13px ${F}`);
path(c, [[bx + bw * 0.65, by - 6], [bx + bw * 0.65, by + 130]], P.wn, 1.5, [4, 3]);
path(c, [[bx + bw * 0.80, by - 6], [bx + bw * 0.80, by + 130]], P.er, 1.5, [4, 3]);
sh.forEach((v, i) => {
const y = by + i * 44; c.fillStyle = P.pn; c.fillRect(bx, y + 14, bw, 18); c.fillStyle = v > 0.8 ? P.er : (v > 0.65 ? P.wn : cl[i]); c.fillRect(bx, y + 14, bw * v, 18);
txt(c, `${nm[i]} · 胜率 ${S.choices.wins[i]}%`, bx, y + 10, P.tx, `12px ${F}`); txt(c, `${(v * 100).toFixed(1)}%`, bx + bw, y + 10, P.tx, `bold 12px ${M}`, "right");
});
const ent = dp.normalized_entropy || 0;
c.fillStyle = P.pn; c.strokeStyle = P.gd; c.lineWidth = 1.5; c.beginPath(); c.roundRect(22, 198, 326, 102, 8); c.fill(); c.stroke();
txt(c, "香农归一化熵 H / log₂(N)", 36, 222, P.tx, `bold 12.5px ${F}`); txt(c, ent.toFixed(4), 36, 260, ent < 0.7 ? P.er : P.ok, `bold 28px ${M}`);
txt(c, ent >= 0.7 ? "健康阈值 >= 0.70（决策均衡）" : "⚠ 低于 0.70：偏斜或支配策略", 36, 286, P.ax, `11.5px ${F}`);
txt(c, "构筑协同图谱（Keystone vs 数值填充）", 388, 24, P.tx, `bold 13px ${F}`);
const tot = res.upgrade_audit.total_upgrades, cx = 568, cy = 166, r = 92;
const nds = Array.from({ length: tot }, (_, u) => { const a = -Math.PI / 2 + (u / tot) * Math.PI * 2; return { x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r, id: `U${u + 1}`, kd: u < S.choices.ks ? "ks" : (u < S.choices.ks + S.choices.fl ? "fl" : "ut") }; });
for (let e = 0; e < Math.min(S.choices.syn, tot - 1); e++) path(c, [[nds[e].x, nds[e].y], [nds[e + 1].x, nds[e + 1].y]], P.ac, 2.2);
nds.forEach((nd) => { c.beginPath(); c.arc(nd.x, nd.y, nd.kd === "ks" ? 18 : 14, 0, Math.PI * 2); c.fillStyle = nd.kd === "ks" ? P.ac : (nd.kd === "fl" ? P.er : P.g2); c.fill(); txt(c, nd.id, nd.x, nd.y + 4, "#0c0e1a", `bold 11px ${M}`, "center"); });
txt(c, `● Keystone(${res.upgrade_audit.keystone_count})`, 390, 304, P.ac, `11.5px ${F}`); txt(c, `● 数值填充(${res.upgrade_audit.stat_filler_count})`, 520, 304, P.er, `11.5px ${F}`); txt(c, `连通 ${Math.round((res.upgrade_audit.synergy_connectivity || 0) * 100)}%`, 648, 304, P.ok, `11.5px ${F}`);
}
function drawPacing(tl, res) {
const g = cvCtx("cv-pacing"); if (!g) return;
const { c, w, h, P } = g, pl = 46, pr = 20, pt = 22, pb = 102, pw = w - pl - pr, ph = h - pt - pb, tot = Math.max(1, res.total_duration_s || 300), sx = (t) => pl + (t / tot) * pw, sy = (v) => pt + ph - (v / 100) * ph;
c.fillStyle = P.bg; c.fillRect(0, 0, w, h);
[0, 25, 50, 75, 100].forEach((v) => { path(c, [[pl, sy(v)], [pl + pw, sy(v)]], P.gd, 1); txt(c, v, pl - 6, sy(v) + 4, P.ax, `10.5px ${M}`, "right"); });
const curve = [];
tl.segments.forEach((s) => {
const x1 = sx(s.start_s), x2 = sx(s.end_s), y = sy(s.intensity);
if (s.phase === "relief" || s.phase === "dead_wait" || s.phase === "boss") { c.fillStyle = s.phase === "relief" ? P.fl : (s.phase === "dead_wait" ? P.af : P.bf); c.fillRect(x1, pt, x2 - x1, ph); }
curve.push([x1, y], [(x1 + x2) / 2, Math.max(pt, y - (s.phase === "peak" || s.phase === "boss" ? 6 : 0))], [x2, y]);
});
path(c, curve, P.ac, 2.8);
const hx = sx(tl.first_feedback_hook_s), hc = tl.first_feedback_hook_s > res.max_hook_s ? P.er : P.g2;
path(c, [[hx, pt], [hx, pt + ph]], hc, 1.8, [4, 3]); txt(c, `首钩子 ${tl.first_feedback_hook_s}s`, Math.min(hx + 5, w - 90), pt + 14, hc, `bold 11.5px ${F}`);
const bands = RULES.genres?.[res.genre]?.persona_win_rate_bands || {}, py0 = pt + ph + 24;
txt(c, "四画像胜率梯度 vs 心流目标带", pl, py0 - 6, P.tx, `bold 12px ${F}`);
[["novice", "新手"], ["mid", "中档"], ["learner", "学习者"], ["skilled", "高手"]].forEach(([k, lbl], i) => {
const x = pl + i * 174, bw = 148, by = py0 + 14, wr = res.persona_gradient.win_rates[k] || 0, bd = bands[k] || [0, 1];
c.fillStyle = P.pn; c.fillRect(x, by, bw, 14); c.fillStyle = P.fl; c.fillRect(x + bd[0] * bw, by, (bd[1] - bd[0]) * bw, 14);
c.strokeStyle = P.ok; c.lineWidth = 1.2; c.strokeRect(x + bd[0] * bw, by, (bd[1] - bd[0]) * bw, 14);
c.fillStyle = wr >= bd[0] && wr <= bd[1] ? P.ac : P.er; c.beginPath(); c.arc(x + wr * bw, by + 7, 5, 0, Math.PI * 2); c.fill();
txt(c, `${lbl} ${Math.round(wr * 100)}%`, x, by + 30, P.tx, `11.5px ${F}`); txt(c, `[${Math.round(bd[0] * 100)}-${Math.round(bd[1] * 100)}%]`, x + 68, by + 30, P.ax, `10.5px ${M}`);
});
}
function drawEconomy(res) {
const g = cvCtx("cv-economy"); if (!g) return;
const { c, w, h, P } = g, pl = 54, pr = 20, pt = 28, pb = 34, pw = w - pl - pr, ph = h - pt - pb, gp = res.pool_summaries.gold || { p10_trajectory: [50], p50_trajectory: [50], p90_trajectory: [50] }, ep = res.pool_summaries.energy || { p50_trajectory: [40] }, nT = res.turns;
const maxY = Math.max(150, Math.ceil(Math.max(gp.peak_p90 || 100, ep.peak_p90 || 100) / 50) * 50), sx = (t) => pl + (t / nT) * pw, sy = (v) => pt + ph - (v / maxY) * ph;
c.fillStyle = P.bg; c.fillRect(0, 0, w, h);
for (let k = 0; k <= 4; k++) { const v = (maxY * k) / 4; path(c, [[pl, sy(v)], [pl + pw, sy(v)]], P.gd, 1); txt(c, Math.round(v), pl - 8, sy(v) + 4, P.ax, `11px ${M}`, "right"); }
[0, 5, 10, 15, 20, 25, 30].forEach((t) => { if (t <= nT) txt(c, `T${t}`, sx(t), pt + ph + 15, P.ax, `11px ${M}`, "center"); });
if (250 <= maxY) { path(c, [[pl, sy(250)], [pl + pw, sy(250)]], P.er, 1.6, [5, 4]); txt(c, "DR-03 通胀红线 (5.0x)", pl + pw - 6, sy(250) - 5, P.er, `bold 11px ${F}`, "right"); }
c.beginPath(); gp.p90_trajectory.forEach((v, i) => (i ? c.lineTo(sx(i), sy(v)) : c.moveTo(sx(i), sy(v))));
for (let i = nT; i >= 0; i--) c.lineTo(sx(i), sy(gp.p10_trajectory[i])); c.closePath(); c.fillStyle = P.df; c.fill();
path(c, gp.p50_trajectory.map((v, i) => [sx(i), sy(v)]), P.ac, 3);
path(c, ep.p50_trajectory.map((v, i) => [sx(i), sy(v)]), P.g2, 2.4, [6, 3]);
txt(c, "━ 金币池 p50（阴影 p10–p90 · 200 局）", pl, 18, P.ac, `12px ${F}`); txt(c, "┅ 能量池 p50（防死锁）", pl + 275, 18, P.g2, `12px ${F}`);
}
function renderControls(el) {
let h = "";
if (S.tab === "koster") {
const k = S.koster;
h = `<div class="card"><h2>Koster 模式与组块预设</h2><div class="btn-row">${pBtn("koster:flow", k.preset === "flow", "四步心流")}${pBtn("koster:overload", k.preset === "overload", "噪声过载 DR-04", "danger")}${pBtn("koster:grok", k.preset === "grok", "看穿无聊 DR-05")}</div></div><div class="card"><h3>参数调控</h3>${rng("k-c", "30s 新概念数", k.c30.toFixed(1), 1, 6, 0.5, " 个")}${rng("k-t", "变奏间隔", k.tw, 20, 140, 5, " s")}${rng("k-w", "单步字数", k.w, 0, 120, 5, " 字")}${rng("k-s", "四步教学", k.steps, 0, 4, 1, "/4")}${chk("k-i", "做中学交互引导", k.inter)}</div>`;
} else if (S.tab === "mda") {
const m = S.mda, am = RULES.mda_aesthetics || {};
const chips = SIM.MDA_LIST.map((a) => { const r = m.primary.includes(a) ? "primary" : (m.secondary.includes(a) ? "secondary" : "none"); return `<button type="button" class="mda-chip" data-mda="${a}" data-role="${r}"><div class="m-top"><span>${a}</span><span class="mono">${r === "primary" ? "主靶" : r === "secondary" ? "副靶" : "未选"}</span></div><div class="m-sub">${esc(am[a]?.zh || a)}</div></button>`; }).join("");
h = `<div class="card"><h2>MDA 8 类乐趣靶心</h2><p class="card-sub">点击切换：未选 → 主靶 → 副靶（≤3）</p><div class="btn-row" style="margin-bottom:10px">${pBtn("mda:aligned", m.preset === "aligned", "高优雅度对齐")}${pBtn("mda:conflict", m.preset === "conflict", "触发 DR-01 矛盾", "danger")}</div><div class="mda-grid">${chips}</div></div><div class="card"><h3>机制约束与优雅度</h3>${chk("m-c1", "加入「高压清档惩罚」冲突", m.c1)}${chk("m-c2", "加入「45s 体力等待锁」冲突", m.c2)}${chk("m-lp", "30s/3m/30m 同心循环完整", m.loops)}${rng("m-r", "核心规则数", m.cr, 2, 12)}${rng("m-e", "涌现交互数", m.em, 2, 20)}</div>`;
} else if (S.tab === "choices") {
const ch = S.choices;
h = `<div class="card"><h2>Sid Meier 决策预设</h2><div class="btn-row">${pBtn("choices:healthy", ch.preset === "healthy", "健康三角")}${pBtn("choices:dominant", ch.preset === "dominant", "支配策略 DR-02", "danger")}${pBtn("choices:sponge", ch.preset === "sponge", "数值海绵 DR-05")}</div></div><div class="card"><h3>选取率与构筑池</h3>${rng("c-0", "擦弹雷环 权重", ch.picks[0], 2, 92)}${rng("c-1", "冲刺残影雷 权重", ch.picks[1], 2, 92)}${rng("c-2", "折光护盾 权重", ch.picks[2], 2, 92)}${rng("c-k", "Keystone 质变", ch.ks, 0, 6)}${rng("c-f", "数值填充数", ch.fl, 0, 8)}${chk("c-t", "选项具明确代价与情境优势", ch.tr)}${chk("c-d", "存在严格劣势废选项", ch.dom)}</div>`;
} else if (S.tab === "pacing") {
const p = S.pacing, gOpts = Object.entries(RULES.genres || {}).map(([k, v]) => `<option value="${k}"${p.genre === k ? " selected" : ""}>${k} · ${esc(v.zh || k)}</option>`).join("");
h = `<div class="card"><h2>Schell 兴趣曲线预设</h2><div class="btn-row">${pBtn("pacing:sawtooth", p.preset === "sawtooth", "锯齿心流")}${pBtn("pacing:burnout", p.preset === "burnout", "高压无喘息 DR-06", "danger")}${pBtn("pacing:deadwait", p.preset === "deadwait", "垃圾等待 DR-06")}</div></div><div class="card"><h3>节拍与四画像参数</h3><div class="ctl"><label for="p-g">目标品类</label><select id="p-g">${gOpts}</select></div>${rng("p-h", "开场首钩子", p.hook, 3, 40, 1, " s")}${rng("p-p", "单波加压", p.pres, 25, 145, 5, " s")}${rng("p-r", "喘息谷", p.rel, 0, 40, 2, " s")}${rng("p-d", "波间空等", p.dead, 0, 35, 5, " s")}${rng("p-m", "中档胜率", p.p.mid, 0, 90, 1, "%")}${rng("p-s", "高手胜率", p.p.skilled, 5, 95, 1, "%")}</div>`;
} else if (S.tab === "economy") {
const e = S.economy;
h = `<div class="card"><h2>Machinations 经济预设</h2><div class="btn-row">${pBtn("economy:balanced", e.preset === "balanced", "负反馈稳态")}${pBtn("economy:snowball", e.preset === "snowball", "滚雪球 DR-03", "danger")}${pBtn("economy:deadlock", e.preset === "deadlock", "死锁 DR-03", "danger")}${pBtn("economy:arbitrage", e.preset === "arbitrage", "套利环", "danger")}</div></div><div class="card"><h3>确定性蒙特卡洛（200 局）</h3>${rng("e-s", "金币源产出", e.src, 10, 60)}${rng("e-d", "金币漏消耗", e.drn, 2, 40)}${rng("e-p", "正反馈增益", e.pos.toFixed(2), 0, 0.25, 0.01)}${rng("e-n", "负反馈阻尼", e.neg.toFixed(2), 0, 0.30, 0.01)}<div class="ctl"><div class="ctl-row"><label for="e-sd">种子 Seed</label><output>${e.seed}</output></div><input id="e-sd" type="number" min="1" max="99999" value="${e.seed}"></div></div>`;
} else {
const b = S.bridge;
h = `<div class="card"><h2>试玩 → 设计处方预设</h2><div class="btn-row">${pBtn("bridge:arena-low", b.preset === "arena-low" && !b.custom, "竞技场低分样板")}${pBtn("bridge:healthy", b.preset === "healthy" && !b.custom, "健康达标样板")}</div></div><div class="card"><h3>导入本地 merged.json</h3><div class="file-drop"><input id="b-file" type="file" accept=".json,application/json"><span>导入 <code>game-playtest-guide</code> 的 <code>merged.json</code></span></div>${b.note ? `<p class="card-sub" style="margin-top:8px;color:var(--pass)">${esc(b.note)}</p>` : ""}<div style="margin-top:10px">${chk("b-cal", "同轮真人校准（解锁 5.0）", b.cal)}</div>${rng("b-bar", "质量基准线", b.qBar.toFixed(1), 3.0, 4.5, 0.1)}</div>`;
}
el.innerHTML = h;
bindCtls();
}
function renderVerdict(el, st, rls, ws, cli) {
const li = [...(rls || []).map((x) => `<li class="diag-item ${x.blocking ? "fail" : "warn"}"><strong>${esc(x.code + " · " + x.title)}</strong><br>${esc(x.detail)}</li>`), ...(ws || []).map((w) => `<li class="diag-item warn">${esc(w)}</li>`)];
if (!li.length) li.push('<li class="diag-item pass"><strong>零红线 · 零告警</strong><br>当前参数满足经典设计理论基线。</li>');
el.innerHTML = `<div class="card"><div class="card-head"><h3>实时设计判定</h3><span class="badge" data-status="${st}">${stLbl(st)}</span></div><ul class="diag-list">${li.join("")}</ul></div><div class="card"><h3>对应本地 CLI 复核命令</h3><div class="cli-box">${esc(cli)}</div></div><div class="card"><h3>六大设计红线</h3><div class="rx-meta"><span class="pill-tag">DR-01 MDA矛盾</span><span class="pill-tag">DR-02 支配策略</span><span class="pill-tag">DR-03 经济崩盘</span><span class="pill-tag">DR-04 认知过载</span><span class="pill-tag">DR-05 数值海绵</span><span class="pill-tag">DR-06 节拍失衡</span><span class="pill-tag">DR-07 数值断层</span></div></div>`;
}
function renderAll() {
const ctl = document.getElementById("controls-col"), stg = document.getElementById("stage-col"), vrd = document.getElementById("verdict-col");
renderControls(ctl);
document.querySelectorAll("[data-tab-btn]").forEach((b) => b.setAttribute("aria-selected", String(b.getAttribute("data-tab-btn") === S.tab)));
document.querySelectorAll("[data-theme-btn]").forEach((b) => b.setAttribute("aria-pressed", String(b.getAttribute("data-theme-btn") === S.theme)));
const CLI = "python -B tools/design_eval_cli.py ";
if (S.tab === "koster") {
const k = S.koster, r = SIM.simulateKosterCorridor({ conceptsPer30s: k.c30, twistIntervalS: k.tw, tutorialWords: k.w, interactive: k.inter, fourSteps: k.steps }, RULES);
stg.innerHTML = stageBox("Koster 模式学习与组块走廊", r.status, r.mode_label, "对比「噪声焦虑（DR-04）/ 四步心流走廊 / 看穿无聊（DR-05）」", "cv-koster", [["心流占比", Math.round(r.flow_ratio * 100) + "%", "建议 ≥65%"], ["噪声焦虑", Math.round(r.anxiety_ratio * 100) + "%", "DR-04"], ["看穿无聊", Math.round(r.boredom_ratio * 100) + "%", "DR-05"], ["组块数", r.chunked_patterns, "180s 吸收"]]);
drawKoster(r); renderVerdict(vrd, r.status, r.redlines, [], CLI + "loop-audit templates/loop-spec.example.json");
} else if (S.tab === "mda") {
const r = evalMda();
stg.innerHTML = stageBox("MDA 双向因果链 &amp; 30s/3m/30m 同心循环", r.status, stLbl(r.status), "目标美学反推机制与动态，主副靶心 ≤3 项，优雅度 ≥1.5", "cv-mda", [["MDA 靶心", r.mda_target_count + " / 3", "超3触发DR-01"], ["矛盾机制", r.mda_contradictions.length, "必须为0"], ["优雅度", r.elegance_ratio?.toFixed(2) ?? "—", "≥" + r.elegance_min], ["同心循环", r.concentric_loops_complete ? "完整咬合" : "衔接断裂", "30s×3m×30m"]]);
drawMda(r); renderVerdict(vrd, r.status, r.redlines, r.warnings, CLI + "brief templates/design-brief.example.json");
} else if (S.tab === "choices") {
const r = evalChoices(), d0 = r.decision_audits[0] || {};
stg.innerHTML = stageBox("Sid Meier 有趣决策与构筑协同矩阵", r.status, stLbl(r.status), "香农归一化熵、支配策略（>80% DR-02）与 Keystone 占比", "cv-choices", [["香农熵", d0.normalized_entropy?.toFixed(4) ?? "—", "建议 ≥0.70"], ["最高占比", d0.max_pick_share != null ? (d0.max_pick_share * 100).toFixed(1) + "%" : "—", "红线 ≤80%"], ["Keystone", Math.round((r.upgrade_audit.keystone_ratio || 0) * 100) + "%", "动作 ≥35%"], ["协同连通", Math.round((r.upgrade_audit.synergy_connectivity || 0) * 100) + "%", "建议 ≥70%"]]);
drawChoices(r); renderVerdict(vrd, r.status, r.redlines, r.warnings, CLI + "choice-audit templates/choice-table.example.json");
} else if (S.tab === "pacing") {
const tl = buildTL(), r = SIM.analyzePacing(tl, RULES), rb = r.relief_target_band || [0.15, 0.25];
stg.innerHTML = stageBox("Schell 锯齿兴趣曲线与四画像心流通道", r.status, stLbl(r.status), `品类 ${r.genre}：首钩子 ≤${r.max_hook_s}s、连续高压 ≤${r.max_allowed_high_pressure_s}s、喘息谷 ${Math.round(rb[0] * 100)}–${Math.round(rb[1] * 100)}%`, "cv-pacing", [["喘息谷", (r.relief_ratio * 100).toFixed(1) + "%", `目标 ${Math.round(rb[0] * 100)}–${Math.round(rb[1] * 100)}%`], ["连续高压", r.max_continuous_high_pressure_s + "s", `红线 ≤${r.max_allowed_high_pressure_s}s`], ["垃圾等待", (r.dead_wait_ratio * 100).toFixed(1) + "%", "红线 <15%"], ["四画像", r.persona_gradient.monotonic_ok ? "单调健康" : "倒挂", "偏离 " + r.persona_gradient.band_deviations.length + " 项"]]);
drawPacing(tl, r); renderVerdict(vrd, r.status, r.redlines, r.warnings, CLI + `pacing-curve templates/pacing-timeline.example.json --config configs/genre-${r.genre}.yaml`);
if (window.CombatCurveLab) window.CombatCurveLab.mount(stg, vrd, r.genre, RULES);
} else if (S.tab === "economy") {
const r = SIM.simulateEconomy(buildEco(), { runs: S.economy.runs, turns: S.economy.turns, seed: S.economy.seed }, RULES);
stg.innerHTML = stageBox("Machinations 确定性经济模拟（200 局蒙特卡洛）", r.status, stLbl(r.status), "Mulberry32 确定性种子对比「滚雪球崩盘 (DR-03)」与「负反馈稳态」", "cv-economy", [["经济死锁", (r.deadlock_rate * 100).toFixed(1) + "%", "红线 ≤15%"], ["终局通胀", r.max_inflation_ratio.toFixed(2) + "x", "动作 ≤5.0x"], ["套利环", r.arbitrage_loops.length, "必须为 0"], ["正/负边", `${r.feedback_balance.positive_edges}/${r.feedback_balance.negative_edges}`, "Seed #" + r.seed]]);
drawEconomy(r); renderVerdict(vrd, r.status, r.redlines, r.warnings, `${CLI}economy-sim templates/economy-graph.example.json --runs 200 --seed ${r.seed}`);
} else {
const { ds, rx } = evalBridge();
const bars = SIM.ALL_DIMS.map((fd) => { const dm = ds.dimensions[fd], v = dm.effective_score, col = v == null ? "var(--untested)" : (v < 3 ? "var(--fail)" : (v < S.bridge.qBar ? "var(--warn)" : "var(--pass)")); return `<div class="f-bar-row"><strong class="mono">${fd}</strong><div class="f-bar-track"><div class="f-bar-fill" style="width:${v != null ? v * 20 : 0}%;background:${col}"></div></div><span class="mono" style="text-align:right">${dm.not_applicable ? "N/A" : (v != null ? v.toFixed(2) : "未测")}</span></div>`; }).join("");
const rxs = rx.prescriptions.map((it) => `<div class="rx-card${it.priority === "P0" ? " p0" : ""}"><div class="rx-head"><span class="rx-title">${esc(it.id + " · " + it.title)}</span><span class="badge" data-status="${it.priority === "P0" ? "fail" : "warning"}">${esc(it.priority + " · " + it.five_repo_route.repo)}</span></div><div class="rx-meta">证据：${esc(it.root_cause)}</div><div>${(it.theory_lenses || []).map((l) => `<span class="pill-tag">${esc(l.name)}</span>`).join("")}<span class="pill-tag mono">${esc(it.five_repo_route.target_skill)}</span></div><div class="rx-body"><strong>改法：</strong>${esc(it.mechanism_changes?.[0] || "")}<br><strong>起步带：</strong>${esc(it.numeric_starting_band || "")}</div></div>`).join("") || '<div class="diag-item pass">所有已测维度达标，无待整改设计处方。</div>';
const rSum = Object.entries(rx.five_repo_summary).map(([k, v]) => `<span class="pill-tag">${esc(k)} × ${v}</span>`).join("") || '<span class="pill-tag">全部达标</span>';
stg.innerHTML = `<div class="card"><div class="card-head"><h2>F1–F8 设计诊断 &amp; 姊妹仓正交处方工作台</h2><span class="badge" data-status="${ds.status}">F1–F8 ${ds.weighted.partial_renormalized?.toFixed(2) ?? "—"}</span></div><p class="card-sub">${ds.calibrated ? "已同轮真人校准，解锁 5.0 满分。" : "未做真人校准：AI/工具硬封顶 4.5 分（ai_cap=4.5）。"}</p><div>${bars}</div><div style="margin-top:10px"><strong>姊妹仓分流：</strong>${rSum}</div><div class="rx-list">${rxs}</div></div>`;
const ws = rx.keep_highlights.map((kh) => `保护 L 亮点：${kh.id} ${kh.title}`);
if (ds.ai_capped) ws.unshift("存在维度触发 AI 4.5 硬封顶，须同轮真人校准解锁 5.0。");
renderVerdict(vrd, rx.prescriptions.some((x) => x.priority === "P0") ? "fail" : ds.status, ds.redlines, ws, CLI + "prescribe --playtest-scores fixtures/arena-dodge-playtest-sample/merged.json --playtest-metrics fixtures/arena-dodge-playtest-sample/metrics.json");
}
}
function bindCtls() {
const on = (id, ev, fn) => { const e = document.getElementById(id); if (e) e.addEventListener(ev, fn); };
document.querySelectorAll("[data-pre]").forEach((b) => { b.onclick = () => applyPreset(b.getAttribute("data-pre")); });
document.querySelectorAll("[data-mda]").forEach((b) => { b.onclick = () => { const a = b.getAttribute("data-mda"), m = S.mda, pi = m.primary.indexOf(a), si = m.secondary.indexOf(a); if (pi >= 0) { m.primary.splice(pi, 1); m.secondary.push(a); } else if (si >= 0) m.secondary.splice(si, 1); else m.primary.push(a); m.preset = "custom"; renderAll(); }; });
[["k-c", "input", (v) => (S.koster.c30 = +v, S.koster.preset = "custom")], ["k-t", "input", (v) => (S.koster.tw = +v, S.koster.preset = "custom")], ["k-w", "input", (v) => (S.koster.w = +v, S.koster.preset = "custom")], ["k-s", "input", (v) => (S.koster.steps = +v, S.koster.preset = "custom")], ["k-i", "change", (_, c) => (S.koster.inter = c)], ["m-c1", "change", (_, c) => (S.mda.c1 = c)], ["m-c2", "change", (_, c) => (S.mda.c2 = c)], ["m-lp", "change", (_, c) => (S.mda.loops = c)], ["m-r", "input", (v) => (S.mda.cr = +v)], ["m-e", "input", (v) => (S.mda.em = +v)], ["c-0", "input", (v) => (S.choices.picks[0] = +v, S.choices.preset = "custom")], ["c-1", "input", (v) => (S.choices.picks[1] = +v, S.choices.preset = "custom")], ["c-2", "input", (v) => (S.choices.picks[2] = +v, S.choices.preset = "custom")], ["c-k", "input", (v) => (S.choices.ks = +v)], ["c-f", "input", (v) => (S.choices.fl = +v)], ["c-t", "change", (_, c) => (S.choices.tr = c)], ["c-d", "change", (_, c) => (S.choices.dom = c)], ["p-g", "change", (v) => (S.pacing.genre = v, S.pacing.preset = "custom")], ["p-h", "input", (v) => (S.pacing.hook = +v, S.pacing.preset = "custom")], ["p-p", "input", (v) => (S.pacing.pres = +v, S.pacing.preset = "custom")], ["p-r", "input", (v) => (S.pacing.rel = +v, S.pacing.preset = "custom")], ["p-d", "input", (v) => (S.pacing.dead = +v, S.pacing.preset = "custom")], ["p-m", "input", (v) => (S.pacing.p.mid = +v)], ["p-s", "input", (v) => (S.pacing.p.skilled = +v)], ["e-s", "input", (v) => (S.economy.src = +v, S.economy.preset = "custom")], ["e-d", "input", (v) => (S.economy.drn = +v, S.economy.preset = "custom")], ["e-p", "input", (v) => (S.economy.pos = +v, S.economy.preset = "custom")], ["e-n", "input", (v) => (S.economy.neg = +v, S.economy.preset = "custom")], ["e-sd", "change", (v) => (S.economy.seed = Math.max(1, Math.round(+v || 42)))], ["b-cal", "change", (_, c) => (S.bridge.cal = c)], ["b-bar", "input", (v) => (S.bridge.qBar = +v)]].forEach(([id, ev, fn]) => on(id, ev, (e) => { fn(e.target.value, e.target.checked); renderAll(); }));
on("b-file", "change", (e) => { const f = e.target.files?.[0]; if (!f) return; const rd = new FileReader(); rd.onload = () => { try { S.bridge.custom = JSON.parse(String(rd.result || "{}")); S.bridge.note = `已导入 ${f.name}`; } catch (err) { S.bridge.note = `解析失败：${err.message}`; } renderAll(); }; rd.readAsText(f, "utf-8"); });
}
function applyPreset(key) {
const ps = String(key || "").split(":"), sc = ps.length === 2 ? ps[0] : S.tab, nm = ps.length === 2 ? ps[1] : ps[0];
if (sc === "bridge") { S.bridge.custom = null; S.bridge.note = ""; S.bridge.preset = nm === "healthy" ? "healthy" : "arena-low"; }
else if (PR[sc]?.[nm]) { const sd = S.economy.seed; S[sc] = JSON.parse(JSON.stringify(PR[sc][nm])); if (sc === "economy") S.economy.seed = sd; }
else return false;
renderAll(); return true;
}
const setTab = (id) => (TABS.includes(id) ? (S.tab = id, renderAll(), true) : false);
const setTheme = (th) => (S.theme = th === "light" ? "light" : "dark", document.documentElement.setAttribute("data-theme", S.theme), renderAll(), true);
const importMergedJson = (obj, label) => { S.bridge.custom = obj; S.bridge.note = `已导入 ${label || "merged.json"}`; S.tab = "bridge"; renderAll(); return evalBridge(); };
function init() {
const ps = new URLSearchParams(root.location.search);
if (ps.get("record") === "1") { S.record = true; document.documentElement.classList.add("rec"); }
S.theme = ps.get("theme") === "light" ? "light" : "dark"; document.documentElement.setAttribute("data-theme", S.theme);
if (TABS.includes(ps.get("tab"))) S.tab = ps.get("tab"); if (ps.get("preset")) applyPreset(ps.get("preset"));
document.querySelectorAll("[data-tab-btn]").forEach((b) => b.addEventListener("click", () => setTab(b.getAttribute("data-tab-btn"))));
document.querySelectorAll("[data-theme-btn]").forEach((b) => b.addEventListener("click", () => setTheme(b.getAttribute("data-theme-btn"))));
document.addEventListener("keydown", (ev) => { if (["INPUT", "TEXTAREA", "SELECT"].includes(ev.target?.tagName)) return; const i = +ev.key - 1; if (i >= 0 && i < TABS.length) { ev.preventDefault(); setTab(TABS[i]); } });
renderAll();
root.__DESIGN_LAB__ = { ready: true, version: "1.3.0", rulesVersion: RULES.version || "1.0", setTab, setTheme, applyPreset, importMergedJson, renderNow: renderAll, getState: () => JSON.parse(JSON.stringify(S)), sim: SIM };
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})(typeof window !== "undefined" ? window : globalThis);
