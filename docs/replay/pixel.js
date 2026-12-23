// Original procedural pixel scenery. One low-resolution world pixel is scaled
// to the available display, with no image, font, or network dependencies.
(() => {
'use strict';
const canvas = document.querySelector('#scene'), ctx = canvas.getContext('2d');
const {sin, cos, floor, round, max, min, abs, PI, sqrt} = Math;
const motion = matchMedia('(prefers-reduced-motion: reduce)');
let w, h, tw, roomH, solo, sky, cards = [], start = 0, raf, last = -1000, visible = true;
let c=ctx, seed=42;
function rng(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
const pick = arr=>arr[floor(rng()*arr.length)];
function rect(x,y,width,height,col){
  c.fillStyle=col; c.fillRect(round(x),round(y),round(width),round(height));
}
function dot(x,y,col){rect(x,y,1,1,col)}
function disk(x,y,r,col){
  for(let i=-r;i<=r;i++){const dx=round(sqrt(r*r-i*i)); rect(x-dx,y+i,dx*2+1,1,col)}
}
function glow(x,y,r,col){
  const g=c.createRadialGradient(x,y,0,x,y,r);
  g.addColorStop(0,col);g.addColorStop(1,'transparent');rect(x-r,y-r,r*2,r*2,g);
}
function grad(y,b,palette){
  const g=c.createLinearGradient(0,y,0,b);
  palette.forEach((color,i)=>g.addColorStop(i/(palette.length-1),color));return g;
}
const palette=[
 ['#173858','#1a798a','#29bda9','#74ffe0','#ecfff0'],
 ['#63254a','#b44940','#f48a40','#ffcf76','#ffffce']
];
function sprite(x,y,rows,colors,flip=false,size=1){
  const width=rows[0].length;
  for(let j=0;j<rows.length;j++) for(let i=0;i<rows[j].length;i++){
    const color=colors[rows[j][i]];
    if(color) rect(x+((flip?width-1-i:i)-floor(width/2))*size,y+(j-rows.length)*size,size,size,color);
  }
}
const icons={
 heart:['.rrr...rrr.','rlllr.rlllr','rlwwlllwhlr','rlwhhhhhlhr','rlhhhhhhshr','.rhhhhhsrr.','..rhhhsrr..','...rhsrr...','....rrr....','.....r.....'],
 sword:['........awww','.......awwsl','......awwsl.','.....awwsl..','....awwsl...','..gawwsl....','..ggwsl.....','...ggo......','..lbggo.....','.lb..go.....','gg..........','og..........'],
 shield:['.....w.....','..wwwwwww..','wwaaawssslw','waaaasssssw','waaaasssssl','laaaasssssl','laaaasssssl','.laaasslsl.','.laaasssl..','..laassl...','...lass....','....ll.....'],
 key:['......gggg.','.....gwwggg','.....gw..og','.....gg..og','.....oggggo','....gooogo.','...gg......','..ggoo.....','.gg.oo.....','ggoo.......','oo.o.......'],
 bell:['....ggg....','....ogo....','...owggo...','..owwgggo..','..owggggo..','..oggggoo..','..oggggoo..','.oggggggoo.','owwwwwggggo','ooooooooooo','....go.....'],
 ex:['.....p.....','....ppp....','...pwpvp...','..pwwvvvv..','.pwwppvuvv.','pppppvuuuup','.ppppvuuup.','..pppvuvp..','...ppvup...','....pvp....','.....p.....'],
 chest:['.bbbbbbbbbbb.','bggoooooooggb','bgokkkooooggb','bgbooooooobgb','bbbbgggggbbbb','gggggwgwggggg','bobbgokogbbob','bgobbgogbbogb','bgobbbbbbbogb','bbbbbbbbbbbbb'],
 gem:['...wwww....','..wlllhh...','.wlllhhhr..','.llhhrhrr..','..lhhhrr...','...hhrr....','....hr.....'],
 vial:['...gooo...','...wwll...','....ws....','...awss...','..awwvss..','.wvppppvs.','.wpwpppvs.','.wpvvvuus.','..svuuus..','...ssss...']
};
const ink={b:'#351c36',g:'#ffc751',o:'#b4642e',k:'#5e2943',w:'#fff6dc',a:'#b6e8ff',s:'#639ee3',l:'#8594bf',h:'#fa506a',r:'#b5214b',p:'#d59aff',v:'#9156ee',u:'#5d37a9'};
const heart={...ink,l:'#ff8b89',s:'#d72e55',w:'#ffded3'};
const hero=[
 '......12222.......','....12233322......','...123333212......','..12211..2........','..11...ogg........',
 '......odwwwab.....','.....bdwaaaslb....','.....bwaaaaassb...','....blaaaaddwwab..','....blaadwwwwwwb..',
 '....blssdbbbbbbb..','....bllldbb3bb3b..','....bbllbbbbbbbb..','.....bblaaaaalb...',
 '.....11333333b....','...b32322222b.....','..b22dwablllb.....','..b1dwwasbaasb....',
 '..11blssblsllb....','.11.bbbbgggbbb....','.1.blslbbooblb....','10.blalbbllblb....',
 '0.bbbllbb.bllb....','..bllslbb.blslb...','..bbbbbb..bbbbb...'
];
const sorcerer=[
 '.....gooo.........','....go..12........','....o....12.......','........1232......',
 '.......123321.....','......1222221.....','.....122223221....','....1222222221....','...ogggggggggo....',
 '..oowwogooogooo...','..11111111111111..','....b1bbbbbbbb....','....b1bb3bb3bb....','....b0bbbbbbbb....',
 '...b12aabbbaab....','...b1213ggo3b.....','..b1221oggolb.....','..b121b1oo1bbb....',
 '..b11b12221aalb...','.b11b122321bbb....','.b11b1223211b.....','b11b12223221b.....',
 'b1b1122232211b....','b0bgoooggggoob....','..bbbblbb.bbbb....'
];
function character(x,y,id,t,scale=1){
 const p=palette[id],col={...ink,b:'#0c0e24',d:'#cfedff',s:'#6875a5',l:'#414b7c',a:'#99bcde',...p};
 const bob=round(sin(t*2.9+id));
 rect(x-10*scale,y-1,21*scale,3,'#050923ae');
 if(!id){
   for(let i=0;i<14;i++){
     const yy=y+(-9+sin(i*.41-t*4)*1.4-i*.2)*scale;
     rect(x-(5+i)*scale,yy,scale,(4-i*.2)*scale,p[1]);rect(x-(5+i)*scale,yy,scale,scale,p[3]);
   }
   sprite(x,y+bob,hero,col,false,scale);
   sprite(x+11*scale,y-2*scale+bob,icons.sword,ink,false,scale);
 } else {
   sprite(x,y+bob,sorcerer,col,true,scale);
   rect(x-10*scale,y-14*scale,scale,14*scale,'#b67442');
   rect(x-12*scale,y-14*scale,5*scale,scale,'#ffbe61');
   const yy=y-(17+bob)*scale;
   glow(x-10*scale,yy,10*scale,'#ff852881');disk(x-10*scale,yy,2*scale,'#ff9a39');disk(x-10*scale,yy,scale,'#fff4b2');
 }
}
window.pixelIcon=(name)=>{
  const cv=document.createElement('canvas');cv.width=cv.height=14;c=cv.getContext('2d');
  sprite(7,13,icons[name],name==='heart'?heart:ink);
  c=ctx;return cv.toDataURL();
};
function pine(x,y,height,color){
  rect(x,y-height,1,height,color);
  for(let i=2;i<height-1;i++){
    const d=round((.14+.09*sin(i*1.1))*i+rng()*1.5);
    rect(x-d,y-height+i,2*d+1,1,color);
    if(rng()<.45)rect(x-d-1,y-height+i+1,2*d+3,1,color);
  }
}
function spire(x,y,base,r,color,light){
  rect(x-r,y,r*2+1,base-y,color);
  for(let i=0;i<r*3;i++)rect(x-floor(i/3),y-r*3+i,2*floor(i/3)+1,1,color);
  rect(x,y-r*3-4,1,7,color);
  rect(x+1,y-r*3-4,3,2,light);
  for(let i=y+3;i<base-1;i+=5)for(let j=x-r+2;j<x+r;j+=3)
    if(rng()<.53)rect(j,i,1,2,light);
}
function landscape(){
  seed=4234;sky=document.createElement('canvas');sky.width=w;sky.height=h;c=sky.getContext('2d');
  rect(0,0,w,h,grad(0,h,['#0d1338','#292354','#63447f','#bd638b','#fe9673','#593962','#101834']));
  const mx=round(w*(solo?.785:.5)),my=round(h*.277),mr=round(min(h*.121,w*(solo?.067:.054)));
  glow(mx,my,h*.53,'#fa7dad4a');glow(mx,my,mr*2.9,'#ffa05755');
  for(let i=0;i<w*.66;i++){
    const x=floor(rng()*w),y=floor(rng()*h*.62);
    dot(x,y,pick(['#ffd3ae','#9582c6','#c1d5fa','#b991b0','#6466a1']));
    if(rng()<.055){rect(x-1,y,3,1,'#f7dab9');rect(x,y-1,1,3,'#ffe6dd');dot(x,y,'white')}
  }
  // Rim light, scattered lunar marks and shallow strips of cloud.
  for(let j=3;j>0;j--)disk(mx,my,mr+2*j,'#ffcb7710');
  disk(mx,my,mr,'#ffcb86');disk(mx,my-1,mr-1,'#fff2bc');
  for(let i=0;i<23;i++){
    const a=rng()*PI*2, r=rng()*(mr-3);
    disk(mx+cos(a)*r,my+sin(a)*r,1+round(rng()),'#ffcd791e');
  }
  for(let i=0;i<58;i++){
    const x=rng()*w,y=h*(.12+rng()*.54),a=round(8+rng()*29);
    if(abs(mx-x)<mr+12&&y<my+mr*.66)continue;
    const cloud=pick(['#725d9c55','#ee90ab45','#fac3a636','#8c679e77']);
    for(let k=0;k<8;k++) rect(x+rng()*a*.72,y+floor(rng()*5),a*(.24+rng()*.46),1+floor(rng()*2),cloud);
    rect(x-4,y+6,a,1,'#ffb89952');
  }
  rect(mx-mr-9,my+mr*.66,mr+4,1,'#e89a98');
  rect(mx+mr*.32,my+mr*.76,mr+9,1,'#e89a98');
  for(let layer=0;layer<4;layer++){
    const rock=['#9d5884','#65447c','#363365','#1c214a'][layer];
    const light=['#e99090','#bc6d98','#795589','#383360'][layer];
    let previous=0;
    for(let x=0;x<w;x++){
      const wave=abs(sin(x*.029+layer*2))*.09+abs(cos(x*.057+layer*4))*.044+sin(x*.13+layer)*.024;
      const y=floor(h*(.47+layer*.121+wave)+rng()*2);
      rect(x,y,1,h-y,rock);
      if(previous<y)rect(x,y,1,1+rng()*5,light);
      if(layer>1 && rng()<.3)pine(x,y+5,4+rng()*10,rock);
      previous=y;
    }
    if(layer===0){
      const zy=round(h*.72),k=round(min(6,w*.011));
      for(let i=-4;i<=4;i++){
        const x=mx+i*k*1.8;
        spire(round(x),zy-round((i===0?.181:.067+rng()*.056)*h),zy+8,k-(i%2?2:0),'#4c3467','#ffab76');
      }
      for(let i=-12;i<=12;i++)rect(mx+i*2,zy-4+floor(rng()*5),2,12,'#4c3467');
    }
  }
  for(let i=0;i<w*.14;i++)pine(rng()*w,h+3,5+rng()*h*.18,'#101731');
  for(let i=0;i<9;i++){pine(i*6,h+3,h*(.18+rng()*.4),'#090e24');pine(w-i*5,h+5,h*(.12+rng()*.44),'#090e24')}
  c=ctx;
}
function stones(x,y,width,height,brick,colors){
  c.save(); c.beginPath(); c.rect(x,y,width,height);c.clip();
  for(let j=0;j<height;j+=5){
    let i= j%2?0:-floor(brick*.5);
    while(i<width){
      const sz=brick+floor(rng()*3)-1;
      rect(x+i,y+j,sz-1,4,pick(colors));
      if(rng()<.6)rect(x+i,y+j,sz-2,1,'#b7bffa13');
      if(rng()<.3)rect(x+i+2,y+j+2,2,1,'#00031933');
      i+=sz;
    }
  }
  c.restore();
}
function arch(x,b,r,ht,color){
  const y=b-ht+r;
  rect(x-r,y,r*2+1,ht-r,color);
  for(let dy=0;dy<=r;dy++){
    const l=round(sqrt(r*r-dy*dy));
    rect(x-l,y-dy,l*2+1,1,color);
  }
}
function banner(x,y,id,size){
  const p=palette[id];
  rect(x-size-2,y-1,size*2+5,2,'#bb734b');
  for(let i=-size;i<=size;i++){
    rect(x+i,y+1,1,20-abs(i),p[abs(i)===size?3:i%4?1:2]);
    if(abs(i)<4){dot(x+i,y+5+abs(i),'#ffdf94');dot(x+i,y+11-abs(i),'#ffdf94')}
  }
  rect(x,y+6,1,8,'#ffebaf');
}
function torch(x,y,t){
  const hot=sin(t*10+x);
  rect(x-1,y,3,8,'#24192a');rect(x-3,y,7,2,'#8d4d34');
  rect(x-2,y+2,5,1,'#d58140');
  glow(x,y-2,23+2*hot,'#ff7f235e');glow(x,y-3,10,'#ff7406a6');
  for(let i=0;i<8+hot;i++){
    const size=round(i<3?2:(9-i)*.36);
    rect(x+round(sin(t*7+i*.5+x))-size,y-1-i,size*2+1,1,i<4?'#ffef8a':i<6?'#ffa524':'#ff541a');
  }
  rect(x-1,y-4,2,4,'#fffdd0');
  for(let i=0;i<3;i++)dot(x+sin(t*4+x*i)*3,y-((t*12+i*6+x)%14)-4,'#ffbd54');
}
function room(x,y,fl,id,active,t){
  const p=palette[id],r=tw/2,edge=r-10,H=roomH;
  const b=y+H-8;
  seed=777*fl+11*id;
  rect(x-r,y,tw,H,'#0c1022');
  stones(x-r,y,tw,H,11,['#323555','#2c3053','#222947','#323451']);
  rect(x-edge,y,edge*2,H-6,'#0a0b1e');
  stones(x-edge+2,y+3,edge*2-4,H-13,10,['#1b203c','#171a35','#161932','#23203c']);
  rect(x-edge+2,y,edge*2-4,H-8,grad(y,b,['#05081cdc','#06082142','#090e2422']));
  const radius=min(14,round(edge*.275));
  arch(x,b,radius+3,43,'#0b1026');arch(x,b,radius+2,42,'#484063');arch(x,b,radius,40,'#1a1938');
  arch(x,b,radius-1,39,grad(b-40,b,['#24234c','#695081','#c17387']));
  for(let i=-1;i<=1;i++)rect(x+i*(radius-2)*.5,b-38+abs(i)*4,1,38-abs(i)*4,'#252241');
  rect(x-radius,b-26,radius*2,2,'#292448');
  rect(x-radius,b-13,radius*2,2,'#292448');
  for(const sign of [-1,1]){
    const cx=x+sign*(r-5);
    rect(cx-5,y+3,10,H-9,'#13152c');
    stones(cx-4,y+4,8,H-10,9,['#424464','#373957','#434463']);
    rect(cx-4,y+3,1,H-7,'#70668b');rect(cx+3,y+4,2,H-7,'#20233b');
    for(const j of [y+2,b-5]){
      rect(cx-7,j,14,5,'#181b38');rect(cx-6,j+1,12,3,'#50516e');rect(cx-6,j,12,1,'#756f90');
    }
    if(edge>51){
      const ax=x+sign*round(edge*.69);
      arch(ax,b-6,6,29,'#444060');arch(ax,b-6,5,28,'#100f25');
      arch(ax,b-7,4,26,grad(b-32,b-7,['#312744','#775070']));
      rect(ax,b-33,1,27,'#241b33');
    }
  }
  // Platforms, chipped edges and supporting blocks.
  rect(x-r-2,b,tw+4,9,'#090d21');
  stones(x-r-3,b+2,tw+6,5,10,['#464564','#3f4362','#38405c']);
  rect(x-r-4,b,tw+8,2,'#767899');rect(x-r-4,b+2,tw+8,1,'#222847');
  rect(x-r-3,b+6,tw+6,1,'#32344e');
  if(active){
    rect(x-edge,b,edge*2,1,p[3]);rect(x-edge,b+1,edge*2,1,p[1]);
    for(let i=0;i<4;i++)rect(x-edge+i*2,b-1-i,edge*2-i*4,1,p[2]+'1f');
    glow(x,b-14,29,p[2]+'4f');
    for(const sign of [-1,1]) {
      banner(x+sign*round(edge*.8),y+4,id,edge>48?6:4);
      torch(x+sign*round(edge*.58),b-15,t);
    }
    for(let i=0;i<9;i++){
      const dx=sin(i*48+t*.38)*edge*.86;
      dot(x+dx,b-((t*7+i*4)%31),p[3]);
    }
  }else{
    for(const sign of [-1,1]){
      if(edge>41)banner(x+sign*(edge-10),y+2,id,4);
      const ax=x+sign*round(edge*.59);
      rect(ax-1,b-7,2,7,'#984f2c');rect(ax,b-9,1,3,'#ffe47c');
      glow(ax,b-8,11,'#ff904c71');
    }
    if([3,6,9,13,15].includes(fl)){
      // Violet wraith on automatic combat floors.
      const q=fl===15?2:1;
      sprite(x,b-2,['.v........v.','.pv..vv..vp.','..vvvvvvvv..','.vuuuuuuuuv.','vuubbbbbbuuv','vubhhbbhhbuv','vubbbbbbbbuv','.vuuuuuuuuv.','vuvvvuuvvvuv','v.v.v..v.v.v'],ink,false,q);
    }else{
      const item=fl===4?'bell':[7,11,14].includes(fl)?'vial':'chest';
      sprite(x,b-1,icons[item],ink,false,fl===4?2:1);
    }
    rect(x-r-4,y,tw+8,H,'#090d298f');
  }
}
function roof(x,y,id,t){
 const r=tw/2,p=palette[id];
 rect(x-r,y-6,tw,8,'#282d4c');rect(x-r,y-6,tw,1,'#737291');
 for(let i=0;i<tw;i+=12){
   rect(x-r+i,y-12,7,7,'#343959');rect(x-r+i,y-12,7,1,'#9794ac');
 }
 rect(x-r-3,y-2,tw+6,2,'#555676');
 for(const sign of [-1,1]){
   const j=x+sign*(r-8);
   rect(j,y-36,1,30,'#ffbe6e');
   for(let i=1;i<15;i++)rect(j+i,y-35+sin(t*4-i/3),1,11-i*.5,p[i%3?2:1]);
 }
}
const numbers=['111101101101111','010110010010111','111001111100111','111001111001111','101101111001001','111100111001111','111100111101111','111001001001001','111101111101111','111101111001111','111100110100100'];
function numeral(x,y,n,col,z=1){
 const str=n+'F';
 let left=round(x-(str.length*4-1)*z/2);
 for(const letter of str){
   const glyph=numbers[letter==='F'?10:+letter];
   for(let k=0;k<15;k++) if(glyph[k]==='1')rect(left+k%3*z,y+floor(k/3)*z,z,z,col);
   left+=4*z;
 }
}
function draw(time){
 const t=motion.matches?1:time/1000;
 const elapsed=motion.matches?100000:time-start;
 c=ctx;c.drawImage(sky,0,0);
 for(let j=0;j<w*.068;j++){
   const x=(j*717+8)%w,y=(j*183+11)%floor(h*.6);
   if(sin(j*20+t*1.75)>.6){dot(x,y,'#fff6b8');if(sin(j*20+t*1.75)>.91)rect(x-1,y,3,1,'#ffffffa0')}
 }
 const focus=round((h-roomH)/2);
 for(let id=0;id<cards.length;id++){
   const {at,old,event,item,duration}=cards[id], x=round(w*(solo?.5:id?.75:.25)),p=palette[id];
   const q=min(1,max(0,elapsed/duration)),travel=q*q*(3-2*q);
   const pos=at+(old-at)*(1-travel);
   const half=tw/2;
   for(let f=max(1,floor(pos)-2);f<=min(15,Math.ceil(pos)+2);f++){
     const y=focus+round((pos-f)*roomH),active=round(pos)===f;
     room(x,y,f,id,active,t);
     if(f===15)roof(x,y,id,t);
     if(f===1){
       rect(x-half,y+roomH,tw,h,'#0f1429');
       stones(x-half,y+roomH,tw,h-y-roomH,13,['#242844','#292940']);
       rect(x-half,y+roomH,tw,h-y-roomH,'#080e2599');
     }
     const compact=half<58, labelX=x+(id===0?-1:1)*(half+(compact?-4:1));
     if(active){
       const z=w<350?1:2,len=z*13+6;
       rect(labelX-len/2,y+19,len,7+5*z,p[4]);rect(labelX-len/2+1,y+20,len-2,5+5*z,p[3]);
       numeral(labelX,y+23,f,'#131229',z);
     }else{numeral(labelX,y+22,f,'#9c99be')}
   }
   const b=focus+roomH-8;
   const dying=event==='dead',rewind=event==='rewind';
   const scale=1;
   if(dying){
      rect(x-11,b,22,1,'#110d25');
      sprite(x,b,['.aaaaaaa.','aasssssaa','asbbbbbsa','assaaaaaaaa','asasassa.','aaaaaaaaa','assssassa','assssassa'],ink);
      glow(x,b-10,25,'#eb4d5266');
   }else{
     const bounce=q<1?round(sin(q*PI)*7):0;
     character(x,b-bounce,id,t,scale);
     if(item&&q>.68){
       const yy=b-28+round(sin(t*3))+round((1-q)*11);
       glow(x,yy-5,13,item==='ex'?'#b366ffb0':'#fcca6666');
       sprite(x,yy,icons[item],item==='heart'?heart:ink);
     }
     if(event==='win')sprite(x,b-27+round(sin(t*3)),['g...g...g','gg.ggg.gg','gwggwggwg','.ggggggg.','.oogoogo.'],ink);
     if(event==='ask')sprite(x,b-28+round(sin(t*3)),['.www.','ww.ww','...ww','..ww.','..w..','.....','..g..'],ink);
   }
   if(rewind&&elapsed<duration+420){
     for(let i=0;i<29;i++){
       const a=(i/29)*PI*2+t*4;
       rect(x+cos(a)*23,b-14+sin(a)*18,2,2,i%2?'#ffe6b2':'#dd89fc');
     }
   }
 }
 // Vignette leaves the active chambers bright.
 rect(0,0,w,13,grad(0,13,['#070b2077','#070b2000']));
 rect(0,h-24,w,24,grad(h-24,h,['#080a1b00','#080c23aa']));
}
function tick(time){
 if(!visible||motion.matches)return;
 if(time-last>45){last=time;draw(time)}
 raf=requestAnimationFrame(tick);
}
function animate(){
 cancelAnimationFrame(raf);
 draw(performance.now());
 if(visible&&!motion.matches)raf=requestAnimationFrame(tick);
}
function resize(){
 const width=canvas.clientWidth,height=canvas.clientHeight;
 if(!width||!height) return;
 h=152;w=Math.max(solo?196:236,round(h*width/height));
 canvas.width=w;canvas.height=h;
 roomH=58;tw=2*round(min(86,w*(solo?.244:.205)));
 landscape();animate();
}
window.drawTowers=(figures,duration=520)=>{
 const old=cards;
 cards=figures.map(({at,event,item,n},i)=>({
   at,event,item,n,duration:old[i]?.n===n?1:duration||1,
   old:duration&&old[i]?old[i].at:at
 }));
 start=performance.now()-(duration?0:10000);
 if(!sky||solo!==(cards.length===1)){solo=cards.length===1;resize()}else animate();
};
new ResizeObserver(resize).observe(canvas);
new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;if(sky)animate()}).observe(canvas);
motion.addEventListener('change',()=>{if(sky)animate()});
})();
