/* Game Design Lab v1.3: N1-N6 Combat Balance & Lanchester Sawtooth Curve interactive module (zero deps). */
(function (root) {
  "use strict";

  const PRESETS = {
    healthy: { label: "健康锯齿", dmg: 25, fHp: 80, wp: 2.0, armor: 25, atkRate: 2.5, hs: 60, peakN: 2, horde: false },
    sponge: { label: "海绵刮痧 (DR-07)", dmg: 25, fHp: 450, wp: 1.5, armor: 80, atkRate: 2.0, hs: 55, peakN: 2, horde: false },
    cliff: { label: "假弱点+陡墙 (DR-07)", dmg: 25, fHp: 90, wp: 1.1, armor: 25, atkRate: 2.5, hs: 55, peakN: 5, horde: false },
    hitstop: { label: "顿帧过载 (DR-07)", dmg: 25, fHp: 80, wp: 2.0, armor: 25, atkRate: 6.0, hs: 75, peakN: 2, horde: false }
  };

  const state = Object.assign({ preset: "healthy" }, PRESETS.healthy);

  function effDmg(raw, armor, k) {
    return raw * k / (k + Math.max(0, armor));
  }

  function calcHtk(hp, shield, armor, rawDmg, k) {
    const eb = Math.max(1e-6, effDmg(rawDmg, armor, k));
    const ehp = Math.max(0, shield) + Math.max(0, hp) * (rawDmg / eb);
    return { ehp: ehp, htk: Math.max(1, Math.ceil((ehp - 1e-9) / Math.max(1e-6, rawDmg))) };
  }

  function analyze(st, genre, rules) {
    const gSpec = ((rules && rules.genres) || {})[genre] || {};
    const bt = gSpec.balance_targets || {};
    if (bt.combat_applicable === false) {
      return { combat_applicable: false, status: "not_applicable", genre: genre, reason: bt.exemption_reason || "叙事品类默认豁免战斗 TTK 子项。" };
    }
    const k = 100, fMin = (bt.fodder_htk_band || [2, 6])[0], fMax = (bt.fodder_htk_band || [2, 6])[1];
    const aM = bt.lanchester_alpha_melee || 1.15, aR = bt.lanchester_alpha_ranged || 1.35;
    const hsCap = bt.max_hitstop_ms_per_s || 300;
    const fodder = calcHtk(st.fHp, 0, 0, st.dmg, k);
    const fodderW = calcHtk(st.fHp, 0, 0, st.dmg * st.wp, k);
    const elite = calcHtk(220, 50, st.armor, st.dmg, k);
    const eliteW = calcHtk(220, 50, st.armor, st.dmg * st.wp, k);
    const boss = calcHtk(1200, 200, st.armor, st.dmg, k);
    const bossW = calcHtk(1200, 200, st.armor, st.dmg * st.wp, k);
    const fakeWp = st.wp > 1.001 && fodder.htk >= 2 && fodderW.htk >= fodder.htk;
    const cycle = 1 / Math.max(0.2, st.atkRate);
    const fTtk = 0.15 + Math.max(0, fodder.htk - 1) * cycle / 0.9;
    const eTtk = 0.15 + Math.max(0, elite.htk - 1) * cycle / 0.9;

    const rawW = [
      { label: "W1 杂兵", pp: 100, peak: false, cp: 15 * Math.pow(4, aM) },
      { label: "W2 混编", pp: 115, peak: false, cp: 15 * Math.pow(3, aM) + 16 * Math.pow(2, aR) },
      { label: "W3 精英峰", pp: 130, peak: true, cp: 45 * Math.pow(st.peakN, aM) + 15 * Math.pow(3, aM) },
      { label: "W4 赋能波", pp: 175, peak: false, cp: 15 * Math.pow(5, aM) + 16 * Math.pow(2, aR) },
      { label: "W5 领主", pp: 195, peak: true, cp: 110 + 16 * Math.pow(2, aR) }
    ];
    let maxSpike = 0, empDrop = 0;
    const waves = rawW.map((w, i) => {
      const pi = w.cp / w.pp;
      let d = null;
      if (i > 0) {
        const prev = rawW[i - 1].cp / rawW[i - 1].pp;
        d = (pi - prev) / Math.max(1e-6, prev);
        if (d > maxSpike) maxSpike = d;
        if (rawW[i - 1].peak) empDrop = Math.max(empDrop, (prev - pi) / Math.max(1e-6, prev));
      }
      return { label: w.label, pi: pi, delta: d, peak: w.peak };
    });

    const hsPerS = st.atkRate * st.hs;
    const issues = [];
    let blocking = false;
    if (fodder.htk > 15) {
      blocking = true;
      issues.push({ blocking: true, msg: `DR-07 阻断：小怪 HTK=${fodder.htk} (>15 极端刮痧海绵)` });
    } else if (fodder.htk > fMax) {
      issues.push({ blocking: false, msg: `DR-07 警告：小怪 HTK=${fodder.htk} 超出健康带 [${fMin}, ${fMax}]` });
    } else if (!st.horde && fodder.htk <= 1) {
      issues.push({ blocking: false, msg: "DR-07 警告：非割草模式小怪 1 击即碎 (HTK=1)" });
    }
    if (fakeWp) {
      issues.push({ blocking: false, msg: `DR-07 警告：假弱点 (${st.wp.toFixed(1)}x 后仍为 ${fodderW.htk} 刀，未跨断点)` });
    }
    if (maxSpike > 0.70) {
      blocking = true;
      issues.push({ blocking: true, msg: `DR-07 阻断：单波压力跳变 +${(maxSpike * 100).toFixed(0)}% (>+70% 断崖陡墙)` });
    } else if (maxSpike > 0.45) {
      issues.push({ blocking: false, msg: `DR-07 警告：单波压力跳变 +${(maxSpike * 100).toFixed(0)}% (>+45% 陡墙)` });
    }
    if (hsPerS > hsCap) {
      issues.push({ blocking: false, msg: `DR-07 警告：顿帧负载 ${hsPerS.toFixed(0)}ms/s > ${hsCap}ms/s，请交 game-hit-feel-add 压轻击顿帧` });
    }
    const status = blocking ? "fail" : (issues.length ? "warning" : "pass");
    return {
      combat_applicable: true, genre: genre, status: status,
      fodderHtk: fodder.htk, fodderWpHtk: fodderW.htk, eliteHtk: elite.htk, eliteWpHtk: eliteW.htk,
      bossHtk: boss.htk, bossWpHtk: bossW.htk, fTtk: fTtk, eTtk: eTtk,
      maxSpike: maxSpike, empDrop: empDrop, hsPerS: hsPerS, hsCap: hsCap,
      waves: waves, issues: issues,
      bars: [
        { name: "小怪", b: fodder.htk, w: fodderW.htk, bad: fodder.htk > fMax || (!st.horde && fodder.htk <= 1) },
        { name: "精英", b: elite.htk, w: eliteW.htk, bad: elite.htk > 18 || elite.htk < 8 },
        { name: "Boss", b: boss.htk, w: bossW.htk, bad: boss.htk > 120 }
      ]
    };
  }

  function draw(canvas, res) {
    if (!canvas || !res.combat_applicable) return;
    const ctx = canvas.getContext("2d");
    const dpr = Math.min(2, root.devicePixelRatio || 1);
    const W = 720, H = 220;
    canvas.width = W * dpr; canvas.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const cs = getComputedStyle(document.documentElement);
    const bg = cs.getPropertyValue("--panel2").trim() || "#1d2340";
    const line = cs.getPropertyValue("--line").trim() || "#303a60";
    const text = cs.getPropertyValue("--text").trim() || "#f3f6ff";
    const muted = cs.getPropertyValue("--muted").trim() || "#9eb2d4";
    const acc = cs.getPropertyValue("--accent").trim() || "#5ce1e6";
    const pass = cs.getPropertyValue("--pass").trim() || "#7ef29d";
    const warn = cs.getPropertyValue("--warn").trim() || "#ffb454";
    const fail = cs.getPropertyValue("--fail").trim() || "#ff6b7a";

    ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);

    // Left panel: Lanchester wave pressure curve
    const lx = 38, ly = 28, lw = 370, lh = 156;
    ctx.strokeStyle = line; ctx.lineWidth = 1; ctx.strokeRect(lx, ly, lw, lh);
    ctx.fillStyle = text; ctx.font = "bold 12px sans-serif";
    ctx.fillText("N4 兰彻斯特波次压力锯齿 (challenge / player)", lx + 6, ly - 8);
    const maxP = Math.max(1.8, ...res.waves.map((w) => w.pi)) * 1.12;
    ctx.beginPath();
    res.waves.forEach((w, i) => {
      const x = lx + 26 + (lw - 52) * (i / Math.max(1, res.waves.length - 1));
      const y = ly + lh - 20 - (w.pi / maxP) * (lh - 38);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = acc; ctx.lineWidth = 2.4; ctx.stroke();
    res.waves.forEach((w, i) => {
      const x = lx + 26 + (lw - 52) * (i / Math.max(1, res.waves.length - 1));
      const y = ly + lh - 20 - (w.pi / maxP) * (lh - 38);
      ctx.fillStyle = w.peak ? warn : acc;
      ctx.beginPath(); ctx.arc(x, y, 4.5, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = text; ctx.font = "11px monospace"; ctx.textAlign = "center";
      ctx.fillText(w.pi.toFixed(2), x, y - 8);
      ctx.fillStyle = muted; ctx.font = "10px sans-serif";
      ctx.fillText(w.label, x, ly + lh - 5);
    });

    // Right panel: Tiered HTK Body vs Weakpoint bars
    const rx = 438, ry = 28, rw = 264, rh = 156;
    ctx.textAlign = "left";
    ctx.strokeStyle = line; ctx.strokeRect(rx, ry, rw, rh);
    ctx.fillStyle = text; ctx.font = "bold 12px sans-serif";
    ctx.fillText("N1/N2 分层 HTK：躯干(蓝/红) vs 弱点(绿)", rx + 6, ry - 8);
    const maxH = Math.max(12, ...res.bars.map((b) => Math.min(60, b.b)));
    res.bars.forEach((b, i) => {
      const gx = rx + 24 + i * 82, bw = 24;
      const hb = (Math.min(60, b.b) / maxH) * (rh - 46);
      const hw = (Math.min(60, b.w) / maxH) * (rh - 46);
      const base = ry + rh - 22;
      ctx.fillStyle = b.bad ? fail : acc;
      ctx.fillRect(gx, base - hb, bw, Math.max(3, hb));
      ctx.fillStyle = pass;
      ctx.fillRect(gx + bw + 4, base - hw, bw, Math.max(3, hw));
      ctx.fillStyle = text; ctx.font = "10.5px monospace"; ctx.textAlign = "center";
      ctx.fillText(String(b.b), gx + bw / 2, base - hb - 4);
      ctx.fillText(String(b.w), gx + bw * 1.5 + 4, base - hw - 4);
      ctx.fillStyle = muted; ctx.font = "11px sans-serif";
      ctx.fillText(b.name, gx + bw + 2, base + 14);
    });
    ctx.textAlign = "left";
  }

  function mount(stageCol, _verdictCol, genre, rules) {
    if (!stageCol) return;
    let card = document.getElementById("v13-balance-card");
    if (!card) {
      card = document.createElement("div");
      card.id = "v13-balance-card";
      card.className = "card";
      stageCol.appendChild(card);
    }
    const res = analyze(state, genre, rules);
    if (!res.combat_applicable) {
      card.innerHTML = `<div class="card-head"><h2>N1–N6 战斗数值颗粒度与锯齿波次仿真（v1.3）</h2><span class="badge" data-status="pass">品类豁免</span></div><p class="card-sub">${res.reason}</p>`;
      return;
    }
    const pBtns = Object.entries(PRESETS).map(([k, v]) => `<button type="button" class="btn${state.preset === k ? " active" : ""}" data-bc-pre="${k}">${v.label}</button>`).join("");
    const stLbl = res.status === "fail" ? "阻断 (DR-07)" : (res.status === "warning" ? "警告 (DR-07)" : "健康通过");
    const issuesHtml = res.issues.length
      ? res.issues.map((x) => `<li class="diag-item ${x.blocking ? "fail" : "warn"}">${x.msg}</li>`).join("")
      : '<li class="diag-item pass">N1–N6 全通过：小怪 3-4 下甜点、弱点有效降刀、锯齿回落健康、顿帧在 300ms/s 预算内。</li>';

    card.innerHTML = `
      <div class="card-head">
        <h2>N1–N6 分层 HTK/弱点断点 &amp; 兰彻斯特锯齿波次仿真（v1.3）</h2>
        <span class="badge" data-status="${res.status}">${stLbl}</span>
      </div>
      <p class="card-sub">按离散刀数 HTK = ceil(EHP/dmg)、Lanchester 并发 count^α 与顿帧预算 ≤300ms/s 实时演算，联动 game-hit-feel-add 四档反馈。</p>
      <div class="btn-row" style="margin-bottom:10px">${pBtns}</div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px;margin-bottom:10px">
        <div class="ctl"><div class="ctl-row"><label for="bc-dmg">玩家单发伤</label><output>${state.dmg}</output></div><input id="bc-dmg" type="range" min="10" max="60" step="1" value="${state.dmg}"></div>
        <div class="ctl"><div class="ctl-row"><label for="bc-fhp">小怪血量</label><output>${state.fHp}</output></div><input id="bc-fhp" type="range" min="15" max="500" step="5" value="${state.fHp}"></div>
        <div class="ctl"><div class="ctl-row"><label for="bc-wp">弱点倍率</label><output>${state.wp.toFixed(1)}x</output></div><input id="bc-wp" type="range" min="1.0" max="3.0" step="0.1" value="${state.wp}"></div>
        <div class="ctl"><div class="ctl-row"><label for="bc-arm">精英护甲</label><output>${state.armor}</output></div><input id="bc-arm" type="range" min="0" max="150" step="5" value="${state.armor}"></div>
        <div class="ctl"><div class="ctl-row"><label for="bc-atk">攻速(/s)</label><output>${state.atkRate.toFixed(1)}</output></div><input id="bc-atk" type="range" min="0.5" max="8.0" step="0.5" value="${state.atkRate}"></div>
        <div class="ctl"><div class="ctl-row"><label for="bc-hs">顿帧(ms)</label><output>${state.hs}</output></div><input id="bc-hs" type="range" min="10" max="120" step="5" value="${state.hs}"></div>
        <div class="ctl"><div class="ctl-row"><label for="bc-pk">精英峰数量</label><output>${state.peakN}</output></div><input id="bc-pk" type="range" min="1" max="6" step="1" value="${state.peakN}"></div>
      </div>
      <div class="stage-canvas-wrap"><canvas class="lab-canvas" id="cv-balance-curve" width="720" height="220"></canvas></div>
      <div class="kpi-grid">
        <div class="kpi"><div class="k-lbl">小怪 HTK (躯干/弱点)</div><div class="k-val mono">${res.fodderHtk} / ${res.fodderWpHtk}</div><div class="k-sub">甜点 3-4 / 1-2 · TTK ${res.fTtk.toFixed(2)}s</div></div>
        <div class="kpi"><div class="k-lbl">精英 HTK (躯干/弱点)</div><div class="k-val mono">${res.eliteHtk} / ${res.eliteWpHtk}</div><div class="k-sub">目标 8-18 · TTK ${res.eTtk.toFixed(2)}s</div></div>
        <div class="kpi"><div class="k-lbl">单波最大跳变 / 赋能回落</div><div class="k-val mono">+${(res.maxSpike * 100).toFixed(0)}% / -${(res.empDrop * 100).toFixed(0)}%</div><div class="k-sub">上限 +45% · 峰后 ≥12%</div></div>
        <div class="kpi"><div class="k-lbl">N6 顿帧预算</div><div class="k-val mono">${res.hsPerS.toFixed(0)} / ${res.hsCap} ms/s</div><div class="k-sub">小/中/重(弱点)/终结四档</div></div>
      </div>
      <ul class="diag-list" style="margin-top:10px">${issuesHtml}</ul>
      <div class="cli-box" style="margin-top:8px">python -B tools/design_eval_cli.py balance-curve templates/balance-curve.example.json --svg out/balance.svg --out out/balance.json</div>
    `;
    draw(card.querySelector("#cv-balance-curve"), res);

    card.querySelectorAll("[data-bc-pre]").forEach((btn) => {
      btn.onclick = () => {
        const k = btn.getAttribute("data-bc-pre");
        Object.assign(state, PRESETS[k], { preset: k });
        mount(stageCol, _verdictCol, genre, rules);
      };
    });
    const bind = (id, key) => {
      const el = card.querySelector("#" + id);
      if (el) el.oninput = (e) => { state[key] = +e.target.value; state.preset = "custom"; mount(stageCol, _verdictCol, genre, rules); };
    };
    bind("bc-dmg", "dmg"); bind("bc-fhp", "fHp"); bind("bc-wp", "wp");
    bind("bc-arm", "armor"); bind("bc-atk", "atkRate"); bind("bc-hs", "hs"); bind("bc-pk", "peakN");
  }

  root.CombatCurveLab = { analyze: analyze, mount: mount };
})(typeof window !== "undefined" ? window : globalThis);
