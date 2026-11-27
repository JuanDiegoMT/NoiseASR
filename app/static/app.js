const $ = id => document.getElementById(id);
let blob, filename, previewURL, recorder, stream, timer, started, jobID, result, activeBranch, referenceRevision, contributionID;
let captureSettings = null;
const colors = ['#5b9f88','#738fbc','#b29362','#9d7fb5','#5a9ba6','#af7d7d'];
const setStatus = text => { $('status').textContent = text; };
async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) { const value = await response.json().catch(() => ({})); throw new Error(value.error?.message || `Request failed (${response.status})`); }
  return response.headers.get('content-type')?.includes('json') ? response.json() : response;
}
function stopTracks() { stream?.getTracks().forEach(track => track.stop()); stream = null; clearInterval(timer); }
function choose(value, name) {
  if (previewURL) URL.revokeObjectURL(previewURL);
  blob = value; filename = name; previewURL = value ? URL.createObjectURL(value) : null;
  $('preview').hidden = !value; $('preview').src = previewURL || ''; $('discard').disabled = !value; $('analyze').disabled = !value;
}
$('record').onclick = async () => {
  try {
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('Recording needs a supported browser on localhost or HTTPS. Upload a file instead.');
    stream = await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:false,noiseSuppression:false,autoGainControl:false}});
    captureSettings = stream.getAudioTracks()[0].getSettings();
    const type = ['audio/webm;codecs=opus','audio/ogg;codecs=opus'].find(t => MediaRecorder.isTypeSupported(t));
    recorder = type ? new MediaRecorder(stream,{mimeType:type}) : new MediaRecorder(stream);
    const chunks = [];
    recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
    recorder.onstop = () => { const mime = recorder.mimeType; stopTracks(); choose(new Blob(chunks,{type:mime}), `recording.${mime.includes('ogg')?'ogg':mime.includes('mp4')?'m4a':'webm'}`); $('record').disabled=false; $('stop').disabled=true; setStatus('Preview your recording before analysis.'); };
    recorder.onerror = () => { stopTracks(); $('record').disabled=false; $('stop').disabled=true; setStatus('Recording failed. Try again or upload audio.'); };
    recorder.start(); started=Date.now(); $('record').disabled=true; $('stop').disabled=false; $('analyze').disabled=true; $('discard').disabled=true;
    timer=setInterval(() => { const seconds=Math.floor((Date.now()-started)/1000); $('timer').textContent=`${String(Math.floor(seconds/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}`; if(seconds>=300) recorder.stop(); },250);
    setStatus('Recording…');
  } catch(error) { stopTracks(); setStatus(error.message); }
};
$('stop').onclick = () => { if(recorder?.state==='recording') recorder.stop(); };
$('discard').onclick = () => { choose(null,''); $('file').value=''; setStatus('Recording discarded.'); };
$('file').onchange = () => {
  const file=$('file').files[0]; if(!file) return;
  if(recorder?.state==='recording') { if(!confirm('Stop and replace the active recording with this file?')) return; recorder.onstop=()=>{stopTracks();choose(file,file.name);$('record').disabled=false;$('stop').disabled=true;};recorder.stop(); }
  else choose(file,file.name);
  captureSettings=null;setStatus('Preview the selected audio before analysis.');
};
$('simulate').onchange = () => { $('simulation').hidden=!$('simulate').checked; };
$('link').onchange = () => { $('link-fields').hidden=!$('link').checked; };
$('analyze').onclick = async () => {
  if(!blob || $('analyze').disabled) return;
  $('analyze').disabled=true; $('progress').hidden=false; $('progress').value=0; $('results').hidden=true; $('corrections').hidden=true;
  try {
    const settings={enhancement_mode:$('mode').value,classical_profile:$('filter').value,speaker_hint:$('hint').value?Number($('hint').value):null,
      simulator_enabled:$('simulate').checked,noise_type:$('noise').value,snr_db:Number($('snr').value),sampling_frequency:Number($('rate').value),bit_depth:Number($('bits').value),
      channel_bandwidth_hz:$('link').checked?Number($('bandwidth').value):null,link_snr_db:Number($('link-snr').value),capture_settings:captureSettings,llm_summary:false};
    const body=new FormData();body.append('audio',blob,filename);body.append('settings',JSON.stringify(settings));setStatus('Validating and uploading audio…');
    const job=await api('/api/jobs',{method:'POST',body});jobID=job.job_id;referenceRevision=null;contributionID=null;$('consent').checked=false;$('contribute').disabled=true;$('withdraw').disabled=true;
    while(true) {
      const state=await api(`/api/jobs/${jobID}`); setStatus(`${state.status} · ${state.stage} (stage-based progress)`);$('progress').value=state.progress||0;
      if(['completed','partial','failed','cancelled'].includes(state.status)) { if(state.status==='cancelled') throw new Error('Job cancelled.'); if(state.status==='failed' && state.stage!=='finished') throw new Error(state.error?.message||'Analysis failed.');break; }
      await new Promise(resolve=>setTimeout(resolve,1000));
    }
    result=await api(`/api/jobs/${jobID}/result`); renderResult();setStatus(`Analysis ${result.status}.`);
  } catch(error) {setStatus(error.message);} finally {$('analyze').disabled=!blob;}
};
function node(tag,text,className) {const el=document.createElement(tag);if(text!==undefined) el.textContent=text;if(className) el.className=className;return el;}
function renderResult() {
  $('results').hidden=false;$('corrections').hidden=false;$('warnings').replaceChildren(...result.warnings.map(w=>node('p',w)));
  $('tabs').replaceChildren(); for(const name of Object.keys(result.branches)) {const b=node('button',name.toUpperCase());b.onclick=()=>renderBranch(name);b.dataset.branch=name;$('tabs').append(b);}
  $('diagnostics').textContent=JSON.stringify({channel:result.channel_metrics,models:result.model_versions},null,2);
  renderBranch(result.primary_branch||Object.keys(result.branches)[0]);
  $('reference-turns').replaceChildren();$('reference-text').value='';
  const segments=result.branches[result.primary_branch]?.segments||[];segments.forEach(addEditorRow);
}
async function renderBranch(name) {
  activeBranch=name;document.querySelectorAll('#tabs button').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.branch===name)));
  const branch=result.branches[name], root=$('branch');root.replaceChildren();$('exports').replaceChildren();
  if(branch.status==='failed') {root.append(node('p',`${branch.error.code}: ${branch.error.message}`,'notice'));return;}
  const metrics=node('div',undefined,'metrics');
  for(const [label,value] of [['Audible speakers',branch.speaker_count],['Duration',`${result.input.duration_s.toFixed(1)} s`],['Processing',`${branch.metrics.processing_s.toFixed(2)} s`],['WER',branch.metrics.wer??'N/A — reference required'],['DER',branch.metrics.der??'N/A — reference required']]) {const block=node('div',undefined,'metric');block.append(node('strong',value),node('span',label));metrics.append(block);}root.append(metrics);
  const audio=node('audio');audio.controls=true;audio.src=branch.audio_url;root.append(audio);
  const canvas=node('canvas');canvas.width=1600;canvas.height=180;canvas.setAttribute('aria-label','Actual waveform amplitude envelope');root.append(canvas);
  const timeline=node('div',undefined,'timeline');timeline.setAttribute('aria-label','Anonymous speaker timeline');root.append(timeline);
  const speakers=[...new Set(branch.segments.map(s=>s.speaker_id))];
  for(const s of branch.segments) {const turn=node('button',s.speaker_id,'turn');turn.style.left=`${s.start_s/result.input.duration_s*100}%`;turn.style.width=`${(s.end_s-s.start_s)/result.input.duration_s*100}%`;turn.style.background=colors[speakers.indexOf(s.speaker_id)%colors.length];turn.title=`${s.speaker_id}: ${s.start_s.toFixed(2)}–${s.end_s.toFixed(2)} seconds`;turn.onclick=()=>{audio.currentTime=s.start_s;audio.play().catch(()=>{});};timeline.append(turn);}
  const table=node('table',undefined,'transcript'), head=node('tr');['Start','End','Speaker','Recognized text'].forEach(h=>head.append(node('th',h)));table.append(head);
  for(const s of branch.segments) {const tr=node('tr');tr.dataset.start=s.start_s;tr.dataset.end=s.end_s;tr.tabIndex=0;[s.start_s.toFixed(2),s.end_s.toFixed(2),s.speaker_id,s.text||'(empty decoder output)'].forEach(text=>tr.append(node('td',text)));const seek=()=>{audio.currentTime=s.start_s;audio.play().catch(()=>{});};tr.onclick=seek;tr.onkeydown=e=>{if(e.key==='Enter') seek();};table.append(tr);}
  root.append(table);audio.ontimeupdate=()=>table.querySelectorAll('tr[data-start]').forEach(tr=>tr.classList.toggle('active',audio.currentTime>=Number(tr.dataset.start)&&audio.currentTime<Number(tr.dataset.end)));
  for(const format of ['txt','json','rttm','csv']) {const a=node('a',`Download ${format.toUpperCase()}`);a.href=`/api/jobs/${jobID}/export/${format}?branch=${name}`;a.download='';$('exports').append(a);}
  const wav=node('a','Enhanced WAV');wav.href=branch.audio_url;wav.download=`${name}.wav`;$('exports').append(wav);
  try {const visual=await api(`/api/jobs/${jobID}/visuals/${name}`);const context=canvas.getContext('2d');context.strokeStyle='#8de1c2';context.beginPath();visual.min.forEach((min,i)=>{const x=i/visual.min.length*canvas.width;context.moveTo(x,90-visual.max[i]*80);context.lineTo(x,90-min*80);});context.stroke();}catch(error){setStatus(error.message);}
}
function addEditorRow(s={start_s:0,end_s:1,speaker_id:'SPEAKER_01',text:''}) {
  const row=node('div',undefined,'editor-row');
  for(const [key,label,type] of [['start_s','Start (s)','number'],['end_s','End (s)','number'],['speaker_id','Anonymous label','text'],['text','Corrected words','text']]) {const l=node('label',label),input=node('input');input.type=type;input.value=s[key]??'';input.dataset.key=key;if(type==='number'){input.step='0.01';input.min='0';}l.append(input);row.append(l);}
  const flags=node('div',undefined,'flags');for(const key of ['overlap','background_noise']){const label=node('label',key.replace('_',' '),'check'),input=node('input');input.type='checkbox';input.dataset.key=key;label.prepend(input);flags.append(label);}const remove=node('button','Remove turn');remove.onclick=()=>row.remove();flags.append(remove);row.append(flags);$('reference-turns').append(row);
}
$('add-turn').onclick=()=>addEditorRow();
$('save-reference').onclick=async()=>{try{const segments=[...document.querySelectorAll('.editor-row')].map(row=>Object.fromEntries([...row.querySelectorAll('input')].map(input=>[input.dataset.key,input.type==='checkbox'?input.checked:input.type==='number'?Number(input.value):input.value])));const value={segments:segments.length?segments:null,transcript:$('reference-text').value||null};const saved=await api(`/api/jobs/${jobID}/reference`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)});referenceRevision=saved.revision;$('reference-status').textContent=`Saved revision ${saved.revision}. Metrics: ${JSON.stringify(saved.metrics)}`;$('contribute').disabled=!$('consent').checked;}catch(error){$('reference-status').textContent=error.message;}};
$('consent').onchange=()=>{$('contribute').disabled=!$('consent').checked||!referenceRevision;};
$('contribute').onclick=async()=>{try{const saved=await api(`/api/jobs/${jobID}/contribution`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({consent:true,consent_version:'1.0',reference_revision:referenceRevision})});contributionID=saved.contribution_id;$('withdraw').disabled=false;$('reference-status').textContent=`Contribution ${contributionID} awaits human review. No training started.`;}catch(error){$('reference-status').textContent=error.message;}};
$('withdraw').onclick=async()=>{try{await api(`/api/contributions/${contributionID}`,{method:'DELETE'});$('withdraw').disabled=true;$('consent').checked=false;$('contribute').disabled=true;setStatus('Contribution withdrawn. Already trained checkpoints may require retraining.');}catch(error){setStatus(error.message);}};
$('delete').onclick=async()=>{try{await api(`/api/jobs/${jobID}`,{method:'DELETE'});$('results').hidden=true;$('corrections').hidden=!contributionID;setStatus('Recording deleted. Withdraw separately if you contributed a copy.');choose(null,'');}catch(error){setStatus(error.message);}};
window.addEventListener('pagehide',()=>{if(recorder?.state==='recording')recorder.stop();stopTracks();if(previewURL)URL.revokeObjectURL(previewURL);});
api('/api/health').then(value=>{const missing=Object.entries(value.models).filter(([k,v])=>k!=='llm'&&!v.ready).map(([k])=>k);$('health').textContent=missing.length?`Models unavailable: ${missing.join(', ')}. See setup instructions.`:'Models ready · local inference';}).catch(error=>{$('health').textContent=error.message;});
