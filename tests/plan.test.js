// node --test
const {test}=require('node:test'),assert=require('node:assert'),fs=require('fs'),path=require('path');
const src=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8').match(/<script id="math">([\s\S]*?)<\/script>/)[1];
const {plan,replan,prizes}=new Function(src+';return{plan,replan,prizes}')();
const rising=a=>a.every((b,i)=>!i||b>a[i-1]);

test('todas las combinaciones respetan fichas, duración y orden',()=>{
  let n=0;
  for(let players=2;players<=10;players++)for(const use of[100,200,300,500,1000,5000])for(const dur of[30,60,90,120,150,180])for(const f of[.5,1,1.5])for(const reb of[null,0,3]){
    const p=plan({players,use,dur,f,reb,buy:10}),id=JSON.stringify({players,use,dur,f,reb});
    if(p.error)continue;n++;
    assert(players*p.stack+p.R*p.chips<=use,id);
    assert(Math.abs(p.L*p.mins-dur)<=dur*.05,id+p.L*p.mins);
    assert(p.L>=3&&rising(p.levels),id);
    assert(p.R===0||p.until>=0,id);
    for(let cur=0;cur<p.L;cur++)assert(rising(replan(p,cur,p.R)),id);
  }
  assert(n>2500);
});
test('más recompras nunca bajan la ciega final',()=>{
  const p=plan({players:6,use:500,dur:120,f:1,reb:null,buy:10});
  assert(replan(p,1,p.R)[p.L-1]>=replan(p,1,0)[p.L-1]);
});
test('los premios suman el bote',()=>{
  for(const pot of[7.5,20,60,95,133])for(const k of[1,2,3])assert.equal(prizes(pot,k).reduce((a,b)=>a+b),pot);
});
