'use strict';

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fa = n => new Intl.NumberFormat('fa-IR', {maximumFractionDigits:0}).format(n);
const duration = n => [Math.floor(Math.max(0,n)/60),Math.max(0,n)%60].map(v=>String(v).padStart(2,'0')).join(':').replace(/\d/g, d=>'۰۱۲۳۴۵۶۷۸۹'[d]);
const states = {available:'آماده',busy:'در مکالمه',ringing:'در حال زنگ',offline:'قطع ارتباط',unknown:'نامشخص'};
const roles = {admin:'مدیر سیستم',operator:'اپراتور',viewer:'مشاهده‌گر'};
const views = {
  board:['نمای کلی','نبض ارتباط سازمان','داخلی‌ها، تماس‌ها و صف‌ها؛ همه در یک نگاه.'],
  calls:['ارتباط‌های فعال','جریان گفتگوها','هر ردیف، یک کانال تلفنی فعال در مرکز ارتباط.'],
  queues:['صف‌های تماس','هیچ تماسی دور از نگاه نیست','وضعیت انتظار و عملکرد صف‌ها از آخرین شروع آمار Asterisk.'],
  trunks:['ترانک‌ها','مسیرهای ارتباط سازمان','وضعیت Endpoint ترانک‌های تعریف‌شده در فهرست پیکربندی.'],
  users:['کاربران و دسترسی','هر دسترسی، به اندازهٔ نیاز','حساب‌های مستقل پنل و داخلی اختصاص‌یافته به اپراتورها.'],
  audit:['رویدادهای امنیتی','ردپای روشن عملیات','ورودها، تغییر حساب‌ها و نتیجهٔ درخواست‌های کنترل تماس.']
};
const paths = {
  grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  phone:'M5 3h4l2 5-3 2c1 3 3 5 6 6l2-3 5 2v4c0 1-1 2-2 2C10 21 3 14 3 5c0-1 1-2 2-2Z',
  queue:'M8 5h13M8 12h13M8 19h13M3 5h.01M3 12h.01M3 19h.01',
  network:'M9 3h6v5H9z M2 16h6v5H2z M16 16h6v5h-6z M12 8v4M5 16v-4h14v4',
  users:'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M22 21v-2a4 4 0 0 0-3-3.8M16 3.2a4 4 0 0 1 0 7.6 M9 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8',
  shield:'m12 3 8 3v6c0 4-4 7-8 9-4-2-8-5-8-9V6l8-3Z M8 12l3 3 5-6',
  settings:'M9 3h6l1 3 3 1 2 5-2 5-3 1-1 3H9l-1-3-3-1-2-5 2-5 3-1 1-3Z M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8',
  search:'M11 3a8 8 0 1 0 0 16 8 8 0 0 0 0-16 M17 17l4 4',
  star:'m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9L12 3Z',
  refresh:'M20 7v5h-5 M4 17v-5h5 M6 6a8 8 0 0 1 13 3M5 15a8 8 0 0 0 13 3',
  moon:'M21 13A9 9 0 0 1 11 3 9 9 0 1 0 21 13Z',
  expand:'M8 3H3v5M16 3h5v5M3 16v5h5M21 16v5h-5',
  chevron:'m7 10 5 5 5-5', close:'m6 6 12 12M6 18 18 6',
  info:'M12 8h.01M12 11v6 M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18',
  headset:'M3 13v-1a9 9 0 0 1 18 0v1 M3 12h4v7H3z M17 12h4v7h-4z M17 19v2h-5',
  building:'M4 21V3h16v18M9 21v-5h6v5M8 7h1M15 7h1M8 11h1M15 11h1',
  move:'M12 3v18M3 12h18 M9 6l3-3 3 3 M9 18l3 3 3-3 M6 9l-3 3 3 3 M18 9l3 3-3 3',
  plus:'M12 5v14M5 12h14',menu:'M4 6h16M4 12h16M4 18h16',
  density:'M3 5h18M3 12h18M3 19h18',clock:'M12 8v5l3 2 M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18',
  check:'m5 12 4 4L19 6',arrow:'M5 12h14M13 6l6 6-6 6',logout:'M9 3H4v18h5M12 12h9M17 8l4 4-4 4'
};
function icon(name){return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]||paths.info}"/></svg>`;}
function icons(root=document){$$('[data-icon]',root).forEach(el=>{el.innerHTML=icon(el.dataset.icon);});}
function pref(key,fallback){try{return JSON.parse(localStorage.getItem('abrin-'+key))??fallback;}catch{return fallback;}}
function savePref(key,value){try{localStorage.setItem('abrin-'+key,JSON.stringify(value));}catch{/* Preferences are optional. */}}
const storedFavorites = pref('favorites',[]);
let favorites = new Set(Array.isArray(storedFavorites)?storedFavorites.filter(x=>typeof x==='string'&&/^[0-9]{2,8}$/.test(x)).slice(0,2000):[]);
let user = null, snapshot = null, currentView='board', currentState='all', pending=false, timer=null, toastTimer=null, refreshRunning=false, connectionError=false;
let theme = pref('theme','light')==='dark'?'dark':'light', compact=pref('compact',false)===true, fontSize=Number(pref('fontSize',13));
fontSize=Number.isFinite(fontSize)?Math.max(12,Math.min(16,fontSize)):13;
function applyPreferences(){document.body.dataset.theme=theme;document.body.classList.toggle('compact',compact);document.documentElement.style.setProperty('--font-scale',String(Math.max(12,Math.min(16,fontSize))/13));}
applyPreferences();icons();

const errors = {
  invalid_credentials:'نام کاربری یا رمز عبور صحیح نیست.',authentication_required:'نشست شما پایان یافت. دوباره وارد شوید.',
  try_later:'تعداد درخواست‌ها زیاد است. چند دقیقهٔ دیگر تلاش کنید.',invalid_input:'اطلاعات واردشده معتبر نیست.',
  controls_disabled:'کنترل تماس در این نصب غیرفعال است.',operator_required:'این حساب اجازهٔ کنترل تماس ندارد.',
  admin_required:'این بخش به دسترسی مدیر نیاز دارد.',invalid_csrf:'نشست معتبر نیست؛ دوباره وارد شوید.',
  inventory_extension_required:'داخلی اپراتور باید در فهرست پیکربندی سرور ثبت شده باشد.',username_exists:'این نام کاربری وجود دارد.',
  invalid_username:'نام کاربری باید ۳ تا ۴۸ نویسهٔ لاتین، عدد، خط تیره یا زیرخط باشد.',not_your_call:'کنترل این تماس در دسترسی شما نیست.',
  pbx_unavailable:'ارتباط با مرکز تلفن برقرار نیست؛ کنترل تماس متوقف شده است.',
  call_or_extension_invalid:'تماس پایان یافته یا داخلی مجاز نیست. وضعیت را به‌روز کنید.',
  pbx_rejected:'مرکز تلفن درخواست را نپذیرفت. مجوز AMI و مسیر تماس را بررسی کنید.',
  outcome_unknown_check_phone:'نتیجهٔ درخواست مشخص نیست. پیش از تلاش دوباره، وضعیت تلفن را بررسی کنید.',
  already_submitted:'این درخواست قبلاً ارسال شده؛ وضعیت تماس را بررسی کنید.',
  cannot_disable_self:'غیرفعال‌کردن حساب خودتان مجاز نیست.',demo_read_only:'حساب نمایشی فقط برای مشاهده است.'
};
async function api(path, body){
  const options={credentials:'same-origin',headers:{}};
  if(body!==undefined){const requestId=typeof crypto.randomUUID==='function'?crypto.randomUUID():Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');options.method='POST';options.headers={'Content-Type':'application/json','X-CSRF-Token':user?.csrf||'','X-Request-ID':requestId};options.body=JSON.stringify(body);}
  let response;
  try{response=await fetch('/api/'+path,options);}catch{throw new Error('ارتباط با سرور برقرار نشد.');}
  let result={};try{result=await response.json();}catch{throw new Error('پاسخ سرور معتبر نیست.');}
  if(!response.ok){
    if(response.status===401&&path!=='login'){showLogin();}
    throw new Error(errors[result.detail]||'انجام درخواست ممکن نشد. دوباره وضعیت را بررسی کنید.');
  }
  return result;
}
function toast(message){$('#toast').textContent=message;$('#toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>{$('#toast').hidden=true;},6500);}
function empty(message){return `<div class="empty-state">${icon('info')}${esc(message)}</div>`;}
function stateLabel(state){return `<span class="state-label"><i class="dot ${esc(state)}"></i>${esc(states[state]||states.unknown)}</span>`;}
function showLogin(){user=null;snapshot=null;clearTimeout(timer);$('#app-view').hidden=true;$('#login-view').hidden=false;if($('#modal').open)$('#modal').close();}
function showApp(actor){
  user=actor;$('#login-view').hidden=true;$('#app-view').hidden=false;
  $('#account-name').textContent=actor.username==='demo-viewer'?'مهمان ابرین':actor.username;
  $('#account-role').textContent=roles[actor.role];$('#avatar').textContent=actor.username==='demo-viewer'?'ا':actor.username[0].toUpperCase();
  $('#users-nav').hidden=actor.role!=='admin';$('#audit-nav').hidden=actor.role!=='admin';
  $('#password').value='';currentView='board';switchView('board');refresh();
}

$('#login-form').addEventListener('submit',async event=>{
  event.preventDefault();const button=$('button[type=submit]',event.target);button.disabled=true;$('#login-error').textContent='';
  try{showApp(await api('login',{username:$('#username').value.trim(),password:$('#password').value}));}
  catch(error){$('#login-error').textContent=error.message;}finally{button.disabled=false;}
});
$('#demo-login').addEventListener('click',async()=>{const button=$('#demo-login');button.disabled=true;try{showApp(await api('demo',{}));}catch(error){$('#login-error').textContent=error.message;}finally{button.disabled=false;}});

async function refresh(){
  if(!user||refreshRunning)return;
  clearTimeout(timer);refreshRunning=true;
  try{snapshot=await api('snapshot');connectionError=false;render();}
  catch(error){connectionError=true;connectionState();if(user)toast(error.message);}
  finally{refreshRunning=false;if(user)timer=setTimeout(refresh,document.hidden?15000:3000);}
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&user)refresh();});
$('#refresh-button').addEventListener('click',async()=>{await refresh();if(currentView==='users'||currentView==='audit')loadAdmin();});

function connectionState(){
  const healthy=snapshot&&!snapshot.stale&&snapshot.connected&&!connectionError;
  $('#connection-state').classList.toggle('disconnected',!healthy);
  $('#connection-state span').textContent=healthy?(snapshot.mode==='demo'?'نمایش زندهٔ دمو':'ارتباط زنده'):'اطلاعات زنده نیست';
  const banner=$('#connection-banner');banner.hidden=healthy;
  banner.textContent='ارتباط با مرکز تلفن قطع یا اطلاعات قدیمی است. اطلاعات زیر آخرین وضعیت دریافت‌شده است؛ کنترل تماس متوقف شده است.';
  if(snapshot){$('#last-updated').textContent=snapshot.updated_at?'آخرین دریافت '+new Date(snapshot.updated_at).toLocaleTimeString('fa-IR',{hour:'2-digit',minute:'2-digit',second:'2-digit'}):'هنوز اطلاعاتی دریافت نشده';}
}
function render(){
  if(!snapshot)return;connectionState();$('#demo-banner').hidden=snapshot.mode!=='demo';$('#capability-banner').hidden=!snapshot.warnings.length;$('#mode-footer').textContent=snapshot.mode==='demo'?'DEMO / SYNTHETIC DATA':'LIVE / OPERATOR PANEL';
  $('#header-date').textContent=new Date().toLocaleDateString('fa-IR',{weekday:'long',day:'numeric',month:'long'});
  const available=snapshot.extensions.filter(e=>e.state==='available').length;
  const waiting=snapshot.queues.reduce((a,q)=>a+q.waiting,0);
  const answered=snapshot.queues.reduce((a,q)=>a+q.answered,0), abandoned=snapshot.queues.reduce((a,q)=>a+q.abandoned,0);
  const rate=answered+abandoned?Math.round(answered/(answered+abandoned)*100):null;
  const callCount=new Set(snapshot.calls.map(c=>c.bridge||c.id)).size;
  const stats=[['phone','', 'ارتباط فعال',callCount,'ارتباط','از کانال‌های جاری مرکز تلفن'],['check','mint','داخلی آماده',available,'داخلی',`از ${fa(snapshot.extensions.length)} داخلی سازمان`],['queue','amber','در انتظار پاسخ',waiting,'تماس',`${fa(snapshot.queues.length)} صف در حال پایش`],['shield','violet','نرخ پاسخ صف‌ها',rate===null?'—':fa(rate),'٪','از آخرین شروع آمار صف']];
  $('#stats').innerHTML=stats.map(([sym,color,label,value,unit,note])=>`<article class="stat-card"><div class="stat-top"><span class="stat-label">${esc(label)}</span><span class="stat-icon ${color}">${icon(sym)}</span></div><div class="stat-number">${typeof value==='number'?fa(value):esc(value)}<small>${esc(unit)}</small></div><p class="stat-note">${esc(note)}</p></article>`).join('');
  $('#extension-count').textContent=fa(snapshot.extensions.length);$('#active-count').textContent=fa(snapshot.calls.length);$('#nav-call-count').textContent=fa(snapshot.calls.length);
  const groups=[...new Set(snapshot.extensions.map(e=>e.group))];const groupSelect=$('#group-filter'),selected=groupSelect.value;
  if(JSON.stringify(groups)!==groupSelect.dataset.groups){groupSelect.innerHTML='<option value="">همهٔ واحدها</option>'+groups.map(g=>`<option value="${esc(g)}">${esc(g)}</option>`).join('');groupSelect.value=selected;groupSelect.dataset.groups=JSON.stringify(groups);}
  renderExtensions();$('#queue-summary').innerHTML=snapshot.queues.map(q=>queueMarkup(q,false)).join('')||empty('صفی تعریف نشده است.');
  $('#queue-cards').innerHTML=snapshot.queues.map(q=>`<section class="panel queue-detail">${queueMarkup(q,true)}</section>`).join('')||empty('صفی در دسترس نیست.');
  $('#trunk-summary').innerHTML=trunksMarkup();$('#all-trunks').innerHTML=trunksMarkup();
  $('#board-calls').innerHTML=callsMarkup();$('#all-calls').innerHTML=callsMarkup();
}
function renderExtensions(){
  if(!snapshot)return;
  const query=$('#extension-search').value.trim().replace(/[۰-۹]/g,d=>String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d))).toLowerCase();
  const group=$('#group-filter').value;
  const entries=snapshot.extensions.filter(e=>(!query||[e.id,e.name,e.group].some(v=>v.toLowerCase().includes(query)))&&(!group||e.group===group)&&(currentState==='all'||(currentState==='favorite'?favorites.has(e.id):e.state===currentState)));
  const active=document.activeElement,focusedId=active?.closest('[data-extension]')?.dataset.extension,focusStar=active?.classList.contains('star-button');
  $('#extension-grid').innerHTML=entries.map(e=>`<article class="extension-card ${esc(e.state)}" data-extension="${esc(e.id)}"><button class="card-main" data-open="${esc(e.id)}" aria-label="${esc(e.name+'، داخلی '+e.id+'، '+states[e.state])}"><div class="card-top"><span class="extension-avatar">${esc(e.name[0])}</span><span class="extension-id">${fa(Number(e.id))}</span></div><div class="extension-name">${esc(e.name)}</div><div class="extension-group">${esc(e.group)}</div><div class="card-bottom">${stateLabel(e.state)}<span class="call-duration">${e.duration?duration(e.duration):'—'}</span></div></button><button class="star-button ${favorites.has(e.id)?'selected':''}" data-favorite="${esc(e.id)}" aria-label="${favorites.has(e.id)?'حذف از منتخب‌ها':'افزودن به منتخب‌ها'}" aria-pressed="${favorites.has(e.id)}">${icon('star')}</button></article>`).join('')||empty('داخلی مطابق این جست‌وجو پیدا نشد.');
  if(focusedId){const card=$(`[data-extension="${CSS.escape(focusedId)}"]`);if(card)$(focusStar?'.star-button':'.card-main',card)?.focus({preventScroll:true});}
}
function queueMarkup(q,detail){
  const total=q.answered+q.abandoned,rate=total?Math.round(q.answered/total*100):0;
  const filled=Math.round(rate/10);
  return `<div class="${detail?'':'queue-summary-item'}"><div class="queue-name"><span>${esc(q.name)} <small> / ${fa(Number(q.id))}</small></span><span class="waiting-badge ${q.waiting?'waiting':''}">${q.waiting?fa(q.waiting)+' منتظر':'بدون انتظار'}</span></div><div class="queue-metrics"><div><strong>${fa(q.answered)}</strong>پاسخ‌داده‌شده</div><div><strong>${fa(q.abandoned)}</strong>رهاشده</div><div><strong>${fa(q.hold)}<small> ثانیه</small></strong>میانگین انتظار</div></div><div class="queue-track" aria-label="نرخ پاسخ ${fa(rate)} درصد">${Array.from({length:10},(_,i)=>`<span class="${total?(i<filled?'filled':'missed'):''}"></span>`).join('')}</div><div class="queue-foot"><span>نرخ پاسخ ${total?fa(rate)+'٪':'—'}</span><span class="member-dots" aria-label="${fa(q.members.length)} عضو صف">${q.members.map(m=>`<i class="${m.paused?'paused':''}" title="${esc(m.name)}"></i>`).join('')}</span></div>${detail?`<h3>تماس‌گیرندگان منتظر</h3>${q.callers.length?`<div class="table-scroll"><table><thead><tr><th>نوبت</th><th>تماس‌گیرنده</th><th>انتظار</th></tr></thead><tbody>${q.callers.map(c=>`<tr><td>${fa(c.position)}</td><td class="number-cell">${esc(c.caller)}</td><td>${duration(c.wait)}</td></tr>`).join('')}</tbody></table></div>`:'<p class="modal-note">تماسی در انتظار نیست.</p>'}<h3>اعضای صف</h3><div class="member-list">${q.members.map(m=>`<div class="trunk-row"><span>${esc(m.name)}</span><small>${m.paused?'در استراحت':'فعال در صف'}</small></div>`).join('')||'<p class="modal-note">عضوی گزارش نشده است.</p>'}</div>`:''}</div>`;
}
function trunksMarkup(){return snapshot.trunks.map(t=>`<div class="trunk-row"><div><span class="section-symbol">${icon('network')}</span><span>${esc(t.name)}<br><small>${esc(t.id)}</small></span></div><span class="trunk-status ${esc(t.state)}"><i class="dot ${esc(t.state)}"></i>${t.state==='available'?'در دسترس':esc(states[t.state]||'نامشخص')}</span></div>`).join('')||empty('ترانکی در فهرست پیکربندی ثبت نشده است.');}
function callsMarkup(){
  if(!snapshot.calls.length)return empty('در حال حاضر ارتباط فعالی وجود ندارد.');
  return `<table><thead><tr><th>داخلی</th><th>تماس‌گیرنده</th><th>طرف ارتباط</th><th>وضعیت</th><th>مدت</th><th>کنترل تماس</th></tr></thead><tbody>${snapshot.calls.map(c=>`<tr data-call="${esc(c.id)}" draggable="${Boolean(c.can_control&&!connectionError)}"><td>${c.extension?fa(Number(c.extension)):'کانال بیرونی'}</td><td class="number-cell">${esc(c.caller||'—')}</td><td class="number-cell">${esc(c.peer||'—')}</td><td>${stateLabel(c.state)}</td><td>${duration(c.duration)}</td><td><div class="table-actions">${c.can_control&&!connectionError?`<button data-transfer="${esc(c.id)}">انتقال</button><button class="danger" data-hangup="${esc(c.id)}">پایان</button>`:'<span class="read-only">فقط مشاهده</span>'}</div></td></tr>`).join('')}</tbody></table>`;
}

function openModal(title,html){$('#modal-title').textContent=title;$('#modal-body').innerHTML=html;icons($('#modal'));if(!$('#modal').open)$('#modal').showModal();}
$('#modal-close').addEventListener('click',()=>{$('#modal').close();});
$('#modal').addEventListener('click',e=>{if(e.target===$('#modal')){const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close();}});
function usableControls(){return Boolean(snapshot&&snapshot.controls_enabled&&snapshot.connected&&!snapshot.stale&&!connectionError&&['operator','admin'].includes(user.role));}
function extensionModal(id){
  const e=snapshot.extensions.find(x=>x.id===id);if(!e)return;
  const canDial=usableControls()&&user.extension&&user.extension!==e.id;
  openModal('جزئیات داخلی',`<div class="detail-number">${fa(Number(e.id))}</div><h3 class="detail-name">${esc(e.name)}</h3>${stateLabel(e.state)}<dl class="detail-list"><div><dt>واحد سازمانی</dt><dd>${esc(e.group)}</dd></div><div><dt>پروتکل</dt><dd>${esc(e.technology)}</dd></div>${e.peer?`<div><dt>طرف ارتباط</dt><dd dir="ltr">${esc(e.peer)}</dd></div>`:''}<div><dt>داخلی شما</dt><dd>${esc(user.extension||'تخصیص داده نشده')}</dd></div></dl><p class="modal-note">${canDial?'ابتدا تلفن داخلی شما زنگ می‌خورد؛ با برداشتن گوشی به مقصد متصل می‌شوید.':'کنترل تماس به نقش مجاز، داخلی اختصاصی و فعال‌بودن کنترل در سرور نیاز دارد.'}</p><button id="dial-confirm" class="primary wide" ${canDial?'':'disabled'}>${icon('phone')}تماس از داخلی من</button>`);
  $('#dial-confirm').addEventListener('click',()=>confirmAction('dial','',id));
}
function confirmAction(action,callId,target=''){
  if(!usableControls()){toast('کنترل تماس در وضعیت فعلی در دسترس نیست.');return;}
  const call=snapshot.calls.find(c=>c.id===callId);if(action!=='dial'&&!call?.can_control){toast('کنترل این تماس در دسترسی شما نیست.');return;}
  const title={dial:'برقراری تماس داخلی',transfer:'انتقال تماس',hangup:'پایان تماس'}[action];
  const choose=action==='transfer'&&!target;
  openModal(title,`<p class="modal-note">${action==='hangup'?'با تأیید، کانال انتخاب‌شده پایان می‌یابد.':action==='dial'?`تلفن داخلی ${esc(user.extension)} زنگ می‌خورد و سپس به ${esc(target)} متصل می‌شود.`:target?`تماس به داخلی ${esc(target)} منتقل می‌شود.`:'داخلی مقصد را انتخاب کنید. انتقال از نوع مستقیم است.'}</p>${choose?`<label class="field-label" for="transfer-target">داخلی مقصد</label><select id="transfer-target" class="target-select">${snapshot.extensions.filter(e=>e.id!==call?.extension).map(e=>`<option value="${esc(e.id)}">${fa(Number(e.id))} — ${esc(e.name)}</option>`).join('')}</select>`:''}<div class="modal-actions"><button class="secondary" id="action-cancel">انصراف</button><button class="primary ${action==='hangup'?'danger':''}" id="action-confirm">تأیید ${esc(title)}</button></div><p class="error-text" id="action-error" role="alert"></p>`);
  $('#action-cancel').addEventListener('click',()=>$('#modal').close());
  $('#action-confirm').addEventListener('click',async()=>{
    if(pending)return;pending=true;$('#action-confirm').disabled=true;
    try{await api('actions',{action,target:choose?$('#transfer-target').value:target,call_id:callId});$('#modal').close();toast('درخواست به مرکز تلفن ارسال شد.');refresh();}
    catch(error){$('#action-error').textContent=error.message;}finally{pending=false;if($('#action-confirm'))$('#action-confirm').disabled=false;}
  });
}
document.addEventListener('click',event=>{
  const nav=event.target.closest('[data-view]');if(nav){switchView(nav.dataset.view);return;}
  const star=event.target.closest('[data-favorite]');if(star){const id=star.dataset.favorite;favorites.has(id)?favorites.delete(id):favorites.add(id);savePref('favorites',[...favorites]);renderExtensions();return;}
  const open=event.target.closest('[data-open]');if(open){extensionModal(open.dataset.open);return;}
  const transfer=event.target.closest('[data-transfer]');if(transfer){confirmAction('transfer',transfer.dataset.transfer);return;}
  const hangup=event.target.closest('[data-hangup]');if(hangup){confirmAction('hangup',hangup.dataset.hangup);return;}
  const disable=event.target.closest('[data-disable]');if(disable)disableUser(Number(disable.dataset.disable));
});
$('#extension-search').addEventListener('input',renderExtensions);$('#group-filter').addEventListener('change',renderExtensions);
$('#state-filters').addEventListener('click',event=>{const el=event.target.closest('[data-state]');if(!el)return;currentState=el.dataset.state;$$('[data-state]').forEach(x=>x.classList.toggle('active',x===el));renderExtensions();});
document.addEventListener('dragstart',event=>{const row=event.target.closest('tr[data-call]');if(!row||row.draggable===false)return;event.dataTransfer.setData('application/x-abrin-call',row.dataset.call);event.dataTransfer.effectAllowed='move';row.classList.add('dragging');});
document.addEventListener('dragend',()=>{$$('.dragging,.drop-target').forEach(el=>el.classList.remove('dragging','drop-target'));});
$('#extension-grid').addEventListener('dragover',event=>{const card=event.target.closest('[data-extension]');if(card&&usableControls()&&event.dataTransfer.types.includes('application/x-abrin-call')){event.preventDefault();card.classList.add('drop-target');}});
$('#extension-grid').addEventListener('dragleave',event=>{const card=event.target.closest('[data-extension]');if(card&&!card.contains(event.relatedTarget))card.classList.remove('drop-target');});
$('#extension-grid').addEventListener('drop',event=>{const card=event.target.closest('[data-extension]');if(!card)return;event.preventDefault();card.classList.remove('drop-target');confirmAction('transfer',event.dataTransfer.getData('application/x-abrin-call'),card.dataset.extension);});
async function switchView(name){
  if(!views[name]||(['users','audit'].includes(name)&&user?.role!=='admin'))return;
  currentView=name;$$('.content-view').forEach(v=>v.hidden=v.id!==name+'-view');$$('.nav-item[data-view]').forEach(v=>v.classList.toggle('active',v.dataset.view===name));
  $('#breadcrumb-title').textContent=views[name][0];$('#page-title').textContent=views[name][1];$('#page-subtitle').textContent=views[name][2];
  $('.sidebar').classList.remove('open');$('#menu-toggle').setAttribute('aria-expanded','false');
  if(['users','audit'].includes(name))await loadAdmin();
}
$('#menu-toggle').addEventListener('click',()=>{const open=$('.sidebar').classList.toggle('open');$('#menu-toggle').setAttribute('aria-expanded',String(open));});
$('#theme-button').addEventListener('click',()=>{theme=theme==='dark'?'light':'dark';savePref('theme',theme);applyPreferences();});
$('#density-button').addEventListener('click',()=>{compact=!compact;savePref('compact',compact);applyPreferences();});
$('#fullscreen-button').addEventListener('click',async()=>{try{document.fullscreenElement?await document.exitFullscreen():await document.documentElement.requestFullscreen();}catch{toast('نمایش تمام‌صفحه در این مرورگر در دسترس نیست.');}});
document.addEventListener('keydown',event=>{if(event.key==='/'&&!$('#modal').open&&user&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)){event.preventDefault();switchView('board');$('#extension-search').focus();}});
function settingsModal(){
  openModal('تنظیمات من',`<p class="modal-note">این تنظیمات فقط در مرورگر شما ذخیره می‌شود.</p><div class="settings-row"><label for="theme-select">پوسته</label><select id="theme-select"><option value="light">روشن</option><option value="dark">تیره</option></select></div><div class="settings-row"><label for="font-range">اندازهٔ نوشته‌ها</label><input id="font-range" type="range" min="12" max="16" value="${fontSize}"></div><div class="settings-row"><label for="compact-input">کارت‌های فشرده</label><input id="compact-input" type="checkbox" ${compact?'checked':''}></div><p class="modal-note settings-note">میان‌بر / برای جست‌وجوی داخلی‌ها</p>`);
  $('#theme-select').value=theme;$('#theme-select').addEventListener('change',e=>{theme=e.target.value;savePref('theme',theme);applyPreferences();});
  $('#font-range').addEventListener('input',e=>{fontSize=Number(e.target.value);savePref('fontSize',fontSize);applyPreferences();});
  $('#compact-input').addEventListener('change',e=>{compact=e.target.checked;savePref('compact',compact);applyPreferences();});
}
$('#settings-button').addEventListener('click',settingsModal);
$('#account-button').addEventListener('click',()=>{
  openModal('حساب کاربری',`<div class="account-info"><h3>${esc(user.username)}</h3><p>${esc(roles[user.role])} · داخلی ${esc(user.extension||'تخصیص داده نشده')}</p></div><button id="password-button" class="secondary wide" ${user.username==='demo-viewer'?'disabled':''}>تغییر رمز عبور</button><button id="logout-button" class="secondary wide">${icon('logout')}خروج از حساب</button>`);
  $('#logout-button').addEventListener('click',async()=>{try{await api('logout',{});showLogin();}catch(error){toast(error.message);}});
  $('#password-button').addEventListener('click',passwordModal);
});
function passwordModal(){
  openModal('تغییر رمز عبور',`<form id="password-form" class="modal-form"><label class="field-label" for="current-password">رمز فعلی</label><input id="current-password" type="password" autocomplete="current-password" dir="ltr" maxlength="256" required><label class="field-label" for="new-password">رمز جدید، حداقل ۱۲ نویسه</label><input id="new-password" type="password" autocomplete="new-password" dir="ltr" minlength="12" maxlength="256" required><p class="modal-note">با تغییر رمز، تمام نشست‌های این حساب بسته می‌شود.</p><p id="form-error" class="error-text" role="alert"></p><button class="primary wide">ذخیرهٔ رمز جدید</button></form>`);
  $('#password-form').addEventListener('submit',async e=>{e.preventDefault();const b=$('button',e.target);b.disabled=true;try{await api('password',{current:$('#current-password').value,password:$('#new-password').value});showLogin();toast('رمز تغییر کرد؛ با رمز جدید وارد شوید.');}catch(error){$('#form-error').textContent=error.message;}finally{b.disabled=false;}});
}
async function loadAdmin(){
  const container=currentView==='users'?$('#users-table'):$('#audit-table');
  try{
    if(currentView==='users'){
      const users=await api('users');container.innerHTML=`<table><thead><tr><th>نام کاربری</th><th>نقش</th><th>داخلی</th><th>وضعیت</th><th>عملیات</th></tr></thead><tbody>${users.map(u=>`<tr><td dir="ltr">${esc(u.username)}</td><td>${esc(roles[u.role])}</td><td>${esc(u.extension||'—')}</td><td>${u.active?'فعال':'غیرفعال'}</td><td>${u.active&&u.id!==user.id?`<button class="text-button" data-disable="${u.id}">غیرفعال کردن</button>`:'—'}</td></tr>`).join('')}</tbody></table>`;
    }else{
      const rows=await api('audit');const outcome={success:'موفق',accepted:'ارسال شد',denied:'رد دسترسی',rejected:'رد مرکز تلفن',unknown:'نامشخص',invalid:'نامعتبر'};
      const actions={login:'ورود',dial:'تماس',hangup:'پایان تماس',transfer:'انتقال',password:'تغییر رمز',create_user:'ایجاد کاربر',disable_user:'غیرفعال‌سازی'};
      container.innerHTML=rows.length?`<table><thead><tr><th>زمان</th><th>کاربر</th><th>عملیات</th><th>مقصد</th><th>نتیجه</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${esc(new Date(r.at*1000).toLocaleString('fa-IR'))}</td><td>${esc(r.actor)}</td><td>${esc(actions[r.action]||r.action)}</td><td>${esc(r.target)}</td><td><span class="audit-outcome">${esc(outcome[r.outcome]||r.outcome)}</span></td></tr>`).join('')}</tbody></table>`:empty('رویدادی ثبت نشده است.');
    }
  }catch(error){container.innerHTML=empty(error.message);}
}
$('#add-user').addEventListener('click',()=>{
  openModal('کاربر جدید',`<form id="user-form" class="modal-form"><label class="field-label" for="new-username">نام کاربری لاتین</label><input id="new-username" dir="ltr" autocomplete="off" pattern="[A-Za-z0-9_.-]{3,48}" minlength="3" maxlength="48" required><label class="field-label" for="user-password">رمز عبور، حداقل ۱۲ نویسه</label><input id="user-password" type="password" dir="ltr" autocomplete="new-password" minlength="12" maxlength="256" required><label class="field-label" for="new-role">نقش</label><select id="new-role"><option value="viewer">مشاهده‌گر</option><option value="operator">اپراتور</option><option value="admin">مدیر سیستم</option></select><p class="role-guide">مشاهده‌گر: نمایش وضعیت · اپراتور: کنترل داخلی خودش · مدیر: مدیریت کاربران و تمام کانال‌ها</p><label class="field-label" for="new-extension">داخلی اختصاصی، برای اپراتور الزامی است</label><input id="new-extension" dir="ltr" inputmode="numeric" pattern="[0-9]{2,8}" maxlength="8"><p class="error-text" id="form-error" role="alert"></p><button class="primary wide">ایجاد حساب</button></form>`);
  $('#user-form').addEventListener('submit',async event=>{event.preventDefault();const button=$('button',event.target);button.disabled=true;try{await api('users',{username:$('#new-username').value,password:$('#user-password').value,role:$('#new-role').value,extension:$('#new-extension').value});$('#modal').close();toast('حساب ایجاد شد.');loadAdmin();}catch(error){$('#form-error').textContent=error.message;}finally{button.disabled=false;}});
});
function disableUser(id){
  openModal('غیرفعال کردن حساب',`<p class="modal-note">تمام نشست‌های این کاربر بسته و ورود او متوقف می‌شود. بازیابی حساب در این نسخه از طریق مدیر سرور انجام می‌شود.</p><div class="modal-actions"><button class="secondary" id="disable-cancel">انصراف</button><button class="primary danger" id="disable-confirm">غیرفعال کن</button></div><p id="form-error" class="error-text" role="alert"></p>`);
  $('#disable-cancel').addEventListener('click',()=>$('#modal').close());$('#disable-confirm').addEventListener('click',async()=>{const b=$('#disable-confirm');b.disabled=true;try{await api(`users/${id}/disable`,{});$('#modal').close();loadAdmin();}catch(error){$('#form-error').textContent=error.message;}finally{b.disabled=false;}});
}
(async function boot(){try{const info=await api('public');$('#demo-login').hidden=!info.demo;if(info.authenticated)showApp(await api('me'));}catch{$('#login-error').textContent='سرور در دسترس نیست. دوباره صفحه را باز کنید.';}})();
