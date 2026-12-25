(()=>{
'use strict';
const $=q=>document.querySelector(q), all=q=>[...document.querySelectorAll(q)];
const root=document.documentElement, isZh=()=>root.lang==='zh-CN', t=(a,b)=>isZh()?b:a;
const icon=(n)=>`<svg class="ic ${n}" viewBox="${n==='mark'?'0 0 34 24':'0 0 24 24'}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
const reduce=matchMedia('(prefers-reduced-motion: reduce)');
const pad=n=>String(n).padStart(2,'0'), smooth=()=>reduce.matches?'instant':'smooth';
const choose=()=>Math.floor(Math.random()*3);
let game='key',finishTimer;
const canvas=$('#celebrate'),ctx=canvas.getContext('2d');
let frame;
function stopConfetti(){ cancelAnimationFrame(frame); canvas.classList.remove('on'); }
function confetti(){
 stopConfetti();
 const w=innerWidth,h=innerHeight,d=Math.min(2,devicePixelRatio||1);
 canvas.width=w*d;canvas.height=h*d;ctx.setTransform(d,0,0,d,0,0);canvas.classList.add('on');
 const pieces=Array.from({length:Math.min(165,Math.ceil(w/6.1))},(_,i)=>{
  const side=i%2?1:-1,speed=.32+Math.random()*.75;
  return {x:side===1?-.02*w:1.02*w,y:h*(.65+Math.random()*.28),dx:side*w*(.12+Math.random()*.57),
   dy:-h*(.68+.92*speed),g:h*(1.42+Math.random()*.53),size:3+Math.random()*5,hue:((i*137)%360),
   spin:Math.random()*9+4,a:Math.random()*6,delay:Math.random()*.45};
 });
 const start=performance.now();
 function draw(now){
  let sec=(now-start)/1000;
  ctx.clearRect(0,0,w,h);
  for(const p of pieces){
   const s=reduce.matches ? .37 : sec-p.delay;
   if(s<0)continue;
   const x=p.x+p.dx*(1-Math.exp(-1.24*s))+.013*w*Math.sin(3*s+p.a),y=p.y+p.dy*s+p.g*s*s/2;
   if(y>h+50||y< -25)continue;
   ctx.save();ctx.translate(x,y);ctx.rotate(p.a+p.spin*s*.41);
   ctx.fillStyle=`hsl(${p.hue} 89% 70%)`;ctx.globalAlpha=Math.min(1,Math.max(0,reduce.matches?1-sec*1.2:3.1-sec));
   ctx.scale(1,.15+.9*Math.abs(Math.cos(p.spin*s)));ctx.fillRect(-p.size/2,-p.size,p.size,p.size*2.5);
   ctx.restore();
  }
  if(sec<(reduce.matches ? .9 : 3.1))frame=requestAnimationFrame(draw);else stopConfetti();
 }
 frame=requestAnimationFrame(draw);
}

const boxes=all('[data-box]'), board=$('.boxscape');
const numbers=[0,1,2];
const rotate=(a,dir)=>dir>0?[a[2],a[0],a[1]]:[a[1],a[2],a[0]];
function shuffled(items){
 const a=[...items];
 for(let i=a.length-1;i>0;i--){
  const j=Math.floor(Math.random()*(i+1));
  [a[i],a[j]]=[a[j],a[i]];
 }
 return a;
}
const roundLabel=(idx)=>t(`Round ${idx} of 3`,`第 ${idx} / 3 局`);
const action=(id,text,primary=true,svg='next')=>`<button type="button" class="${primary?'primary':'secondary'}" id="${id}">${svg==='mark'?icon(svg):''}${text}${svg&&svg!=='mark'?icon(svg):''}</button>`;
const toBots=()=>`<a href="#leak" class="primary">${t('Who remembers?','谁还记得？')}${icon('next')}</a>`;
let past=[],round=null,phase='waiting',pick=null,replays=0,bonus=false;
let seq=0,bonusTimer,animations=[],declined=false;
function makeRound(start){
 // Pick a box by its engraved ID, not by its eventual screen position.
 const key=choose(),dir=Math.random()<.5?1:-1;
 const a=rotate(start,dir), b=rotate(a,dir);
 const end=shuffled(numbers);
 if(end.every((v,i)=>v===start[i]||v===b[i]))[end[1],end[2]]=[end[2],end[1]];
 return {key,start,steps:[a,b,end],end,retried:false};
}
function points(){
 const hit=pick===round.key, count=past.filter(turn=>turn.hit).length;
 const score=bonus?2:count+Number(hit), done=past.length+Number(pick!==null);
 return {hit,score,won:score===2,lost:done-score>=2};
}
function onBoard(order){
 for(const id of order)board.append(boxes[id]);
}
function stopRound(){
 seq++;clearTimeout(bonusTimer);clearTimeout(finishTimer);stopConfetti();
 for(const a of animations)a.cancel();
 animations=[];
}
function paintBoxes(){
 if(!round)return;
 const {hit,score,won,lost}=points(), k=pad(round.key+1);
 const shown=phase==='shown',moving=phase==='shuffle'||phase==='rewind';
 const replay=action('rewind',t('Rewind','回档'),true,'mark');
 const again=action('newMatch',t('Play again','再玩一次'),false,'again');
 let title=t('Find the <em>key.</em>','找到钥匙'),desc='',buttons='';
 const number=past.length+1;
 const label=bonus?t('Rewind · Round 1','回档 · 第一局'):roundLabel(number);
 $('#tally').innerHTML=`<span>${label}</span><i></i><span>${bonus?t('2 points secured','已锁定 2 分'):t(`${score} / 2 points`,`${score} / 2 分`)}</span>`;
 if(shown){
  if(bonus){
   title=hit?t('You <em>remembered.</em>','你还记得。'):t(`Box <em>${k}.</em>`,`是 ${k} 号。`);
   desc=hit?t('For the agent, this was your first try.','对 AI 来说，你是第一次就选对了。'):t('You already won. Try the same moment again.','你已经赢了。要不要带着答案再来一次？');
   buttons=(hit?again:replay)+toBots();
  }else if(won){
   title=t('You <em>win.</em>','你赢了！');
   desc=declined?t('Two points secured.','两分已锁定。'):replays?t('You remember both timelines. Your agent remembers one.','你记得两条时间线。AI 只记得其中一条。'):t('Two points secured. Rewinding to round one…','两分已锁定。带你回到第一局…');
   buttons=(declined||replays)?again+toBots():action('skipEncore',t('Keep the win','留在这里'),false,'');
  }else if(hit){
   title=round.retried?t('How did you <em>know?</em>','你怎么知道的？'):t('One <em>point.</em>','拿到一分。');
   desc=round.retried?t('You’ve been here before. Your agent hasn’t.','你已经来过一次了。对 AI 来说，这是第一次。'):t('One more key to win.','再找到一把钥匙就赢了。');
   buttons=action('nextRound',t('Next round','下一局'));
  }else{
   title=t(`It was in <em>${k}.</em>`,`钥匙在 ${k} 号。`);
   desc=lost?t('Two misses. Rewind this round and change the result.','两局没猜中。回档再选一次，就能改写比分。'):t('Remember the number. Rewind to try this round again.','记住号码，回档重选。这一局不扣分。');
   buttons=replay+(lost?again:action('nextRound',t('Next round','下一局'),false));
  }
 }else if(phase==='rewind'){
  title=t('Rewinding…','正在回档…');
  desc=t('Same key. Same shuffle.','同一把钥匙，同一次洗牌。');
 }else if(bonus){
  title=t('Remember <em>round one?</em>','还记得第一局吗？');
  desc=t('A free replay. Where was the key?','这次不计分。第一局的钥匙藏在哪儿？');
  buttons=action('bonusEnd',t('Finish','结束彩蛋'),false,'');
 }else if(round.retried){
  desc=t('Same shuffle. Do you remember the number?','同一次洗牌。你还记得那个号码吗？');
 }else{
  desc=number===1?t('Pick a box. Win two out of three rounds.','三局两胜。盒子停下后，选一个打开。'):t('The key has been hidden again. Pick a box.','钥匙重新藏好了。选一个盒子。');
 }
 $('#btitle').innerHTML=title;$('#bdesc').textContent=desc;
 board.classList.toggle('reverse',phase==='rewind');
 board.classList.toggle('moving',moving);
 board.setAttribute('aria-busy',String(moving));
 boxes.forEach((b,i)=>{
  const revealed=shown&&(i===pick||i===round.key);
  b.className='box'+(revealed?' open '+(i===round.key?'winner':'lost'):shown?' dull':'');
  b.disabled=phase!=='ready';
  b.setAttribute('aria-label',t(`Open box ${i+1}`,`打开 ${i+1} 号盒子`)+(revealed?(i===round.key?t(', key found','，有钥匙'):t(', empty','，空盒')):''));
 });
 $('#baction').innerHTML=buttons;
}
function keyFocus(){
 if(game==='key'&&scrollY<innerHeight*.48)(phase==='ready'?board.querySelector('button') : $('#baction button'))?.focus({preventScroll:true});
}
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function shuffleRound(rewind=false,focus=false){
 stopRound();
 const token=seq;
 pick=null;
 if(rewind){
  phase='rewind';paintBoxes();
  if(!reduce.matches)await delay(490);
  if(token!==seq)return;
 }
 const {start,steps,end}=round;
 onBoard(start);phase='shuffle';paintBoxes();
 if(!reduce.matches&&!rewind)await Promise.all(all('.box .base,.box .lid').map(img=>img.decode().catch(()=>{})));
 if(token!==seq)return;
 if(!reduce.matches&&board.clientWidth&&board.animate){
  // Each exchange follows two arcs at different depths. The recorded route is replayed verbatim.
  const pitch=(board.clientWidth/boxes[0].offsetWidth-1)*50;
  const poses=start.map(id=>{
   let old=start.indexOf(id);
   const frames=[{transform:'translate(0%,0%) scale(1)',zIndex:1,offset:0}];
   steps.forEach((order,j)=>{
    const target=order.indexOf(id), delta=target-old;
    const depth=delta<0?1:delta>0?-1:0;
    for(let k=1;k<=12;k++){
     const f=k/12, arc=Math.sin(f*Math.PI),ease=(1-Math.cos(f*Math.PI))/2;
     const x=(old+delta*ease-start.indexOf(id))*pitch;
     frames.push({transform:`translate(${x}%,${arc*depth*17}%) scale(${1+arc*depth*.135})`,zIndex:2+depth,offset:(j+f)/steps.length});
    }
    old=target;
   });
   return frames;
  });
  animations=start.map((id,i)=>boxes[id].animate(poses[i],{duration:rewind?960:1520,delay:rewind?0:160,fill:'both'}));
  await Promise.all(animations.map(a=>a.finished.catch(()=>{})));
  if(token!==seq)return;
 }
 animations.forEach(a=>a.cancel());animations=[];
 onBoard(end);phase='ready';paintBoxes();
 if(focus)keyFocus();
}
function startMatch(focus=false){
 past=[];replays=0;bonus=false;declined=false;round=makeRound(numbers);
 shuffleRound(false,focus);
}
function encore(){
 if(game!=='key'||scrollY>=innerHeight*.5||document.hidden){declined=true;paintBoxes();return;}
 bonus=true;round=past[0].round;
 shuffleRound(true);
}
function chooseBox(i,focus=false){
 if(game!=='key'||phase!=='ready')return;
 pick=i;phase='shown';paintBoxes();
 const {hit,won}=points();
 if(hit&&won){
  finishTimer=setTimeout(()=>{if(game==='key'&&phase==='shown'&&scrollY<innerHeight*.5)confetti()},reduce.matches?0:460);
  if(!bonus&&!replays)bonusTimer=setTimeout(encore,3200);
 }
 if(focus)keyFocus();
}
boxes.forEach((b,i)=>b.onclick=e=>chooseBox(i,e.detail===0));
$('#baction').onclick=e=>{
 const b=e.target.closest('button'); if(!b)return;
 const focus=e.detail===0;
 if(b.id==='newMatch'){startMatch(focus);return}
 if(b.id==='bonusEnd'){
  stopRound();bonus=false;round=past.at(-1).next;pick=round.key;phase='shown';replays++;onBoard(round.end);paintBoxes();if(focus)keyFocus();return;
 }
 if(phase!=='shown')return;
 if(b.id==='skipEncore'){clearTimeout(bonusTimer);declined=true;paintBoxes();if(focus)keyFocus()}
 if(b.id==='rewind'){
  replays++;round.retried=true;shuffleRound(true,focus);
 }
 if(b.id==='nextRound'&&!points().won&&!points().lost){
  const next=makeRound(round.end);
  past.push({round,hit:points().hit,next});round=next;shuffleRound(false,focus);
 }
};

const secrets=[
 {pic:'key',name:['Key','钥匙'],hint:['It opens a lock','能打开门锁']},
 {pic:'boat',name:['Sailboat','帆船'],hint:['It sails with the wind','靠风在海上航行']},
 {pic:'crown',name:['Crown','王冠'],hint:['A king wears it','国王戴在头上']}
];
const scene=$('#leaks');
let secret=null,stage=-1,order=[],wrong=new Set(),found=false,wiping=false;
let wipeId;
const thing=(id)=>`<img src="assets/${secrets[id].pic}.png" alt="" draggable="false">`;
const nameOf=i=>t(...secrets[i].name);
const thought=(i)=>stage===2?t(...secrets[i].hint):nameOf(i);
function deck(){
 const old=order.indexOf(secret);
 order=shuffled(numbers);
 if(old>=0&&order[old]===secret){
  const neighbor=(old+1+Math.floor(Math.random()*2))%3;
  [order[neighbor],order[old]]=[order[old],order[neighbor]];
 }
 wrong.clear();found=false;
}
function resetSecret(){
 clearTimeout(wipeId);stopConfetti();
 stage=-1;secret=null;wrong.clear();found=false;wiping=false;order=[];paintCases();
}
function secretIntro(title,sub,meta=''){
 return `<div class="intro" aria-live="polite"><div class="tally">${meta}</div><h1 id="ltitle">${title}</h1><p>${sub}</p></div>`;
}
function paintCases(){
 if(secret===null){
  scene.innerHTML=secretIntro(t('Pick a <em>secret.</em>','选一个秘密'),t('Show the three robots one thing to remember.','点一样东西，给三个机器人看一眼。'))+
   `<div class="exhibits">`+numbers.map(i=>`<button data-secret="${i}"><span class="object">${thing(i)}</span><span>${nameOf(i)}</span></button>`).join('')+'</div>';
  return;
 }
 const shared=stage<0, noun=nameOf(secret);
 const title=shared?t('They all <em>remember.</em>','它们都记住了。'):found?t('Caught <em>you.</em>','抓到了！'):t('Who <em>remembers?</em>','谁还记得？');
 const subtitle=shared?t('Rewind to just before you showed them.','现在，回到你给它们看之前。'):found?[
  t(`A file kept the drawing. That’s a memory leak.`,`这就是记忆泄漏。聊天回档了，文件里还画着${noun}。`),
  t(`The picture disappeared. Its name survived in a note.`,`图片没了，笔记里却写着「${noun}」。`),
  t(`It never said “${noun.toLowerCase()}”. You knew what it meant.`,`它连「${noun}」都没说。可你还是认出来了。`)
 ][stage]:[
  t('Tap the robot still thinking of your secret.','回档了。点一下还记得你选了什么的机器人。'),
  t('Same secret. This time look for its name.','还是刚才那个秘密。这次，找它的名字。'),
  t('Now they can only describe it. Who gave it away?','这次它们只能描述，不能说名字。谁说漏嘴了？')
 ][stage];
 const progress=shared?'':t(`Clue ${stage+1} of 3`,`第 ${stage+1} / 3 关`);
 let body=secretIntro(title,subtitle,progress);
 const ids=shared?[secret,secret,secret]:order;
 body+=`<div class="bots${wiping?' wipe':''}${found?' solved':''}">`+ids.map((id,idx)=>{
  const label=thought(id),correct=found&&id===secret;
  const cls=wrong.has(idx)?'miss':correct?'caught':'';
  const aria=t(`Robot ${idx+1} thinks of: ${label}`,`${idx+1} 号机器人在想，${label}`);
  const inside=`<span class="thought ${stage===2?'hint':''}">${stage<1?thing(id):`<span>${label}</span>`}</span>
   <span class="robot"><img src="assets/bot.png" alt="" draggable="false"></span>`;
  return shared?`<div class="bot" role="img" aria-label="${aria}">${inside}</div>`:
   `<button class="bot ${cls}" data-bot="${idx}" aria-label="${aria}" ${wrong.has(idx)||found?'disabled':''}>${inside}</button>`;
 }).join('')+'</div>';
 let buttons='';
 if(shared)buttons=action('erase',t('Rewind','回档'),true,'mark');
 else if(found)buttons=stage===2?action('newSecret',t('Play again','再玩一次'),false,'again')+`<a class="primary" href="#essay">${t('Read the essay','读文章')}${icon('down')}</a>`:action('more',t('Next clue','下一关'));
 else if(wrong.size){
  const last=[...wrong].at(-1);
  buttons=`<span class="try-again" role="status">${t(`That’s the ${nameOf(order[last]).toLowerCase()}. Try another robot.`,`它想的是${nameOf(order[last])}，再选一个。`)}</span>`;
 }
 scene.innerHTML=body+`<div class="actions">${buttons}</div>`;
 if(wiping)$('#erase').disabled=true;
}
function focusBot(){
 if(game==='leak')scene.querySelector('button:not(:disabled)')?.focus({preventScroll:true});
}
scene.onclick=e=>{
 const b=e.target.closest('button');if(!b||b.disabled||wiping)return;
 const focus=e.detail===0;
 if(b.id==='newSecret'){resetSecret();if(focus)focusBot();return}
 if(b.hasAttribute('data-secret')){
  secret=Number(b.dataset.secret);paintCases();
 }else if(b.id==='erase'){
  wiping=true;$('.bots').classList.add('wipe');b.disabled=true;
  wipeId=setTimeout(()=>{
   wiping=false;stage=0;deck();paintCases();if(focus)focusBot();
  },reduce.matches?0:570);
  return;
 }else if(b.hasAttribute('data-bot')&&!found){
  const pos=Number(b.dataset.bot);
  if(order[pos]===secret)found=true;
  else wrong.add(pos);
  paintCases();
  if(found&&stage===2)confetti();
 }else if(b.id==='more'&&found&&stage<2){
  stage++;deck();paintCases();
 }
 if(focus)focusBot();
};
function controls(){
 $('#forward').href=game==='key'?'#leak':'#key';
 $('#forward').innerHTML=game==='key'?t('Who remembers?','谁还记得？')+icon('next'):icon('back')+t('Find the key','开盒子');
 $('#resetlabel').textContent=game==='key'?t('New match','重新开局'):t('Start over','重新选');
}
function reset(){if(game==='key')startMatch();else resetSecret()}
document.addEventListener('keydown',e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||e.repeat||scrollY>innerHeight*.45||!['1','2','3'].includes(e.key))return;
 const index=Number(e.key)-1;
 if(game==='key')chooseBox(index,true);
 else scene.querySelector(`[data-bot="${index}"],[data-secret="${index}"]`)?.click();
});

const small=matchMedia('(max-width:1000px)');
function changeGame(to){
 if(to!==game){stopConfetti();clearTimeout(finishTimer)}
 game=to;$('#boxes').hidden=game!=='key';$('#leaks').hidden=game!=='leak';controls();
 if(game==='key'&&!round)startMatch();
}
function selectPage(hash,instant=false){
 const name=hash.slice(1);
 if(name==='leak'||name==='key'||name===''){
  changeGame(name==='leak'?'leak':'key');
  window.scrollTo({top:0,behavior:instant?'instant':smooth()});
 }else if(name==='essay'||/^s[1-7]$/.test(name)){
  if(small.matches)$('aside details').open=false;
  document.getElementById(name).scrollIntoView({block:'start',behavior:instant?'instant':smooth()});
 }
 updateScroll();
}
function updateScroll(){
 const reading=$('#essay').getBoundingClientRect().top<innerHeight*.42;
 for(const a of all('#nav a')){if(a.hash==='#'+(reading?'essay':game))a.setAttribute('aria-current','true');else a.removeAttribute('aria-current')}
 const ratio=Math.min(1,Math.max(0,(scrollY-$('#essay').offsetTop+70)/Math.max(1,document.body.scrollHeight-$('#essay').offsetTop-innerHeight+70)));
 $('#readline').style.transform=`scaleX(${ratio})`;
 let active='';
 for(const s of all('.chapter'))if(s.getBoundingClientRect().top<=innerHeight*.32)active='#'+s.id;
 for(const a of all('aside nav a')){if(a.hash===active)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current')}
}
function setLang(lang){
 root.lang=lang;document.title=$('.cover-text h1 span[lang="'+lang+'"]').textContent+' — TimeSlip';
 $('#switch').href=isZh()?'index.html':'zh-CN.html';
 $('#switch').setAttribute('aria-label',t('切换为中文','Switch to English'));
 $('.stage').setAttribute('aria-label',t('TimeSlip simulations','TimeSlip 模拟游戏'));
 paintBoxes();paintCases();controls();
}
$('#switch').onclick=e=>{
 if(e.metaKey||e.ctrlKey||e.shiftKey)return;
 e.preventDefault();
 const candidates=all('.chapter,.sources,article,#essay').filter(el=>el.getBoundingClientRect().top<=innerHeight*.28&&el.getBoundingClientRect().bottom>innerHeight*.28);
 const ref=candidates.at(-1), frac=ref?(innerHeight*.28-ref.getBoundingClientRect().top)/ref.offsetHeight:0;
 const hash=location.hash;
 const atChapter=ref?.classList.contains('chapter')&&Math.abs(ref.getBoundingClientRect().top-$('#mast').offsetHeight-23)<4;
 try{history.replaceState(null,'',$('#switch').getAttribute('href')+hash)}catch{}
 setLang(isZh()?'en':'zh-CN');
 if(atChapter)ref.scrollIntoView({block:'start',behavior:'instant'});
 else if(ref){
  const delta=ref.getBoundingClientRect().top+frac*ref.offsetHeight-innerHeight*.28;
  window.scrollBy({top:delta,behavior:'instant'});
 }
 updateScroll();
};
$('#fresh').onclick=()=>{reset();window.scrollTo({top:0,behavior:smooth()})};
document.addEventListener('click',e=>{
 const a=e.target.closest('a[href^="#"]');if(!a||e.ctrlKey||e.metaKey||e.shiftKey)return;
 e.preventDefault();
 if(location.hash!==a.hash)history.pushState(null,'',a.hash);
 selectPage(a.hash);
});
if('scrollRestoration' in history)history.scrollRestoration='manual';
let pending=false;
window.addEventListener('scroll',()=>{if(!pending){pending=true;requestAnimationFrame(()=>{updateScroll();pending=false})}},{passive:true});
window.addEventListener('resize',updateScroll);
window.addEventListener('popstate',()=>{
 setLang(location.pathname.endsWith('zh-CN.html')?'zh-CN':'en');selectPage(location.hash,true)
});
small.addEventListener('change',()=>{$('aside details').open=!small.matches});
$('aside details').open=!small.matches;
setLang(root.lang);
if(location.hash!=='#leak')startMatch();
selectPage(location.hash,true);
})();
