// Hole Town: reasons to come back (daily missions, 7-day gift calendar, near-miss + best score).
// No paid loot boxes, and missing a day never takes anything away.
(()=>{
const X=window.HT,{T}=X,$=i=>document.getElementById(i);
const S=()=>X.S;
const today=()=>{const d=new Date();return d.getFullYear()+'-'+(d.getMonth()+1)+'-'+d.getDate()};
const POOL=[
 {k:'cnt',n:150,e:'Swallow 150 things',ko:'물건 150개 삼키기',r:60},
 {k:'wins',n:1,e:'Finish 1st',ko:'1등 한 번 하기',r:80},
 {k:'kos',n:2,e:'Gulp 2 holes',ko:'구멍 2개 잡아먹기',r:70},
 {k:'items',n:3,e:'Grab 3 power-ups',ko:'아이템 3개 먹기',r:50},
 {k:'stars',n:4,e:'Earn 4 stars',ko:'별 4개 모으기',r:70},
 {k:'rounds',n:3,e:'Play 3 rounds',ko:'3판 하기',r:40},
 {k:'gems',n:1,e:'Grab a comeback gem',ko:'역전 보석 1개 먹기',r:60}];
const GIFTS=[50,80,100,150,200,250,'char'];

function daily(){const s=S(),t=today();if(!s.daily||s.daily.d!==t){
  let h=0;for(const c of t)h=(h*31+c.charCodeAt(0))>>>0;const idx=[];while(idx.length<3){const i=h%POOL.length;h=(h*1103515245+12345)>>>0;if(!idx.includes(i))idx.push(i)}
  s.daily={d:t,m:idx.map(i=>({i,got:0,done:false})),all:false};X.save()}return s.daily}

function render(){const dl=daily();const el=$('daily');if(!el)return;
 el.innerHTML='<div class="dh">'+T("Today's missions","오늘의 미션")+'</div>'+dl.m.map(m=>{const p=POOL[m.i];const pct=Math.min(100,Math.round(m.got/p.n*100));
  return '<div class="dm'+(m.done?' ok':'')+'"><span>'+(m.done?X.EI('e_ok')+' ':'')+T(p.e,p.ko)+'</span><b>'+(m.done?T('Done','완료'):Math.min(m.got,p.n)+'/'+p.n)+'</b><i style="width:'+pct+'%"></i><em>'+X.EI('coin')+p.r+'</em></div>'}).join('')+
  '<div class="dc">'+T('Gift calendar','선물 달력')+' · '+T('day ','')+(S().cal?S().cal.n:0)+T('/7','/7일째')+'</div>'}

// called from endRound
window.EX={onEnd(r){const s=S(),dl=daily();const msgs=[];let coins=0;
 s.stats=s.stats||{};
 const add={cnt:r.cnt,wins:r.rank===1?1:0,kos:r.kos,items:r.items,stars:r.st,rounds:1,gems:r.gems};
 for(const m of dl.m){if(m.done)continue;const p=POOL[m.i];m.got+=add[p.k]||0;if(m.got>=p.n){m.done=true;coins+=p.r;msgs.push(X.EI('e_target')+' '+T(p.e,p.ko)+' +'+p.r)}}
 if(!dl.all&&dl.m.every(m=>m.done)){dl.all=true;coins+=100;msgs.push(T('All missions done! +100','오늘 미션 전부 완료! +100'))}
 let best='';if(r.score>(s.bestScore||0)){if(s.bestScore)best=X.EI('e_best')+' '+T('New best score!','최고 기록 경신!');s.bestScore=r.score}
 let near='';if(r.rank>1&&r.gap>0)near=T('Only '+r.gap+' points from 1st!','1등까지 겨우 '+r.gap+'점!');
 s.coins+=coins;X.save();
 return {near,best,msgs,coins}},
 render};

// 7-day gift calendar: opens on the first visit of a new day. Skipped days are fine.
function calendar(){const s=S(),t=today();s.cal=s.cal||{n:0,last:''};if(s.cal.last===t||window.__bot)return;
 s.cal.n=s.cal.n%7+1;s.cal.last=t;X.save();const n=s.cal.n;
 $('gDays').innerHTML=GIFTS.map((g,i)=>'<div class="gd'+(i+1<n?' past':i+1===n?' now':'')+'"><small>'+T('Day ','')+(i+1)+T('','일')+'</small>'+(g==='char'?'<img src="img/k_giraffe.png" alt="">':X.EI('coin')+'<b>'+g+'</b>')+'</div>').join('');
 $('gT').textContent=T('Day '+n+' gift','선물 '+n+'일째');
 $('gOk').onclick=()=>{X.A();const g=GIFTS[n-1];let txt;
  if(g==='char'){const locked=X.SKINS.map((k,i)=>({k,i})).filter(o=>!(s.owned||[0]).includes(o.i)).sort((a,b)=>a.k.c-b.k.c)[0];
    if(locked){s.owned=[...(s.owned||[0]),locked.i];txt=T('New character: '+locked.k.n,'새 캐릭터: '+locked.k.kn)}else{s.coins+=500;txt='+500 '+X.EI('coin')}}
  else{s.coins+=g;txt='+'+g+' '+X.EI('coin')}
  X.save();X.renderSkins();document.querySelectorAll('.cc').forEach(e=>e.textContent=s.coins);$('gOk').innerHTML=txt;setTimeout(()=>$('ovGift').classList.remove('on'),900);render()};
 $('gOk').textContent=T('Open gift','선물 받기');$('ovGift').classList.add('on')}

function init(){render();calendar();$('gOk')&&0}
if(document.readyState==='loading')addEventListener('DOMContentLoaded',init);else init();
})();
