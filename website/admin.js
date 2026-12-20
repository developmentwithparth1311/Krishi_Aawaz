const records = [
  {id:'KA-24018', initials:'RJ', farmer:'Ramesh Jadhav', village:'Niphad', district:'Nashik', state:'Maharashtra', crop:'Onion', variety:'Summer onion', qty:50, grade:'A/B mixed', language:'Marathi', langCode:'MR', emoji:'◉', pickup:'Buyer pickup', urgency:'Within 48 hours', buyers:[['Vilas Patil','Pimpalgaon Baswant · pickup available','Quote received'],['Anil Shinde','Nashik Wholesale · capacity fit','Quote received'],['Suresh More','Lasalgaon · payment terms review','Review terms']], status:'ready', statusText:'Shortlist ready', updated:'12 min ago', count:'3 / 3', phase:'Summary prepared', events:[['✓','Farmer listing confirmed','50 qtl · minimum price recorded','09:42'],['✓','3 crop-matched buyers selected','Nashik · Pimpalgaon · Lasalgaon','09:43'],['✓','Buyer terms compared','Pickup, deductions and payment checked','09:45'],['✓','Provisional shortlist prepared','Farmer confirmation still required','09:46']]},
  {id:'KA-24017', initials:'GS', farmer:'Gurpreet Singh', village:'Mullanpur Dakha', district:'Ludhiana', state:'Punjab', crop:'Wheat', variety:'PBW 826', qty:120, grade:'FAQ · 11.5% moisture', language:'Punjabi', langCode:'PA', emoji:'◉', pickup:'Farmer transport', urgency:'Within 10 days', buyers:[['Harjit Grain Co.','Jagraon Mandi · capacity fit','Quote received'],['Gill Commission Agents','Khanna · payment timing check','Review terms'],['Punjab Harvest','Ludhiana Grain Market · matched','No response']], status:'review', statusText:'Terms to review', updated:'38 min ago', count:'2 / 3', phase:'Terms review', events:[['✓','Farmer listing confirmed','120 qtl · PBW 826 wheat','08:54'],['✓','3 nearby wheat buyers selected','Jagraon · Khanna · Ludhiana','08:55'],['!','Payment timing needs review','One quote exceeds stated preference','08:58'],['…','Shortlist awaiting review','No offer accepted','—']]},
  {id:'KA-24016', initials:'MR', farmer:'Meenakshi Rajendran', village:'Usilampatti', district:'Madurai', state:'Tamil Nadu', crop:'Tomato', variety:'Local hybrid', qty:30, grade:'Grade A · ripe', language:'Tamil', langCode:'TA', emoji:'◉', pickup:'Buyer pickup preferred', urgency:'Within 24 hours', buyers:[['Kannan Fresh Produce','Madurai Central · pickup available','Quote received'],['South Valley Traders','Oddanchatram · matched','Quote received'],['Mattuthavani Produce Co.','Mattuthavani · terms pending','Review terms']], status:'ready', statusText:'Shortlist ready', updated:'1 hr ago', count:'3 / 3', phase:'Summary prepared', events:[['✓','Farmer listing confirmed','30 qtl · sale needed within 24 hours','07:36'],['✓','3 tomato buyers selected','Nearby market and crop match','07:37'],['✓','Buyer terms normalized','Pickup and deductions included','07:39'],['✓','Provisional shortlist prepared','Localized summary queued in demo','07:40']]},
  {id:'KA-24015', initials:'LN', farmer:'Lakshmi Narayana', village:'Tenali', district:'Guntur', state:'Andhra Pradesh', crop:'Dried chilli', variety:'Teja Sannam', qty:20, grade:'FAQ · sun dried', language:'Telugu', langCode:'TE', emoji:'◉', pickup:'Farmer transport', urgency:'Within 5 days', buyers:[['Guntur Chilli Merchants','Guntur Chilli Yard · matched','Quote received'],['Tenali Agri Trade','Tenali · capacity fit','Quote received'],['Prathipadu Commission Co.','Prathipadu · quote pending','No response']], status:'intake', statusText:'Intake confirmed', updated:'3 hr ago', count:'2 / 3', phase:'Buyer calls in demo', events:[['✓','Farmer intake confirmed','20 qtl · Teja Sannam chilli','06:12'],['✓','Crop-matched buyers selected','Guntur · Prathipadu · Tenali','06:13'],['↗','Buyer call examples dispatched','Independent demo call lanes','06:14'],['…','Waiting on remaining terms','No shortlist prepared yet','—']]}
];

const statusClass = {ready:'ready',review:'review',intake:'intake'};
let activeFilter='all';
let selectedId=records[0].id;
const table = document.querySelector('#callsTable');
const fmt = value => new Intl.NumberFormat('en-IN').format(value);

function renderTable(){
  const query=document.querySelector('#searchInput').value.trim().toLowerCase();
  const visible=records.filter(r=>(activeFilter==='all'||r.status===activeFilter)&&`${r.farmer} ${r.crop} ${r.village} ${r.district} ${r.id}`.toLowerCase().includes(query));
  table.innerHTML=visible.map(r=>`<tr data-id="${r.id}" class="${r.id===selectedId?'selected':''}" tabindex="0" aria-label="Open ${r.farmer} call details">
    <td><div class="farmer-cell"><span class="row-avatar ${r.langCode.toLowerCase()}">${r.initials}</span><span><b>${r.farmer}</b><small>${r.id} · ${r.district}</small></span></div></td>
    <td><div class="listing-cell"><b>${r.crop}</b><small>${r.qty} qtl · ${r.village}</small></div></td>
    <td><span class="lang">${r.langCode}</span></td><td><span class="buyer-count">${r.count.split(' / ')[0]} <small>/ ${r.count.split(' / ')[1]}</small></span></td>
    <td><span class="status-pill ${statusClass[r.status]}">● ${r.statusText}</span></td><td class="time-cell">${r.updated}</td><td class="row-open">›</td></tr>`).join('');
  document.querySelector('#tableCount').textContent=`Showing ${visible.length} sample record${visible.length===1?'':'s'}`;
  table.querySelectorAll('tr').forEach(row=>{row.addEventListener('click',()=>selectRecord(row.dataset.id));row.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();selectRecord(row.dataset.id)}})});
}

function selectRecord(id){
  selectedId=id;const r=records.find(item=>item.id===id);if(!r)return;
  renderTable();
  document.querySelector('#detailTitle').textContent=`${r.district} ${r.crop.toLowerCase()} listing`;
  document.querySelector('#detailStatus').className=`status-pill ${statusClass[r.status]}`;
  document.querySelector('#detailStatus').textContent=`● ${r.statusText}`;
  document.querySelector('#detailCallId').textContent=`CALL · ${r.id}`;
  document.querySelector('#farmerAvatar').textContent=r.initials;
  document.querySelector('#farmerName').textContent=r.farmer;
  document.querySelector('#farmerLocation').textContent=`${r.village}, ${r.district} · ${r.state}`;
  document.querySelector('#farmerLang').textContent=r.langCode;
  document.querySelector('#cropTitle').textContent=r.variety;
  document.querySelector('#cropAmount').textContent=`${r.qty} quintals · ${r.grade}`;
  document.querySelector('#pickupPreference').textContent=r.pickup;
  document.querySelector('#urgencyValue').textContent=r.urgency;
  document.querySelector('#buyerCount').textContent=`${r.count.split(' / ')[0]} contacted`;
  document.querySelector('#buyerList').innerHTML=r.buyers.map((b,i)=>`<div class="buyer-entry"><span class="buyer-dot">${String.fromCharCode(65+i)}</span><div><b>${b[0]}</b><small>${b[1]}</small></div><span class="buyer-response ${b[2]==='No response'||b[2]==='Review terms'?'pending':''}">${b[2]}</span></div>`).join('');
  document.querySelector('#timeline').innerHTML=r.events.map((e,i)=>`<div class="timeline-entry ${e[0]==='…'?'pending':''}"><span class="timeline-marker">${e[0]}</span><div><b>${e[1]}</b><small>${e[2]}</small></div><time>${e[3]}</time></div>`).join('');
}

function renderEvents(){
 const events=[['✓','Farmer intake confirmed','Ramesh Jadhav · Onion · Nashik','09:42',''],['⌁','Buyer terms received','2 of 3 responses · Nashik scenario','09:45','amber'],['☷','Shortlist prepared','Provisional options · farmer decision pending','09:46','blue'],['↗','Buyer calls dispatched','Guntur chilli scenario · sample run','06:14','']];
 document.querySelector('#eventList').innerHTML=events.map(e=>`<div class="event-entry"><span class="event-icon ${e[4]}">${e[0]}</span><div><b>${e[1]}</b><small>${e[2]}</small></div><time>${e[3]}</time></div>`).join('');
}

document.querySelector('#searchInput').addEventListener('input',renderTable);
document.querySelectorAll('.filter').forEach(button=>button.addEventListener('click',()=>{document.querySelector('.filter.active')?.classList.remove('active');button.classList.add('active');activeFilter=button.dataset.filter;renderTable()}));
document.querySelector('#exportCsv').addEventListener('click',()=>{
 const headers=['Call ID','Farmer','Village','District','State','Crop','Quantity quintals','Grade','Language','Buyer calls','Status','Updated'];
 const rows=records.map(r=>[r.id,r.farmer,r.village,r.district,r.state,r.crop,r.qty,r.grade,r.language,r.count,r.statusText,r.updated]);
 const csv=[headers,...rows].map(row=>row.map(value=>`"${String(value).replaceAll('"','""')}"`).join(',')).join('\r\n');
 const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));link.download='krishi-awaaz-sample-calls.csv';link.click();URL.revokeObjectURL(link.href);showToast('Sample call records exported');
});
function showToast(message){const toast=document.querySelector('#toast');toast.textContent=message;toast.classList.add('show');setTimeout(()=>toast.classList.remove('show'),2400)}
document.querySelector('#activityToggle').addEventListener('click',()=>{document.querySelector('#activity').scrollIntoView({behavior:'smooth',block:'center'});showToast('Activity log shows sample workflow events')});
document.querySelector('#viewAllEvents').addEventListener('click',()=>showToast('All available sample events are shown'));
document.querySelector('#menuButton').addEventListener('click',()=>document.querySelector('.sidebar').classList.toggle('mobile-open'));
document.querySelectorAll('.side-link[href^="#"]').forEach(link=>link.addEventListener('click',()=>document.querySelector('.sidebar').classList.remove('mobile-open')));
renderTable();renderEvents();selectRecord(selectedId);
