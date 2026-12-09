const $ = (s, root=document) => root.querySelector(s);
const $$ = (s, root=document) => [...root.querySelectorAll(s)];
let currentUser = null, editingListingId = null, exchangeFilter = 'all', searchTimer;
const categoryIcons = {Books:'▤',Electronics:'⌁',Stationery:'✎','Lab Equipment':'⚗',Furniture:'▱',Sports:'⚽',Other:'✳'};

async function api(url, options={}) {
  const config={credentials:'same-origin',...options,headers:{'Content-Type':'application/json',...(options.headers||{})}};
  const response=await fetch(url,config); let data={};
  try{data=await response.json()}catch(_e){}
  if(!response.ok) throw new Error(data.error||'Something went wrong. Please try again.');
  return data;
}
function toast(message,type='success'){
  const el=document.createElement('div');el.className=`toast ${type==='error'?'error':''}`;el.textContent=message;$('#toastRegion').append(el);setTimeout(()=>el.remove(),3500);
}
function escapeHTML(value='') {return String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function showView(name){
  const target=$(`#view-${name}`);if(!target)return;
  $$('.view').forEach(v=>v.classList.toggle('active',v===target));
  $$('.nav-link').forEach(b=>b.classList.toggle('active',b.dataset.view===name));
  $('.desktop-nav').classList.remove('open');window.scrollTo({top:0,behavior:'smooth'});
  if(name==='overview')loadOverview();if(name==='explore')loadListings();if(name==='my-listings')loadMyListings();if(name==='exchanges')loadExchanges();if(name==='colleges')loadColleges();if(name==='impact')loadImpact();if(name==='profile')loadProfile();
}
function openModal(id){$(`#${id}`).classList.remove('hidden');document.body.style.overflow='hidden'}
function closeModal(id){$(`#${id}`).classList.add('hidden');document.body.style.overflow=''}
function openAuth(mode='login'){
  setAuthMode(mode);openModal('authModal');
}
function setAuthMode(mode){
  const registering=mode==='register';$('#registerFields').classList.toggle('hidden',!registering);
  $('#authName').required=registering;$('#authCollege').required=registering;
  $('#showLogin').classList.toggle('active',!registering);$('#showRegister').classList.toggle('active',registering);
  $('#authEyebrow').textContent=registering?'JOIN THE CAMPUS CIRCLE':'WELCOME BACK';
  $('#authTitle').textContent=registering?'Make room for good things.':'Good to have you here.';
  $('#authSubtitle').textContent=registering?'Create your account and start sharing.':'Log in to continue sharing useful things.';
  $('#authSubmit').textContent=registering?'Create my account':'Log in';
  $('#authForm').dataset.mode=mode;
}
function setUser(user){currentUser=user;$('#loginOpen').classList.toggle('hidden',!!user);$('#registerOpen').classList.toggle('hidden',!!user);$('#userMenu').classList.toggle('hidden',!user);if(user){$('#avatarButton').textContent=(user.name||'U').trim().charAt(0).toUpperCase();$('#menuUserName').textContent=user.name;}}
async function refreshSession(){try{setUser(await api('/api/me'))}catch(_e){setUser(null)}}
async function requireAuth(action){if(!currentUser){openAuth('login');toast('Log in to continue.','error');return false}return true}
function listingCard(item,owner=false){
 const title=escapeHTML(item.title),desc=escapeHTML(item.description||'No description provided.'),category=escapeHTML(item.category),condition=escapeHTML(item.condition),college=escapeHTML(item.owner_college||''),name=escapeHTML(item.owner_name||'You');
 let actions='';
 if(owner){actions=`<button class="btn btn-soft" data-edit-listing="${item.id}">Edit</button><button class="btn btn-soft danger-text" data-delete-listing="${item.id}">Delete</button>`}
 else if(currentUser&&item.user_id!==currentUser.id){actions=`<button class="btn btn-primary" data-request-listing="${item.id}">Request exchange ↗</button>`}
 else if(!currentUser){actions=`<button class="btn btn-soft" data-request-listing="${item.id}">Log in to request</button>`}
 return `<article class="listing-card glass"><div class="listing-top"><span class="category-pill">${category}</span><span class="status-pill">Available</span></div><div class="listing-symbol">${categoryIcons[item.category]||'✳'}</div><h3>${title}</h3><p class="listing-desc">${desc}</p><div class="listing-meta"><span><strong>${condition}</strong></span><span>${owner?'Your listing':name}</span></div><div class="listing-meta"><span>${owner?'Visible to everyone':college}</span><span>#${item.id}</span></div>${actions?`<div class="listing-actions">${actions}</div>`:''}</article>`;
}
function renderListings(container,items,owner=false){container.innerHTML=items.length?items.map(i=>listingCard(i,owner)).join(''):'<div class="empty-state glass">Nothing here just yet. Check back soon, or be the first to share something.</div>';}
async function loadOverview(){
 try{const [stats,items]=await Promise.all([api('/api/platform-stats'),api('/api/listings')]);$$('[data-stat]').forEach(el=>el.textContent=(stats[el.dataset.stat]??0).toLocaleString());renderListings($('#featuredListings'),items.slice(0,3));}
 catch(e){$('#featuredListings').innerHTML='<div class="empty-state glass">Unable to load listings right now.</div>';}
}
async function loadListings(){
 const params=new URLSearchParams();const q=$('#searchInput').value.trim(),cat=$('#categoryFilter').value;if(q)params.set('q',q);if(cat&&cat!=='All')params.set('category',cat);
 try{const items=await api('/api/listings?'+params.toString());$('#listingCount').textContent=`${items.length} ${items.length===1?'resource':'resources'} found`;renderListings($('#allListings'),items)}catch(e){$('#allListings').innerHTML=`<div class="empty-state glass">${escapeHTML(e.message)}</div>`}
}
async function loadMyListings(){if(!await requireAuth())return;try{const items=await api('/api/my-listings');renderListings($('#myListings'),items,true)}catch(e){toast(e.message,'error')}}
function openListingModal(item=null){if(!currentUser){openAuth('login');toast('Create an account or log in to list an item.','error');return}editingListingId=item?.id||null;$('#listingModalTitle').textContent=item?'Edit your listing.':'List an item.';const f=$('#listingForm');f.reset();if(item){f.elements.title.value=item.title;f.elements.category.value=item.category;f.elements.condition.value=item.condition;f.elements.description.value=item.description||'';$('#listingSubmit').textContent='Save changes'}else $('#listingSubmit').textContent='Publish listing';openModal('listingModal')}
async function loadExchanges(){if(!await requireAuth())return;try{const items=await api('/api/exchanges');const filtered=items.filter(x=>exchangeFilter==='all'||(exchangeFilter==='incoming'?x.owner_id===currentUser.id:x.requester_id===currentUser.id));const host=$('#exchangeList');if(!filtered.length){host.innerHTML='<div class="empty-state glass">No exchange activity yet. Explore the marketplace to find something useful.</div>';return}host.innerHTML=filtered.map(x=>{const incoming=x.owner_id===currentUser.id;const person=incoming?x.requester_name:x.owner_name;let controls='';if(incoming&&x.status==='pending')controls=`<button class="btn btn-primary" data-exchange="${x.id}" data-status="accepted">Accept</button><button class="btn btn-soft" data-exchange="${x.id}" data-status="rejected">Decline</button>`;if(x.status==='accepted')controls=`<button class="btn btn-primary" data-exchange="${x.id}" data-status="completed">Mark completed</button>`;return `<article class="exchange-card glass"><div class="exchange-icon">↔</div><div class="exchange-info"><h3>${escapeHTML(x.title)}</h3><p>${incoming?'Request from':'Requested from'} <b>${escapeHTML(person)}</b> · ${escapeHTML(incoming?x.requester_college:x.owner_college)}<br>${incoming?'You own this listing':'You requested this item'} · ${new Date(x.created_at+'Z').toLocaleDateString()}</p></div><span class="status-pill ${x.status}">${escapeHTML(x.status)}</span><div class="exchange-controls">${controls}</div></article>`}).join('')}
 catch(e){toast(e.message,'error')}}
async function loadColleges(){try{const rows=await api('/api/colleges');$('#collegeGrid').innerHTML=rows.length?rows.map(c=>`<article class="college-card glass"><div class="college-emblem">⌂</div><h3>${escapeHTML(c.college)}</h3><div class="college-numbers"><div><strong>${c.members}</strong><small>Members</small></div><div><strong>${c.available_items}</strong><small>Available items</small></div></div></article>`).join(''):'<div class="empty-state glass">No college communities yet. Register to add your college to the loop.</div>'}catch(e){toast(e.message,'error')}}
async function loadImpact(){if(!await requireAuth())return;try{const d=await api('/api/dashboard');$('#impactExchangeTotal').textContent=d.completed_exchanges;$('#impactListings').textContent=d.total_listings;$('#impactShared').textContent=d.items_shared_by_you;$('#impactPeople').textContent=d.people_impacted;$('#impactCo2').textContent=`${d.estimated_co2_saved_kg} kg`;$('#impactGreeting').textContent=d.completed_exchanges?`You've helped keep ${d.completed_exchanges} exchange${d.completed_exchanges===1?'':'s'} moving.`:'Your impact starts with one exchange.'}catch(e){toast(e.message,'error')}}
async function loadProfile(){if(!await requireAuth())return;try{const u=await api('/api/me');setUser(u);$('#profileInitial').textContent=u.name.charAt(0).toUpperCase();$('#profileName').value=u.name;$('#profileEmail').value=u.email;$('#profileCollege').value=u.college;$('#profileBio').value=u.bio||''}catch(e){toast(e.message,'error')}}

// Navigation and entry points
$$('[data-view]').forEach(b=>b.addEventListener('click',()=>showView(b.dataset.view)));
$$('[data-go]').forEach(b=>b.addEventListener('click',()=>showView(b.dataset.go)));
$('#loginOpen').addEventListener('click',()=>openAuth('login'));$('#registerOpen').addEventListener('click',()=>openAuth('register'));
$('#heroListButton').addEventListener('click',()=>openListingModal());$('#ctaListButton').addEventListener('click',()=>openListingModal());$('#exploreListButton').addEventListener('click',()=>openListingModal());$('#myListAdd').addEventListener('click',()=>openListingModal());
$('#showLogin').addEventListener('click',()=>setAuthMode('login'));$('#showRegister').addEventListener('click',()=>setAuthMode('register'));
$$('[data-close]').forEach(b=>b.addEventListener('click',()=>closeModal(b.dataset.close)));
$$('.modal-backdrop').forEach(m=>m.addEventListener('click',e=>{if(e.target===m)closeModal(m.id)}));
$('#mobileMenu').addEventListener('click',()=>$('.desktop-nav').classList.toggle('open'));
$('#avatarButton').addEventListener('click',()=>$('#userDropdown').classList.toggle('hidden'));
document.addEventListener('click',e=>{if(!e.target.closest('#userMenu'))$('#userDropdown').classList.add('hidden')});
$('#logoutButton').addEventListener('click',async()=>{try{await api('/api/logout',{method:'POST'});setUser(null);showView('overview');toast('You are logged out.')}catch(e){toast(e.message,'error')}});
$('#themeToggle').addEventListener('click',toggleTheme);$('#settingsTheme').addEventListener('click',toggleTheme);
function toggleTheme(){document.body.classList.toggle('dark');const on=document.body.classList.contains('dark');localStorage.setItem('ecoloop-theme',on?'dark':'light');$('#settingsTheme').classList.toggle('on',on)}
if(localStorage.getItem('ecoloop-theme')==='dark'){document.body.classList.add('dark');$('#settingsTheme').classList.add('on')}
$('#searchInput').addEventListener('input',()=>{clearTimeout(searchTimer);searchTimer=setTimeout(loadListings,250)});$('#categoryFilter').addEventListener('change',loadListings);$('#clearFilters').addEventListener('click',()=>{$('#searchInput').value='';$('#categoryFilter').value='All';loadListings()});
$$('[data-exchange-filter]').forEach(b=>b.addEventListener('click',()=>{exchangeFilter=b.dataset.exchangeFilter;$$('[data-exchange-filter]').forEach(x=>x.classList.toggle('active',x===b));loadExchanges()}));

$('#authForm').addEventListener('submit',async e=>{e.preventDefault();const f=e.currentTarget,mode=f.dataset.mode;const data=Object.fromEntries(new FormData(f).entries());try{const result=await api(mode==='register'?'/api/register':'/api/login',{method:'POST',body:JSON.stringify(data)});setUser(result.user);closeModal('authModal');f.reset();toast(mode==='register'?'Your EcoLoop account is ready.':'Welcome back!');showView('overview')}catch(err){toast(err.message,'error')}});
$('#listingForm').addEventListener('submit',async e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.currentTarget).entries());try{await api(editingListingId?`/api/listings/${editingListingId}`:'/api/listings',{method:editingListingId?'PUT':'POST',body:JSON.stringify(data)});closeModal('listingModal');toast(editingListingId?'Listing updated.':'Your item has been published.');editingListingId=null;loadMyListings();loadOverview();loadListings()}catch(err){toast(err.message,'error')}});
$('#profileForm').addEventListener('submit',async e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.currentTarget).entries());try{const result=await api('/api/profile',{method:'PUT',body:JSON.stringify(data)});setUser(result.user);toast(result.message);loadProfile()}catch(err){toast(err.message,'error')}});
$('#passwordForm').addEventListener('submit',async e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.currentTarget).entries());try{const result=await api('/api/password',{method:'PUT',body:JSON.stringify(data)});e.currentTarget.reset();toast(result.message)}catch(err){toast(err.message,'error')}});

document.addEventListener('click',async e=>{
 const req=e.target.closest('[data-request-listing]');if(req){if(!await requireAuth())return;try{const r=await api('/api/exchanges',{method:'POST',body:JSON.stringify({listing_id:Number(req.dataset.requestListing)})});toast(r.message);req.disabled=true;req.textContent='Request sent';}catch(err){toast(err.message,'error')}return}
 const edit=e.target.closest('[data-edit-listing]');if(edit){try{const items=await api('/api/my-listings');const item=items.find(x=>x.id===Number(edit.dataset.editListing));if(item)openListingModal(item)}catch(err){toast(err.message,'error')}return}
 const del=e.target.closest('[data-delete-listing]');if(del){if(!confirm('Delete this listing and its related exchange requests?'))return;try{const r=await api(`/api/listings/${del.dataset.deleteListing}`,{method:'DELETE'});toast(r.message);loadMyListings();loadOverview()}catch(err){toast(err.message,'error')}return}
 const action=e.target.closest('[data-exchange]');if(action){try{const r=await api(`/api/exchanges/${action.dataset.exchange}`,{method:'PUT',body:JSON.stringify({status:action.dataset.status})});toast(r.message);loadExchanges();loadOverview()}catch(err){toast(err.message,'error')}}
});

(async function init(){await refreshSession();await loadOverview();})();
