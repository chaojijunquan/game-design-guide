/* Pure offline JS simulation & audit kernel for Game Design Lab (<35KB). */
(function(root){
"use strict";
const ALL_DIMS=["F1","F2","F3","F4","F5","F6","F7","F8"];
const W={F1:15,F2:15,F3:10,F4:15,F5:15,F6:10,F7:10,F8:10};
const CAPS={E3:5.0,E2:4.5,E1:3.5,E0:null};
const CORE_D=["F1","F2","F3","F5"],NA_T=new Set(["N/A","NA","NOT_APPLICABLE"]);
const MDA_LIST=["Sensation","Fantasy","Narrative","Challenge","Fellowship","Discovery","Expression","Submission"];
const P2D={D1:["F1","F2"],D4:["F2"],D5:["F5"],D6:["F3","F4"],D7:["F6"],D8:["F7"],D9:["F5"],D10:["F8"]};
const CLOSED=new Set(["closed","resolved","fixed","closed_verified","wontfix","rejected","duplicate"]);
const str=(x)=>String(x||"").trim();
const num=(v)=>(v==null||typeof v==="boolean"||v===""?null:(isFinite(+v)?+v:null));
const rhu=(v,d=2)=>{
if(v==null||!isFinite(+v))return null;
const p=10 ** d,s=Math.round(+v * 1e6)/ 1e6;
return((s<0?-1:1)* Math.floor(Math.abs(s)* p + 0.5 + 1e-12))/ p;
};
const rOf=(r)=>r||root.DESIGN_RULES||{};
const normG=(g,r)=>{const s=str(g||"action").toLowerCase().replace(/[\s_]+/g,"-").replace(/^-+|-+$/g,""),rm=rOf(r),gs=rm.genres||{},al=rm.genre_aliases||{};if(s in gs)return s;if(al[s]&&(al[s] in gs))return al[s];return"action";};
const isNA=(e)=>Boolean(e&&(e.not_applicable===true||str(e.status).toLowerCase()==="not_applicable"||NA_T.has(str(e.evidence||e.evidence_level).toUpperCase())));
const mkRL=(code,detail,r)=>{
const sp=rOf(r).redlines?.[code]||{},blk=Boolean(sp.blocking);
return{code,title:str(sp.title||code),severity:str(sp.severity||(blk?"P0":"P1")),blocking:blk,dimensions:[...(sp.dimensions||[])],detail:str(detail)};
};
const tail=(rls,ws)=>{const blk=rls.filter((x)=>x.blocking);return{status:blk.length?"fail":(rls.length||ws.length?"warning":"pass"),redlines:rls,blocking_redlines:blk,warnings:ws};};
function mulberry32(seed){
let a=((+seed)>>>0)||1;
return()=>{a=(a + 0x6D2B79F5)>>>0;let t=Math.imul(a ^(a>>>15),1|a);t=(t + Math.imul(t ^(t>>>7),61|t))^ t;return((t ^(t>>>14))>>>0)/ 4294967296;};
}
function entropy(w){
if(w.length<2)return null;
const tot=w.reduce((a,b)=>a +(b>0?b:0),0);
if(tot<=0)return null;
let h=0;for(const x of w)if(x>0){const p=x / tot;h -=p * Math.log2(p);}
return rhu(h / Math.log2(w.length),4);
}
const pct=(a,q)=>{if(!a.length)return 0;const pos=q *(a.length - 1),lo=Math.floor(pos),hi=Math.min(lo + 1,a.length - 1);return a[lo]*(1 -(pos - lo))+ a[hi]*(pos - lo);};
const wLim=(r)=>{const d=r.redlines?.["DR-04"]||{};return[+(d.max_tutorial_words_per_step||45),+(d.max_interactive_words_per_step||90)];};
function auditLoop(spec,rules){
const r=rOf(rules),g=normG(spec?.genre,r),gs=r.genres?.[g]||{},d4=r.redlines?.["DR-04"]||{};
const maxC=+(d4.max_unchunked_concepts_30s||3),[maxW,maxI]=wLim(r),minEl=+(gs.elegance_ratio_min||1.5),maxH=+(gs.hook_max_s||15);
const rls=[],ws=[],at=spec?.atomic_loop||{};
const missSt=["observe","decide","act","feedback","pattern_update"].filter((k)=>(typeof at[k]==="boolean"?!at[k]:!str(at[k])));
if(missSt.length)ws.push("原子循环缺失：" + missSt.join(", "));
let maxUn=0,twCnt=0;
const wAud=(spec?.onboarding_windows||[]).map((w,i)=>{
const st=num(w.start_s)||0,en=num(w.end_s)??(st + 30),dur=Math.max(1,en - st),ch=new Set((w.chunked_from||[]).map(str));
const cnt=(w.new_concepts||[]).map(str).filter((x)=>x&&!ch.has(x)).length,eff=dur<=30?cnt:(rhu(cnt *(30 / dur),2)||0);
if(cnt>maxUn)maxUn=cnt;
const words=Math.round(num(w.tutorial_words)||0),inter=w.interactive!==false;
const ov=(dur<=30&&cnt>maxC)||(dur>30&&eff>maxC),tw=(!inter&&words>maxW)||words>maxI;
if(ov)rls.push(mkRL("DR-04",`窗口#${i + 1} 未组块 ${cnt}>${maxC}`,r));
if(tw){twCnt++;rls.push(mkRL("DR-04",`窗口#${i + 1} 文字墙(${words}字)`,r));}
return{window_index:i + 1,start_s:st,end_s:en,unchunked_count:cnt,effective_30s_load:eff,tutorial_words:words,interactive:inter,overload:ov,text_wall:tw};
});
const fs=spec?.four_step_onboarding||{},miss4=["safe_intro","twist","mastery_test","synthesis"].filter((k)=>!(typeof fs[k]==="boolean"?fs[k]:Boolean(str(fs[k]))));
if(miss4.length)ws.push("四步教学缺失：" + miss4.join(", "));
const hookS=num(spec?.first_feedback_hook_s);if(hookS!==null&&hookS>maxH)ws.push(`首反馈 ${hookS}s>${maxH}s`);
const cr=num(spec?.elegance?.core_rules_count),em=num(spec?.elegance?.emergent_interactions_count),elR=cr>0&&em!==null?rhu(em / cr,2):null;
if(elR!==null&&elR<minEl)rls.push(mkRL("DR-05",`优雅度 ${elR}<${minEl}`,r));
return{subcommand:"loop-audit",genre:g,...tail(rls,ws),atomic_loop_complete:!missSt.length,missing_atomic_stages:missSt,max_unchunked_concepts_30s:maxUn,max_allowed_unchunked_30s:maxC,text_wall_windows:twCnt,window_audits:wAud,four_step_coverage:rhu((4 - miss4.length)/ 4,2)||0,missing_onboarding_steps:miss4,first_feedback_hook_s:hookS,elegance_ratio:elR};
}
function simulateKosterCorridor(p,rules){
const r=rOf(rules),[maxW,maxI]=wLim(r),c30=Math.max(0.5,+(p.conceptsPer30s||2)),tw=Math.max(15,+(p.twistIntervalS||50)),words=Math.max(0,+(p.tutorialWords||18)),inter=p.interactive!==false,steps=Math.max(0,Math.min(4,Math.round(+(p.fourSteps??4))));
const pts=[];let skill=18,ch=22,chunked=0,anx=0,bor=0,flw=0;
for(let t=0;t<=180;t +=3){
const pulse=t>0&&t % tw<6?14:0,load=c30 * 8.5 +(inter?0:12)+ Math.max(0,words - 45)* 0.28;
ch=ch * 0.62 +(16 + t * 0.27 + load * 0.65 + pulse *(steps / 4 + 0.35))* 0.38;
const lr=(inter?1:0.58)*(0.65 + steps * 0.12)*(c30>3.5?0.72:1),gap=ch - skill,abs=gap>22?0.35:(gap<-12?0.25:1);
skill=Math.min(96,skill + 1.18 * lr * abs +(t % tw===0?1.2:0));
if(t>0&&t % 30===0)chunked +=Math.min(3,Math.round(c30 * abs));
const lo=Math.max(8,skill - 13),hi=Math.min(98,skill + 15);
const zone=ch>hi?(anx++,"anxiety"):(ch<lo?(bor++,"boredom"):(flw++,"flow"));
pts.push({t,skill:rhu(skill,1),challenge:rhu(ch,1),lo:rhu(lo,1),hi:rhu(hi,1),zone,twist:pulse>0});
}
const n=pts.length,fr=rhu(flw / n,3),ar=rhu(anx / n,3),br=rhu(bor / n,3),rls=[];
if(c30>3)rls.push(mkRL("DR-04",`30s 新概念 ${c30}>3，跌入噪声焦虑`,r));
if((!inter&&words>maxW)||words>maxI)rls.push(mkRL("DR-04",`单步说明 ${words} 字触发文字墙`,r));
if(tw>95||br>0.35)rls.push(mkRL("DR-05",`变奏间隔 ${tw}s 过长，看穿无聊 ${Math.round(br * 100)}%`,r));
const lbl=ar>0.35||c30>3?"噪声焦虑区（认知过载）":(br>0.35||tw>95?"看穿无聊区（Grokking）":"四步心流组块走廊");
return{points:pts,flow_ratio:fr,anxiety_ratio:ar,boredom_ratio:br,chunked_patterns:chunked,mode_label:lbl,status:rls.length?(ar>0.45?"fail":"warning"):"pass",redlines:rls};
}
function auditBrief(brief,rules){
const r=rOf(rules),g=normG(brief?.genre,r),minEl=+(r.genres?.[g]?.elegance_ratio_min||1.5),rls=[],ws=[],mda=brief?.mda||{};
const pri=(mda.primary||[]).map(str).filter(Boolean),sec=(mda.secondary||[]).map(str).filter(Boolean),all=[...new Set([...pri,...sec])];
const unk=all.filter((a)=>!MDA_LIST.includes(a));
if(unk.length)rls.push(mkRL("DR-01","非标准MDA：" + unk.join(","),r));
if(!pri.length)rls.push(mkRL("DR-01","主MDA靶心不能为空",r));
if(all.length>3)rls.push(mkRL("DR-01",`主副靶心${all.length}项>3，失焦`,r));
if(!mda.explicit_mode_separation)for(const cp of r.mda_conflict_pairs||[])if(cp.pair?.length===2&&pri.includes(cp.pair[0])&&pri.includes(cp.pair[1]))rls.push(mkRL("DR-01",`冲突对${cp.pair.join("+")}`,r));
const contras=[];
for(const e of mda.mechanics_to_aesthetics||[]){
const mech=str(e.mechanic||"未命名"),aes=str(e.aesthetic),cf=(e.conflicts_with||[]).filter((c)=>all.includes(c));
if(e.supports_target===false||cf.length){contras.push({mechanic:mech,aesthetic:aes,conflicts_with:cf.length?cf:(e.conflicts_with||[])});rls.push(mkRL("DR-01",`机制「${mech}」与MDA矛盾`,r));}
else if(aes&&all.length&&!all.includes(aes))ws.push(`机制「${mech}」指向非目标${aes}`);
}
const verbs=brief?.atomic_verbs||[],incV=verbs.map((v,i)=>({verb:v.verb||`v-${i + 1}`,missing:["verb","prep","action","outcome","feedback"].filter((f)=>!str(v[f]))})).filter((x)=>x.missing.length);
if(!verbs.length)ws.push("未声明原子动词");if(incV.length)ws.push(`${incV.length}动词缺四拍`);
const loops=brief?.concentric_loops||{},missL=["micro_30s","meso_3m","macro_30m"].filter((k)=>!loops[k]||["goal","action","reward","feeds_next"].some((f)=>!str(loops[k][f])));
if(missL.length)ws.push("同心循环缺失：" + missL.join(","));
const cr=num(brief?.elegance?.core_rules_count),em=num(brief?.elegance?.emergent_interactions_count),elR=cr>0&&em!==null?rhu(em / cr,2):null;
if(elR===null)ws.push("缺优雅度计数");else if(elR<minEl)ws.push(`优雅度${elR}<${minEl}`);
return{subcommand:"brief",genre:g,...tail(rls,ws),mda_primary:pri,mda_secondary:sec,mda_target_count:all.length,mda_contradictions:contras,atomic_verbs_count:verbs.length,incomplete_verbs:incV,concentric_loops_complete:!missL.length,missing_concentric_loops:missL,elegance_ratio:elR,elegance_min:minEl};
}
function auditChoices(table,rules){
const r=rOf(rules),g=normG(table?.genre,r),gs=r.genres?.[g]||{},d2=r.redlines?.["DR-02"]||{},d5=r.redlines?.["DR-05"]||{};
const wSh=+(d2.warn_share||0.65),bSh=+(d2.block_share||0.8),minH=+(d2.min_normalized_entropy||0.7),blkH=+(d2.block_normalized_entropy||0.5),minK=+(gs.keystone_ratio_min||d5.min_keystone_ratio||0.3),maxF=+(d5.max_stat_filler_ratio||0.7);
const rls=[],ws=[];
const dAud=(table?.decision_points||[]).map((dp,idx)=>{
const id=String(dp.id||`DP-0${idx + 1}`),name=String(dp.name||id),opts=dp.options||[];
if(opts.length<2){rls.push(mkRL("DR-02",`${id} 少于 2 选项`,r));return{id,name,option_count:opts.length,normalized_entropy:null,max_pick_share:null,dominant_option:null,triangularity_ok:false,dominated_options:[],shares:[]};}
const raw=opts.map((o)=>Math.max(0,num(o.pick_rate)||0)),tot=raw.reduce((a,b)=>a + b,0),sh=tot>0?raw.map((p)=>p / tot):[],h=sh.length?entropy(sh):null;
let maxS=null,domO=null;
if(sh.length){
let bi=0;for(let j=1;j<sh.length;j++)if(sh[j]>sh[bi])bi=j;
maxS=rhu(sh[bi],4);domO=String(opts[bi].id||opts[bi].name||`opt-${bi}`);
if(maxS>bSh)rls.push(mkRL("DR-02",`${id} 支配策略：${domO} ${(maxS * 100).toFixed(1)}%>80%`,r));
else if(maxS>wSh)ws.push(`${id} 支配倾向：${domO} ${(maxS * 100).toFixed(1)}%>65%`);
}
if(h!==null&&h<blkH&&maxS<=bSh)rls.push(mkRL("DR-02",`${id} 香农熵 ${h}<${blkH}`,r));else if(h!==null&&h<minH)ws.push(`${id} 香农熵 ${h}<${minH}`);
const missT=[],doms=[];
opts.forEach((o,k)=>{const oid=str(o.id||o.name||`opt-${k}`);if(!str(o.cost_or_risk)||!str(o.upside)||!str(o.situational_edge))missT.push(oid);if(str(o.dominated_by))doms.push(oid);});
if(doms.length)rls.push(mkRL("DR-02",`${id} 劣势选项：${doms.join(",")}`,r));else if(missT.length)ws.push(`${id} 缺三角代价`);
return{id,name,option_count:opts.length,normalized_entropy:h,max_pick_share:maxS,dominant_option:domO,triangularity_ok:!missT.length&&!doms.length,dominated_options:doms,shares:sh};
});
const ups=table?.upgrades||[],totU=ups.length,adj={},tags={};let ks=0,fl=0,ut=0;
ups.forEach((u,i)=>{const id=str(u.id||`UP-0${i + 1}`);adj[id]=new Set();const kd=str(u.kind).toLowerCase(),al=Boolean(u.alters_decision_space);if(kd==="keystone"||(!kd&&al))ks++;else if(kd==="stat_filler"||(!kd&&!al))fl++;else ut++;});
let kR=null,fR=null,synC=null,iso=[];
if(totU>0){
kR=rhu(ks / totU,4);fR=rhu(fl / totU,4);let hasE=false;
ups.forEach((u,i)=>{const id=str(u.id||`UP-0${i + 1}`);(u.synergy_targets||[]).forEach((t)=>{const tid=str(t);if(adj[tid]&&tid!==id){adj[id].add(tid);adj[tid].add(id);hasE=true;}});(u.tags||[]).forEach((tg)=>{const k=str(tg).toLowerCase();if(k)(tags[k]||=[]).push(id);});});
if(!hasE)Object.values(tags).forEach((arr)=>{if(arr.length>=2)for(const a of arr)for(const b of arr)if(a!==b)adj[a].add(b);});
let conn=0;for(const id of Object.keys(adj).sort())if(adj[id].size)conn++;else iso.push(id);
synC=rhu(conn / totU,4);
if(kR<minK)rls.push(mkRL("DR-05",`Keystone ${(kR * 100).toFixed(1)}%<${(minK * 100).toFixed(0)}%`,r));
if(fR>maxF)rls.push(mkRL("DR-05",`数值填充 ${(fR * 100).toFixed(1)}%>${(maxF * 100).toFixed(0)}%`,r));
if(synC<0.5)ws.push(`协同连通度 ${(synC * 100).toFixed(1)}%`);
}
return{subcommand:"choice-audit",genre:g,...tail(rls,ws),decision_audits:dAud,upgrade_audit:{total_upgrades:totU,keystone_count:ks,utility_count:ut,stat_filler_count:fl,keystone_ratio:kR,stat_filler_ratio:fR,synergy_connectivity:synC,isolated_upgrades:iso}};
}
function analyzePacing(tl,rules){
const r=rOf(rules),g=normG(tl?.genre,r),gs=r.genres?.[g]||{},d6=r.redlines?.["DR-06"]||{};
const maxH=+(gs.hook_max_s||d6.max_hook_s||15),rB=gs.relief_ratio_band||[0.15,0.25],maxHP=+(gs.max_continuous_high_pressure_s||d6.max_continuous_high_pressure_s||120),maxDW=+(d6.max_dead_wait_ratio||0.15);
const segs=[...(tl?.segments||[])].sort((a,b)=>(num(a.start_s)||0)-(num(b.start_s)||0));
let totS=num(tl?.total_duration_s);if(!totS||totS<=0)totS=segs.reduce((m,s)=>Math.max(m,num(s.end_s)||0),0);
let relS=0,deadS=0,pk=0,rc=0,curHP=0,maxCHP=0;
for(const s of segs){
const st=num(s.start_s)||0,en=num(s.end_s)??st,dur=Math.max(0,en - st),ph=String(s.phase||"pressure").toLowerCase(),inten=num(s.intensity)||0;
if(ph==="relief"){relS +=dur;rc++;curHP=0;}else if(ph==="dead_wait"){deadS +=dur;curHP=0;}else if(ph==="hook")curHP=0;
else{if(ph==="peak"||ph==="boss")pk++;if(ph==="pressure"||ph==="peak"||ph==="boss"||inten>=65){curHP +=dur;if(curHP>maxCHP)maxCHP=curHP;}else curHP=0;}
}
const relR=totS>0?rhu(relS / totS,4):0,deadR=totS>0?rhu(deadS / totS,4):0,hookS=num(tl?.first_feedback_hook_s),rls=[],ws=[];
if(hookS!==null&&hookS>maxH)rls.push(mkRL("DR-06",`开场首钩子 ${hookS}s>${maxH}s`,r));
if(maxCHP>maxHP)rls.push(mkRL("DR-06",`连续高压 ${maxCHP.toFixed(1)}s>${maxHP}s`,r));
if(deadR>=maxDW)rls.push(mkRL("DR-06",`垃圾等待 ${(deadR * 100).toFixed(1)}%>=15%`,r));
if(totS>=90){if(relR<rB[0])rls.push(mkRL("DR-06",`喘息谷 ${(relR * 100).toFixed(1)}%<${(rB[0] * 100).toFixed(0)}%`,r));else if(relR>rB[1])ws.push("喘息谷偏高");}
else if(totS>=45&&pk>0&&(rc===0||relR<0.08))ws.push("短局缺少喘息谷(<8%)");
const pIn=tl?.personas||{},bands=gs.persona_win_rate_bands||{},pRates={},devs=[];
for(const pn of["novice","mid","skilled","learner"]){const nd=pIn[pn],wr=num(nd&&typeof nd==="object"?nd.win_rate:nd);pRates[pn]=wr;if(wr!==null&&bands[pn]&&(wr<bands[pn][0]||wr>bands[pn][1])){devs.push({persona:pn,win_rate:wr,target_band:bands[pn]});ws.push(`${pn} 偏离目标带`);}}
let mono=true;
if(pRates.novice!==null&&pRates.skilled!==null&&pRates.novice>pRates.skilled + 1e-9){mono=false;ws.push("倒挂：novice>skilled");}
if(pRates.mid!==null&&pRates.skilled!==null&&pRates.mid>pRates.skilled + 1e-9){mono=false;ws.push("倒挂：mid>skilled");}
const sN=pIn.serious,uRef=pRates.skilled??num(sN&&typeof sN==="object"?sN.win_rate:sN),uSat=Boolean(pRates.mid!==null&&uRef!==null&&pRates.mid>=0.95&&uRef>=0.95);
if(uSat)ws.push("上端难度封顶饱和");
return{subcommand:"pacing-curve",genre:g,...tail(rls,ws),first_feedback_hook_s:hookS,max_hook_s:maxH,total_duration_s:rhu(totS,2),relief_ratio:relR,relief_target_band:rB,dead_wait_ratio:deadR,max_continuous_high_pressure_s:rhu(maxCHP,2)||0,max_allowed_high_pressure_s:maxHP,peak_count:pk,relief_count:rc,persona_gradient:{win_rates:pRates,monotonic_ok:mono,upper_ceiling_saturated:uSat,band_deviations:devs}};
}
function detectArb(convs){
const adj={},found=[],seen=new Set();
(convs||[]).forEach((c,i)=>{const s=String(c.from||"").trim(),d=String(c.to||"").trim(),cost=num(c.cost)||0,out=num(c.output)||0;if(s&&d&&cost>0&&out>0)(adj[s]||=[]).push([d,out / cost,String(c.id||`c-${i}`)]);});
const dfs=(st,cur,pn,pe,mult)=>{
if(pn.length>6)return;
for(const[nxt,ratio,eid]of adj[cur]||[]){
const nm=mult * ratio;
if(nxt===st&&nm>1 + 1e-9){const k=[...pe,eid].sort().join("|");if(!seen.has(k)){seen.add(k);found.push({cycle_pools:[...pn,st],converters:[...pe,eid],net_multiplier:rhu(nm,4)});}}
else if(!pn.includes(nxt)&&nxt>st)dfs(st,nxt,[...pn,nxt],[...pe,eid],nm);
}
};
Object.keys(adj).sort().forEach((n)=>dfs(n,n,[n],[],1));return found;
}
function simulateEconomy(graph,opts={},rules){
const r=rOf(rules),g=normG(graph?.genre,r),gs=r.genres?.[g]||{},d3=r.redlines?.["DR-03"]||{};
const maxDL=+(d3.max_deadlock_rate||0.15),maxInf=+(gs.economy_inflation_max||d3.max_inflation_ratio||5),minDf=+(d3.min_deflation_ratio||0.15);
const nT=Math.max(1,Math.round(+(opts.turns||graph?.turns||30))),nR=Math.max(1,Math.round(+(opts.runs||graph?.runs||200))),seed=Math.round(+(opts.seed??graph?.seed??42));
const pSp={},pOrd=[];
for(const p of graph?.pools||[]){const id=str(p.id);if(!id)continue;pSp[id]={initial:num(p.initial)||0,min:num(p.min)??0,max:num(p.max),crit:Boolean(p.critical_for_action)};pOrd.push(id);}
const srcs=graph?.sources||[],drns=graph?.drains||[],convs=graph?.converters||[],fbs=graph?.feedback_edges||[],fbMap={};let posFb=0,negFb=0;
for(const fb of fbs){const t=str(fb.target_node);if(t)(fbMap[t]||=[]).push(fb);str(fb.polarity).toLowerCase()==="positive"?posFb++:negFb++;}
const applyFb=(id,base,st,isDrain)=>{
let rt=base;
for(const fb of fbMap[str(id)]||[]){
const sp=str(fb.source_pool);if(st[sp]===undefined)continue;
const pol=str(fb.polarity||"negative").toLowerCase(),gn=num(fb.gain)||0,th=num(fb.threshold)||0,v=st[sp];
rt +=isDrain?((pol==="negative"?1:-1)* Math.abs(gn)* Math.max(0,v - th)):(pol==="positive"?Math.abs(gn)* Math.max(0,v - th):(gn<0?Math.abs(gn)* Math.max(0,th - v):-Math.abs(gn)* Math.max(0,v - th)));
}
return Math.max(0,rt);
};
const rng=mulberry32(seed),traj={};for(const id of pOrd)traj[id]=Array.from({length:nT + 1},()=>[]);
let dlRuns=0;
for(let run=0;run<nR;run++){
const st={},zs={};let dead=false;
for(const id of pOrd){st[id]=pSp[id].initial;zs[id]=0;traj[id][0].push(st[id]);}
for(let turn=1;turn<=nT;turn++){
for(const s of srcs){
const tp=str(s.to);if(st[tp]===undefined||turn % Math.max(1,Math.round(num(s.active_every)||1)))continue;
const v=num(s.variance)||0;st[tp]+=applyFb(s.id,(num(s.rate)||0)+(v>0?(rng()* 2 - 1)* v:0),st,false);
}
for(const c of convs){
const sp=str(c.from),dp=str(c.to),cost=num(c.cost)||0,out=num(c.output)||0;
if(st[sp]!==undefined&&st[dp]!==undefined&&cost>0&&out>0)for(let k=0;k<Math.max(1,Math.round(num(c.rate_limit)||1));k++)if(st[sp]>=cost + pSp[sp].min){st[sp]-=cost;st[dp]+=out;}else break;
}
for(const d of drns){
const fp=str(d.from);if(st[fp]===undefined)continue;
const v=num(d.variance)||0,rt=applyFb(d.id,(num(d.rate)||0)+(v>0?(rng()* 2 - 1)* v:0),st,true);
if(d.required&&st[fp]- rt<pSp[fp].min - 1e-9)dead=true;st[fp]-=rt;
}
for(const id of pOrd){
const sp=pSp[id];if(st[id]<sp.min)st[id]=sp.min;if(sp.max!==null&&st[id]>sp.max)st[id]=sp.max;
if(sp.crit){if(st[id]<=sp.min + 1e-9){if(++zs[id]>=2)dead=true;}else zs[id]=0;}
traj[id][turn].push(st[id]);
}
}
if(dead)dlRuns++;
}
const dlRate=rhu(dlRuns / nR,4)||0,arb=detectArb(convs),pSum={};let maxInfl=0;
for(const id of pOrd){
const p10=[],p50=[],p90=[];
for(let t=0;t<=nT;t++){const sv=traj[id][t].sort((a,b)=>a - b);p10.push(rhu(pct(sv,0.1),2)||0);p50.push(rhu(pct(sv,0.5),2)||0);p90.push(rhu(pct(sv,0.9),2)||0);}
const iv=pSp[id].initial,f50=p50[nT],inf=iv>0?rhu(f50 / iv,3):null;if(inf!==null&&inf>maxInfl)maxInfl=inf;
pSum[id]={initial:iv,final_p10:p10[nT],final_p50:f50,final_p90:p90[nT],peak_p90:Math.max(...p90),inflation_ratio:inf,p10_trajectory:p10,p50_trajectory:p50,p90_trajectory:p90};
}
const rls=[],ws=[];
if(dlRate>maxDL)rls.push(mkRL("DR-03",`死锁率 ${(dlRate * 100).toFixed(1)}%>${(maxDL * 100).toFixed(0)}%`,r));
if(maxInfl>maxInf)rls.push(mkRL("DR-03",`滚雪球通胀 ${maxInfl.toFixed(2)}x>${maxInf.toFixed(2)}x`,r));
if(arb.length)rls.push(mkRL("DR-03",`套利环 ${arb.length} 条(${arb[0].net_multiplier}x)`,r));
for(const id of pOrd){const q=pSum[id].inflation_ratio,m=`${id} 干涸到初值 ${(q*100).toFixed(1)}%`;if(q!==null&&q<minDf)pSp[id].crit?rls.push(mkRL("DR-03",m,r)):ws.push(m);}
if(posFb>0&&negFb===0)ws.push("含正反馈但无负反馈阻尼边");
return{subcommand:"economy-sim",genre:g,...tail(rls,ws),seed,turns:nT,runs:nR,deadlock_rate:dlRate,max_inflation_ratio:rhu(maxInfl,3)||0,arbitrage_loops:arb,feedback_balance:{positive_edges:posFb,negative_edges:negFb},pool_summaries:pSum};
}
function scoreDesign(ev,audits,rules){
const r=rOf(rules),e=ev||{},g=normG(e.genre,r),aiCap=num(r.ai_cap)||4.5,caps=r.evidence_caps||CAPS,meta=r.dimensions||{},cal=Boolean(e.calibrated),dIn=e.dimensions||{};
const core=new Set(r.core_design_dims||CORE_D),gs=r.genres?.[g]||{},expNA=new Set((e.not_applicable||[]).map((x)=>str(x).toUpperCase())),defNA=new Set((gs.default_not_applicable||[]).map((x)=>str(x).toUpperCase()));
for(const d of ALL_DIMS)if(isNA(dIn[d]))expNA.add(d);
const dimRes={},unt=[],naD=[],rejNA=[];let tW=0,naW=0,wSum=0,aiCapped=false;
for(const d of ALL_DIMS){
const m=meta[d]||{},w=+(m.weight||W[d]),ent=dIn[d]||{};
const rawEv=str(ent.evidence||ent.evidence_level||"E0").toUpperCase(),lv=(rawEv in caps)?rawEv:"E0",raw=num(ent.score??ent.raw_score);
const hasV=raw!==null&&lv!=="E0"&&caps[lv]!==null&&!isNA(ent),reqNA=expNA.has(d)||(defNA.has(d)&&!hasV),rs=[];
if(reqNA&&!core.has(d)){naD.push(d);naW+=w;dimRes[d]={name:String(m.name||d),weight:w,playtest_dims:[...(m.playtest_dims||[])],not_applicable:true,raw_score:null,evidence_level:"N/A",effective_score:null,cap_reasons:["不适用(权重已重归一)"],note:str(ent.note)};continue;}
if(reqNA&&core.has(d)){rejNA.push(d);rs.push("核心维不可排除");}
let eff=null;
if(lv==="E0"||caps[lv]===null||raw===null){unt.push(d);rs.push("E0 未取证");}
else{
eff=Math.max(1,Math.min(5,raw));
if(eff>caps[lv]){eff=caps[lv];rs.push(`证据 ${lv} 封顶 ${caps[lv]}`);}
if(!cal&&eff>aiCap){eff=aiCap;aiCapped=true;rs.push(`AI 硬封顶 ${aiCap}`);}
eff=rhu(eff,2);tW +=w;wSum +=w * eff;
}
dimRes[d]={name:String(m.name||d),weight:w,playtest_dims:[...(m.playtest_dims||[])],not_applicable:false,raw_score:raw!==null?rhu(raw,2):null,evidence_level:lv,effective_score:eff,cap_reasons:rs,note:str(ent.note)};
}
const seen=new Set(),rls=[];
for(const it of[...(e.redlines_detected||[]),...(e.redlines||[]),...(audits||[]).flatMap((a)=>a?.redlines||[])]){
if(!it?.code)continue;const k=`${it.code}|${it.detail || ""}`;if(seen.has(k))continue;seen.add(k);
rls.push({code:String(it.code),title:String(it.title||it.code),severity:String(it.severity||(it.blocking?"P0":"P1")),blocking:Boolean(it.blocking),dimensions:[...(it.dimensions||[])],detail:String(it.detail||"")});
}
const blk=rls.filter((x)=>x.blocking),appW=100 - naW,comp=!unt.length&&appW>0&&tW===appW,part=tW>0?rhu(wSum / tW,2):null;
return{subcommand:"score",genre:g,scoring_version:r.scoring_version||"design-v1.0-fun-first",calibrated:cal,human_playtesters:Math.round(num(e.human_playtesters)||0),ai_cap:aiCap,ai_capped:aiCapped,status:blk.length?"fail":(!comp?"untested":(rls.length?"warning":"pass")),dimensions:dimRes,weighted:{complete:comp,total:comp?rhu(wSum / appW,2):null,partial_renormalized:part,applicable_weight:appW,tested_weight:tW,untested_weight:appW - tW,untested_dims:unt,not_applicable_dims:naD,rejected_not_applicable:rejNA},redlines:rls,blocking_redlines:blk};
}
const PB={
F1:["重构核心循环与首30秒钩子",["DR-06"],["Koster","Schell"],"微目标前置至5-10s，删前置弹窗，动词绑正反馈","首反馈<=15s；单拍2-5s"],
F2:["压缩认知负荷与补齐前摇",["DR-04"],["Hodent","Koster"],"前摇拉长至0.5-0.9s，30s<=3概念，做中学代文字墙","未组块<=3；不公平死<=5%"],
F3:["修复MDA矛盾与提升优雅度",["DR-01"],["MDA","Sylvester"],"主副靶心<=3项，切除冲突惩罚，统一规则代特例","MDA<=3；优雅度>=1.5"],
F4:["消除支配策略与风险回报三角",["DR-02"],["Sid Meier","Schell"],"打破绕边通解，补齐代价与情境优势，每10-20s取舍","单一<=65%(红线80%)；熵>=0.70"],
F5:["校准锯齿兴趣曲线与四画像",["DR-06"],["Csikszentmihalyi","Schell"],"拆分>120s高压为峰+喘息谷，清>=15%空等校直四画像","喘息15-25%；高压<=120s"],
F6:["引入组合变奏防过早看穿",["DR-05"],["Koster","Schell"],"2-3种正交敌型组合波次代换色加血，每45-60s变奏","变奏<=60s；重复<60s"],
F7:["提升Keystone与构筑协同",["DR-05"],["Sylvester","Sid Meier"],"压+X%填充<=40%，拉升Keystone>=35%并绑协同标签","Keystone>=35%；连通>=70%"],
F8:["建立负反馈阻尼与长线动机",["DR-03"],["Adams-Dormans","Schell"],"递增消耗漏+低存量保底边，结算增Near-Miss与横向解锁","死锁<=5%；通胀<=5.0x"]
};
function routeFiveRepos(opts={},rules){
const rt=rOf(rules).five_repo_routing||{},sc={},rs={};
Object.keys(rt).forEach((k)=>{sc[k]=0;rs[k]=[];});
const add=(k,pts,msg)=>{if(k in sc){sc[k]+=pts;rs[k].push(msg);}};
for(const raw of opts.dims||[]){
const d=str(raw).toUpperCase();
if(d==="D3"||/^E[123457]/.test(d))add("game-hit-feel-guide",10,d);
else if(d==="D11A.A5"||d==="A5")add("game-ui-guide",10,d);
else if(d==="D2"||d==="D12")add("game-dev-guide",10,d);
else if(d==="D11A"||d==="D11B")add("game-playtest-guide",8,d);
else if(P2D[d]||ALL_DIMS.includes(d))add("game-design-guide",10,d);
}
const ft=str(opts.finding_type).toUpperCase();
if(ft==="P0")add("game-design-guide",8,"P0");else if(ft==="B")add("game-dev-guide",8,"B");
const kw=(opts.keywords||[]).map((k)=>String(k).toLowerCase()).join(" ");
if(kw)for(const k of Object.keys(rt)){const h=(rt[k].keywords||[]).filter((w)=>kw.includes(String(w).toLowerCase()));if(h.length)add(k,4 * h.length,h.slice(0,3).join(","));}
const rk=Object.keys(sc).sort((a,b)=>(sc[b]- sc[a])||(a<b?-1:1)),pri=rk.length&&sc[rk[0]]>0?rk[0]:"game-design-guide";
const mk=(k)=>({repo:k,score:sc[k]||0,reasons:rs[k]||[],target_skills:rt[k]?.target_skills||[]});
return{subcommand:"route",primary_repo:pri,primary:mk(pri),secondary_repos:rk.slice(1).filter((k)=>sc[k]>0).map(mk)};
}
function inferDesignEvidenceFromPlaytest(pt,rules){
const dims=pt?.dimensions||{},fSc={},fNt={},fEv={};
ALL_DIMS.forEach((d)=>{fSc[d]=[];fNt[d]=[];fEv[d]="E0";});
for(const[pd,fds]of Object.entries(P2D)){
const e=dims[pd];if(!e)continue;
const s=num(e.effective_score??e.score),lv=str(e.evidence_level||"E2").toUpperCase(),nt=str(e.deduction_note||e.note);
if(s!==null)for(const fd of fds){fSc[fd].push(s);if(nt)fNt[fd].push(`${pd}:${nt}`);if(fEv[fd]==="E0"||lv==="E3"||(lv==="E2"&&fEv[fd]==="E1"))fEv[fd]=lv;}
}
const dOut={};
for(const fd of ALL_DIMS)dOut[fd]=fSc[fd].length?{score:rhu(fSc[fd].reduce((a,b)=>a + b,0)/ fSc[fd].length,2),evidence:fEv[fd],note:fNt[fd].join("；")}:{score:null,evidence:"E0",note:"未覆盖"};
return scoreDesign({title:pt?.title||"Playtest-Derived",genre:normG(pt?.genre,rules),calibrated:Boolean(pt?.calibrated),human_playtesters:pt?.human_playtesters||0,dimensions:dOut},[],rules);
}
const SYN1_KW=["强耦合","移瞄耦合","朝向耦合","朝向锁","锁死","无法风筝","不能风筝","风筝死锁","coupled","aim lock","cannot kite"];
function diagnoseSyndromes(o={}){
const pd=o.playtest_scores?.dimensions||{},dd=o.design_score?.dimensions||{},m=o.playtest_metrics||{},ms=m.summary||{},ps=m.personas||{};
const gd=(s,k)=>(!s[k]||isNA(s[k])?null:num(s[k].effective_score??s[k].score));
const[d1,d2,d4,d5,d6,d7,d8,d9,d10]=["D1","D2","D4","D5","D6","D7","D8","D9","D10"].map((k)=>gd(pd,k));
const[f3,f4,f5]=["F3","F4","F5"].map((k)=>gd(dd,k));
const af=(Array.isArray(o.playtest_findings)?o.playtest_findings:(o.playtest_findings?.items||[])).filter((f)=>f&&!CLOSED.has(String(f.status||"active").toLowerCase()));
const kh=af.some((f)=>{if(String(f.type||"").toUpperCase()==="L")return false;const b=`${f.title || ""} ${f.fact || ""} ${f.reason || ""}`.toLowerCase();return SYN1_KW.some((k)=>b.includes(k));});
const out=[],pwr=(...ks)=>{for(const k of ks){const n=ps[k],v=num(n&&typeof n==="object"?n.win_rate:n);if(v!==null)return v;}return null;};
if(d2!==null&&d2<3.5&&((d6!==null&&d6<3.5)||(f3!==null&&f3<3.5)||(f4!==null&&f4<3.5)||kh))out.push({id:"SYN-01",severity:"P0",recommended_wave:"Wave 1: 核心循环与体验止血"});
if(d7!==null&&d7<3.5&&d8!==null&&d8<3.5)out.push({id:"SYN-02",severity:d10!==null&&d10<3.5?"P0":"P1",recommended_wave:"Wave 2: 有趣决策与构筑变奏"});
if(d1!==null&&d1<3.5&&d4!==null&&d4<3.5)out.push({id:"SYN-03",severity:"P0",recommended_wave:"Wave 1: 核心循环与体验止血"});
if(d5!==null&&d5<3.5&&((d9!==null&&d9<3.5)||(d10!==null&&d10<3.5)))out.push({id:"SYN-04",severity:"P0",recommended_wave:"Wave 3: 心流曲线与长线留存"});
const mw=pwr("mid"),uw=pwr("serious","skilled"),ow=num(ms.overall_win_rate??m.overall_win_rate??ms.win_rate);
let mdc=num(ms.max_death_cause_share??m.max_death_cause_share);
if(mdc===null){const dc=ms.death_causes||m.death_causes;if(dc&&typeof dc==="object"){const vs=Object.values(dc).map((x)=>num(x)||0).filter((x)=>x>=0),s=vs.reduce((a,b)=>a + b,0);if(s>0)mdc=rhu(Math.max(...vs)/ s,4);}}
if(((mw!==null&&uw!==null&&mw>=0.85&&uw>=0.85&&Math.abs(uw - mw)<0.1)||(ow!==null&&ow>=0.55))&&((d5!==null&&d5<3.5)||(mdc!==null&&mdc>=0.65)||(f5!==null&&f5<3.5)))out.push({id:"SYN-05",severity:"P1",recommended_wave:"Wave 3: 心流曲线与长线留存"});
return out;
}
function buildPrescriptions(opts={},rules){
const r=rOf(rules),qB=+(opts.quality_bar??4.0),{playtest_scores:ptS,playtest_metrics:ptM,playtest_findings:ptF,playtest_video:ptV,design_score:dS}=opts;
const g=normG(opts.genre||dS?.genre||ptS?.genre||ptM?.genre||"action",r),hMax=+(r.genres?.[g]?.hook_max_s||15);
const naF=new Set((dS?.weighted?.not_applicable_dims||[]).map((x)=>str(x).toUpperCase())),naP=new Set([...(ptS?.not_applicable||[]),...(ptS?.weighted?.not_applicable_dims||[])].map((x)=>str(x).toUpperCase()));
for(const fd of ALL_DIMS)if(isNA(dS?.dimensions?.[fd]))naF.add(fd);
for(const[pd,e]of Object.entries(ptS?.dimensions||{}))if(isNA(e))naP.add(str(pd).toUpperCase());
for(const pd of naP)for(const fd of P2D[pd]||[])naF.add(fd);
const syndromes=diagnoseSyndromes(opts);
const actF=(Array.isArray(ptF)?ptF:(ptF?.items||[])).filter((f)=>f&&!CLOSED.has(String(f.status||"active").toLowerCase()));
const keeps=actF.filter((f)=>String(f.type||"").toUpperCase()==="L").map((f)=>({id:String(f.id||""),title:String(f.title||""),reason:String(f.reason||"")}));
const weak={},cross=[];
const reg=(fd,src,sc,txt,st,pr,rl)=>{if(naF.has(fd))return;const b=(weak[fd]||={src:[],sc:[],ev:[],st:new Set(),pr:[],rl:[]});if(!b.src.includes(src))b.src.push(src);if(sc!=null)b.sc.push(sc);if(txt&&!b.ev.includes(txt))b.ev.push(txt);b.st.add(st);b.pr.push(pr);if(rl&&!b.rl.includes(rl))b.rl.push(rl);};
const mkX=(priority,title,src,st,rc,ln,ch,bd,repo,sk)=>({priority,title,source_dims:[src],design_dims:[],redlines:[],evidence_status:st,root_cause:rc,theory_lenses:[{name:ln}],mechanism_changes:[ch],numeric_starting_band:bd,five_repo_route:{repo,target_skill:sk}});
if(dS?.dimensions){
for(const fd of ALL_DIMS){const e=dS.dimensions[fd],sc=num(e?.effective_score);if(sc!==null&&sc<qB)reg(fd,fd,sc,`${fd} 实评 ${sc}/${qB}`,/E[23]/.test(e.evidence_level)?"confirmed":"assumed",sc<3?"P0":"P1");}
for(const rl of dS.redlines||[])for(const fd of rl.dimensions||[])if(ALL_DIMS.includes(fd))reg(fd,fd,null,`红线 ${rl.code}：${rl.detail}`,"confirmed",rl.blocking?"P0":"P1",rl.code);
}
for(const[pd,e]of Object.entries(ptS?.dimensions||{})){
if(!e||typeof e!=="object"||naP.has(str(pd).toUpperCase())||isNA(e))continue;
const sc=num(e.effective_score??e.score),lv=String(e.evidence_level||"E2").toUpperCase(),nt=String(e.deduction_note||e.note||"").trim(),st=/E[23]/.test(lv)?"confirmed":"assumed";
if(P2D[pd]&&sc!==null&&sc<qB)for(const fd of P2D[pd])reg(fd,pd,sc,`试玩 ${pd} ${sc}/${qB}${nt ? "(" + nt + ")" : ""}`,st,sc<3?"P0":"P1");
if(pd==="D3"&&sc!==null&&sc<qB){const vn=Object.entries(ptV?.hit_feel_scorecard?.items||{}).filter(([,v])=>(num(v?.score)||5)<3.5).map(([k,v])=>`${k}=${v.score}`);cross.push(mkX("P1","转交打击感仓：补齐命中四拍（D3）","D3",st,`D3 ${sc}/${qB}${vn.length ? "；" + vn.join(",") : ""}`,"Schell","接入四档顿帧/闪白/震屏与分层音效","轻击1-2f闪白+2-3f顿帧；重击4-6f","game-hit-feel-guide","game-hit-feel-brief -> add -> eval"));}
else if(pd==="D11A"){const a5=num(e.subanchors?.A5?.effective_score??e.subanchors?.A5?.score);if(a5!==null&&a5<qB)cross.push(mkX("P1","转交UI仓：修复HUD占屏与对比度（D11A·A5）","D11A.A5",st,`A5 ${a5}/${qB}`,"Hodent","校准HUD<=18%、对比度>=4.5:1与安全区","HUD<=18%；字号>=12px；对比度>=4.5:1","game-ui-guide","game-ui-brief -> layout -> add -> eval"));}
else if((pd==="D2"||pd==="D12")&&sc!==null&&sc<qB)cross.push(mkX(pd==="D12"&&sc<3.5?"P0":"P1",`转交工程仓：修复操控或稳定性（${pd}）`,pd,st,`${pd} ${sc}/${qB}`,"Hodent","复现报错/延迟并按TDD补回归测试与输入缓冲","输入响应<=2帧；报错=0","game-dev-guide","game-dev-process"));
}
const ms=ptM?.summary||{};
if((num(ms.first_success_p50_s)||0)>hMax)reg("F1","D1",null,`首反馈 ${ms.first_success_p50_s}s`,"confirmed",ms.first_success_p50_s>Math.max(30,hMax*1.5)?"P0":"P1","DR-06");
if((num(ms.unfair_death_ratio)||0)>0.05)reg("F2","D4",null,`不公平死 ${(ms.unfair_death_ratio * 100).toFixed(1)}%`,"confirmed",ms.unfair_death_ratio>0.15?"P0":"P1");
if((num(ms.dominant_strategy_share)||0)>0.65)reg("F4","D6",null,`单一策略 ${(ms.dominant_strategy_share * 100).toFixed(1)}%`,"confirmed",ms.dominant_strategy_share>0.8?"P0":"P1",ms.dominant_strategy_share>0.8?"DR-02":null);
if((num(ms.dead_wait_ratio)||0)>=0.15)reg("F5","D9",null,`空等 ${(ms.dead_wait_ratio * 100).toFixed(1)}%`,"confirmed","P1","DR-06");
for(const f of actF){const ft=String(f.type||"").toUpperCase();if(ft==="P0"||ft==="P1")for(const pd of f.dimensions||[])for(const fd of P2D[String(pd).toUpperCase()]||[])reg(fd,String(pd).toUpperCase(),null,`发现${f.id || ""}：${f.title || ""}`,"confirmed",ft);}
const prk={P0:0,P1:1,P2:2},rk=(p)=>prk[p]??2;
const ord=Object.keys(weak).sort((a,b)=>(Math.min(...weak[a].pr.map(rk))- Math.min(...weak[b].pr.map(rk)))||((weak[a].sc.length?Math.min(...weak[a].sc):3.5)-(weak[b].sc.length?Math.min(...weak[b].sc):3.5))||(ALL_DIMS.indexOf(a)- ALL_DIMS.indexOf(b)));
const SKILL_MAP={F1:"game-design-brief -> game-design-loop",F2:"game-design-loop",F3:"game-design-brief -> game-design-loop",F4:"game-design-loop",F5:"game-design-balance",F6:"game-design-loop",F7:"game-design-loop",F8:"game-design-balance"};
const list=[...ord.map((fd)=>{const w=weak[fd],[t,rl,ln,ch,bd]=PB[fd],top=w.pr.reduce((b,p)=>(rk(p)<rk(b)?p:b),"P2");return{id:"",priority:top,title:`[${fd}] ${t}`,source_dims:w.src,design_dims:[fd],redlines:w.rl.length?w.rl:[...rl],evidence_status:w.st.has("confirmed")?"confirmed":"assumed",root_cause:w.ev.join("；"),theory_lenses:ln.map((name)=>({name})),mechanism_changes:[ch],numeric_starting_band:bd,five_repo_route:{repo:"game-design-guide",target_skill:SKILL_MAP[fd]||"game-design-review"}};}),...cross].sort((a,b)=>(rk(a.priority)- rk(b.priority))||((a.five_repo_route.repo==="game-design-guide"?0:1)-(b.five_repo_route.repo==="game-design-guide"?0:1)));
const sum={};list.forEach((it,i)=>{it.id=`GD${String(i + 1).padStart(2, "0")}`;sum[it.five_repo_route.repo]=(sum[it.five_repo_route.repo]||0)+ 1;});
return{subcommand:"prescribe",genre:g,quality_bar:qB,syndromes,prescription_count:list.length,five_repo_summary:sum,prescriptions:list,keep_highlights:keeps};
}
root.DesignSim={ALL_DIMS,MDA_LIST,normalizeGenre:normG,roundHalfUp:rhu,mulberry32,shannonNormalizedEntropy:entropy,auditLoop,simulateKosterCorridor,auditBrief,auditChoices,analyzePacing,simulateEconomy,scoreDesign,routeFiveRepos,inferDesignEvidenceFromPlaytest,diagnoseSyndromes,buildPrescriptions};
})(typeof window!=="undefined"?window:globalThis);
