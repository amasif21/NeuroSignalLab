// Run the actual dashboard code in a minimal DOM. This checks presentation
// contracts, not browser rendering; no npm dependencies or EEG fixtures needed.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
class Element {
  constructor(tag){this.tag=tag;this.children=[];this.attrs={};this.listeners={};this.textContent='';this.open=false;}
  append(...items){this.children.push(...items);}
  replaceChildren(...items){this.children=items;}
  setAttribute(key,value){this.attrs[key]=String(value);}
  addEventListener(key,fn){this.listeners[key]=fn;}
}
const elements=new Map();
const byId=id=>{if(!elements.has(id))elements.set(id,new Element('div'));return elements.get(id);};
const context=vm.createContext({document:{getElementById:byId,createElement:tag=>new Element(tag),
  createElementNS:(_,tag)=>new Element(tag)},fetch:async()=>({ok:true,json:async()=>[]}),console});
vm.runInContext(fs.readFileSync(process.argv[2],'utf8'),context);
const all=node=>[node,...node.children.flatMap(all)];
const text=node=>all(node).map(n=>n.textContent).join(' ');
const partition={train_participants:['S001'],test_participants:['S003'],models:{
  dummy_prior:{metrics:{accuracy:.99}},logistic_regression:{metrics:{accuracy:.98},explanation:{coefficients:[1,2]}}}};
function fixture(stage){
  const samples=[{participant_id:'S003'},{participant_id:'S003'},{participant_id:'S005'}];
  const data={stage,protocol_sha256:'same',lineage:{samples,feature_names:['alpha','beta'],
    processing:[],dataset_snapshot:{recordings:[{sha256:'a'},{sha256:'a'},{sha256:'b'}]}},environment:{},
    ...(stage==='development_cv'?{folds:[partition,partition]}:{evaluation:partition})};
  const record={id:stage,stage,protocol_sha256:'same',metrics:{dummy_prior:{participant_mean_balanced_accuracy:.42},
    logistic_regression:{participant_mean_balanced_accuracy:.63}}};
  return {data,record};
}
(async()=>{
  await new Promise(resolve=>setImmediate(resolve)); // Initial empty API responses.
  assert.match(byId('experiment-status').textContent,/No completed/);
  for(const stage of ['development_cv','reserved_final_test']){
    const {data,record}=fixture(stage);const panel=context.renderExperiment(record,data);
    assert.match(text(panel),/42\.00%/);assert.match(text(panel),/63\.00%/);
    const cards=all(panel).filter(n=>n.tag==='strong').map(n=>n.textContent);
    assert.deepEqual(cards,['42.00%','63.00%']); // Not ordinary accuracy (.99/.98).
    assert.deepEqual(Array.from(all(panel).filter(n=>n.tag==='dd'),n=>n.textContent),['2','2','3','2']);
    assert.deepEqual(all(panel).filter(n=>n.tag==='rect').map(n=>n.attrs.width),['416','174.72','416','262.08']);
    assert.match(all(panel).find(n=>n.tag==='svg').attrs['aria-label'],/Scale 0 to 100/);
    const disclosures=all(panel).filter(n=>n.tag==='details');
    assert.equal(disclosures.length,3);assert.ok(disclosures.every(n=>!n.open));
    assert.deepEqual(JSON.parse(disclosures[2].children[1].textContent),data);
    let exported;context.downloadJSON=(value,name)=>{exported={value,name};};
    all(panel).find(n=>n.tag==='button').listeners.click();
    assert.equal(exported.value,data);assert.equal(exported.name,stage+'.json');
    record.metrics.logistic_regression.participant_mean_balanced_accuracy=null;
    assert.match(text(context.renderExperiment(record,data)),/Not available/);
    for(const value of [NaN,Infinity,-.1,1.1,'0.7']){
      record.metrics.logistic_regression.participant_mean_balanced_accuracy=value;
      assert.equal(context.resultScore(record,'logistic_regression'),null);
    }
  }
  assert.equal(context.resultCounts({}).recordings,null);
  const dev=fixture('development_cv'),final=fixture('reserved_final_test');
  dev.data.lineage.samples=[{participant_id:'S001'},{participant_id:'S002'}];
  final.data.lineage.samples=[{participant_id:'S003'}];
  context.getJSON=async url=>url==='/api/v1/experiments'?[dev.record,final.record]:url.endsWith('development_cv')?dev.data:final.data;
  await context.loadExperiments();
  assert.equal(byId('experiments').children.length,2);
  assert.match(byId('experiment-limitations').textContent,/cohort of 3 participants, with only 1 reserved/);
  final.data.protocol_sha256='mismatch';await context.loadExperiments();
  assert.equal(byId('experiments').children.length,0);
  assert.match(byId('experiment-status').textContent,/do not identify/);
  context.getJSON=async()=>{throw Error('offline');};await context.loadExperiments();
  assert.match(byId('experiment-status').textContent,/Could not load.*offline/);
  assert.equal(byId('experiments').children.length,0);
  console.log('Dashboard contracts passed: dynamic metrics/counts, fixed scales, disclosures, export, missing/error states.');
})().catch(error=>{console.error(error);process.exitCode=1;});
