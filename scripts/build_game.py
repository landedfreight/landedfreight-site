"""Build sort-and-seg/index.html: Sort & Seg, the freight word puzzle.

Usage: python3 scripts/build_game.py [SITE_DIR]
data/puzzle.json is the first puzzle: groups run easiest to hardest, "first" is the opening order. From WEEKLY on, a new
puzzle goes up each Monday. The coming ones are kept in the editor's private draft dashboard, never in this public repository:
the nightly refresh runs build_public.py, which copies each one into the home page (the "word-game" block) once it is due.
The game page reads that block and opens on the newest puzzle whose Monday has started, midnight Central. The earlier ones stay
playable from the numbers under the ship, and the last one stays up until another is due. Raise "rev" when words in a puzzle change, so that a game saved on a phone starts fresh.

The share button on the results never posts anything. It opens LinkedIn with the post written, in the way that works on each device:
its computer address on a computer, and the phone's own share menu, with the post and the score picture, on a phone. That opens the
LinkedIn app, already signed in; words without the picture did not work on a real iPhone (Dec 31, 2026). The smaller link under it is
for people without the app: LinkedIn's share-a-link address with the whole post in place of the link, which also worked on that iPhone.
It takes the big button's place if the phone can't share a picture. The post is always copied as well, to paste. Each result has a small
page (RESULTS, below) that gives LinkedIn a preview card with the score and sends people on to the puzzle that was played.
Those pages say nothing about any one puzzle, so a new puzzle needs no new page or picture.
"""
import datetime
import html as h
import json
import os
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trackers as bt  # noqa: E402

WEEKLY = datetime.datetime(2027, 1, 18, tzinfo=ZoneInfo("America/Chicago"))

# What a player's network sees on the card under a shared result: heading for LinkedIn. The pictures are og/sort-and-seg-<key>.png.
RESULTS = {
    "clean": "No mistakes on Sort & Seg, the freight word puzzle. Can you match it?",
    "1-mistake": "1 mistake on Sort & Seg, the freight word puzzle. Can you beat it?",
    "2-mistakes": "2 mistakes on Sort & Seg, the freight word puzzle. Can you beat it?",
    "3-mistakes": "3 mistakes on Sort & Seg, the freight word puzzle. Can you beat it?",
    "refused": "Sort & Seg, the freight word puzzle, won this one. Can you do better?",
}

CSS = r"""
:root{--sky:light-dark(#ffc9a6,#2a1b3d);--low:light-dark(#ffe9d2,#5a3350);--sun:light-dark(#fff4dc,#f6e3c5);--far:light-dark(#efa98c,#3d2549);--sea:light-dark(#0a4a54,#082630);--crest:light-dark(#2b7580,#17444f);--hull:light-dark(#1a1817,#0f0d0c);--rail:light-dark(#5c534e,#6b5f59);--keel:light-dark(#b8325a,#8f2646);--box:light-dark(#0d7680,#1c7f89)}
h1.t{margin-top:22px}.sns{margin:16px 0 0}
.past{margin:18px 0 0}.past h2{font-size:17px;font-weight:700;border:0;margin:0 0 8px;padding:0}
.past div{display:flex;flex-wrap:wrap;gap:8px}
.past button{min-width:64px;height:44px;padding:0 12px;border:2px solid var(--teal);border-radius:4px;background:#0000;color:var(--ink);font:700 15px "Libre Franklin",system-ui,sans-serif;cursor:pointer;touch-action:manipulation}
.past button[aria-current=true]{background:var(--teal);color:var(--bg)}
.past button:focus-visible{outline:3px solid var(--teal);outline-offset:2px}
@media(max-width:640px){.trk{display:none!important}.sns{margin-inline:-20px}h1.t{margin-top:14px}.dek{margin-top:2px!important}}
.sns .scene{position:relative;overflow:hidden;padding:22px 16px 0;background:linear-gradient(var(--sky),var(--low))}
.sns .sun,.sns .far,.sns .crane{position:absolute;pointer-events:none}
.sns .sun{width:150px;height:150px;top:14px;right:20px}
@media(max-width:640px){.sns .sun{top:-40px;right:-40px}}
.sns .crane{width:150px;height:143px;bottom:12px;display:none}
@media(min-width:860px){.sns .crane{display:block}}
.sns .far{left:0;bottom:0;width:100%;height:190px}
.sns .ship{position:relative;max-width:600px;margin:0 auto}
.sns .ship{transition:transform .7s ease-out}
.sns #board{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px;padding:0 6px}
.sns #board>*{height:clamp(62px,17vw,92px);border-radius:3px;font-family:"Barlow Condensed","Arial Narrow",sans-serif;
border:3px solid #0003;border-width:4px 3px;
background-image:repeating-linear-gradient(90deg,#00000014 0,#00000014 4px,#ffffff0d 4px,#ffffff0d 6px,#0000 6px,#0000 12px)}
.sns #board button{margin:0;padding:0 1px;background-color:var(--box);color:#fff;font-size:clamp(15px,4.2vw,27px);font-weight:700;line-height:1;white-space:nowrap;overflow:hidden;cursor:pointer;touch-action:manipulation;-webkit-user-select:none;user-select:none;-webkit-tap-highlight-color:transparent;transition:transform .12s,background-color .12s}
.sns #board button[aria-pressed=true]{background-color:#ffd447;color:#17202b;transform:translateY(-4px)}
.sns .won{grid-column:1/-1;display:flex;flex-direction:column;justify-content:center;text-align:center;padding:0 10px;line-height:1.15}
.sns .won b{font-size:clamp(20px,5.6vw,28px);font-weight:800}
.sns .won span{font-size:clamp(15px,4.3vw,21px);font-weight:600}
.sns .g0{background-color:#f3922b;color:#17202b}
.sns .g1{background-color:#2257a6;color:#fff}
.sns .g2{background-color:#bf2f1d;color:#fff}
.sns .g3{background-color:#fffdf7;color:#17202b}
.sns .new{animation:sns-load .45s ease-out}
@keyframes sns-load{from{transform:translateY(-22px);opacity:0}}
.sns .hull{position:relative;margin-top:5px;color:#fff}
.sns .hull>svg{position:absolute;left:0;width:100%}
.sns .side{top:0;height:calc(100% - 64px)}
.sns .keel{bottom:0;height:64px}
.sns .in{position:relative;padding:12px 26px 80px}
.sns #msg{min-height:26px;margin:0 0 8px;text-align:center;font-weight:700;font-size:17px}
.sns .left{display:flex;align-items:center;justify-content:center;gap:8px;margin-bottom:12px}
.sns .left svg{width:22px;height:22px;flex:none}
.sns .left .gone{opacity:.22}
.sns .row{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px}
.sns .row button{height:48px;padding:0 4px;border-radius:4px;border:2px solid #ffffff8c;background:#0000;color:#fff;font:700 15px "Libre Franklin",system-ui,sans-serif;cursor:pointer;touch-action:manipulation}
.sns .row button[aria-disabled=true]{opacity:.5}
.sns .row .go{background:#fff;border-color:#fff;color:#17202b}
.sns #end{text-align:center;padding-top:10px}
.sns #end h2{font-size:clamp(23px,6.2vw,28px);font-weight:800;letter-spacing:-.02em;border:0;margin:0;padding:0;color:#fff}
.sns #end p{margin:4px 0 10px}
.sns #squares{margin:0 0 14px;font:24px/1.2 "Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",system-ui,sans-serif;letter-spacing:2px;-webkit-user-select:text;user-select:text}
.sns #end .row{grid-template-columns:1fr 1fr}
.sns .share,.sns #tip{scroll-margin-bottom:18px}
.sns .share{display:block;margin:0 0 12px;padding:15px 12px 14px;border-radius:6px;background:#ffd447;color:#17202b;text-decoration:none;cursor:pointer;touch-action:manipulation;box-shadow:0 5px 0 #b98a00}
.sns .share b{display:block;font-size:clamp(21px,5.9vw,27px);font-weight:800;line-height:1.15;letter-spacing:-.02em;text-wrap:balance}
.sns .share span{display:block;margin-top:4px;font-size:15px;font-weight:600}
.sns .web{display:inline-block;padding:10px 4px;margin:0 0 4px;color:#fff;font-size:15px;font-weight:600;text-underline-offset:3px}
.sns .share:active{transform:translateY(4px);box-shadow:0 1px 0 #b98a00}
.sns .share:focus-visible{outline:3px solid #fff;outline-offset:3px}
.sns #tip{margin:14px 0;font-size:15px;line-height:1.45}.sns #tip:empty{display:none}.sns #tip a{display:inline-block;padding:6px 2px;color:#fff;font-weight:700;text-underline-offset:3px}
.sns .join{margin:14px 0 0!important;font-size:15px}
.sns .join a{display:inline-block;padding:10px 2px;font-weight:700;color:#fff;text-underline-offset:3px}
.sns [hidden]{display:none!important}
.sns button:focus-visible{outline:3px solid #fff;outline-offset:2px;box-shadow:0 0 0 7px #17202b}
.sns .sea{position:relative;height:64px;margin-top:-16px;background:var(--sea)}
.sns .sea svg{display:block;position:absolute;left:0;width:100%}
@media(hover:hover){.sns #board button:hover{filter:brightness(1.12)}
.sns .row button:hover{border-color:#fff;filter:brightness(1.1)}.sns .share:hover{background:#ffe07a}}
@media(prefers-reduced-motion:reduce){.sns *{transition:none!important;animation:none!important}}
"""

GAME = r"""
<div class="sns">
<div class="scene">
<svg class="sun" viewBox="0 0 190 190" aria-hidden="true"><circle cx="95" cy="95" r="95" fill="var(--sun)" opacity=".35"/><circle cx="95" cy="95" r="66" fill="var(--sun)"/></svg>
<svg class="far" viewBox="0 0 1600 190" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><path fill="var(--far)" d="M0 190V132Q120 92 250 128T520 118T800 134T1080 112T1360 130T1600 108V190Z"/></svg>
<svg class="crane" style="left:4px" viewBox="0 0 220 210" aria-hidden="true"><path fill="var(--far)" d="M78 210V62H0V52H78L104 8L130 52H220V62H130V210H120V130H88V210ZM88 120H120V62H88ZM92 52H117L104 28ZM30 62H34V92H46V104H18V92H30Z"/></svg>
<svg class="crane" style="right:4px" viewBox="0 0 220 210" aria-hidden="true"><path fill="var(--far)" d="M78 210V62H0V52H78L104 8L130 52H220V62H130V210H120V130H88V210ZM88 120H120V62H88ZM92 52H117L104 28ZM30 62H34V92H46V104H18V92H30Z"/></svg>
<div class="ship" id="ship">
<div id="board" role="group" aria-label="Containers"></div>
<div class="hull">
<svg class="side" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path fill="var(--hull)" d="M0 0H100L97.5 100H2Z"/><path fill="var(--rail)" d="M0 0H100V3H0Z"/></svg>
<svg class="keel" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path fill="var(--keel)" d="M2 0H97.5L93 100H5Z"/><path fill="#fff" opacity=".8" d="M2 0H97.5V5H2.2Z"/></svg>
<div class="in">
<p id="msg" role="status"></p>
<div id="play">
<div class="left" id="left"></div>
<div class="row"><button id="shuffle">Shuffle</button><button id="clear">Deselect</button><button id="submit" class="go">Submit</button></div>
</div>
<div id="end" hidden>
<h2 id="head" tabindex="-1"></h2><p id="sum"></p>
<div id="squares"></div>
<a class="share" id="share" target="_blank" rel="noopener"><b></b><span></span></a>
<a class="web" id="web" target="_blank" rel="noopener" hidden>No LinkedIn app? Use your browser</a>
<p id="tip" role="status"></p>
<div class="row"><button id="again">Play again</button><button id="copy">Copy result</button></div>
<p class="join">Free freight news every Monday. <a href="#signup">Subscribe</a></p>
</div>
</div>
</div>
</div>
</div>
<div class="sea" aria-hidden="true">
<svg style="top:-9px;height:10px"><defs><pattern id="w1" width="48" height="10" patternUnits="userSpaceOnUse"><path fill="var(--sea)" d="M0 10V6Q12 -3 24 4T48 6V10Z"/></pattern></defs><rect width="100%" height="10" fill="url(#w1)"/></svg>
<svg style="top:20px;height:46px"><defs><pattern id="w2" width="150" height="46" patternUnits="userSpaceOnUse"><path fill="none" stroke="var(--crest)" stroke-width="3" stroke-linecap="round" d="M10 8q10 -7 20 0t20 0M88 32q10 -7 20 0t20 0"/></pattern></defs><rect width="100%" height="46" fill="url(#w2)"/></svg>
</div>
</div>
"""

JS = r"""
{
const FIRST=__PUZZLE__,SHARE='__SHARE__',WEEKLY=__WEEKLY__;
const LINK='https://landedfreight.com/sort-and-seg/';
// The share button and the post, for a game with no mistakes, a win with some, and a loss. {m} is "one mistake", "2 mistakes" and so on.
const WORDS={
  button:['Dare LinkedIn to match it','Dare LinkedIn to beat it','Dare LinkedIn to do better'],
  post:['I sorted 16 freight terms into 4 hidden groups with zero mistakes. Work in freight? I dare you to match that.',
    'I sorted 16 freight terms into 4 hidden groups with {m}. Work in freight? I dare you to beat that.',
    '16 freight terms, 4 hidden groups, and this puzzle beat me. Work in freight? I dare you to do better.']};
const PHONE=/iPhone|iPod|iPad|Android/.test(navigator.userAgent);
const SQ=['🟧','🟦','🟥','⬜'],MAX=4;
const $=i=>document.getElementById(i);
let PUZZLE,KEY,groupOf;
const use=p=>{PUZZLE=p;KEY='sort-and-seg-'+p.no+'.'+p.rev;groupOf={};p.groups.forEach((g,i)=>g.words.forEach(w=>groupOf[w]=i))};
use(FIRST);
const fresh=()=>({order:[...PUZZLE.first],found:[],tries:[],sel:[]});
let S=fresh();

const missed=()=>S.tries.filter(t=>!hit(t)).length;
const hit=t=>t.every(w=>groupOf[w]===groupOf[t[0]]);
const over=()=>S.found.length===4||missed()>=MAX;
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}};
const mix=a=>{for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a};
const say=t=>{$('msg').textContent=t};

function valid(d){
  const known=a=>Array.isArray(a)&&a.every(w=>w in groupOf);
  return d&&known(d.order)&&known(d.sel)&&d.sel.length<=4&&Array.isArray(d.found)&&d.found.every(g=>g in SQ)
    &&d.order.length===16-4*d.found.length&&Array.isArray(d.tries)&&d.tries.every(t=>known(t)&&t.length===4);
}

function wonRow(g,isNew){
  const G=PUZZLE.groups[g],words=G.words.join(', ');
  return `<div class="won g${g}${isNew?' new':''}"><b>${G.name}</b><span>${words}</span></div>`;
}

function draw(newest=[]){
  const done=over(),rest=done?[0,1,2,3].filter(g=>!S.found.includes(g)):[];
  $('board').innerHTML=[...S.found,...rest].map(g=>wonRow(g,newest.includes(g)||rest.includes(g)&&newest.length)).join('')
    +(done?'':S.order.map(w=>`<button data-w="${w}" aria-pressed="${S.sel.includes(w)}">${w}</button>`).join(''));
  fit();state();past();
  $('play').hidden=done;$('end').hidden=!done;$('msg').hidden=done;
  if(done)finish();
}

function state(){
  const m=missed();
  $('ship').style.transform=`translateY(${m*9}px)`;
  document.querySelectorAll('#board button').forEach(b=>b.setAttribute('aria-pressed',S.sel.includes(b.dataset.w)));
  $('left').innerHTML='<span>Mistakes left: '+(MAX-m)+'</span>'+[0,1,2,3].map(i=>`<svg viewBox="0 0 22 22" aria-hidden="true"${i<MAX-m?'':' class="gone"'}><circle cx="11" cy="11" r="7.5" fill="none" stroke="#fff" stroke-width="6"/><circle cx="11" cy="11" r="7.5" fill="none" stroke="#f0522f" stroke-width="6" stroke-dasharray="5.89 5.89"/></svg>`).join('');
  $('submit').setAttribute('aria-disabled',S.sel.length!==4);
  $('clear').setAttribute('aria-disabled',!S.sel.length);
  if(S.found.length>1||m>2)fetchPic(result());
  if(m>2)fetchPic('refused');
  save();
}

// Shrinks a label only where a fallback font would overflow its container.
function fit(){
  document.querySelectorAll('#board button').forEach(b=>{b.style.fontSize='';let s=parseFloat(getComputedStyle(b).fontSize);
    while(b.scrollWidth>b.clientWidth&&s>10)b.style.fontSize=(s-=.5)+'px'});
}

const squares=()=>S.tries.map(t=>t.map(w=>SQ[groupOf[w]]).join('')).join('\n');

function finish(){
  const m=missed(),won=S.found.length===4;
  $('head').textContent=!won?'Refused at the dock':m===0?'Clean bill of lading':m===1?'Delivered, one exception':'Delivered with exceptions';
  $('sum').textContent=!won?'That was your fourth mistake. The answers are above.':'All four groups sorted with '+(m===0?'no mistakes':m===1?'one mistake':m+' mistakes')+'.';
  $('squares').innerHTML=squares().replaceAll('\n','<br>');
  $('copy').textContent='Copy result';
  dare();
}

function toggle(w){
  const i=S.sel.indexOf(w);
  if(i>=0)S.sel.splice(i,1);
  else if(S.sel.length<4)S.sel.push(w);
  else return say('Four is a full load. Drop one first.');
  say('');state();
}

function submit(){
  if(over())return;
  if(S.sel.length!==4)return say('Pick four containers first.');
  const t=S.order.filter(w=>S.sel.includes(w)),id=a=>[...a].sort().join();
  if(S.tries.some(x=>id(x)===id(t)))return say('You already tried those four.');
  S.tries.push(t);
  if(hit(t)){
    const g=groupOf[t[0]];
    S.found.push(g);S.order=S.order.filter(w=>!t.includes(w));S.sel=[];
    say('Loaded.');draw([g]);
  }else{
    const n=Math.max(...[0,1,2,3].map(g=>t.filter(w=>groupOf[w]===g).length));
    if(over()){S.sel=[];draw([9])}
    else{
      say(n===3?'One away!':'Not a group.');state();
      if(!matchMedia('(prefers-reduced-motion:reduce)').matches)document.querySelectorAll('#board [aria-pressed=true]').forEach(b=>
        b.animate?.([0,-5,5,-4,4,0].map(x=>({transform:`translate(${x}px,-4px)`})),380));
    }
  }
  if(over()){$('head').focus({preventScroll:true});$('share').scrollIntoView?.({block:'nearest',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'})}
}

// Copies at once, inside the tap, because the page may lose focus to LinkedIn right after.
async function put(text){
  const was=document.activeElement,a=document.createElement('textarea');a.value=text;a.readOnly=true;a.style.cssText='position:fixed;top:0;opacity:0;font-size:16px';
  document.body.append(a);a.select();a.setSelectionRange(0,text.length);
  let ok=false;try{ok=document.execCommand('copy')}catch(e){}
  a.remove();was?.focus?.({preventScroll:true});
  if(!ok)try{await navigator.clipboard.writeText(text);ok=true}catch(e){}
  return ok;
}

async function copy(){
  const m=missed(),won=S.found.length===4;
  const ok=await put(`Sort & Seg No. ${PUZZLE.no}\n${won?(m?m+(m===1?' mistake':' mistakes'):'No mistakes'):'Refused at the dock'}\n${squares()}`+(SHARE?'\n'+SHARE:''));
  $('copy').textContent=ok?'Copied':'Copy result';
  if(!ok)$('sum').textContent="Your browser wouldn't copy. Press and hold the squares to select them.";
}

const kind=()=>missed()>=MAX?2:missed()?1:0;
const result=()=>{const m=missed();return ['clean',m+(m===1?'-mistake':'-mistakes'),'refused'][kind()]};
const page=()=>LINK+result()+'/?no='+PUZZLE.no;
const post=(link=page())=>{const m=missed();return WORDS.post[kind()].replace('{m}',m===1?'one mistake':m+' mistakes')+`\n\nPlay Sort & Seg No. ${PUZZLE.no}: ${link}\n\n${squares()}`};
// Neither address is one LinkedIn documents for a written post, so the button also copies it.
const linkedin=()=>PHONE?'https://www.linkedin.com/sharing/share-offsite/?url='+encodeURIComponent(post()):'https://www.linkedin.com/feed/?shareActive=true&text='+encodeURIComponent(post());
// The score pictures, fetched before the game ends, because a phone opens its share menu only straight from a tap.
const PICS={};
function fetchPic(key){
  if(!PHONE||!navigator.canShare||key in PICS)return;
  PICS[key]=null;
  fetch('/og/sort-and-seg-'+key+'.png').then(r=>{if(!r.ok)throw 0;return r.blob()}).then(b=>{
    const f=new File([b],'sort-and-seg.png',{type:'image/png'});
    if(navigator.canShare({files:[f]})){PICS[key]=f;if(over())labels()}
  }).catch(()=>{delete PICS[key]});
}
function labels(){
  const menu=!!PICS[result()];
  $('share').querySelector('span').textContent=menu?'Your post is written. Pick LinkedIn in the menu, or tap More to find it.':PHONE?'Your post is written. If LinkedIn opens empty, just paste it in.':'Your post is already written';
  $('web').hidden=!menu;
}
function dare(){
  $('share').querySelector('b').textContent=WORDS.button[kind()];
  $('share').href=$('web').href=linkedin();
  $('tip').textContent='';
  fetchPic(result());labels();
}
async function tip(copied){
  $('tip').textContent=await copied?'If LinkedIn opens an empty post, paste. Yours is copied.':'';
  $('tip').scrollIntoView?.({block:'nearest'});
}
$('web').onclick=()=>{tip(put(post()))};
$('share').onclick=e=>{
  const text=post(),pic=PICS[result()],copied=put(text);
  if(!pic)return tip(copied);
  e.preventDefault();
  navigator.share({text,files:[pic]}).then(()=>tip(copied),x=>{
    if(x?.name==='AbortError')return tip(copied);
    PICS[result()]=null;labels();$('tip').textContent="Your phone's menu didn't open. Tap the button again to use your browser.";
  });
};

function start(d){
  if(!valid(d)){try{d=JSON.parse(localStorage.getItem(KEY))}catch(e){d=null}}
  S=valid(d)?d:fresh();
  say('');draw();
}

$('board').addEventListener('click',e=>{const b=e.target.closest('button');if(b)toggle(b.dataset.w)});
$('shuffle').onclick=()=>{mix(S.order);say('');draw()};
$('clear').onclick=()=>{S.sel=[];say('');state()};
$('submit').onclick=submit;
$('copy').onclick=copy;
$('again').onclick=()=>{S=fresh();mix(S.order);say('');draw()};
addEventListener('resize',fit);
document.fonts?.ready.then(fit);

// From WEEKLY on, the puzzles that are out come from the block that the nightly build puts in the home page.
const sound=p=>{try{const w=p.groups.flatMap(g=>g.words);return p.no>0&&p.groups.length===4&&new Set(w).size===16&&[...w].sort().join()===[...p.first].sort().join()}catch(e){return false}};
const read=t=>JSON.parse(t).filter(sound),LIST='sort-and-seg-list';
async function out(){
  try{
    const r=await Promise.race([fetch('/',{cache:'no-cache'}),new Promise((_,no)=>setTimeout(no,4000))]);
    const t=new DOMParser().parseFromString(await r.text(),'text/html').getElementById('word-game').textContent,l=read(t);
    try{localStorage.setItem(LIST,t)}catch(e){}
    return l;
  }catch(e){try{return read(localStorage.getItem(LIST))}catch(e){return[]}}
}
let ALL=[FIRST];
// The numbers under the ship: this week's puzzle first, then every earlier one. Hidden while there is only one.
function past(){
  $('past').hidden=ALL.length<2;
  $('past').querySelector('div').innerHTML=[...ALL].reverse().map(p=>{let d;try{d=JSON.parse(localStorage.getItem('sort-and-seg-'+p.no+'.'+p.rev))}catch(e){}
    const won=d?.found?.length===4;return `<button data-no="${p.no}" aria-current="${p===PUZZLE}"${won?` aria-label="No. ${p.no}, solved"`:''}>No. ${p.no}${won?' ✓':''}</button>`}).join('');
}
$('past').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;use(ALL.find(p=>p.no===+b.dataset.no));start();$('ship').scrollIntoView({block:'center'})});
async function boot(){
  if(Date.now()>=WEEKLY){
    $('play').style.visibility='hidden';$('board').innerHTML='<div style="background:var(--box)"></div>'.repeat(16);
    const l=(await out()).filter(p=>p.at<=Date.now()).sort((a,b)=>a.no-b.no);
    ALL=[FIRST,...l.filter(p=>p.no!==FIRST.no)];const asked=+(location.hash.match(/^#no-(\d+)$/)||[])[1];use(ALL.find(p=>p.no===asked)||ALL[ALL.length-1]);
    $('play').style.visibility='';
  }
  start();
}
// A tab left open for an hour or more looks for a new puzzle, unless a game is under way.
const opened=Date.now();
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&Date.now()>=WEEKLY&&Date.now()-opened>36e5&&(over()||!S.tries.length))location.reload()});
boot();/*PREVIEW*/
}
"""

SIGNUP = ('<div class="brief" id="signup"><p><b>Get the Landed Freight weekly.</b> Every Monday: the freight stories that mattered, the deals behind them, '
          'and what to watch next. Free.</p><div class="form">' + bt.FORM + "</div></div>")


def html(puzzle, share="landedfreight.com/sort-and-seg"):
    words = [w for g in puzzle["groups"] for w in g["words"]]
    assert len(set(words)) == 16 and sorted(words) == sorted(puzzle["first"]), "the opening order must hold the same 16 words"
    body = f"""
<h1 class="t">Sort &amp; Seg</h1>
<p class="dek">The freight word puzzle. Sixteen containers, four groups of four: tap the four that belong together.</p>
{GAME.strip()}
<nav class="past" id="past" aria-labelledby="past-h" hidden><h2 id="past-h">Every puzzle so far</h2><div></div></nav>
<noscript><p>The puzzle needs JavaScript to run.</p></noscript>
{SIGNUP}
"""
    page = bt.page("Sort & Seg", "sort-and-seg", "A freight word puzzle: sixteen trade terms, four hidden groups, four mistakes allowed.", body)
    page = page.replace("Libre+Franklin:wght@400;500;600;700;800&display", "Libre+Franklin:wght@400;500;600;700;800&family=Barlow+Condensed:wght@600;700;800&display", 1)
    page = page.replace("</style></head>", CSS + "</style></head>", 1)
    js = JS.replace("__PUZZLE__", json.dumps(puzzle).replace("</", "<\\/")).replace("__SHARE__", share).replace("__WEEKLY__", str(int(WEEKLY.timestamp() * 1000)))
    return page.replace("<script data-goatcounter", f"<script>{js}</script>\n<script data-goatcounter", 1)


def result_page(key, title):
    """A page that only LinkedIn and other preview readers stay on. People go straight to the puzzle in the link (?no=3)."""
    url, desc = f"https://landedfreight.com/sort-and-seg/{key}/", "Sixteen freight terms, four hidden groups, four mistakes allowed. Free to play."
    return f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>{h.escape(title)}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{h.escape(title)}"><meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}"><meta property="og:type" content="website"><meta property="og:site_name" content="Landed Freight">
<meta property="og:image" content="https://landedfreight.com/og/sort-and-seg-{key}.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{h.escape(title)}"><meta name="twitter:card" content="summary_large_image">
<script>var n=new URLSearchParams(location.search).get('no');location.replace('/sort-and-seg/?ref=shared-score'+(/^[0-9]+$/.test(n)?'#no-'+n:''))</script>
</head><body><p><a href="/sort-and-seg/">Play Sort &amp; Seg, the freight word puzzle</a></p></body></html>
"""


def build(site):
    page = html(json.load(open(os.path.join(site, "data", "puzzle.json"), encoding="utf-8")))
    os.makedirs(os.path.join(site, "sort-and-seg"), exist_ok=True)
    open(os.path.join(site, "sort-and-seg", "index.html"), "w", encoding="utf-8").write(page)
    for key, title in RESULTS.items():
        os.makedirs(os.path.join(site, "sort-and-seg", key), exist_ok=True)
        open(os.path.join(site, "sort-and-seg", key, "index.html"), "w", encoding="utf-8").write(result_page(key, title))
    print("built sort-and-seg/ and its result pages")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
