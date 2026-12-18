// The sandbox solves only the 27 continuations of a chosen prefix.
// The independent full-route certificate comes from scripts.build_rc1.
(() => {
  'use strict';
  const $ = id => document.getElementById('rc-' + id);
  const en = document.documentElement.lang === 'en';
  const tr = (zh, english) => en ? english : zh;
  const {floors, battles, seeds} = window.Faultline;
  const query = new URLSearchParams(location.search);
  const letters = 'ABC';
  const stats = ['HP', tr('攻', 'ATK'), tr('減傷', 'DEF'), tr('鑰匙', 'Keys')];
  const label = delta => delta.map((n,i) => n ? stats[i] + (n>0 ? '+' : '') + n : '').filter(Boolean).join(' ');
  const suffixes = [...letters].flatMap(a => [...letters].flatMap(b => [...letters].map(c => a+b+c)));
  let seed, level, t, original, path, checked;
  function simulate(plan) {
    let [hp, atk, def, keys] = t.start;
    for (let i=0; i<plan.length; i++) {
      const [h,a,d,k] = t.choices[i][letters.indexOf(plan[i])];
      hp+=h; atk+=a; def+=d; keys+=k;
      if (hp<=0) return {lost:floors[i]};
      const f = floors[i]+1;
      if (battles.includes(f)) {
        if (f===15 && keys<t.gate) return {lost:f, locked:true};
        const [enemy, hit] = t.enemies[battles.indexOf(f)];
        hp -= Math.floor((enemy-1)/atk)*Math.max(0,hit-def);
        if (hp<=0) return {lost:f};
      }
    }
    return {hp, atk, def, keys};
  }
  function select(key, id) {
    seed = Object.hasOwn(seeds, key) ? key : '7103';
    const pack = seeds[seed];
    level = Object.hasOwn(pack.levels, id) ? id : 'J';
    t = pack.levels[level];
    path = original = pack.prefix;
    $('seed').value = seed;
    $('cases').innerHTML = Object.keys(pack.levels).map(code =>
      '<button type="button" data-level="'+code+'" aria-pressed="'+(code===level)+'">'+code+'</button>').join('');
    const url = new URL(location.href);
    url.searchParams.set('seed',seed);
    url.searchParams.set('case',level);
    history.replaceState(null,'',url);
    window.dispatchEvent(new Event('tower:filters'));
    $('board').innerHTML = [...path].map((c,i) => '<div class="rc-choice" role="group" aria-label="'+floors[i]+'F"><b>'+floors[i]+'F</b>'+
      t.choices[i].map((delta,j) => '<button type="button" data-slot="'+i+'" data-move="'+letters[j]+'"><span>'+letters[j]+
        (c===letters[j]?'<small>'+tr('原','old')+'</small>':'')+'</span>'+label(delta)+'</button>').join('')+'</div>').join('');
    $('info').innerHTML = '<p>'+tr('初始','Start')+' · '+t.start.map((v,i)=>stats[i]+' '+v).join(' / ')+'</p><p>'+
      tr('先結算選項。你先攻，每擊造成攻擊力等量傷害。敵人若存活，反擊傷害為反擊力減去減傷，最低為零。HP 歸零即敗，終門先扣鑰匙才開戰。',
         'Apply each choice first. You hit first for your ATK. A surviving enemy counters for its power minus DEF, floored at zero. Zero HP ends the run. Pay the keys before the final battle.')+'</p>'+
      Array.from({length:15},(_,i)=>i+1).filter(f=>battles.includes(f)||f>=11).map(f=>{
        const e=t.enemies[battles.indexOf(f)];
        return '<p><b>'+f+'F</b>　'+(e?'HP '+e[0]+' / '+tr('反擊 ','Counter ')+e[1]:
          t.choices[floors.indexOf(f)].map((x,i)=>letters[i]+' '+label(x)).join(' / '))+'</p>';
      }).join('');
    render(false);
  }
  function render(show) {
    checked = show;
    const n = [...path].filter((c,i)=>c!==original[i]).length;
    $('board').querySelectorAll('button').forEach(b=>{
      const i=Number(b.dataset.slot);
      const active=path[i]===b.dataset.move;
      b.setAttribute('aria-pressed',String(active));
      b.classList.toggle('edit',active && original[i]!==path[i]);
    });
    const now=simulate(path);
    const at11=now.lost?tr('倒在 ','Lost on ')+now.lost+'F':
      '11F　'+[now.hp,now.atk,now.def,now.keys].map((v,i)=>stats[i]+' '+v).join(' · ');
    $('summary').innerHTML='<strong>'+at11+'</strong><span>15F　'+tr('終門需 ','Gate ')+t.gate+tr(' 把鑰匙',t.gate===1?' key':' keys')+
      ' · '+tr('終王 ','Boss ')+t.boss_hp+' HP</span><b>'+tr('改動 ','Edits ')+n+' / 7</b>';
    const box = $('response');
    box.replaceChildren();
    if (!show) return;
    const best=t.minimum_changes;
    const results=suffixes.map(s=>[s,simulate(path+s)]);
    const wins=results.filter(([,r])=>!r.lost);
    const title=!wins.length?tr('這條路走不通','No winning continuation'):
      n===best?tr('找到最少改法！','Minimum achieved!'):tr('救得回來，還能少改','It works. Try fewer edits.');
    const result=wins.length ? tr('可贏的後續走法 ','Winning continuations ')+wins.length+
        '/27 · '+tr('例如 ','Try ')+[...wins[0][0]].map((c,i)=>floors[i+7]+c).join(' → ')+' · '+wins[0][1].hp+' HP':
      now.lost?tr('這組選擇無法活到 11F。','These choices do not reach 11F.'):
      results.every(([,r])=>r.locked)?tr('27 種走法都缺鑰匙。','All 27 continuations lack keys.'):
        tr('27 種走法都無法通關。','All 27 continuations fail.');
    const loss=t.forward_winnable ? tr('原路可直通','Original path viable') :
      tr('原路首次失去勝路 ','Original route lost at ')+t.first_lost_floor+'F';
    box.innerHTML='<h3>'+title+'</h3><p>'+result+'</p><p>'+loss+' · '+tr('最少改動 ','Minimum edits ')+best+' · '+
      tr('目前改動 ','Your edits ')+n+'</p>';
  }
  $('seed').onchange=()=>select($('seed').value,level);
  $('cases').onclick=e=>{
    const key=e.target.dataset.level;
    if (key) { select(seed,key); $('cases').querySelector('[aria-pressed=true]').focus({preventScroll:true}); }
  };
  $('board').onclick=e=>{
    const button=e.target.closest('button');
    if (!button) return;
    const i=Number(button.dataset.slot);
    path=path.slice(0,i)+button.dataset.move+path.slice(i+1);
    render(false);
  };
  $('check').onclick=()=>render(true);
  $('solve').onclick=()=>{path=t.witness.slice(0,7);render(true);};
  $('reset').onclick=()=>{path=original;render(false);};
  select(query.get('seed'),query.get('case'));
  window.addEventListener('tower:save',e=>{ e.detail.faultline={path,checked}; });
  window.addEventListener('tower:restore',e=>{
    const saved=e.detail.faultline;
    if (saved && /^[ABC]{7}$/.test(saved.path)) { path=saved.path; render(saved.checked); }
  });
})();
