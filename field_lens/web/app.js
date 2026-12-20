'use strict';
const el = id => document.getElementById(id);
const canvas = el('photo');
const ctx = canvas.getContext('2d');
const label = key => ({
  cassava:'Cassava', other_reference:'Other reference', unfamiliar:'Unfamiliar',
  review:'Needs review', uncertain:'Uncertain'
})[key];
const reasons = {
  empty_mask:'No green region found. Choose a point inside the leaf.',
  clipped_leaf:'The mask touches the frame. Try a wider view with space around the leaf.',
  distance_above_threshold:'The outline is too far from the reference groups. Check for overlapping leaves.',
  tied_centroids:'Both groups are equally close. Please review the leaf.',
  illustrated_reference:'Your photo is being compared with drawings. Check the label independently.',
  provisional_reference:'The local photo labels are provisional. Check this similarity independently.'
};
let state, sample, result, source, mask, file, cursor, serial = 0, view = 'overlay';

function showError(message) {
  el('error').hidden = !message;
  el('error').textContent = message;
}
async function request(url, body) {
  const options = body === undefined ? {} : {method:'POST', headers:{'X-FieldLens':'1'}, body};
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}
async function image(url) {
  const img = new Image();
  img.src = url;
  await img.decode();
  return img;
}
function select(group, key, value) {
  for (const b of el(group).children) b.setAttribute('aria-pressed', b.dataset[key] === value);
}
function draw() {
  if (!result) return;
  const {width:w, height:h} = result;
  const factor = 720 / Math.max(w, h);
  canvas.width = Math.round(w * factor);
  canvas.height = Math.round(h * factor);
  ctx.drawImage(view === 'mask' ? mask : source, 0, 0, canvas.width, canvas.height);
  if (view === 'overlay') {
    const layer = document.createElement('canvas');
    layer.width = w; layer.height = h;
    const brush = layer.getContext('2d');
    brush.drawImage(mask,0,0);
    const data = brush.getImageData(0,0,w,h);
    const original = data.data.slice();
    for (let i=0;i<w*h;i++) {
      const k = i*4;
      const edge = !original[k-4] || !original[k+4] || !original[k-4*w] || !original[k+4*w];
      data.data[k] = edge ? 204 : 80;
      data.data[k+1] = 252;
      data.data[k+2] = 93;
      data.data[k+3] = !original[k] ? 0 : edge ? 245 : 42;
    }
    brush.putImageData(data,0,0);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(layer,0,0,canvas.width,canvas.height);
  }
  const pt = cursor || result.point;
  if (pt) {
    ctx.beginPath();
    ctx.arc((pt[0]+0.5)*factor,(pt[1]+0.5)*factor,8,0,Math.PI*2);
    ctx.fillStyle='#173d30'; ctx.fill();
    ctx.strokeStyle='white'; ctx.lineWidth=3; ctx.stroke();
  }
}
function display() {
  const r = result, upload = sample === 'upload';
  const demo = state.cases.find(c=>c.id===sample);
  el('stage').className='canvas '+(upload ? 'upload' : demo.lighting);
  el('demo').value = upload ? 'upload' : demo.plant;
  el('lights').hidden = upload;
  el('uploadLabel').hidden = !upload;
  if (!upload) {
    select('lights','light',demo.lighting);
    el('lights').querySelector('[data-light=sun]').disabled = demo.plant === 'u1';
  }
  el('tag').textContent = (upload?'UPLOAD':'DEMO / '+sample.toUpperCase())+' · '+(r.point?'POINT':'AUTO');
  el('dims').textContent = r.width+' × '+r.height+' px';
  el('badge').textContent = upload ? 'Unverified' : 'Simulation';
  el('label').textContent = label(r.label);
  el('reason').textContent = reasons[r.reason] || (demo.label === r.label ?
    'The outline falls within the review cutoff for this illustrated example.' :
    'Mismatch with the known demo label. A similar shape can fool the classifier.');
  el('distance').textContent = r.distance?.toFixed(2) ?? '—';
  el('meter').value = r.distance == null ? 0 : r.distance / (r.cutoff || 1);
  el('cutoff').textContent = r.cutoff == null ? 'Validation deferred all cases.' :
    'Review cutoff '+r.cutoff.toFixed(2)+' · Smaller distances mean closer shapes.';
  el('reference').hidden = !r.nearest;
  if (r.nearest) {
    el('thumbnail').src=r.nearest.image;
    el('refLabel').textContent=label(r.nearest.label);
    el('refNote').textContent=(r.private?'Provisional photo':'Illustration')+' · '+r.nearest.id.toUpperCase();
  }
  el('coverage').textContent=(100*r.pixels/r.width/r.height).toFixed(1)+'%';
  el('solidity').textContent=r.features[2]?.toFixed(2) ?? '—';
  el('perimeter').textContent=r.features[1]?.toFixed(2) ?? '—';
  el('disclosure').textContent=upload ? 'Private upload · JPEG or PNG up to 6 MiB and 16 MP.' :
    'Illustrated specimen · Known demo label is '+label(demo.label).toLowerCase()+'.';
  el('reset').disabled=!r.point;
  el('review').disabled=false;
  draw();
}
async function analyze(key, pt=null, upload=null) {
  const version = ++serial;
  showError('');
  el('loader').hidden=false;
  el('review').disabled=true;
  try {
    const q = new URLSearchParams({sample:key});
    if (pt) { q.set('x',pt[0]); q.set('y',pt[1]); }
    const data = await request('/analyze?'+q,upload || '');
    const images = await Promise.all([image(data.image),image(data.mask)]);
    if (version !== serial) return;
    [source,mask]=images;
    sample=key; result=data; file=upload; cursor=null;
    display();
  } catch (err) {
    if (version === serial) {
      showError(err.message);
      if (result) display();
    }
  } finally {
    if (version===serial) el('loader').hidden=true;
  }
}
canvas.onclick = event => {
  if (!result) return;
  const box=canvas.getBoundingClientRect();
  analyze(sample,[Math.floor((event.clientX-box.left)*result.width/box.width),
                  Math.floor((event.clientY-box.top)*result.height/box.height)],file);
};
canvas.onkeydown = event => {
  if (!result) return;
  const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];
  if (event.key==='Enter' && cursor) { event.preventDefault(); analyze(sample,cursor,file); }
  if (!delta) return;
  event.preventDefault();
  const dims=[result.width,result.height];
  cursor=(cursor || result.point || dims.map(d=>Math.floor(d/2))).map((v,i)=>
    Math.max(0,Math.min(dims[i]-1,v+delta[i]*(event.shiftKey?10:1))));
  draw();
};
el('reset').onclick=()=>analyze(sample,null,file);
el('views').onclick=e=>{
  if (!e.target.dataset.view) return;
  view=e.target.dataset.view; select('views','view',view); draw();
};
el('lights').onclick=e=>{
  const match=state.cases.find(c=>c.plant===el('demo').value && c.lighting===e.target.dataset.light);
  if (match) analyze(match.id);
};
el('demo').onchange=e=>{
  const plant=e.target.value;
  const match=state.cases.find(c=>c.plant===plant && c.lighting==='sun') || state.cases.find(c=>c.plant===plant);
  if (match) analyze(match.id);
};
el('upload').onclick=()=>el('file').click();
el('file').onchange=e=>{
  const incoming=e.target.files[0];
  e.target.value='';
  if (!incoming) return;
  if (incoming.size>6*1024*1024) return showError('Choose an image up to 6 MiB.');
  analyze('upload',null,incoming);
};
function tableRow(id, values) {
  const row=el(id).insertRow();
  for (const v of values) row.insertCell().textContent=v;
}
function historyRows(rows) {
  el('count').textContent=rows.length;
  el('empty').hidden=!!rows.length;
  el('reviews').replaceChildren();
  for (const r of rows) tableRow('reviews',[r.id,r.source,r.lighting,r.mode,label(r.prediction),label(r.correction),r.overlap]);
}
function evaluation() {
  for (const r of state.scores) tableRow('scores',[r.lighting,r.method==='area'?'Area':'Area + shape',
    r.plants+' / '+r.images,r.iou.toFixed(3),r.macro_f1.toFixed(3),r.reviews,
    r.unfamiliar ? r.false_accepts+' / '+r.unfamiliar : 'No cases']);
  for (const c of state.cases) {
    const card=document.createElement('button');
    card.className='card';
    const img=document.createElement('img');
    img.alt=''; card.append(img);
    request('/demo/'+c.id).then(data=>img.src=data.image).catch(err=>showError(err.message));
    for (const [i,v] of [c.id.toUpperCase()+' · '+c.lighting,label(c.label),'Shape · '+label(c.shape),'Area · '+label(c.area),
       'Distance '+(c.distance?.toFixed(2) ?? '—'),'IoU '+c.iou.toFixed(3)].entries()) {
      const line=document.createElement(i===1?'strong':'span');
      line.textContent=v;
      if (i===2 && c.label!==c.shape) line.className='warn';
      card.append(line);
    }
    card.onclick=()=>{ location.hash='analysis'; analyze(c.id); };
    el('gallery').append(card);
  }
}
el('review').onclick=()=>{
  el('form').reset(); el('formError').textContent='';
  el('lighting').disabled=sample!=='upload';
  el('lighting').value=state.cases.find(c=>c.id===sample)?.lighting || 'unknown';
  el('dialog').showModal();
};
el('close').onclick=()=>el('dialog').close();
el('form').onsubmit=async event=>{
  event.preventDefault();
  el('save').disabled=true;
  try {
    const rows=await request('/review',JSON.stringify({token:result.token,correction:el('correction').value,
      lighting:el('lighting').value,overlap:el('overlap').checked}));
    historyRows(rows);
    el('review').disabled=true;
    el('dialog').close();
    location.hash='log';
  } catch (err) { el('formError').textContent=err.message; }
  finally { el('save').disabled=false; }
};
function route() {
  const tab=['#log','#evaluation'].includes(location.hash) ? location.hash : '#analysis';
  for (const a of document.querySelectorAll('nav a')) {
    if (a.hash===tab) a.setAttribute('aria-current','page'); else a.removeAttribute('aria-current');
    el(a.hash.slice(1)).hidden=a.hash!==tab;
  }
  window.scrollTo(0,0);
}
window.onhashchange=route;
route();
request('/state').then(data=>{
  state=data; historyRows(data.reviews); evaluation(); analyze('s08');
}).catch(err=>showError(err.message));
