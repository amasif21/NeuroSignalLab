"use strict";
const el = id => document.getElementById(id);
let offset = 0;
let generation = 0;
let lastAnalysis = null;
function clearSignalResults() {
  el("traces").replaceChildren();
  el("analysis-traces").replaceChildren();el("spectra").replaceChildren();
  el("analysis-details").textContent="";lastAnalysis=null;el("export-analysis").disabled=true;
}
async function getJSON(url) {
  const response = await fetch(url, {cache:"no-store"});
  const body = await response.json();
  if (!response.ok) throw new Error(`${body.error?.message || "Request failed"} (request ${body.error?.request_id || "unknown"})`);
  return body;
}
function report(error) {el("status").textContent = error.message;}
async function loadCatalog() {
  const current = ++generation;
  clearSignalResults();
  el("identity").textContent="";el("metadata").textContent="";
  el("channels").replaceChildren();el("events").replaceChildren();
  el("recording").replaceChildren();
  const records = await getJSON(`/api/v1/recordings?limit=25&offset=${offset}`);
  if (current !== generation) return;
  el("recording").replaceChildren(...records.map(r => new Option(`${r.recording_id.slice(0,12)} · ${r.sha256.slice(0,12)}`,r.recording_id)));
  el("previous").disabled = offset === 0;
  el("next").disabled = records.length < 25;
  if (records.length) {el("recording").selectedIndex=0; await loadRecording();}
  else {el("status").textContent="No recordings on this page. Import a local EDF using the CLI.";el("traces").replaceChildren();}
}
async function loadRecording() {
  const current = ++generation;
  el("identity").textContent="";el("metadata").textContent="";
  el("channels").replaceChildren();el("events").replaceChildren();
  el("traces").replaceChildren();
  el("analysis-traces").replaceChildren();el("spectra").replaceChildren();
  el("analysis-details").textContent="";lastAnalysis=null;el("export-analysis").disabled=true;
  const record = await getJSON(`/api/v1/recordings/${encodeURIComponent(el("recording").value)}`);
  if (current !== generation) return;
  const m = record.metadata;
  el("metadata").textContent = JSON.stringify(record,null,2);
  el("identity").textContent = `${record.provenance.source_filename} · ${m.channels.length} signal channels · ${m.duration_seconds} seconds · ${record.dataset_identity?.participant_id || "Participant unknown"}`;
  el("recording").selectedOptions[0].textContent=`${record.provenance.source_filename} · ${record.recording_id.slice(0,12)}`;
  el("channels").replaceChildren(...m.channels.map((c,i) => new Option(`${i}: ${c.original_label} · ${c.sampling_hz} Hz · source ${c.physical_unit}`,String(i),false,i<3)));
  el("start").value="0";el("stop").value=String(Math.min(5,m.duration_seconds));
  const meanings = new Map((record.dataset_identity?.interpretations || []).map(x => [x.annotation_index,x.meaning]));
  el("events").replaceChildren(...m.annotations.map(a => {
    const tr=document.createElement("tr");
    for (const value of [a.index,a.onset_seconds,a.duration_seconds ?? "unspecified",a.description,meanings.get(a.index) ?? "uninterpreted"]) {
      const td=document.createElement("td");td.textContent=String(value);tr.append(td);
    }
    return tr;
  }));
  el("status").textContent="Select channels and a window of up to 30 seconds.";
}
function drawTrace(trace, start, stop) {
  const box=document.createElement("div");box.className="trace";
  const label=document.createElement("p");
  const values=trace.values_volts.map(v=>v*1e6);
  const min=Math.min(...values),max=Math.max(...values),span=max-min || 1;
  label.textContent=`${trace.original_label} · ${min.toFixed(2)} to ${max.toFixed(2)} µV · independent vertical scale`;
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 1000 130");svg.setAttribute("role","img");svg.setAttribute("aria-label",label.textContent);
  const line=document.createElementNS(svg.namespaceURI,"polyline");
  line.setAttribute("points",values.map((v,i)=>`${10+980*(trace.times_seconds[i]-start)/(stop-start)},${115-100*(v-min)/span}`).join(" "));
  line.setAttribute("fill","none");line.setAttribute("stroke","#74ddc5");line.setAttribute("stroke-width","1");
  svg.append(line);box.append(label,svg);return box;
}
el("recording").addEventListener("change",()=>loadRecording().catch(report));
el("previous").addEventListener("click",()=>{offset=Math.max(0,offset-25);loadCatalog().catch(report);});
el("next").addEventListener("click",()=>{offset+=25;loadCatalog().catch(report);});
for(const id of ["channels","start","stop","filter","low","high","segment","overlap"]){
  el(id).addEventListener("input",()=>{
    ++generation; // Ignore responses for the previous selection/configuration.
    clearSignalResults();
    el("status").textContent="Selection or settings changed. Inspect the window or calculate analysis again.";
  });
}
el("waveform-form").addEventListener("submit",async event=>{
  event.preventDefault();
  const current=++generation;
  el("traces").replaceChildren();
  try {
    const start=Number(el("start").value),stop=Number(el("stop").value);
    const params=new URLSearchParams({start,stop});
    for(const option of el("channels").selectedOptions) params.append("channels",option.value);
    el("status").textContent="Reading and verifying the managed source…";
    const result=await getJSON(`/api/v1/recordings/${encodeURIComponent(el("recording").value)}/waveform?${params}`);
    if(current!==generation) return;
    el("traces").replaceChildren(...result.traces.map(t=>drawTrace(t,start,stop)));
    el("status").textContent=`${start}–${stop} s · ${result.sampling_hz} Hz source · ${result.source_samples_per_channel} source samples/channel · display reduction: ${result.display_reduction}. Display points are not resampled scientific data.`;
  } catch(error) {if(current===generation) report(error);}
});
loadCatalog().catch(report);

function downloadJSON(value,name) {
  const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:"application/json"}));
  const link=document.createElement("a");link.href=url;link.download=name;link.click();URL.revokeObjectURL(url);
}
el("analyze").addEventListener("click",async()=>{
  const current=++generation;
  lastAnalysis=null;el("export-analysis").disabled=true;
  el("analysis-traces").replaceChildren();el("spectra").replaceChildren();
  el("analysis-details").textContent="";
  try {
    const start=Number(el("start").value),stop=Number(el("stop").value);
    const body={channels:[...el("channels").selectedOptions].map(o=>Number(o.value)),start,stop,
      processing:el("filter").checked?{low_hz:Number(el("low").value),high_hz:Number(el("high").value)}:{},
      welch:{segment_samples:Number(el("segment").value),overlap_samples:Number(el("overlap").value)}};
    el("status").textContent="Calculating exploratory window analysis…";
    const response=await fetch(`/api/v1/recordings/${encodeURIComponent(el("recording").value)}/analysis`,{
      method:"POST",headers:{"Content-Type":"application/json","X-Neurosignal-Request":"1"},body:JSON.stringify(body)});
    const data=await response.json();
    if(!response.ok)throw new Error(`${data.error?.message} (request ${data.error?.request_id})`);
    if(current!==generation)return;
    lastAnalysis=data;el("export-analysis").disabled=false;
    el("analysis-traces").replaceChildren(...data.traces.map(t=>drawTrace(t,start,stop)));
    el("spectra").replaceChildren(...data.traces.map(t=>{
      const box=drawTrace({original_label:t.original_label,times_seconds:data.frequency_hz,
        values_volts:t.psd_volts_squared_per_hz.map(v=>v*1e6)},0,data.frequency_hz.at(-1));
      const power=t.psd_volts_squared_per_hz.map(v=>v*1e12);
      box.firstChild.textContent=`${t.original_label} · Welch PSD ${Math.min(...power).toPrecision(3)}–${Math.max(...power).toPrecision(3)} µV²/Hz · 0–${data.frequency_hz.at(-1)} Hz · linear axes · independent vertical scale`;
      box.querySelector("svg").setAttribute("aria-label",box.firstChild.textContent);
      return box;
    }));
    el("analysis-details").textContent=JSON.stringify({scope:data.scope,processing:data.processing,welch:data.welch,
      frequency_bin_spacing_hz:data.frequency_bin_spacing_hz,channels:data.traces.map(t=>({label:t.original_label,
      time_features:t.time_features,spectral_summary:t.spectral_summary}))},null,2);
    el("status").textContent="Exploratory analysis complete. Source files are unchanged. PSD units are voltage squared per Hz.";
  }catch(error){if(current===generation)report(error);}
});
el("export-analysis").addEventListener("click",()=>{if(lastAnalysis)downloadJSON(lastAnalysis,"neurosignal-analysis.json");});
// Presentation only: scores come from the summary API; counts from saved lineage.
function resultNode(tag, text, className) {
  const node=document.createElement(tag);
  if(text!==undefined)node.textContent=String(text);
  if(className)node.className=className;
  return node;
}
function resultScore(record, model) {
  const value=record.metrics?.[model]?.participant_mean_balanced_accuracy;
  return typeof value==="number" && Number.isFinite(value) && value>=0 && value<=1 ? value : null;
}
function resultPercent(value) {return value===null ? "Not available" : `${(value*100).toFixed(2)}%`;}
function resultCounts(data) {
  const samples=data.lineage?.samples;
  const members=data.lineage?.dataset_snapshot?.recordings;
  const names=data.lineage?.feature_names;
  return {
    participants:Array.isArray(samples) && samples.every(s=>typeof s.participant_id==="string") ? new Set(samples.map(s=>s.participant_id)).size : null,
    recordings:Array.isArray(members) && members.every(r=>typeof r.sha256==="string") ? new Set(members.map(r=>r.sha256)).size : null,
    epochs:Array.isArray(samples) ? samples.length : null,
    features:Array.isArray(names) ? names.length : null
  };
}
function resultDisclosure(title, value) {
  const details=resultNode("details",undefined,"result-disclosure");
  details.append(resultNode("summary",title),resultNode("pre",JSON.stringify(value,null,2)));
  return details;
}
function resultChart(record) {
  const figure=resultNode("figure",undefined,"result-chart");
  figure.append(resultNode("figcaption","Baseline vs. model · same evaluated samples"));
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 440 152");svg.setAttribute("role","img");
  const models=[["dummy_prior","Dummy baseline","#8ba3ba"],["logistic_regression","Logistic Regression","#74ddc5"]];
  svg.setAttribute("aria-label",`Participant-mean balanced accuracy. ${models.map(([key,label])=>`${label}: ${resultPercent(resultScore(record,key))}`).join(". ")}. Scale 0 to 100 percent.`);
  function shape(tag,attrs,text){
    const node=document.createElementNS(svg.namespaceURI,tag);
    for(const [key,value] of Object.entries(attrs))node.setAttribute(key,String(value));
    if(text!==undefined)node.textContent=text;
    svg.append(node);return node;
  }
  for(const [i,[key,label,color]] of models.entries()){
    const value=resultScore(record,key),y=18+i*58;
    shape("text",{x:12,y,fill:"#c3d3df","font-size":12},label);
    shape("text",{x:428,y,fill:color,"font-size":13,"text-anchor":"end"},resultPercent(value));
    shape("rect",{x:12,y:y+9,width:416,height:17,rx:4,fill:"#23384a"});
    if(value!==null)shape("rect",{x:12,y:y+9,width:416*value,height:17,rx:4,fill:color});
  }
  for(const [x,label,anchor] of [[12,"0%","start"],[220,"50%","middle"],[428,"100%","end"]]){
    shape("line",{x1:x,x2:x,y1:121,y2:126,stroke:"#819aad"});
    shape("text",{x,y:144,fill:"#aabfce","font-size":11,"text-anchor":anchor},label);
  }
  figure.append(svg);return figure;
}
function renderExperiment(record,data) {
  const development=data.stage==="development_cv",final=data.stage==="reserved_final_test";
  const panel=resultNode("article",undefined,"result-panel");
  const heading=resultNode("div",undefined,"result-panel-heading");
  heading.append(resultNode("p",development ? "DEVELOPMENT" : final ? "RESERVED COHORT" : "RECORDED STAGE","eyebrow"),
    resultNode("h3",development ? "Participant-aware cross-validation" : final ? "Reserved final test" : data.stage));
  panel.append(heading,resultNode("p",development ?
    `${data.folds.length}-fold validation within the development cohort. Each participant is evaluated once.` :
    final ? "Evaluation on unseen participants after the methodology freeze. No final-test tuning." : "Saved evaluation record.","result-context"));
  const scores=resultNode("div",undefined,"result-scores");
  for(const [key,label] of [["dummy_prior","Dummy baseline"],["logistic_regression","Logistic Regression"]]){
    const card=resultNode("div",undefined,`result-score ${key==="logistic_regression" ? "result-score-model" : ""}`);
    card.append(resultNode("span",label),resultNode("strong",resultPercent(resultScore(record,key))),
      resultNode("small","Participant-mean balanced accuracy"));scores.append(card);
  }
  const stats=resultNode("dl",undefined,"result-stats");
  const counts=resultCounts(data);
  for(const [key,label] of [["participants","Evaluated participants"],["recordings","Source recordings"],["epochs","Epochs"],["features","Features"]]){
    const item=resultNode("div");const count=counts[key];
    item.append(resultNode("dt",label),resultNode("dd",count===null ? "—" : count.toLocaleString("en-US")));stats.append(item);
  }
  panel.append(scores,stats,resultChart(record));
  const warnings=Object.values(record.metrics || {}).flatMap(model=>model.warnings || []);
  if(warnings.length)panel.append(resultNode("p",`${warnings.length} recorded model warning(s). Inspect the full record before interpreting results.`,"result-warning"));
  const partitions=data.folds || [data.evaluation];
  const methods={stage:data.stage,protocol_sha256:data.protocol_sha256,
    processing:data.lineage.processing[0]?.processing,first_sample_definition:data.lineage.samples[0],
    feature_names:data.lineage.feature_names,
    partitions:partitions.map(p=>({training_participants:p.train_participants,evaluated_participants:p.test_participants,
      model_explanation:p.models.logistic_regression.explanation,
      metrics:Object.fromEntries(Object.entries(p.models).map(([name,result])=>[name,result.metrics]))}))};
  const evidence=resultNode("div",undefined,"result-evidence");
  evidence.append(resultDisclosure("Methods, coefficients & metrics",methods),
    resultDisclosure("Provenance & dataset snapshot",{protocol_sha256:data.protocol_sha256,
      started_at:data.started_at,finished_at:data.finished_at,dataset_snapshot:data.lineage.dataset_snapshot,
      environment:data.environment}),resultDisclosure("Full immutable record · JSON",data));
  const button=resultNode("button","Export full result and provenance","result-export");button.type="button";
  button.addEventListener("click",()=>downloadJSON(data,`${record.id}.json`));
  panel.append(evidence,button);return panel;
}
let experimentGeneration=0;
async function loadExperiments(){
  const current=++experimentGeneration;
  el("experiments").replaceChildren();
  el("experiment-status").textContent="Loading recorded evidence…";
  el("experiment-limitations").textContent="Convenience-cohort results with a small final cohort do not establish clinical reliability.";
  try {
    const records=await getJSON("/api/v1/experiments");
    const data=await Promise.all(records.map(r=>getJSON(`/api/v1/experiments/${encodeURIComponent(r.id)}`)));
    if(current!==experimentGeneration)return;
    for(let i=0;i<records.length;i++){
      if(records[i].protocol_sha256!==data[i].protocol_sha256 || records[i].stage!==data[i].stage)
        throw new Error("Recorded summary and detail do not identify the same evaluation.");
    }
    el("experiments").replaceChildren(...records.map((r,i)=>renderExperiment(r,data[i])));
    el("experiment-status").textContent=records.length ? "Saved results · no training is run by this view" : "No completed case-study execution is recorded.";
    const development=data.find(r=>r.stage==="development_cv"),final=data.find(r=>r.stage==="reserved_final_test");
    if(development && final && development.protocol_sha256===final.protocol_sha256 &&
        resultCounts(development).participants!==null && resultCounts(final).participants!==null){
      const total=new Set([...development.lineage.samples,...final.lineage.samples].map(s=>s.participant_id)).size;
      el("experiment-limitations").textContent=`These results come from a convenience cohort of ${total} participants, with only ${resultCounts(final).participants} reserved final participants. They do not establish clinical reliability.`;
    }
  }catch(error){
    if(current!==experimentGeneration)return;
    el("experiments").replaceChildren();
    el("experiment-status").textContent=`Could not load recorded results. ${error.message}`;
  }
}
el("refresh-experiments").addEventListener("click",loadExperiments);
loadExperiments();
