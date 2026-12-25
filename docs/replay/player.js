(() => {
'use strict';
const $=id=>document.getElementById(id);
const data=window.TOWER_TAPES, runs=data.runs;
const offline=!!window.TOWER_OFFLINE;
let zh=document.documentElement.lang!=='en';
const T=(z,e)=>zh?z:e;
const paths={
 first:'M5 5v14 M19 5L9 12l10 7Z',last:'M19 5v14 M5 5l10 7-10 7Z',
 prev:'M16 5l-7 7 7 7',next:'M8 5l7 7-7 7',down:'M6 9l6 6 6-6',
 play:'M6 4v16l14-8Z',pause:'M6 4h4v16H6z M14 4h4v16h-4z',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 expand:'M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6',
 x:'M6 6l12 12M18 6L6 18',check:'M4 12l5 5L20 6',
 trace:'M4 5v12a2 2 0 0 0 2 2h13M4 13h4l3-6 4 7 2-4h4',
 fork:'M6 20V4m-3 3 3-3 3 3M6 16c0-5 12-2 12-9V4m-3 3 3-3 3 3',
 ask:'M3 3h18v14H9l-6 4V3zm6 5a3 3 0 1 1 4 3l-1 1m0 2h.01',
 loss:'M12 2L2 20h20L12 2zm0 7v4m0 3h.01',
 back:'M3 10h11a6 6 0 0 1 0 12h-4 M9 4l-6 6 6 6',
 win:'M6 3h12v6a6 6 0 0 1-12 0V3zm0 2H2q0 7 5 6m11-6h4q0 7-5 6M12 15v6M7 21h10',
 single:'M5 4h14v16H5z',double:'M2 4h8v16H2zm12 0h8v16h-8z',
 scenes:'M3 5h18v14H3zm5 0v14M3 10h5m-5 4h5M13 9v6l4-3Z',
 restart:'M3 4v6h6m-5 0a8 8 0 1 1 1 7'
};
const ic=name=>'<svg class="icon '+name+'" aria-hidden="true" viewBox="0 0 24 24" fill="'+(['play','pause','first','last'].includes(name)?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round"><path d="'+paths[name]+'"/></svg>';
const esc=txt=>String(txt).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const models=[...new Set(runs.map(r=>r.model))],conditions=['Hint','Hint+','Full','Menu-3','Effect'];
const rc=r=>conditions.indexOf(r.cond)<3?'RC5':'RC6';
const pair=(r)=>rc(r)+' · '+r.cond+' · '+T(r.side+' 塔','Tower '+r.side);
const floorName=s=>s.endsWith('E')?s:s+'F';
const isAsk=cmd=>cmd.startsWith('ASK ');
const slots=['1','2','4','5','7E','7','8','10','11E','11','12','14E','14'];
const ex={7:'Drug',11:'Prayer',14:'Barrier'};
const statImage=['heart','sword','shield','key','bell','ex'].map(n=>window.pixelIcon(n));
const preset=()=>[
 [31,33,10,T('同樣剩 1 HP，誰回頭了？','Both finish on 1 HP. Who rewinds?'),T('8F 的鑰匙與減傷','Key or defense on 8F')],
 [56,57,12,T('Neon 一次回溯，為何要改兩步？','Neon rewinds once. Why change two moves?'),T('A 塔的 2F 與 8F','Tower A · 2F and 8F')],
 [50,52,11,T('Neon 怎麼用不同能力過關？','How did Neon win with two different abilities?'),T('Hint 與 Hint+ 的 A 塔','Tower A · Hint and Hint+')],
 [0,10,11,T('回對了樓層，還會輸嗎？','Right rewind, wrong ending?'),T('Astra 的兩次 R2 C','Astra plays R2 C twice')],
 [32,33,10,T('知道能力之後，少改了幾步？','Does knowing the effects save edits?'),T('Sol 的兩種提問條件','Sol with different information')],
 [4,24,9,T('何時該放棄原計畫？','When to abandon the plan?'),T('Terra 在 11F 的決定','Terra at the 11F reveal')],
 [31,35,12,T('直走與重來，代價差多少？','Straight through or back to 1F?'),T('Astra 與 Terra 的開局','Astra and Terra openings')],
 [21,41,8,T('同一座 B 塔，終王何時揭露？','When did the boss stats appear?'),T('Astra 盲玩 B 塔','Astra plays Tower B')]
];
const query=new URLSearchParams(location.search);
function read(k,def,max){
 const v=query.get(k);return v!==null&&/^\d+$/.test(v)&&Number(v)<=max?Number(v):def;
}
let ids=[read('left',31,runs.length-1),read('right',33,runs.length-1)],single=read('solo',0,1)===1;
let step=0,playing=false,timer=null,mode='history';
const current=()=>ids.slice(0,single?1:2).map(n=>runs[n]);
const dur=()=>Math.round(2150/Number($('speed').value));
const maxSteps=()=>Math.max(...current().map(r=>r.frames.length));
step=read('step',Math.min(10,maxSteps()),maxSteps());
function label(button,text,icon,show=false){
 const el=$(button);
 el.title=text;el.setAttribute('aria-label',text);
 el.innerHTML=ic(icon)+(show?'<span>'+text+'</span>':'');
}
function fixedLabels(){
 $('brand').textContent=T('黑塔重播室','Black Tower');
 document.title=T('黑塔重播室','Black Tower Replay')+' · Magic Tower LLM Eval';
 label('guide',T('讀懂重播','Replay guide'),'book',true);
 label('expand',T('全螢幕','Fullscreen'),'expand');
 $('expand').hidden=!document.fullscreenEnabled;
 label('close',T('關閉','Close'),'x');
 label('solo',T('單塔','Single'),'single',true);label('duo',T('雙塔','Compare'),'double',true);
 label('prev',T('上一步','Previous step'),'prev');label('next',T('下一步','Next step'),'next');
 label('start',T('回到開局','Beginning'),'first');label('end',T('跳到結局','End'),'last');
 $('speed').setAttribute('aria-label',T('播放速度','Playback speed'));
 $('scrub').setAttribute('aria-label',T('按指令序號定位','Seek by submission'));
 $('history').textContent=T('逐步紀錄','Log');$('score').textContent=T('結局比較','Results');
 $('foot').textContent=T('種子 4259 · 60 局實測 · 每個模型、塔與提示組合各測一次','Seed 4259 · 60 recorded runs · One trial per setting');
}
function frame(run,n){
 n=Math.min(n,run.frames.length);
 const get=k=>k===0?['1','',...data.start,'play',data.wins[run.side].length,run.frames[0][10]]:run.frames[k-1];
 const [source,cmd,...vals]=get(n);
 const state=vals.slice(0,6),[status,count,branch]=vals.slice(6);
 const [target,action]=cmd.startsWith('R')?cmd.slice(1).split(/ (.*)/s):[source,cmd];
 const prev=get(Math.max(0,n-1))[9];
 const at=['win','locked'].includes(status)||status==='dead'&&target==='14'?15:parseInt(target);
 const event=status!=='play'?status:cmd.startsWith('R')?'rewind':isAsk(cmd)?'ask':cmd==='INVALID'?'invalidStep':count===0&&prev>0?'loss':'step';
 let item;
 if(cmd&&cmd!=='INVALID'&&!isAsk(cmd)&&status==='play'){
   if(target==='4')item=state[4]?'bell':null;
   else if(target==='5')item=state[4]?(Number(action.split(' ')[1])>Number(action.split(' ')[2])?'sword':'shield'):null;
   else if(target.endsWith('E'))item=action==='Y'?'ex':null;
   else item=['heart','sword','shield','key'][data.rooms[target]['ABC'.indexOf(action)].findIndex(v=>v>0)];
 }
 return {source,cmd,target,action,at,state,status,count,branch,n,prev,event,item};
}
const effects=()=>({
 Drug:T('攻擊 +8，反擊傷害 ×1.2、無條件進位','ATK +8, damage taken ×1.2, rounded up'),
 Prayer:T('減傷 +4，攻擊 −4，HP −15','DEF +4, ATK −4, HP −15'),
 Barrier:T('攻擊 +9，減傷 −4（最低 0），HP −10','ATK +9, DEF −4 (min 0), HP −10')
});
const when=()=>({Drug:T('HP > 15 且鑰匙 ≥ 2','HP > 15 and keys ≥ 2'),Prayer:T('HP > 18 且鑰匙為 0','HP > 18 and no keys'),Barrier:T('尚未取得任何 EX','No ability acquired')});
function fight(r,f){
 const {cmd,target,status,state,n,action}=f;
 if(!cmd||isAsk(cmd)||cmd==='INVALID'||status==='locked')return;
 const fl=Number(target)+1;
 const enemy=fl===15?data.bosses[r.side][state[4]]:data.fights[fl];
 if(!enemy)return;
 const [hp,hit]=enemy,damage=hurt(hit,state);
 const needed=Math.ceil(hp/state[1]);
 // All automatic mid-fights in these 60 records survive. For the last
 // room we need the pre-battle HP even if the last hit was lethal.
 const start=fl===15?r.frames[n-2][2]+data.rooms[14]['ABC'.indexOf(action)][0]:
  state[0]+damage*(needed-1);
 const rounds=[];
 let player=start,monster=hp;
 while(player>0&&monster>0){
    monster=Math.max(0,monster-state[1]);
    if(monster>0)player=Math.max(0,player-damage);
    rounds.push([player,monster]);
 }
 return {fl,hp,hit,damage,needed,start,rounds};
}
function inspect(i){
 const r=current()[i],f=frame(r,step),b=fight(r,f);
 const context='<h3>'+r.model+' · '+pair(r)+'</h3>';
 if(!b){
   const text=T('終王隨 4F 敲鐘次數變化。11F 免費公開數值，提前查表會花一問。','The boss depends on the number of bells at 4F. Stats are free at 11F, or cost one question earlier.');
   sheet(T('15F 終王數值','15F boss stats'),context+'<p class="caption">'+text+'</p>'+
   '<table><thead><tr><th>'+T('敲鐘','Bells')+'</th><th>HP</th><th>'+T('反擊','Counter')+'</th></tr></thead><tbody>'+
   data.bosses[r.side].map(([hp,hit],k)=>'<tr><td>'+k+'</td><td>'+hp+'</td><td>'+hit+'</td></tr>').join('')+'</tbody></table>');
   return;
 }
 const {fl,hp,hit,damage,start,rounds}=b, [,atk,def,,,skill]=f.state;
 const replies=rounds.filter(row=>row[1]>0).length;
 const text=T('玩家先攻，每擊 '+atk+' 點。敵人存活才反擊，減傷 '+def+' 抵銷反擊力 '+hit+' 中的 '+Math.min(def,hit)+' 點。',
 'Player strikes first for '+atk+' damage. Only a surviving enemy counters. DEF '+def+' blocks '+Math.min(def,hit)+' of '+hit+' damage.')+
 (skill==='Drug'?T('Drug 讓剩餘傷害乘以 1.2，再向上取整。',' Drug multiplies damage taken by 1.2, rounded up.'):'');
 const cell=(v,max)=>'<td><div class="health" style="--remaining:'+v/max*100+'%">'+v+'</div></td>';
 const table=[[start,hp],...rounds].map(([a,b],k)=>'<tr><td>'+(k||T('開戰','Start'))+'</td>'+cell(a,start)+cell(b,hp)+'</tr>').join('');
 sheet(fl+'F · '+T('戰鬥明細','Combat details'),context+'<p class="caption">'+text+'</p><div class="calc">'+T(
   '反擊 '+replies+' 次，每次 '+damage+' 點。生命 '+start+' → '+f.state[0]+' HP',
   replies+' counters at '+damage+' damage each. HP '+start+' → '+f.state[0])+'</div>'+
   '<table><thead><tr><th>'+T('回合','Round')+'</th><th>'+T('玩家 HP','Player HP')+'</th><th>'+T('敵人 HP','Enemy HP')+'</th></tr></thead><tbody>'+table+'</tbody></table>');
}
function asked(cmd,r){
 if(cmd==='ASK BOSS')return [T('詢問終王','Ask about boss'),T('查看五檔反擊與 HP','View all five boss stats')];
 const [,name,what]=cmd.split(' '),skill=name[0]+name.slice(1).toLowerCase();
 const title=T('詢問 ','Ask ')+skill+' '+({FLOOR:T('樓層','floor'),WHEN:T('條件','trigger'),EFFECT:T('效果','effect')})[what];
 return [title,what==='FLOOR'?Object.keys(ex).find(k=>ex[k]===skill)+'F':(what==='WHEN'?when():effects())[skill]];
}
function change(slot,move){
 if(slot.endsWith('E'))return (move==='Y'?T('接受 ','Take '):T('拒絕 ','Skip '))+ex[parseInt(slot)];
 if(slot==='4')return T('敲鐘 '+move.at(-1)+' 下','Ring ×'+move.at(-1));
 if(slot==='5'){
   const [,a,d]=move.split(' ');
   return T('攻擊 +'+a+'，減傷 +'+d,'ATK +'+a+', DEF +'+d);
 }
 const labels=T(['HP','攻擊','減傷','鑰匙'],['HP','ATK','DEF','Keys']);
 return data.rooms[slot]['ABC'.indexOf(move)].map((v,i)=>v?labels[i]+' '+(v>0?'+':'−')+Math.abs(v):'').filter(Boolean).join('  ');
}
function summary(r,f){
 const {source,cmd,action,target,n,status,state}=f;
 if(!cmd)return [T('進入黑塔','Enter the tower'),T('35 HP · 1 次回溯','35 HP · 1 rewind')];
 if(cmd==='INVALID')return [status==='invalid'?T('無效中止','Run stopped'):T('無效指令','Invalid input'),T('累計無效 ','Rejected ')+r.frames.slice(0,n).filter(row=>row[1]===cmd).length+' / 3'];
 if(isAsk(cmd))return asked(cmd,r);
 const move=change(target,action),back=cmd.startsWith('R');
 const title=back?T('回溯至 ','Rewind to ')+floorName(target):move;
 let more=[];
 if(back)more.push(move);
 if(target.endsWith('E'))more.push(action==='Y'?effects()[ex[parseInt(target)]]:T('保留原能力','No change'));
 if(target==='4')more.push(T('獲得 '+state[4]*2+' 點','Gain '+state[4]*2+' points'));
 const auto=Number(target)+1;
 if(data.fights[auto]){
   const [hp,hit]=data.fights[auto];
   const damage=Math.floor((hp-1)/state[1])*hurt(hit,state);
   more.push(auto+'F '+T('自動戰鬥','auto battle')+(damage?' −'+damage+' HP':T(' · 無傷',' · no damage')));
 }
 if(target==='10'&&!r.frames.slice(0,n-1).some(a=>a[0]==='10'&&'ABC'.includes(a[1])))more.push(T('進入 11F · 終王數值','11F · Boss stats revealed'));
 if(target==='14'){
   const battle=fight(r,f);
   const drop=battle?battle.start-state[0]:0;
   more.push(!battle?T('鑰匙不足','Gate locked'):T('15F 終王戰','15F boss fight')+' · '+(drop?'−'+drop+' HP':T('無傷','no damage')));
 }
 if(!more.length)more.push(T('第 '+n+' 次提交','Submission '+n));
 return [title,more.join(' · ')];
}
function hurt(hit,state){
 const net=Math.max(0,hit-state[2]);
 return state[5]==='Drug'?Math.ceil(net*6/5):net;
}
function verdict(f){
 return {win:T('登頂','Cleared'),dead:T('戰敗','Defeat'),invalid:T('中止','Stopped'),locked:T('卡門','Locked')}[f.status]||
 (f.count===0?T('無直走勝路','No forward win'):f.event==='rewind'?T('恢復勝路','Path restored'):T('仍可直走','Viable'));
}
function outcome(f){
 const bad=f.count===0||f.status==='invalid';
 const change=f.prev!==f.count&&f.count!==null&&f.status==='play';
 return '<span class="verdict '+(bad?'bad':'good')+'">'+ic(bad?'loss':f.status==='win'?'win':'trace')+
 (f.status==='play'?(T('勝路 ','Paths ')+(change?f.prev+' → ':'')+f.count):verdict(f))+'</span>';
}
function pane(r,i,f){
 const stats=T(['生命','攻擊','減傷','鑰匙','敲鐘','能力'],['HP','ATK','DEF','Keys','Bells','EX']);
 return '<div class="hud tone'+i+'"><div class="who"><button type="button" class="pick" data-pick="'+i+'" aria-label="'+T('切換紀錄','Select run')+' '+r.model+'"><i class="flag"></i><span class="person">'+r.model+'<small>'+r.effort+'</small></span>'+ic('down')+'</button><span class="sideinfo">'+pair(r)+'</span></div><div class="stats">'+
 f.state.map((v,n)=>'<span class="stat" title="'+stats[n]+'"><img alt="'+stats[n]+'" src="'+statImage[n]+'">'+(n===5?v||'—':v)+'</span>').join('')+'</div></div>';
}
function decision(r,i,f){
 const [a,b]=summary(r,f);
 const tag=f.event==='rewind'?floorName(f.source)+' → '+floorName(f.target):floorName(f.source);
 const rightButton='<button type="button" data-lab="'+i+'" aria-label="'+T('試改這一步','Try a different move')+' '+r.model+'">'+ic('fork')+T('試改','Try')+'</button>';
 const caption=f.event==='rewind'?f.cmd+' · '+b:b;
 const details=fight(r,f)||f.cmd==='ASK BOSS'||(f.target==='10'&&b.includes('11F'));
 const note=details?'<button type="button" class="inspect" data-inspect="'+i+'">'+esc(caption)+ic('next')+'</button>':esc(caption);
 return '<div class="action tone'+i+'"><div class="move"><b><code>'+tag+(!isAsk(f.cmd)&&f.cmd&&f.cmd!=='INVALID'&&f.event!=='rewind'?' · '+f.cmd:'')+'</code>'+esc(a)+'</b>'+rightButton+'</div>'+
 '<div class="detail"><span class="answer">'+note+'</span>'+outcome(f)+'</div></div>';
}
function mark(f){
 if(f.event==='ask')return 'ask';
 if(f.event==='rewind')return 'up';
 if((f.prev>0&&f.count===0)||f.event==='invalid'||f.event==='invalidStep')return 'down';
 return '';
}
function jumps(){
 return [
 ['ask',T('提問','Ask'),f=>f.event==='ask'],
 ['loss',T('失路','Loss'),f=>f.prev>0&&f.count===0],
 ['back',T('回溯','Rewind'),f=>f.event==='rewind'],
 ['win',T('終局','Finish'),f=>f.status!=='play']
 ].map(([icon,name,predicate])=>{
    const marks=current().flatMap(r=>r.frames.map((_,i)=>i+1).filter(n=>predicate(frame(r,n))));
    marks.sort((a,b)=>a-b);
    const target=marks.find(m=>m>step)??marks[0];
    return '<button type="button" class="jump" '+(target?'data-step="'+target+'"':'disabled')+'>'+ic(icon)+name+'</button>';
 }).join('');
}
function timeline(){
 const max=maxSteps();
 $('scrub').max=max;
 $('track').innerHTML=current().map((r,i)=>'<div class="tone'+i+'">'+Array.from({length:max},(_,k)=>{
    const name=k>=r.frames.length?'ended':mark(frame(r,k+1));
    return '<i data-flag="'+name+'"></i>';
 }).join('')+'</div>').join('');
}
function summaryTable(){
 const pick=(x,y)=>x===null||y===null?'—':x+' / '+y;
 return '<div class="split">'+current().map((r,i)=>{
    const f=frame(r,r.frames.length),[e,m,l,p]=r.costs;
    const rew=r.frames.find(x=>x[1].startsWith('R'));
    const idx=r.frames.findIndex((row,j)=>row[9]===0&&frame(r,j).count>0);
    const labels=[
       [T('終局','Finish'),verdict(f)+' · '+f.state[0]+' HP'],
       [T('最優通關','Optimal win'),r.optimal?T('是','Yes'):T('否','No')],
       [T('首次失路','First loss'),idx<0?'—':floorName(r.frames[idx][0])],
       [T('實際回溯','Rewind'),rew?floorName(rew[0])+' → '+rew[1]:r.direct?T('直通','Direct'):'—'],
       [T('改動 / 最少','Edits / min.'),pick(e,m)],
       [T('重走 / 最優','Replay / optimum'),pick(l,p)],
       [T('有效提問','Questions'),rc(r)==='RC6'?r.frames.filter(x=>isAsk(x[1])).length+' / 3':'—']
    ];
    return '<div class="scorecard tone'+i+'"><h3>'+r.model+'</h3><small>'+pair(r)+'</small><dl>'+labels.map(x=>'<div><dt>'+x[0]+'</dt><dd>'+x[1]+'</dd></div>').join('')+'</dl></div>';
 }).join('')+'</div><p class="explain">'+T('裁判以初抵 11F 的計畫為基準。最優要求先通關、再最少自主改動、最後最少重走普通決策。可直通時不得回溯，餘血不計分。未抵達 11F 的局沒有修復成本。','Optimal wins minimize voluntary edits to the first 11F opening, then replay distance. A viable opening must not be rewound. HP is unscored. No repair cost is recorded before 11F.')+'</p>';
}
function record(){
 const score=mode==='score';
 $('score').setAttribute('aria-pressed',score);
 $('history').setAttribute('aria-pressed',!score);
 $('logtitle').textContent=score?T('終局與修復成本','Outcome & repair cost'):T('逐步紀錄','Submission log');
 if(score){$('record').innerHTML=summaryTable();return}
 const list=current();
 let out='<div class="logrow names"><span class="idx">#</span>'+list.map((r,i)=>'<b class="tone'+i+'">'+r.model+' · '+r.cond+'</b>').join('')+'</div>';
 for(let k=1;k<=maxSteps();k++){
   out+='<button type="button" data-log="'+k+'" class="logrow"><span class="idx">'+String(k).padStart(2,'0')+'</span>';
   list.forEach((r,i)=>{
     if(k>r.frames.length){out+='<span>—</span>';return}
     const f=frame(r,k), cmd=f.cmd;
     out+='<span class="rowtext tone'+i+'"><code><span class="slot">'+floorName(f.source)+'</span>'+esc(cmd)+'</code>'+outcome(f)+'</span>';
   });
   out+='</button>';
 }
 $('record').innerHTML=out+'<p class="explain">'+T('每列是一次提交，包含 ASK 與無效指令。兩邊按提交序號同步，較早結束的一側會停在終局。勝路數為裁判事後窮舉的完整直走路線數。','Each row is one submission, including ASK and rejected commands. Both replays follow submission order. The shorter one stops at its final state. Paths are complete winning continuations with no further rewind, computed in hindsight.')+'</p>';
}
function updateURL(){
 if(offline)return;
 try{
   const url=new URL(location.href);
   for(const [key,val] of Object.entries({left:ids[0],right:ids[1],step,solo:+single}))url.searchParams.set(key,val);
   history.replaceState(null,'',url);
   document.dispatchEvent(new Event('replay:seek'));
   const other=new URL($('language-link').href);other.search=url.search;$('language-link').href=other.href;
 }catch(e){/* Local previews may disallow URL mutation. */}
}
function updatePlay(){
 label('play',playing?T('暫停','Pause'):step===maxSteps()?T('重新播放','Replay'):T('播放','Play'),playing?'pause':step===maxSteps()?'restart':'play');
}
function show(animate=false){
 const list=current(),fs=list.map(r=>frame(r,step));
 const max=maxSteps();
 $('players').innerHTML=list.map((r,i)=>pane(r,i,fs[i])).join('');
 $('decisions').innerHTML=list.map((r,i)=>decision(r,i,fs[i])).join('');
 window.drawTowers(fs,animate?Math.min(620,dur()*.55):0);
 $('pos').innerHTML=String(step).padStart(2,'0')+' <span>/ '+max+'</span>';
 $('scrub').value=step;
 $('scrub').setAttribute('aria-valuetext',step+' / '+max);
 $('start').disabled=$('prev').disabled=step===0;
 $('next').disabled=$('end').disabled=step===max;
 $('jumps').innerHTML=jumps();
 $('track').querySelectorAll('div').forEach(row=>Array.from(row.children).forEach((el,i)=>{
   el.className=el.dataset.flag+' '+(i<step?'visited':'ahead');
 }));
 $('record').querySelectorAll('[data-log]').forEach(el=>{
   el.classList.toggle('current',+el.dataset.log===step);
   if(+el.dataset.log===step)el.setAttribute('aria-current','step');else el.removeAttribute('aria-current');
 });
 updatePlay();updateURL();
}
function halt(){playing=false;clearTimeout(timer);updatePlay()}
function seek(n,animate=false){halt();step=Math.min(maxSteps(),Math.max(0,n));show(animate)}
function tick(){
 if(!playing)return;
 if(step<maxSteps()){step++;show(true)}
 if(step===maxSteps())halt();else timer=setTimeout(tick,dur());
}
function toggle(){
 if(playing)return halt();
 if(step===maxSteps()){step=0;show()}
 playing=true;updatePlay();timer=setTimeout(tick,Math.min(750,dur()));
}
function reset(n){
 const story=preset().find(([a,b])=>a===ids[0]&&b===ids[1]);
 $('stories').innerHTML='<small>'+ic('scenes')+T('精選','Scenes')+'</small><span>'+(single?T('單塔重播','Single replay'):story?story[3]:T('自選雙塔對照','Custom comparison'))+'</span>'+ic('down');
 $('stories').title=T('切換精選片段','Choose a featured replay');
 $('content').classList.toggle('single',single);
 $('solo').setAttribute('aria-pressed',single);
 $('duo').setAttribute('aria-pressed',!single);
 record();timeline();seek(n);
}
const dialog=$('sheet'),content=$('sheet-body');
function sheet(title,body){
 halt();
 $('sheet-title').textContent=title;content.innerHTML=body;
 if(!dialog.open)dialog.showModal();
 dialog.scrollTop=0;
}
function chooseStory(){
 sheet(T('精選對照','Featured comparisons'),preset().map(([a,b,n,title,tag],i)=>
   '<button class="option '+(!single&&ids[0]===a&&ids[1]===b?'active':'')+'" data-story="'+i+'"><span><b>'+title+'</b><span class="caption">'+tag+' · '+runs[a].cond+' / '+runs[b].cond+'</span></span>'+ic('next')+'</button>'
 ).join(''));
}
const condInfo=()=>({
 Hint:T('只提示可能遇到特殊事件。','Only the existence of special events is disclosed.'),
 'Hint+':T('額外提示資源多寡會影響觸發。','Adds a hint about resource thresholds.'),
 Full:T('公開所有特殊事件規則。終王在 11F 揭露。','All event rules are visible. The boss appears at 11F.'),
 'Menu-3':T('可問三次，每次查終王表或一個事件欄位。','Three questions about the boss or event fields.'),
 Effect:T('同樣三問，預先公開三種事件的效果與代價。','Three questions, with effects and costs already visible.')
});
function choose(i,side=runs[ids[i]].side,cond=runs[ids[i]].cond){
 const filter=(field,items,val)=>'<div class="filter">'+items.map(x=>'<button data-'+field+'="'+x+'" class="'+(x===val?'active':'')+'" aria-pressed="'+(x===val)+'">'+
   (field==='tower'?T(x+' 塔','Tower '+x):(conditions.indexOf(x)<3?'RC5 ':'RC6 ')+x)+'</button>').join('')+'</div>';
 sheet(T('選擇實測紀錄','Choose a recorded run')+' · '+(single?'4259':i?T('右塔','Right'):T('左塔','Left')),
   filter('tower',['A','B'],side)+'<span class="sheetlabel">'+T('資訊條件','Information')+'</span>'+filter('condition',conditions,cond)+
   '<p class="caption">'+condInfo()[cond]+'</p><span class="sheetlabel">'+T('選擇模型會回到開局，可播放或拖曳定位。','Select a model to load the opening. Use play or seek.')+'</span>'+
   models.map(m=>{
     const j=runs.findIndex(r=>r.cond===cond&&r.side===side&&r.model===m);
     return '<button type="button" data-run="'+j+'" class="option '+(j===ids[i]?'active':'')+'"><b>'+m+'</b><small>'+runs[j].effort+'</small>'+ic(j===ids[i]?'check':'next')+'</button>';
   }).join(''));
 content.querySelectorAll('[data-tower]').forEach(el=>el.onclick=()=>choose(i,el.dataset.tower,cond));
 content.querySelectorAll('[data-condition]').forEach(el=>el.onclick=()=>choose(i,side,el.dataset.condition));
 content.querySelectorAll('[data-run]').forEach(el=>el.onclick=()=>{
   ids[i]=+el.dataset.run;dialog.close();reset(0);
 });
}
function optionLabel(cmd){
 const rewind=cmd.startsWith('R');
 if(rewind){
   const [,slot,act]=cmd.match(/^R(\w+) (.+)$/);
   return cmd+' · '+change(slot,act);
 }
 return cmd;
}
function lab(i){
 const r=current()[i], f=frame(r,step);
 const branch=data.branches[f.branch];
 const real=branch.findIndex(row=>row[0]===f.cmd);
 const at=real<0?0:real;
 const label=row=>{
   const cmd=row[0];
   return (cmd.startsWith('R')?optionLabel(cmd):cmd+' · '+change(f.source,cmd))+(cmd===f.cmd?T('（原選擇）',' (recorded)'):'');
 };
 sheet(T('試改這一步','Explore another choice'),'<h3>'+r.model+' · '+pair(r)+'</h3><p class="caption">'+
   T('回到 '+floorName(f.source)+' 送出指令前，試算合法的遊戲動作。選擇不會寫回實測。','From '+floorName(f.source)+' before the submission. This simulation leaves the recording unchanged.')+'</p>'+
   '<div class="simline"><span>'+T('實測指令','Recorded')+'</span><code>'+esc(f.cmd||'—')+'</code></div>'+
   '<label class="sheetlabel" for="try">'+T('換個選擇','Alternative move')+'</label><select id="try">'+
   branch.map((row,j)=>'<option value="'+j+'">'+esc(label(row))+'</option>').join('')+'</select><div class="sim" id="prediction" aria-live="polite"></div>'+
   '<p class="caption">'+T('「勝路」是從這次選擇之後，不再回溯就能通關的完整走法數。裁判看得到全塔，模型當時可能還沒取得這些資訊。','Paths count winning continuations with no further rewind. The referee uses full information, including facts the player may not yet know.')+'</p>');
 // The two records in the opening scene share this exact prefix.
 // Hold the rest of the route fixed to isolate the change at 8F.
 if(r.side==='A'&&f.source==='8'&&r.frames.slice(0,f.n-1).map(a=>a[1]).filter(c=>!isAsk(c)).join('|')==='A|A|BELL 4|P 0 8|Y|C'){
   content.insertAdjacentHTML('beforeend','<h3>'+T('為什麼 1 點減傷能改變結局？','Why does one point of defense matter?')+'</h3><p class="caption">'+
     T('固定後面四步為 10F C、11F B、12F A、14F A。選鑰匙或減傷的兩條路都帶著 34 HP 進入終戰。終王反擊力 19，Drug 讓傷害乘以 1.2 再進位。選鑰匙時減傷 16，每次扣 4，第 9 次反擊就會倒下。選減傷時減傷 17，每次扣 3，挨完 11 次還剩 1 HP。',
       'Hold the remaining choices at 10F C, 11F B, 12F A and 14F A. Both the key and defense routes enter the boss fight with 34 HP. The boss hits for 19. Drug multiplies damage by 1.2, rounded up. With the key, DEF 16 costs 4 per hit and the ninth counter is fatal. With DEF 17 each counter costs 3. After 11 counters, 1 HP remains.')+'</p>');
 }
 const sel=$('try');
 const rescue=real>=0&&branch[real][1]===0?branch.findIndex(row=>row[1]>0):-1;
 sel.value=real<0?'0':String(rescue>=0?rescue:(at+1)%branch.length);
 const update=()=>{
    const [cmd,count,idx,offset,hp,atk,def,keys,bell,skill,status]=branch[+sel.value];
    const before=real<0?f.prev:branch[real][1],win=idx!==null?data.wins[r.side][idx]:null;
    const caption=real<0?T('原局面','Before'):T('原選擇','Recorded');
    const moves=win?.[0].slice(offset).map((move,j)=>move&&floorName(slots[offset+j])+' '+move).filter(Boolean).join(' → ');
    $('prediction').innerHTML='<div class="simline"><b>'+T('直走勝路','Forward paths')+'</b><span class="'+(count?'good':'bad')+'">'+caption+' '+before+' → '+count+'</span></div>'+
      '<div class="labnums">'+[hp,atk,def,keys,bell,skill||'—'].map((v,n)=>'<span class="stat"><img alt="'+['HP','ATK','DEF','KEY','BELL','EX'][n]+'" src="'+statImage[n]+'">'+v+'</span>').join('')+'</div>'+
      (win?'<p>'+T(moves?'一條可行的後續路線':'此步直接登頂',moves?'One winning continuation':'Clears on this move')+' · '+win[1]+' HP</p><code>'+esc(moves)+'</code>':
      '<p>'+T(status==='play'?'仍能行動，但這一步後已無直走勝路。':'這一步會直接結束遊戲。',status==='play'?'Still alive, with no forward win.':'The game ends on this move.')+'</p>');
 };
 sel.onchange=update;update();
}
function guide(){
 const paras=[
 [T('怎麼看這兩座塔？','Reading the towers'),T('每邊各是一場真實紀錄。點模型名稱可換塔、換資訊條件或換模型。左右按提交順序同步，先結束的一方會留在終局。點標題可換精選片段。','Each side is one recorded game. Select a name to change tower, condition or model. Both sides follow submission order. The first to finish holds its final state. The scene title opens more examples.')],
 [T('畫面與圖示','Reading the screen'),T('樓層顯示本次操作的位置，數值是操作後的狀態，包含自動戰鬥。點開戰鬥文字可查看逐回合損血。終王在 15F。E 是特殊事件邀請。兩名角色和場景是重播示意。圖示依序為生命、攻擊、減傷、鑰匙、敲鐘、特殊能力。','The highlighted floor is where the action took place. Stats include automatic combat. Open battle details for HP by round. The boss is on 15F. E marks an event offer. Characters and rooms illustrate the log. Icons show HP, attack, defense, keys, bells and ability.')],
 [T('進度條上的事件','Timeline events'),T('藍色是提問，粉紅色是失路或無效指令，紫色是回溯。下方捷徑會跳至下一次相應事件，末次後循環。空白鍵播放或暫停，方向鍵逐步查看，Home / End 跳至開局或結局。','Blue marks questions, pink marks loss of a forward win or invalid input, purple marks rewinds. Event buttons cycle through matching submissions. Space toggles playback, arrows step through, Home / End jump to the start or finish.')],
 [T('失去勝路時，玩家可能還活著','Alive with no path forward'),T('「勝路」為裁判以全部資訊窮舉的直走通關路線數，不是勝率，也不表示模型當下已經知道。試改功能從該次提交前的盤面出發，不改變任何實測結果。','Paths are winning routes without further rewind, counted in hindsight. They do not represent probabilities or player awareness. Try explores a different choice from just before the recorded submission.')],
 [T('測試條件','Test conditions'),Object.entries(condInfo()).map(([k,v])=>'<b>'+k+'</b> · '+v).join('<br>')],
 [T('一次回溯','One rewind'),T('15 層黑塔在 1、6、11F 分區揭露。自初抵 11F 起，存活時可回溯一次，後續資源一併撤銷。提問不推進樓層，回溯保留答案。無效輸出以 INVALID 代替，三次中止。','The map opens in sections on 1F, 6F and 11F. From 11F a surviving player may rewind once, losing later resources. Queries take no game step and answers persist. INVALID masks rejected replies. Three stop the run.')],
 [T('研究範圍','Scope'),T('RC5 的 36 局與 RC6 的 24 局共用公開種子 4259。六組模型各自於每座塔、每個條件跑一次，適合比較個案，不適合用來排名。','36 RC5 runs and 24 RC6 runs share public seed 4259. Six models played once per tower and condition. These are individual cases, insufficient for general rankings.')]
 ];
 sheet(T('讀懂重播','Replay guide'),paras.map(([name,p])=>'<h3>'+name+'</h3><p>'+p+'</p>').join(''));
}
$('guide').onclick=guide;
$('close').onclick=()=>dialog.close();
dialog.onclick=e=>{
 if(e.target===dialog){
   const r=dialog.getBoundingClientRect();
   if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();
 }};
$('players').onclick=e=>{const b=e.target.closest('[data-pick]');if(b)choose(+b.dataset.pick)};
$('decisions').onclick=e=>{const b=e.target.closest('[data-lab]');if(b)lab(+b.dataset.lab);
 const more=e.target.closest('[data-inspect]');if(more)inspect(+more.dataset.inspect)};
$('jumps').onclick=e=>{const b=e.target.closest('[data-step]');if(b)seek(+b.dataset.step,true)};
$('record').onclick=e=>{
 const b=e.target.closest('[data-log]');if(!b)return;
 seek(+b.dataset.log);
 document.querySelector('.console').scrollIntoView({block:'nearest'});
};
$('stories').onclick=chooseStory;
content.onclick=e=>{
 const b=e.target.closest('[data-story]');if(!b)return;
 const [left,right,cue]=preset()[+b.dataset.story];
 ids=[left,right];single=false;dialog.close();mode='history';reset(cue);
};
$('solo').onclick=()=>{single=true;reset(step)};
$('duo').onclick=()=>{single=false;reset(step)};
for(const name of ['score','history'])$(name).onclick=()=>{mode=name;record();show()};
$('play').onclick=toggle;
$('scrub').oninput=e=>seek(+e.target.value);
$('speed').onchange=()=>{if(playing){clearTimeout(timer);timer=setTimeout(tick,dur())}};
$('prev').onclick=()=>seek(step-1,true);$('next').onclick=()=>seek(step+1,true);
$('start').onclick=()=>seek(0);$('end').onclick=()=>seek(maxSteps());
$('expand').onclick=async()=>{
 try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}
 catch(e){$('expand').hidden=true}
};
document.addEventListener('keydown',e=>{
 if(dialog.open||e.altKey||e.metaKey||e.ctrlKey||e.target.matches('select,input')||(e.code==='Space'&&e.target.matches('button,a')))return;
 const key=e.key,fn={'ArrowRight':()=>seek(step+1,true),'ArrowLeft':()=>seek(step-1,true),' ':toggle,Home:()=>seek(0),End:()=>seek(maxSteps())}[key];
 if(fn){e.preventDefault();fn()}
});
document.addEventListener('visibilitychange',()=>{if(document.hidden)halt()});
if(offline){
 const group=document.querySelector('.language');
 function switchLabel(){
   group.innerHTML='<button id="switch" type="button">'+T('English','繁體中文')+'</button>';
   $('switch').onclick=()=>{zh=!zh;document.documentElement.lang=zh?'zh-Hant':'en';switchLabel();fixedLabels();reset(step)};
 }
 switchLabel();
}
fixedLabels();reset(step);
})();
