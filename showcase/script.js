const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const calm=matchMedia('(prefers-reduced-motion: reduce)').matches;
document.documentElement.classList.add('js');
// Reveal sections as they come into view
const seen=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){e.target.classList.add('on');seen.unobserve(e.target)}}),{threshold:.08});
$$('.rv').forEach(e=>seen.observe(e));
// Feature cards
$$('.card button').forEach(b=>b.onclick=()=>b.setAttribute('aria-expanded',b.closest('.card').classList.toggle('open')));
// Architecture steps
$$('.arch button').forEach(b=>b.onclick=()=>{$$('.arch button').forEach(x=>x.setAttribute('aria-pressed',x===b));$('#archinfo').textContent=b.dataset.d});
$('.arch button')?.click();
// Gallery
$$('.gal button').forEach(b=>b.onclick=()=>{const i=$('img',b),d=$('dialog');$('img',d).src=i.src;$('img',d).alt=i.alt;d.showModal()});
// Light and dark
const tb=$('#theme');if(tb){let k=document.body.dataset.mode;tb.onclick=()=>{k=k==='dark'?'light':'dark';document.body.dataset.mode=k;tb.textContent=k==='dark'?'Light view':'Dark view'}}
// Choose one button from a group, then call fn(value)
function choose(sel,fn){const g=$(sel),bs=$$('button',g);bs.forEach(b=>b.onclick=()=>{bs.forEach(x=>x.setAttribute('aria-pressed',x===b));g.dataset.v=b.value;fn(b.value)});g.dataset.v=bs[0].value;bs[0].setAttribute('aria-pressed','true')}

function go(){const s=$('#src').dataset.v,l=$('#loc').dataset.v,st=[['OCR reads the image',s==='img'],['Page text, first 4,000 characters',s==='link'],['Clean the text',1],['Find 4 similar statements',1],['TinyLlama judges with them',l!=='off'],['Gemini judges the claim alone',l!=='clear'],['Status, confidence, summary',1]];$('#pt').innerHTML=st.map(([n,o])=>'<li class="'+(o?'on':'')+'">'+n+'</li>').join('');
$('#why').textContent=l==='clear'?'The local model decides, using the statements that were found.':(l==='off'?'This is the normal setup. ':'The unsure local answer is dropped. ')+'Gemini sees only the claim, not the statements that were found. The verdict is its opinion.'}
choose('#src',go);choose('#loc',go);go();
