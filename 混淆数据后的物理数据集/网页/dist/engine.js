(function(root){
'use strict';
const METHODS=[
{id:'parameters',name:'参数扰动',desc:'修改数值或比例，保留题目结构',icon:'01'},
{id:'conditions',name:'条件扰动',desc:'改变初态、理想模型或约束',icon:'02'},
{id:'information',name:'信息扰动',desc:'删去或弱化一个已给条件',icon:'03'},
{id:'target',name:'目标扰动',desc:'更换物理量、对象或定义',icon:'04'},
{id:'process',name:'过程扰动',desc:'改变操作顺序或测量阶段',icon:'05'},
{id:'logic',name:'逻辑扰动',desc:'切换判断要求或物理类别',icon:'06'}];
function rng(seed){let a=2166136261;for(const c of String(seed))a=Math.imul(a^c.charCodeAt(0),16777619);return()=>{a+=0x6D2B79F5;let t=a;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61);return((t^t>>>14)>>>0)/4294967296;};}
function shuffle(items,random){let a=[...items];for(let i=a.length-1;i>0;i--){const j=Math.floor(random()*(i+1));[a[i],a[j]]=[a[j],a[i]];}return a;}
const clone=x=>JSON.parse(JSON.stringify(x));
function replace(q,oldText,newText,method,description){
 if(!q.stem.includes(oldText)||!q.html.stem.includes(oldText))return null;
 const c={stem:q.stem.split(oldText).join(newText),options:clone(q.options),html:clone(q.html),method,description,expected:null,validOptions:null,abnormal:null,validation:'pending',evidence:'规则生成的候选题；需重新求解并检查全部选项。',oldText,newText};
 c.html.stem=c.html.stem.split(oldText).join(newText);return c;
}
function candidates(q,enabled){let out=[];
 if(q.prepared&&enabled.includes(q.prepared.method))out.push({...clone(q.prepared),precomputed:true});
 for(const v of q.variants||[])if(v.abnormal&&enabled.includes(v.method))out.push({...clone(v),description:v.description+' · 复算样本'});
 const push=v=>{if(v)out.push(v);};
 if(enabled.includes('logic')){
  for(const [a,b] of [['正确的是','错误的是'],['错误的是','正确的是'],['正确的有','错误的有'],['属于矢量','属于标量'],['属于标量','属于矢量']]){
   const v=replace(q,a,b,'logic',a+' → '+b);
   if(v&&/^(正确的是|错误的是)$/.test(a)&&q.answer?.length===1){v.expected='多个正确选项';v.validOptions=['A','B','C','D'].filter(k=>!q.answer.includes(k));v.validation='source_inferred';v.evidence='按来源单选答案取补集，仅为来源推定；须独立核验原题与四个选项。';}
   push(v);
  }
 }
 if(enabled.includes('parameters')){
  const ms=[...q.stem.matchAll(/\d+(?:\.\d+)?/g)];
  for(const m of ms){let old=m[0],n=Number(old);let pre=q.stem.slice(Math.max(0,m.index-5),m.index),after=q.stem.slice(m.index+old.length);
   if(n<=0||n>=1900||/第$/.test(pre)||/\^\($/.test(pre)||/^[年月日]/.test(after)||!/^\s*(?:km|cm|mm|m|s|h|kW|W|kV|V|A|Ω|N|kg|g|L|Pa|T|Hz|℃|K|匝|吨|个大气压|倍|%)/.test(after)||/(公式|图片)$/.test(pre)||/^[）)]?年/.test(after)||ms.filter(x=>x[0]===old).length!==1)continue;
   let next=String(Number((n*1.5).toPrecision(6)));let html=q.html.stem;let count=0;
   // 只替换可见文本或完整mn节点，绝不修改属性、图片地址或公式索引。
   let updated=html.replace(/(<[^>]+>)|([^<]+)/g,(all,tag,txt)=>{if(tag)return tag;return txt.replace(new RegExp('(^|[^\\d.])'+old.replace('.','\\.')+'(?![\\d.])','g'),(s,p)=>{count++;return p+next;});});
   if(count!==1)continue;
   const c={stem:q.stem.slice(0,m.index)+next+q.stem.slice(m.index+old.length),options:clone(q.options),html:{...clone(q.html),stem:updated},method:'parameters',description:old+' → '+next,oldText:old,newText:next,expected:null,validOptions:null,validation:'pending',evidence:'修改一个数值；是否改变正确答案尚未求解。含图题须额外核对图中文字。'};push(c);break;
  }
 }
 if(enabled.includes('conditions'))for(const [a,b] of [['由静止开始','以非零初速度开始'],['不计空气阻力','空气阻力不可忽略，其大小尚未给定'],['忽略空气阻力','空气阻力不可忽略，其大小尚未给定'],['理想变压器','绕组电阻不可忽略的变压器'],['光滑水平面','粗糙水平面，摩擦因数未给定'],['温度不变','热力学温度升高至初始的1.2倍'],['不考虑气体温度的变化','气体最终热力学温度为初始的1.2倍']])push(replace(q,a,b,'conditions',a+' → '+b));
 if(enabled.includes('information')){
  for(const [a,b] of [['由静止开始','以未给定的初速度开始'],['不计空气阻力','空气阻力情况未说明'],['电阻恒定不变','电阻变化规律未给定'],['所受阻力不变','所受阻力的变化规律未给定']])push(replace(q,a,b,'information','弱化条件：'+a));
  for(const m of q.stem.matchAll(/(质量|距离|电压|电流|电阻|电容|角度|温度|长度|高度|半径|速度|速率|频率|周期|摩擦因数|重力加速度|功率|密度|压强)(?:约为|大于|小于|等于|为|是)?\s*\d+(?:\.\d+)?\s*(?:m\/s|km\/s|kg|km|cm|mm|kW|kV|Hz|Pa|m|g|s|V|A|Ω|N|W|K|L|℃|°)/g)){
   const v=replace(q,m[0],m[1]+'未给定','information','弱化数值条件：'+m[0]);if(v){push(v);break;}
  }
 }
 if(enabled.includes('target'))for(const [a,b] of [['瞬时功率','平均功率'],['平均速度','平均速率'],['位移大小','路程'],['通过的位移','通过的路程'],['与地心连线扫过的面积','沿轨道运动的弧长'],['重力做的功','合力做的功'],['动能的变化量','机械能的变化量'],['线速度大小','角速度大小']])push(replace(q,a,b,'target',a+' → '+b));
 if(enabled.includes('process')){
  for(const [a,b] of [['闭合瞬间','闭合并达到稳定状态后'],['断开瞬间','断开一段时间后'],['闭合开关后','断开开关后'],['先断开电源','先保持电源接通'],['落地前瞬间','下落时间过半时'],['碰撞前','碰撞后']])push(replace(q,a,b,'process',a+' → '+b));
  const m=q.stem.match(/先([^，。；]{2,22})，再([^，。；]{2,22})/);if(m)push(replace(q,m[0],'先'+m[2]+'，再'+m[1],'process','交换两步操作顺序'));
 }
 if(enabled.includes('logic')&&!out.some(v=>v.method==='logic')){
  const valid=['A','B','C','D'].filter(k=>!q.answer.includes(k));
  out.push({stem:'对于下述问题，请在A—D中选择不符合其要求的一项。\n\n'+q.stem,options:clone(q.options),html:{...clone(q.html),stem:'<div><p>对于下述问题，请在A—D中选择不符合其要求的一项。</p>'+q.html.stem+'</div>'},method:'logic',description:'反向判断：选择不符合原问题要求的一项',expected:'多个正确选项',validOptions:valid,validation:'source_inferred',evidence:'按来源单选答案取补集推定，尚须独立复核。'});
 }
 return out;
}
function generate(pool,config){
 const {count,percent,methods,seed}=config;
 if(!Number.isInteger(count)||count<200||count>500||count>pool.length)throw Error('题目数量须为200—500之间的整数。');
 if(!Number.isFinite(percent)||percent<0||percent>100)throw Error('修改比例须在0%—100%之间。');
 const n=Math.round(count*percent/100);if(n&&!methods.length)throw Error('请至少勾选一种修改方法。');
 const random=rng(seed),selected=shuffle(pool,random).slice(0,count);const eligible=selected.map(q=>({q,variants:candidates(q,methods)})).filter(x=>x.variants.length);
 if(eligible.length<n){let e=Error('本轮抽样有 '+eligible.length+' 道题匹配所选方法，少于需要的 '+n+' 道。请增加方法、降低比例或更换随机种子。');e.eligible=eligible.length;throw e;}
 const changed=new Map();for(const {q,variants} of shuffle(eligible,random).slice(0,n)){
  const prepared=variants.filter(v=>v.precomputed);const worked=variants.filter(v=>v.validation==='worked_example');const choices=prepared.length?prepared:(worked.length?worked:variants);
  changed.set(q.id,clone(choices[Math.floor(random()*choices.length)]));
 }
 const rows=shuffle(selected,random).map((q,i)=>({exportId:'ITEM_'+String(i+1).padStart(4,'0'),original:clone(q),modified:changed.get(q.id)||null,review:null}));
 return {config:clone(config),requestedModified:n,eligible:eligible.length,rows};
}
function publicQuestions(batch,originalOnly=false){return batch.rows.map(r=>{const q=originalOnly?r.original:(r.modified||r.original);return {id:r.exportId,question_type:'single_choice',stem:q.stem,options:clone(r.original.options),stem_html:q.html.stem,options_html:Object.fromEntries('ABCD'.split('').map(k=>[k,r.original.html[k]]))};});}
function answerKey(batch){return batch.rows.map(r=>({id:r.exportId,source_id:r.original.id,modified:!!r.modified,method:r.modified?.method||null,original_source_answer:r.original.answer,expected_response:r.modified?(r.review?.expected||r.modified.expected):r.original.answer.join(','),valid_options:r.modified?(r.review?.validOptions||r.modified.validOptions):r.original.answer,validation:r.review?'human_reviewed':(r.modified?.validation||'source_answer_unreviewed'),evidence:r.review?.note||r.modified?.evidence||'来源答案；未经全面独立复核。'}));}
root.BenchEngine={METHODS,rng,shuffle,candidates,generate,publicQuestions,answerKey};
})(typeof window==='undefined'?globalThis:window);
