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
async function loadExperiments(){
  const records=await getJSON("/api/v1/experiments");
  el("experiments").replaceChildren();
  if(!records.length){el("experiments").textContent="No completed case-study execution is recorded.";return;}
  for(const record of records){
    const box=document.createElement("div");box.className="trace";
    const heading=document.createElement("h3");heading.textContent=record.stage;
    const content=document.createElement("pre");content.textContent=JSON.stringify(record,null,2);
    const button=document.createElement("button");button.textContent="Export full result and provenance";
    button.addEventListener("click",()=>getJSON(`/api/v1/experiments/${record.id}`).then(data=>downloadJSON(data,`${record.id}.json`)).catch(report));
    const inspect=document.createElement("button");inspect.textContent="Inspect methods and coefficients";
    const details=document.createElement("pre");
    inspect.addEventListener("click",()=>getJSON(`/api/v1/experiments/${record.id}`).then(data=>{
      const partitions=data.folds || [data.evaluation];
      details.textContent=JSON.stringify({stage:data.stage,protocol_sha256:data.protocol_sha256,
        processing:data.lineage.processing[0]?.processing,
        first_sample_definition:data.lineage.samples[0],feature_names:data.lineage.feature_names,
        partitions:partitions.map(p=>({training_participants:p.train_participants,evaluated_participants:p.test_participants,
          model_explanation:p.models.logistic_regression.explanation,
          metrics:Object.fromEntries(Object.entries(p.models).map(([name,result])=>[name,result.metrics]))}))},null,2);
    }).catch(report));
    box.append(heading,content,inspect,button,details);el("experiments").append(box);
  }
}
el("refresh-experiments").addEventListener("click",()=>loadExperiments().catch(report));
loadExperiments().catch(report);
