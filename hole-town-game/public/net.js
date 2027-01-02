// Hole Town: friend link battle (up to 4 players, empty seats = computer rivals)
// Talks to the Cloudflare Durable Object at /ws/<ROOM>. Works only on the game's own server.
(()=>{
const $=i=>document.getElementById(i);
const X=window.HT,{T,SKINS,A,music,countdown,updHud,bigTxt,gulp,nt,W,H}=X;
const NET=window.NET={on:false,ws:null,me:null,host:null,roster:[],out:[],code:null,ko:[],playing:false};
const SEATS=[[.25,.25],[.75,.75],[.75,.25],[.25,.75]];
const canNet=location.protocol.startsWith('http')&&!/claude|claudeusercontent/.test(location.host);

function code(){const c='ABCDEFGHJKMNPQRSTUVWXYZ23456789';let s='';for(let i=0;i<4;i++)s+=c[Math.floor(Math.random()*c.length)];return s}
function myName(){return (localStorage.getItem('ht_name')||'').trim().slice(0,10)||SKINS[X.S.skin||0].n}
function link(){return location.origin+location.pathname+'?room='+NET.code}
function send(m){if(NET.ws&&NET.ws.readyState===1)NET.ws.send(JSON.stringify(m))}
NET.send=send;

function open(c){
 NET.code=c;NET.on=true;lobby(true);
 const ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws/'+c);NET.ws=ws;
 $('lbSt').textContent=T('Connecting…','연결 중…');
 ws.onopen=()=>send({t:'hello',name:myName(),skin:X.S.skin||0});
 ws.onclose=()=>{if(NET.on){$('lbSt').textContent=T('Disconnected. Tap Join again.','연결이 끊겼어요. 다시 들어가기를 눌러요.');NET.ws=null}};
 ws.onmessage=e=>{let m;try{m=JSON.parse(e.data)}catch(_){return}on(m)};
}
function leave(){NET.on=false;NET.playing=false;if(NET.ws)NET.ws.close();NET.ws=null;lobby(false);history.replaceState(null,'',location.pathname)}

function on(m){
 if(m.t==='full'){$('lbSt').textContent=T('This room is full (4 players).','방이 꽉 찼어요 (최대 4명).');return}
 if(m.t==='welcome'){NET.me=m.id;return}
 if(m.t==='roster'){NET.roster=m.players;NET.host=m.host;drawLobby();return}
 if(m.t==='start'){begin(m);return}
 const sc=X.G;if(!sc||!NET.playing)return;
 if(m.t==='st')remote(sc,m);
 else if(m.t==='ko'&&isHost()){const rv=sc.rivals.find(r=>r.aid===m.id);if(rv&&!rv.dead){if(rv.rank===1)rv.score*=.8;rv.dead=3500}}
 else if(m.t==='eaten'&&isHost()){const rv=sc.rivals.find(r=>r.aid===m.by);if(rv){rv.area+=m.a;rv.r=Math.sqrt(rv.area)}}
 else if(m.t==='freeze'){sc.netFrozen=6000;if(isHost())sc.buff.freeze=6000;bigTxt(T('FROZEN by '+m.n+'!',m.n+'의 얼음!'));sc.cameras.main.flash(200,160,220,255)}
}
const isHost=()=>NET.me&&NET.me===NET.host;NET.isHost=isHost;

// ---------- lobby ----------
function lobby(show){$('ovLobby').classList.toggle('on',show);if(show){$('ovStart').classList.remove('on');$('ovEnd').classList.remove('on')}else $('ovStart').classList.add('on')}
function drawLobby(){
 $('lbCode').textContent=NET.code;$('lbLink').textContent=link();
 $('lbList').innerHTML=NET.roster.map(p=>'<div class="'+(p.id===NET.me?'me':'')+'"><img src="img/'+SKINS[p.skin||0].ch+'.png" alt="">'+esc(p.name)+(p.id===NET.host?' '+X.EI('e_crown'):'')+(p.id===NET.me?T(' (you)',' (나)'):'')+'</div>').join('')+
  Array.from({length:4-NET.roster.length},()=>'<div class="cpu">'+X.EI('e_cpu')+' '+T('Computer','컴퓨터')+'</div>').join('');
 const h=isHost();$('lbGo').style.display=h?'':'none';
 $('lbSt').textContent=h?(NET.roster.length>1?T('Everyone in? Tap Start!','다 모였으면 시작을 눌러요!'):T('Send the link to friends. You can also start now.','친구에게 링크를 보내요. 지금 시작해도 돼요.')):T('Waiting for the host to start…','방장이 시작하길 기다리는 중…');
}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

// ---------- round ----------
function begin(m){
 if(!X.G||!X.G.ready)return;A();music();NET.playing=true;NET.seats=m.seats;NET.level=m.level;
 ['ovStart','ovEnd','ovLobby'].forEach(i=>$(i).classList.remove('on'));
 X.G.build(m.level);X.G.running=false;X.G.timeLeft=90;updHud(X.G);countdown();
}
// called by build(): where my hole starts
NET.startPos=function(){const i=Math.max(0,(NET.seats||[]).indexOf(NET.me));const s=SEATS[i%4];return {x:W*s[0],y:H*s[1]}};
// called by build() after rivals are made
NET.setup=function(sc){
 sc.objById=new Map(sc.objs.map(o=>[o.id,o]));sc.netFrozen=0;NET.out=[];NET.lastSend=0;
 const humans=(NET.seats||[]).length;
 if(isHost()){const keep=Math.max(0,4-humans);sc.rivals.slice(keep).forEach(rv=>rv.lab.destroy());sc.rivals=sc.rivals.slice(0,keep);
   sc.rivals.forEach((rv,i)=>{rv.aid='a'+i;const s=SEATS[(humans+i)%4];rv.x=W*s[0];rv.y=H*s[1]})}
 else{sc.rivals.forEach(rv=>rv.lab.destroy());sc.rivals=[]}
};
function mkRemote(sc,id,name,skin,ai){
 const rv={net:true,ai,rid:id,x:0,y:0,tx:0,ty:0,r:30,tr:30,vis:30,area:900,skin:skin||0,name,score:0,look:{x:0,y:0},happy:0,blinkT:0,dead:0,cool:0,inv:0,seen:0,
  lab:sc.add.text(0,0,name,{fontFamily:'Fredoka, sans-serif',fontSize:'20px',fontStyle:'700',color:ai?'#fff':'#9ff0ff',stroke:'#2b1d4a',strokeThickness:5}).setOrigin(.5).setDepth(99985)};
 sc.rivals.push(rv);return rv}
function upd(sc,id,name,skin,ai,d){
 let rv=sc.rivals.find(r=>r.net&&r.rid===id);const first=!rv;if(!rv)rv=mkRemote(sc,id,name,skin,ai);
 rv.tx=d.x;rv.ty=d.y;rv.tr=d.r;rv.score=d.sc;rv.inv=d.inv||0;rv.seen=performance.now();
 if(first){rv.x=d.x;rv.y=d.y;rv.r=rv.vis=d.r;rv.area=d.r*d.r}
 if(ai){rv.dead=d.d||0;if(rv.dead)rv.r=rv.tr}
}
function remote(sc,m){
 const p=NET.roster.find(p=>p.id===m.from)||{name:'?',skin:0};
 upd(sc,m.from,p.name,p.skin,false,m);
 for(const a of m.ai||[])if(!isHost())upd(sc,a.id,a.n,a.k,true,a);
 for(const id of m.e||[]){const o=sc.objById&&sc.objById.get(id);if(!o||o.gone)continue;o.gone=true;o.sh.destroy();o.im.setDepth(-4);
   const who=sc.rivals.find(r=>r.net&&r.rid===(m.w&&m.w[id]||m.from))||{x:m.x,y:m.y};
   sc.tweens.add({targets:o.im,x:who.x,y:who.y,scale:0,angle:160,duration:260+o.s,ease:'Cubic.easeIn',onComplete:()=>o.im.destroy()})}
}
NET.eatOut=function(id,who){NET.out.push(id);if(who){(NET.who||(NET.who={}))[id]=who}};
NET.freezeOut=function(){send({t:'freeze',n:myName()})};

// per-frame: remote holes move smoothly, hole vs hole
NET.stepRemote=function(sc,rv,dt){
 const h=sc.hole;rv.cool=Math.max(0,rv.cool-dt);
 if(performance.now()-rv.seen>4000&&!rv.ai){rv.lab.setVisible(false);rv.r=0;return}
 const ox=rv.x,oy=rv.y;rv.x+=(rv.tx-rv.x)*.25;rv.y+=(rv.ty-rv.y)*.25;rv.r+=(rv.tr-rv.r)*.25;rv.area=rv.r*rv.r;
 const mx=rv.x-ox,my=rv.y-oy,md=Math.hypot(mx,my);if(md>.5){rv.look.x+=(mx/md-rv.look.x)*.15;rv.look.y+=(my/md-rv.look.y)*.15}
 rv.blinkT-=dt;if(Math.random()<.004)rv.blinkT=140;
 if(rv.dead||!sc.running)return;
 const dd=Math.hypot(h.x-rv.x,h.y-rv.y);
 if(!(rv.inv>0)&&!(rv.cool>0)&&h.r>rv.r*1.15&&dd<h.r-rv.r*.3){
   rv.cool=3000;if(rv.rank===1){const st=Math.round(rv.score*.2);sc.bonus=(sc.bonus||0)+st}h.area+=rv.area*.5;h.r=Math.sqrt(h.area);sc.coinsRound+=30;sc.kos=(sc.kos||0)+1;bigTxt('K.O.! +30');sc.cameras.main.shake(250,.012);sc.flame.emitParticleAt(rv.x,rv.y,20);gulp(200);
   if(rv.ai){send({t:'ko',id:rv.rid});rv.dead=3500}}
 else if(rv.r>h.r*1.15&&dd<rv.r-h.r*.3&&!(h.inv>0)&&!(sc.buff.shield>0)){
   if(sc.myRank===1){sc.bonus=(sc.bonus||0)-Math.round((sc.eaten+(sc.bonus||0))*.2)}const give=h.area*.5;const r0=X.baseR();h.area=Math.max(r0*r0,h.area*.35);h.r=Math.sqrt(h.area);h.inv=2500;sc.dizzy=1200;
   send({t:'eaten',by:rv.rid,a:give});
   bigTxt(T('GULPED by '+rv.name+'!',rv.name+'에게 먹혔다!'));sc.cameras.main.shake(300,.015);sc.cameras.main.flash(200,255,60,60);[300,220,150].forEach((f,i)=>nt(f,i*.1,.2,'sawtooth',.12))}
};
// per-frame: send my state 10 times a second
NET.tick=function(sc,time,dt){
 sc.netFrozen=Math.max(0,(sc.netFrozen||0)-dt);
 if(time-NET.lastSend<100)return;NET.lastSend=time;const h=sc.hole;
 const m={t:'st',x:Math.round(h.x),y:Math.round(h.y),r:Math.round(h.r*10)/10,sc:Math.round(sc.eaten+(sc.bonus||0)),inv:h.inv>0?1:0};
 if(NET.out.length){m.e=NET.out;NET.out=[];if(NET.who){m.w=NET.who;NET.who=null}}
 if(isHost())m.ai=sc.rivals.filter(r=>r.aid).map(r=>({id:r.aid,n:r.name,k:r.skin,x:Math.round(r.x),y:Math.round(r.y),r:Math.round(r.r*10)/10,sc:Math.round(r.score),d:r.dead>0?1:0}));
 send(m);
};
// end screen: same friends again
NET.onEnd=function(){
 $('bNext').style.display='none';
 if(isHost()){$('bRetry').textContent=T('Rematch!','한 판 더!');$('bRetry').disabled=false}
 else{$('bRetry').textContent=T('Waiting for host…','방장을 기다리는 중…');$('bRetry').disabled=true}
 $('bLeave').style.display='';
};
NET.retry=function(){if(isHost())send({t:'start',level:NET.level})};

// ---------- buttons ----------
function wire(){
 if(!canNet){$('bVs').style.display='none';return}
 $('bVs').onclick=()=>{A();const c=code();history.replaceState(null,'',location.pathname+'?room='+c);open(c)};
 $('lbGo').onclick=()=>{A();send({t:'start',level:X.S.level})};
 $('lbCopy').onclick=async()=>{try{await navigator.clipboard.writeText(link());$('lbCopy').textContent=T('Copied!','복사했어요!')}catch(e){$('lbCopy').textContent=T('Copy failed','복사 안 됨')}setTimeout(()=>$('lbCopy').textContent=T('Copy link','링크 복사'),1500)};
 $('lbShare').onclick=async()=>{try{await navigator.share({title:'Hole Town',text:T('Battle me in Hole Town!','구멍 키우기 한 판 붙자!'),url:link()})}catch(e){}};
 if(!navigator.share)$('lbShare').style.display='none';
 $('lbBack').onclick=leave;$('bLeave').onclick=leave;
 const ni=$('lbName');ni.value=localStorage.getItem('ht_name')||'';ni.placeholder=SKINS[X.S.skin||0].n;
 ni.onchange=()=>{localStorage.setItem('ht_name',ni.value.trim().slice(0,10));send({t:'hello',name:myName(),skin:X.S.skin||0})};
 const q=new URLSearchParams(location.search).get('room');
 if(q&&/^[A-Z0-9]{4}$/.test(q.toUpperCase()))open(q.toUpperCase());
}
if(document.readyState==='loading')addEventListener('DOMContentLoaded',wire);else wire();
})();
