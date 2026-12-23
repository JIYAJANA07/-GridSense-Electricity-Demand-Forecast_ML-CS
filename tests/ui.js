// Component tests with a minimal DOM and actual generated data.
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const payload=JSON.parse(require('node:child_process').execFileSync(process.env.PYTHON||'python',['-c','import ml_model as m,json;print(json.dumps(m.read_outputs(m.OUT)))']));
const els={},context={window:{scrollTo(){}},location:{hash:''},document:{
 querySelector:s=>s==='#mw'?null:els[s]??={},querySelectorAll:()=>[],addEventListener(){}},
 fetch:async()=>({ok:true,json:async()=>payload})};
const run=s=>vm.runInNewContext(s,context);
for(const file of ['charts','script'])run(fs.readFileSync('static/js/'+file+'.js','utf8'));
setImmediate(async()=>{
 for(const route of ['overview','forecast','evaluation','risk','about']){
  context.location.hash='#'+route;context.window.onhashchange();
  const html=els['#page'].innerHTML;
  assert(html.length>400&&!html.includes('undefined'));
  if(route==='forecast'){
   assert.equal(html.match(/class="hit"/g).length,48);
   assert.equal(html.match(/height="260" fill="#e5efde"/g).length,4);
   assert(html.includes(payload.test[0].predicted_mw+' MW'));
   assert(html.includes(payload.forecast[0].purchase_mw+' MW'));
  }
 }
 for(const v of ['-1','','NaN','Infinity'])assert.match(run(`calculate("${v}","peak",data.buffers)`),/valid/);
 assert.match(run('calculate("100","peak",data.buffers)'),/107.000/);
 assert.match(run('calculate("100","off",data.buffers)'),/105.000/);
 let count=0;
 context.fetch=async(url,opt)=>{count++;assert.equal(opt.method,'POST');return {ok:false,json:async()=>({error:'test failure'})}};
 const pending=els['#generate'].onclick();assert(els['#generate'].disabled);
 await els['#generate'].onclick();await pending;assert.equal(count,1);
 assert.match(els['#notice'].textContent,/test failure/);assert(!els['#generate'].disabled);
 console.log('Component tests passed');
});
