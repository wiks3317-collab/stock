const RAW={TW:{
"電子":{"伺服器":"2317 鴻海,2382 廣達,3231 緯創,6669 緯穎,2356 英業達,3706 神達,2376 技嘉,2353 宏碁","散熱":"3017 奇鋐,3324 雙鴻,6230 尼得科超眾,3653 健策,2421 建準","記憶體":"2408 南亞科,2344 華邦電,2337 旺宏,8299 群聯,3260 威剛","載板":"3037 欣興,8046 南電,3189 景碩,2368 金像電","被動元件":"2327 國巨,2492 華新科,2456 奇力新,3026 禾伸堂","封測":"3711 日月光投控,6239 力成,2449 京元電子,6257 矽格","晶圓製造":"2330 台積電,2303 聯電,5347 世界,6770 力積電,3105 穩懋","IP 專利":"3443 創意,3661 世芯-KY,6531 愛普*,3035 智原,6643 M31","IC 設計":"2454 聯發科,3034 聯詠,2379 瑞昱,4966 譜瑞-KY,6415 矽力*-KY","網通":"2345 智邦,2412 中華電,4906 正文,6285 啟碁,3704 合勤控","組裝代工":"4938 和碩,2324 仁寶,2301 光寶科","面板光電":"2409 友達,3481 群創,3008 大立光,2393 億光"},
"生技醫療":{"新藥":"4743 合一,6446 藥華藥,4162 智擎,6547 高端疫苗","醫材":"1795 美時,4126 太醫,4736 泰博,4104 佳醫"},
"傳產":{"鋼鐵":"2002 中鋼,2014 中鴻,2027 大成鋼,2006 東和鋼鐵","塑化":"1301 台塑,1303 南亞,1326 台化,6505 台塑化","食品":"1216 統一,1227 佳格,1210 大成"},
"運輸":{"航運":"2603 長榮,2609 陽明,2615 萬海","航空":"2610 華航,2618 長榮航,2646 星宇航空"},
"百貨零售":{"百貨":"2903 遠百,5904 寶雅,2912 統一超,8454 富邦媒"},
"金融":{"金控":"2881 富邦金,2882 國泰金,2891 中信金,2886 兆豐金,2884 玉山金"}},
US:{
"科技":{"AI 晶片":"NVDA NVIDIA,AMD AMD,AVGO Broadcom,MRVL Marvell,ARM Arm","雲端軟體":"MSFT Microsoft,CRM Salesforce,NOW ServiceNow,SNOW Snowflake,ORCL Oracle","半導體設備":"ASML ASML,AMAT Applied Materials,LRCX Lam Research,KLAC KLA","記憶體":"MU Micron,WDC Western Digital,STX Seagate","伺服器散熱":"SMCI Super Micro,DELL Dell,VRT Vertiv,HPE HPE"},
"生技醫療":{"大型藥廠":"LLY Eli Lilly,JNJ J&J,PFE Pfizer,MRK Merck,ABBV AbbVie","生技新藥":"AMGN Amgen,GILD Gilead,VRTX Vertex,REGN Regeneron,MRNA Moderna"},
"運輸":{"航空":"DAL Delta,UAL United,AAL American,LUV Southwest","物流鐵路":"UPS UPS,FDX FedEx,UNP Union Pacific,CSX CSX"},
"零售百貨":{"零售":"WMT Walmart,COST Costco,TGT Target,HD Home Depot,AMZN Amazon"},
"金融":{"銀行支付":"JPM JPMorgan,BAC BofA,GS Goldman,MS Morgan Stanley,V Visa"}}};
const $=id=>document.getElementById(id);
const esc=x=>String(x==null?'':x).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let mkt='TW',ind='',q='',liveOn=true,fav=[],sortKey='score',sortDir=-1,DATA_VER=0,RENDER_SIG='';
try{fav=JSON.parse(localStorage.getItem('fav')||'[]')}catch(e){}
const S={};
function rng(a){return()=>{a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
function hs(s){let h=7;for(const c of s)h=Math.imul(h^c.charCodeAt(0),16777619);return h>>>0}
function mk(m,code,name,i,sub){const r=rng(hs(code)),us=m=='US';let p=us?30+r()*400:15+r()*500,k=[],tr=(r()-.45)*.004,bv=us?(2+r()*30)*1e6:500+r()*40000;const d=new Date();
 for(let n=0;n<130;n++){const o=p,ret=tr+(r()-.5)*.035,c=o*(1+ret),h=Math.max(o,c)*(1+r()*.01),l=Math.min(o,c)*(1-r()*.01);p=c;
  const dt=new Date(d-(129-n)*864e5*1.45);k.push({o,h,l,c,v:bv*(.6+r()*.8)*(1+Math.abs(ret)*18),t:dt.toISOString().slice(0,10)})}
 const s={m,code,name,i,sub,k,r:hs(code)};S[m+code]=s;return s}
const TREE={TW:{},US:{}};
for(const m in RAW)for(const i in RAW[m]){TREE[m][i]={};for(const sub in RAW[m][i]){TREE[m][i][sub]=RAW[m][i][sub].split(',').map(x=>{const j=x.indexOf(' ');return mk(m,x.slice(0,j),x.slice(j+1),i,sub)})}}
const ma=(k,n,i)=>i<n-1?null:k.slice(i-n+1,i+1).reduce((a,b)=>a+b.c,0)/n;
function ind_(s){if(s.snap){const k=s.k;s.p=k[1].c;s.pv=k[0].c;s.chg=s.pv?(s.p/s.pv-1)*100:0;s.vr=1;s.m5=s.m20=s.m60=NaN;s.rsi=s.kd=50;s.bull=false;s.score=(s.tp||0)*50+Math.min(Math.abs(s.chg),10)*6;s.tags=[];if(s.chg>3)s.tags.push("強漲");if(s.chg<-3)s.tags.push("急跌");return}const k=s.k,n=k.length-1,c=k[n].c;s.p=c;s.pv=k[n-1].c;s.chg=(c/s.pv-1)*100;
 s.m5=ma(k,5,n);s.m20=ma(k,20,n);s.m60=ma(k,60,n);
 const av=k.slice(n-20,n).reduce((a,b)=>a+b.v,0)/20;s.vr=k[n].v/av;
 let g=0,l=0;for(let i=n-13;i<=n;i++){const d=k[i].c-k[i-1].c;d>0?g+=d:l-=d}s.rsi=100-100/(1+g/(l||1e-9));
 const w=k.slice(n-8),hh=Math.max(...w.map(x=>x.h)),ll=Math.min(...w.map(x=>x.l));s.kd=(c-ll)/(hh-ll||1)*100;
 s.bull=c>s.m5&&s.m5>s.m20&&s.m20>s.m60;
 s.score=Math.min(s.vr,3)*30+Math.min(Math.abs(s.chg),10)*4+(c>s.m5?10:0)+(c>s.m20?10:0)+(s.m5>s.m20?10:0)+(s.bull?10:0);
 s.tags=[];if(s.vr>1.5)s.tags.push('爆量');if(s.chg>3)s.tags.push('強漲');if(s.chg<-3)s.tags.push('急跌');if(s.bull)s.tags.push('多頭排列');if(s.rsi>70)s.tags.push('RSI過熱');if(s.rsi<30)s.tags.push('RSI超賣')}
const all=()=>Object.values(S);
function recalc(){all().forEach(ind_)}recalc();
const cls=(s,v)=>(s.m!='US'?v>=0:v<0)?'up':'dn'; // 台股、匯率、加密貨幣、全球市場：紅漲綠跌；美股：綠漲紅跌
const col=(m,up)=>getComputedStyle(document.documentElement).getPropertyValue((m!='US')==up?'--up':'--dn').trim();
const f2=n=>n.toLocaleString('en',{minimumFractionDigits:2,maximumFractionDigits:2});
const fv=s=>{const v=s.k[s.k.length-1].v;return s.m=='TW'?Math.round(v).toLocaleString()+' 張':(v/1e6).toFixed(1)+'M 股'};
function row(s,i){const st=fav.includes(s.m+s.code),key=s.m+s.code;return `<tr class="r" tabindex="0" data-k="${esc(key)}" aria-label="${esc(s.code)} ${esc(s.name)}，按 Enter 看詳情"><td><button type="button" class="star ${st?'on':''}" data-f="${esc(key)}" aria-pressed="${st}" aria-label="${st?'取消自選':'加入自選'} ${esc(s.code)} ${esc(s.name)}">${st?'★':'☆'}</button>${i?`<span class="rk">${i}</span>`:''}<span class="cd">${esc(s.code)}</span>${esc(s.name)}${s.tags.slice(0,2).map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</td><td class="${cls(s,s.chg)}">${f2(s.p)}</td><td class="${cls(s,s.chg)}">${s.chg>=0?'▲':'▼'} ${Math.abs(s.chg).toFixed(2)}%</td><td>${fv(s)}</td><td>${Math.round(s.score)}</td></tr>`}
const SORTS={p:s=>s.p,chg:s=>s.chg,v:s=>s.k[s.k.length-1].v,score:s=>s.score};
const sortRows=a=>[...a].sort((x,y)=>((SORTS[sortKey](x)-SORTS[sortKey](y))||0)*sortDir);
const th=()=>'<div class="tw"><table><tr><th scope="col">股票</th>'+[['p','現價'],['chg','漲跌幅'],['v','成交量'],['score','熱度']].map(([k,t])=>`<th scope="col" aria-sort="${sortKey==k?(sortDir<0?'descending':'ascending'):'none'}"><button type="button" class="sort" data-sort="${k}" aria-label="依${t}排序">${t}${sortKey==k?(sortDir<0?' ▼':' ▲'):''}</button></th>`).join('')+'</tr>';
function render(){if(mkt=='CAL')return renderCal();if(FIN[mkt])return renderFin();SIG='';
 const sig=[mkt,ind,q,fav.join(','),DATA_VER,sortKey,sortDir,CHU,CHK,CHETF,CHLOAD].join('|');
 if(sig==RENDER_SIG&&$('main').firstChild)return;RENDER_SIG=sig;
 const m=$('main'),T=TREE[mkt];
 $('inds').innerHTML=['🔥 全市場熱門','⭐ 自選',...(mkt=='TW'?['🏛 三大法人']:[]),...Object.keys(T)].map(x=>`<button class="chip ${x==ind?'on':''}" data-i="${esc(x)}" aria-pressed="${x==ind}">${esc(x.replace(/^[^\p{L}\p{N}]+/u,''))}</button>`).join('');
 let h='';
 if(q){const r=sortRows(all().filter(s=>s.m==mkt&&(s.code+s.name).toLowerCase().includes(q.toLowerCase()))).slice(0,50);h=`<div class="sec"><h2>搜尋結果（${r.length}） <small style="color:var(--mu)">搜尋範圍：精選名單與全市場名單（本地資料）</small></h2>${th()}${r.map(s=>row(s)).join('')}</table></div></div>`}
 else if(ind=='🔥 全市場熱門'){const r=sortRows(all().filter(s=>s.m==mkt)).slice(0,20);h=`<div class="sec"><h2>${mkt=='TW'?'台股':'美股'}全市場熱門 Top 20</h2>${th()}${r.map((s,i)=>row(s,i+1)).join('')}</table></div></div>`}
 else if(ind=='🏛 三大法人'&&mkt=='TW'){h=chipsHtml()}
  else if(ind=='⭐ 自選'){const r=sortRows(all().filter(s=>fav.includes(s.m+s.code)));h=`<div class="sec"><h2>自選股（${r.length}）</h2>${r.length?th()+r.map(s=>row(s)).join('')+'</table></div>':'<p class="empty">點股票左側的 ☆ 加入自選</p>'}</div>`}
 else {h='<div class="industry-grid">';const groups=T[ind]||{};for(const sub in groups){const r=sortRows([...groups[sub]].filter(s=>s&&s.m==mkt)).slice(0,10);if(!r.length)continue;h+=`<div class="sec"><h2>${esc(ind)} › ${esc(sub)}　<small style="color:var(--mu)">Top ${r.length}</small></h2>${th()}${r.map((s,i)=>row(s,i+1)).join('')}</table></div></div>`}if(!h.includes('class="sec"'))h+='<div class="sec"><p class="empty">目前沒有可顯示的分類資料。</p></div>';h+='</div>'}
 m.innerHTML=h}
function news(s){const a=['法人上修目標價，看好後市接單動能','外資買超，股價量能放大','公布最新月營收，年增表現受市場關注','宣布擴產計畫，產能預計逐步開出','產業供應鏈傳出新訂單消息'];const r=rng(s.r+new Date().getDate());
 return [0,1,2,3].map(i=>`<div class="news">${esc(s.name)}${a[Math.floor(r()*a.length)]}<br><small>${String(8+i*2).padStart(2,'0')}:${String(Math.floor(r()*59)).padStart(2,'0')} ・ 示範範例標題</small></div>`).join('')}
// ── modal 焦點管理 + hash 深連結（#TW、#TW/2330、#FX/USDTWD%3DX）──
let lastFocus=null,curKey=null,applyingHash=false,pendingHash=null;
function setHash(h){if(location.hash.slice(1)===h)return;applyingHash=true;location.hash=h;setTimeout(()=>applyingHash=false,50)}
function openModal(){const ov=$('ov'),was=ov.style.display=='block';ov.style.display='block';
 if(!was){const c=$('md').querySelector('.md-close');if(c)c.focus()}}
function closeModal(fromHash){if($('ov').style.display!='block')return;$('ov').style.display='none';cur=null;curKey=null;
 if(lastFocus&&lastFocus.focus)lastFocus.focus();if(!fromHash)setHash(mkt)}
function openRow(key,trigger){lastFocus=trigger||document.activeElement;curKey=key;
 if(M[key]){finDetail(key);setHash(mkt+'/'+encodeURIComponent(key))}
 else if(S[key]){detail(key);setHash(S[key].m+'/'+encodeURIComponent(S[key].code))}}
function parseHash(){const h=location.hash.slice(1);if(!h)return;const [mk,codeRaw]=h.split('/');
 if(!['TW','US','FX','CR','GL','CAL'].includes(mk))return;
 if(mk!=mkt)setM(mk,false);
 if(!codeRaw){closeModal(true);return}
 let code=codeRaw;try{code=decodeURIComponent(codeRaw)}catch(e){}
 const key=FIN[mk]?code:mk+code;
 if(M[key]||S[key]){lastFocus=document.activeElement;curKey=key;M[key]?finDetail(key):detail(key)}
 else pendingHash={mk,code}}
window.addEventListener('hashchange',()=>{if(!applyingHash)parseHash()});
document.addEventListener('keydown',e=>{
 if($('ov').style.display=='block'){
  if(e.key=='Escape'){closeModal();return}
  if(e.key=='Tab'){const f=[...$('md').querySelectorAll('button,a[href],input,select,[tabindex]')].filter(x=>x.offsetParent!==null);
   if(f.length){const first=f[0],last=f[f.length-1];
    if(e.shiftKey&&document.activeElement==first){e.preventDefault();last.focus()}
    else if(!e.shiftKey&&document.activeElement==last){e.preventDefault();first.focus()}}}
  return}
 const tr=e.target.closest&&e.target.closest('tr.r');
 if(tr&&(e.key=='Enter'||e.key==' ')&&e.target.tagName!='BUTTON'){e.preventDefault();openRow(tr.dataset.k,tr)}});
const chartSummary=(s,range)=>{const R=s.k.slice(-range);if(R.length<2)return'';
 const hi=Math.max(...R.map(x=>x.h)),lo=Math.min(...R.map(x=>x.l)),a=R[0].c,b=R[R.length-1].c;
 return `<p class="sr-only">K 線摘要：近 ${R.length} 日，最高 ${f2(hi)}，最低 ${f2(lo)}，起點收盤 ${f2(a)}，最新收盤 ${f2(b)}，期間漲跌 ${a?((b/a-1)*100).toFixed(2):'—'}%。</p>`};
function detail(key,range=90,tab=0){const s=S[key];if(!s)return;ensureExtras();if(s.snap)return snapDetail(s);const r=rng(s.r+9),us=s.m=='US',d=new Date(),ex=new Date(+d+(10+Math.floor(r()*60))*864e5),pay=new Date(+ex+25*864e5),cash=us?(.2+r()*1.2):(.5+r()*6);
 const hi=Math.max(...s.k.map(x=>x.h)),lo=Math.min(...s.k.map(x=>x.l));
 const sig=[s.p>s.m5?'站上5日線':'跌破5日線',s.p>s.m20?'站上月線':'跌破月線',s.p>s.m60?'站上季線':'跌破季線',s.rsi>70?'RSI 過熱':s.rsi<30?'RSI 超賣':'RSI 中性',s.kd>80?'KD 高檔':s.kd<20?'KD 低檔':'KD 中性'];
 $('md').innerHTML=`<div class="mh"><div><b class="mt">${esc(s.code)} ${esc(s.name)}</b><br><span class="tag nm">${us?'美股':'台股'} ・ ${esc(s.i)} › ${esc(s.sub)}</span></div><button class="chip md-close" aria-label="關閉詳細資訊">✕ 關閉</button></div>
 <div class="px ${cls(s,s.chg)}">${f2(s.p)} <small>${s.chg>=0?'▲':'▼'} ${Math.abs(s.chg).toFixed(2)}%</small></div>
 ${updHtml(key)}
 ${s._sourceMeta?`<div class="note" style="margin:6px 0">行情：${esc(s._sourceMeta.quote||'Yahoo Finance')} ・ 抓取：${esc(s._sourceMeta.fetched||'—')} ${s._sourceMeta.compare?`・ 比對：${esc(s._sourceMeta.compare.status)}${s._sourceMeta.compare.message?' — '+esc(s._sourceMeta.compare.message):''}`:''}</div>`:''}
 <div class="row tabs">${['技術分析','公司資訊 / 除權息','今日新聞'].map((t,i)=>`<button class="chip ${i==tab?'on':''}" data-t="${i}" aria-pressed="${i==tab}">${t}</button>`).join('')}</div>
 ${tab==0?`<div class="row rg">${[30,60,90,130].map(n=>`<button class="chip ${n==range?'on':''}" data-r="${n}" aria-pressed="${n==range}">${n}日</button>`).join('')}<small style="color:var(--mu)"><span style="color:#c8963e">━</span> 5日 <span style="color:#5b86a8">━</span> 月線(20) <span style="color:#8f7aa8">━</span> 季線(60)</small></div><canvas class="kchart" role="img" aria-label="${esc(s.code)} ${esc(s.name)} K 線圖"></canvas>${chartSummary(s,range)}
 <div class="kv" style="margin-top:8px"><div><b>5日線</b>${f2(s.m5)}</div><div><b>月線 (20)</b>${f2(s.m20)}</div><div><b>季線 (60)</b>${f2(s.m60)}</div><div><b>RSI(14)</b>${s.rsi.toFixed(1)}</div><div><b>KD 值(9)</b>${s.kd.toFixed(1)}</div><div><b>量比(對20日均量)</b>${s.vr.toFixed(2)}x</div></div>
 <p><b>訊號：</b>${sig.join('、')}${s.bull?'、<b>多頭排列</b>':''}</p>`
 :tab==1&&DET[key]?infoHtml(s,key):tab==1?`<div class="kv"><div><b>產業</b>${esc(s.i)} / ${esc(s.sub)}</div><div><b>市值（示範）</b>${(us?(50+r()*3000).toFixed(0)+' 億美元':(300+r()*30000).toFixed(0)+' 億元')}</div><div><b>本益比</b>${(8+r()*30).toFixed(1)}</div><div><b>EPS（近四季）</b>${(s.p/(8+r()*30)).toFixed(2)}</div><div><b>${130}日最高</b>${f2(hi)}</div><div><b>${130}日最低</b>${f2(lo)}</div></div>
 <h3>除權息（示範）</h3><div class="kv"><div><b>${us?'每季現金股利':'現金股利'}</b>${cash.toFixed(2)}</div><div><b>${us?'':'股票股利'}</b>${us?'—':(r()>.8?'0.5':'0')}</div><div><b>除息日</b>${ex.toISOString().slice(0,10)}</div><div><b>發放日</b>${pay.toISOString().slice(0,10)}</div><div><b>殖利率</b>${(cash*(us?4:1)/s.p*100).toFixed(2)}%</div></div>`
 :newsHtml(s,key)}`;
 openModal();
 if(tab==0)draw(s,range);
 $('md').onclick=e=>{const t=e.target;if(t.classList&&t.classList.contains('md-close'))closeModal();else if(t.dataset.t)detail(key,range,+t.dataset.t);else if(t.dataset.r)detail(key,+t.dataset.r,0)};cur=[key,range,tab]}
let cur=null;
function draw(s,range){const cv=document.querySelector('#md canvas.kchart');if(!cv)return;const dp=devicePixelRatio||1,W=cv.clientWidth,H=340;cv.width=W*dp;cv.height=H*dp;const c=cv.getContext('2d');c.scale(dp,dp);
 const k=s.k,N=k.length,st=N-range,D=k.slice(st),PH=250,pr=46,bw=(W-pr)/D.length;
 const hi=Math.max(...D.map(x=>x.h)),lo=Math.min(...D.map(x=>x.l)),mv=Math.max(1,...D.map(x=>x.v));
 const Y=v=>10+(hi-v)/(hi-lo||1)*(PH-20),X=i=>i*bw+bw/2;
 const css=getComputedStyle(document.documentElement);c.strokeStyle=css.getPropertyValue('--bd');c.fillStyle=css.getPropertyValue('--mu');c.font='11px "Noto Sans TC",sans-serif';c.textAlign='left';
 for(let i=0;i<5;i++){const v=lo+(hi-lo)*i/4,y=Y(v);c.beginPath();c.moveTo(0,y);c.lineTo(W-pr,y);c.stroke();c.fillText(fa(v),W-pr+4,y+4)}
 D.forEach((x,i)=>{const u=x.c>=x.o,cl=col(s.m,u);c.strokeStyle=c.fillStyle=cl;c.beginPath();c.moveTo(X(i),Y(x.h));c.lineTo(X(i),Y(x.l));c.stroke();
  const y1=Y(Math.max(x.o,x.c)),hh=Math.max(1,Math.abs(Y(x.o)-Y(x.c)));c.fillRect(X(i)-bw*.35,y1,bw*.7,hh);
  const vh=x.v/mv*60;c.globalAlpha=.55;c.fillRect(X(i)-bw*.35,H-vh-14,bw*.7,vh);c.globalAlpha=1;
  if(i%Math.ceil(D.length/6)==0){c.fillStyle=css.getPropertyValue('--mu');c.fillText(String(x.t).slice(-5),X(i)-12,H-2)}});
 [[5,'#c8963e'],[20,'#5b86a8'],[60,'#8f7aa8']].forEach(([n,cl])=>{c.strokeStyle=cl;c.lineWidth=1.4;c.beginPath();let on=0;for(let i=0;i<D.length;i++){const m=ma(k,n,st+i);if(m==null)continue;on?c.lineTo(X(i),Y(m)):c.moveTo(X(i),Y(m));on=1}c.stroke()});c.lineWidth=1}
// 主題：與 index.html 共用相同主題名稱與配色邏輯
const THEME_KEY='tools-theme';
const THEME_VALUES=['system','light','dark','sepia','forest','ocean','dracula'];
function syncThemeColor(){const tc=$('themeColor');if(!tc)return;
 const bg=getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();if(bg)tc.content=bg}
function applyTheme(v){
 if(!THEME_VALUES.includes(v))v='system';
 if(v==='system')delete document.documentElement.dataset.theme;else document.documentElement.dataset.theme=v;
 document.querySelectorAll('.theme-sw').forEach(b=>{const on=b.dataset.themeChoice===v;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)});
 syncThemeColor();
 try{localStorage.setItem(THEME_KEY,v)}catch(e){}
}
// 風格：6 風格（移植 LifeHub），與主題明暗正交；預設 minimal（現行 Notion）
const STYLE_KEY='stock-style';
const STYLE_VALUES=['cute','tech','literary','industrial','minimal','retro'];
function applyStyle(v){
 if(!STYLE_VALUES.includes(v))v='minimal';
 document.documentElement.dataset.style=v;
 document.querySelectorAll('[data-style-option]').forEach(b=>b.setAttribute('aria-checked',String(b.dataset.styleOption===v)));
 syncThemeColor();
 try{localStorage.setItem(STYLE_KEY,v)}catch(e){}
}
(function(){let v='minimal';try{v=localStorage.getItem(STYLE_KEY)||'minimal'}catch(e){};applyStyle(v)})();
$('styleToggle').addEventListener('click',e=>{e.stopPropagation();
 const menu=$('styleMenu'),open=menu.hidden;menu.hidden=!open;
 $('styleToggle').setAttribute('aria-expanded',String(open))});
document.querySelectorAll('[data-style-option]').forEach(b=>b.addEventListener('click',()=>{
 applyStyle(b.dataset.styleOption);$('styleMenu').hidden=true;
 $('styleToggle').setAttribute('aria-expanded','false')}));
document.addEventListener('click',e=>{const menu=$('styleMenu');
 if(!menu.hidden&&!e.target.closest('.style-switcher')){menu.hidden=true;
  $('styleToggle').setAttribute('aria-expanded','false')}});
document.addEventListener('keydown',e=>{const menu=$('styleMenu');
 if(e.key==='Escape'&&!menu.hidden){menu.hidden=true;
  $('styleToggle').setAttribute('aria-expanded','false');$('styleToggle').focus()}});
(function(){let v='system';try{v=localStorage.getItem(THEME_KEY)||localStorage.getItem('stock-theme')||localStorage.getItem('diff-theme')||'system'}catch(e){};window.addEventListener('DOMContentLoaded',()=>applyTheme(v))})();
document.querySelectorAll('.theme-sw').forEach(b=>b.addEventListener('click',()=>applyTheme(b.dataset.themeChoice)));
// events
document.addEventListener('click',e=>{const t=e.target;
 if(t.dataset.sort){const k=t.dataset.sort;if(sortKey==k)sortDir=-sortDir;else{sortKey=k;sortDir=-1}render();return}
 if(t.dataset.f){const k=t.dataset.f;fav=fav.includes(k)?fav.filter(x=>x!=k):[...fav,k];try{localStorage.setItem('fav',JSON.stringify(fav))}catch(x){}render();e.stopPropagation();return}
 if(t.dataset.i){ind=t.dataset.i;q='';$('q').value='';render();return}
 const tr=t.closest&&t.closest('tr.r');if(tr&&!$('ov').contains(t))openRow(tr.dataset.k,tr)});
$('ov').addEventListener('click',e=>{if(e.target.id=='ov')closeModal()});
function setM(m,push=true){mkt=m;ind=m=='CAL'?CT[0]:FIN[m]?FIN[m][0]:'🔥 全市場熱門';q='';$('q').value='';['TW','US','FX','CR','GL','CAL'].forEach(x=>{const b=$('m'+x);b.classList.toggle('on',x==m);b.setAttribute('aria-pressed',x==m)});if(push)setHash(m);if(FIN[m]&&!MD)loadMarkets();if(m=='CAL'&&!CD)loadCal();render()}
['TW','US','FX','CR','GL','CAL'].forEach(x=>$('m'+x).onclick=()=>setM(x));
$('q').oninput=e=>{q=e.target.value.trim();render()};  // 只搜本地名單（精選+全市場）
$('live').onclick=()=>{liveOn=!liveOn;$('live').classList.toggle('on',liveOn);$('live').setAttribute('aria-pressed',liveOn);$('live').textContent=(liveOn?'● ':'○ ')+'即時更新'};
// 替換成真實 API：回傳 {代號:{price,volume}} 後更新 S[m+code].k 最後一根
// 資料放在 repo 的 data 分支，經 raw.githubusercontent.com 讀取（支援跨網域，不需重新部署網站）
// 自動由 xxx.github.io/repo/ 推算；自訂網域或推算錯誤時，把下一行改成 'https://raw.githubusercontent.com/帳號/repo名稱/data/'
const DATA_URL_OVERRIDE='';
const DATA_URL=DATA_URL_OVERRIDE||(()=>{const h=location.hostname,p=location.pathname.split('/')[1];
 if(h.endsWith('.github.io')){const o=h.split('.')[0];return 'https://raw.githubusercontent.com/'+o+'/'+(p&&!p.includes('.')?p:o+'.github.io')+'/data/'}
 return 'data/'})();
const HIST=new Set();let real=false,tk=0,DET={},NEWS={},DET_AT='',NEWS_AT='';
// 日期相容：新資料 YYYY-MM-DD、舊資料 mm-dd。normD 統一成完整日期（mm-dd 以今年推，跨年往前一年）
const normD=t=>{t=String(t||'');if(/^\d{4}-\d\d-\d\d$/.test(t))return t;
 if(!/^\d\d-\d\d$/.test(t))return '';const now=new Date(),y=now.getFullYear(),cand=y+'-'+t;
 return cand>new Date(now.getTime()+2*864e5).toISOString().slice(0,10)?(y-1)+'-'+t:cand};
const sameDay=(a,b)=>{const x=normD(a),y=normD(b);return x&&x===y};
const LD={TW:'',US:''};  // 各市場最新資料日（live/universe/history），假日判斷用
const noteDataDate=(m,t)=>{const d=normD(t);if(d&&d>LD[m])LD[m]=d};
const cap=(v,us)=>v?(v>=1e12?(v/1e12).toFixed(2)+' 兆':(v/1e8).toFixed(0)+' 億')+(us?' 美元':' 元'):'—';
const nz=(v,d=2)=>v==null?'—':Number(v).toFixed(d);
function infoHtml(s,key){const D=DET[key],I=D.info||{},us=s.m=='US',dv=D.div||[];
 return `<div class="kv"><div><b>產業</b>${esc(I.sector||s.i)}${I.industry?' / '+esc(I.industry):''}</div><div><b>市值</b>${cap(I.cap,us)}</div><div><b>本益比</b>${nz(I.pe,1)}</div><div><b>EPS</b>${nz(I.eps)}</div><div><b>52週高 / 低</b>${nz(I.hi)} / ${nz(I.lo)}</div><div><b>員工數</b>${I.emp?Number(I.emp).toLocaleString():'—'}</div></div>
 ${I.sum?`<p style="color:var(--mu)">${esc(I.sum)}${/^https?:/.test(I.web||'')?` <a href="${esc(I.web)}" target="_blank" rel="noopener">官網</a>`:''}</p>`:''}
 <h3>除息資料</h3><div class="kv"><div><b>近12個月現金股利</b>${D.ttm?nz(D.ttm,3):'—'}</div><div><b>殖利率（近12個月）</b>${D.ttm?(D.ttm/s.p*100).toFixed(2)+'%':'—'}</div></div>
 ${dv.length?`<div class="tw"><table style="min-width:0"><tr><th scope="col">除息日</th><th scope="col">現金股利</th></tr>${dv.map(x=>`<tr><td>${esc(x[0])}</td><td>${nz(x[1],3)}</td></tr>`).join('')}</table></div>`:'<p style="color:var(--mu)">查無股利紀錄</p>'}
 <small style="color:var(--mu)">公司資訊、K線與股利：Yahoo Finance。僅含現金股利；股票股利與未來除權息日請以公司公告為準。公司簡介為原文（英文）。抓取：${esc(DET_AT)}</small>`}
function newsHtml(s,key){const a=NEWS[key];if(!a||!a.length)return news(s);const now=Date.now()/1000;
 return a.map(n=>`<div class="news">${/^https:/.test(n.u)?`<a href="${esc(n.u)}" target="_blank" rel="noopener" style="color:inherit">${esc(n.t)}</a>`:esc(n.t)}<br><small>${n.ts>now-86400?'<b style="color:var(--ac)">今日</b> ・ ':''}${esc(n.s)} ・ ${esc(n.d)}（台北時間）${n.srcs&&n.srcs.length>1?` ・ <b>多來源</b>：${esc(n.srcs.join(' + '))}`:''}</small></div>`).join('')+`<small style="color:var(--mu)">來源：Google 新聞 + Yahoo Finance RSS；系統會合併高度相似且時間接近的重複新聞。更新：${esc(NEWS_AT)}。</small>`}
let EXTRAS_P=null;
function ensureExtras(){if(!EXTRAS_P)EXTRAS_P=loadExtras();return EXTRAS_P}  // details/news 延到第一次開詳情才載
async function loadExtras(){let ok=0;
 try{const d=await getJSON('details.json');DET=d.data;DET_AT=d.updated;ok++}catch(e){console.warn('details.json',e)}
 try{const d=await getJSON('news.json');NEWS=d.data;NEWS_AT=d.updated;ok++}catch(e){console.warn('news.json',e)}
 if(ok)$('note').innerHTML+='公司資訊、除息資料來自 Yahoo Finance；新聞由 Google 新聞 + Yahoo Finance RSS 交叉整理。';
 if($('ov').style.display=='block'&&cur)detail(cur[0],cur[1],cur[2])}
async function getJSON(f,res=6e4){const r=await fetch(DATA_URL+f+'?t='+Math.floor(Date.now()/res),{cache:'no-store'});if(!r.ok)throw new Error(f+' '+r.status);return r.json()}
async function loadHistory(){try{const h=await getJSON('history.json');let n=0;
 for(const key in h.data){const s=S[key],a=h.data[key];if(!s||!a.length)continue;HIST.add(key);s.k=a.map(x=>({t:x[0],o:x[1],h:x[2],l:x[3],c:x[4],v:x[5]}));noteDataDate(s.m,a[a.length-1][0]);n++}
 real=n>0;DATA_VER++;recalc();render();
 HU=h.updated||'';updateDataBanner();$('note').innerHTML='資料來源：Yahoo Finance，由 GitHub Actions 定時抓取（可能有延遲）。K 線更新：'+esc(h.updated)+'。'}
 catch(e){console.warn('無法載入 history.json，維持示範資料',e)}finally{LOAD_DONE=true;updateDataBanner()}}
let LIVE_UPDATED='',SHARD_RETRY=0;  // 分片檔不存在時不每 10 秒打 404：5 分鐘後再探測一次
async function loadQuotes(quiet){try{
 // 同時讀 live.json 與分片 live-0..2.json（多 session 分片抓取時才有），存在才合併、ft 新者優先；無分片檔不報錯
 const files=['live.json'];if(Date.now()>=SHARD_RETRY)files.push('live-0.json','live-1.json','live-2.json');
 const rs=await Promise.all(files.map(f=>getJSON(f,5e3).then(d=>({f,d})).catch(()=>null)));
 const ok=rs.filter(Boolean);if(!ok.length)throw new Error('live.json 無法載入');
 if(files.length>1&&!ok.some(x=>x.f!=='live.json'))SHARD_RETRY=Date.now()+3e5;else if(ok.some(x=>x.f!=='live.json'))SHARD_RETRY=0;
 const q={updated:'',data:{}};
 for(const {d} of ok){if(d.updated>q.updated)q.updated=d.updated;
  for(const k in d.data){const cur=q.data[k];if(!cur||String(d.data[k].ft||'')>String(cur.ft||''))q.data[k]=d.data[k]}}
 if(!quiet)stamp('GitHub Actions／Yahoo',q.updated);updateDataBanner();
 const sig=ok.map(x=>x.f+'@'+x.d.updated).join('|');
 if(sig===LIVE_UPDATED)return false;  // 資料沒變：不重套用、不重繪
 LIVE_UPDATED=sig;
 for(const k in q.data){const t=tsOf(q.data[k].ft);if(t){if(t>=(ST[k]||0))QD[k]=q.data[k].t;ST[k]=Math.max(ST[k]||0,t)}
  if(k.startsWith('TW')||k.startsWith('US'))noteDataDate(k.slice(0,2),q.data[k].t)}
 applyQ(q);DATA_VER++;return true}catch(e){console.warn('live.json 載入失敗',e);return false}}
function demoTick(){all().forEach(s=>{const l=s.k[s.k.length-1];if(Math.random()<.5){l.c*=1+(Math.random()-.5)*.004;l.h=Math.max(l.h,l.c);l.l=Math.min(l.l,l.c);l.v*=1+Math.random()*.003}})}
setInterval(async()=>{if(!liveOn||document.hidden)return;tk++;
 if(real){if(tk%POLL_TICKS)return;  // 每 10 秒查一次 live.json
  if(!isTrading('TW')&&!isTrading('US')&&tk%(POLL_TICKS*30))return;  // 休市/假日降為約 5 分鐘一次
  if(await loadQuotes()){recalc();if($('ov').style.display!='block')render();else if(cur&&cur[2]==0)detail(cur[0],cur[1],0)}}
 else if(LOAD_DONE&&tk%3==0){demoTick();DATA_VER++;recalc();if($('ov').style.display!='block')render()}},1000);
const MAP={'半導體業':'電子','電腦及週邊':'電子','光電業':'電子','通信網路':'電子','電子零組件':'電子','電子通路':'電子','資訊服務':'電子','其他電子':'電子','數位雲端':'電子','生技醫療':'生技醫療','航運業':'運輸','觀光餐旅':'百貨零售','貿易百貨':'百貨零售','居家生活':'百貨零售','電子商務':'百貨零售','運動休閒':'百貨零售','金融保險':'金融','建材營造':'營建','綠能環保':'綠能環保','ETF':'ETF','興櫃':'興櫃'};
const USMAP={'Information Technology':'科技','Health Care':'生技醫療','Financials':'金融','Industrials':'工業運輸','Consumer Discretionary':'零售百貨','Consumer Staples':'零售百貨','Energy':'能源','Utilities':'公用事業','Materials':'原物料','Real Estate':'不動產','Communication Services':'通訊媒體','ETF':'ETF'};
function snapDetail(s){const l=s.k[1],us=s.m=='US';
 $('md').innerHTML=`<div class="mh"><div><b class="mt">${esc(s.code)} ${esc(s.name)}</b><br><span class="tag nm">${us?'美股':'台股'} ・ ${esc(s.i)} › ${esc(s.sub)}</span></div><button class="chip md-close" aria-label="關閉詳細資訊">✕ 關閉</button></div>
 <div class="px ${cls(s,s.chg)}">${f2(s.p)} <small>${s.chg>=0?'▲':'▼'} ${Math.abs(s.chg).toFixed(2)}%</small></div>
 ${updHtml(s.m+s.code)}
 <div class="kv"><div><b>開</b>${f2(l.o)}</div><div><b>高</b>${f2(l.h)}</div><div><b>低</b>${f2(l.l)}</div><div><b>昨收</b>${f2(s.pv)}</div><div><b>成交量</b>${fv(s)}</div></div>
 <p style="color:var(--mu)">此股票只有全市場名單提供的報價（約每分鐘更新）；K 線、公司資訊與新聞僅提供精選名單內的股票。</p>`;
 openModal();$('md').onclick=e=>{if(e.target.classList&&e.target.classList.contains('md-close'))closeModal()};cur=null}
function rebuildDynamicTree(){
 const next={TW:{},US:{}};
 for(const m of ['TW','US']){
  const market=all().filter(s=>s.m==m);
  for(const s of market){
   if(!s.i||!s.sub)continue;
   const i=s.i,sub=s.sub;
   (next[m][i]||(next[m][i]={}))[sub]||(next[m][i][sub]=[]);
   next[m][i][sub].push(s);
  }
 }
 // 保留「精選分類」名稱，但股票內容完全以目前市場 universe 為準。
 // RAW 只作為 universe 尚未載入時的初始畫面，不再主導正式分類資料。
 TREE.TW=next.TW;TREE.US=next.US;
}
// 精選名單的 K 線來自 history.json（每天只更新 2 次）。universe.json 每檔都有資料日期（x[10]，YYYY-MM-DD，舊資料 mm-dd），
// 如果它比 history 最後一根 K 棒還新，就補上一根，這樣即時報價（live.json）漏抓時，也不會顯示前一天的價格。
const dateNewer=(a,b)=>{const x=normD(a),y=normD(b);return x&&y&&x>y};
function mergeUniverseIntoCurated(){
 if(!real)return;   // history.json 沒載入成功時是示範資料，不要合併
 for(const m of ['TW','US'])for(const x of UROWS[m]||[]){
  const t=x[10],s=S[m+x[0]];
  if(!s||s.snap||!normD(t)||!s.k||!s.k.length||!x[7])continue;
  const l=s.k[s.k.length-1];
  if(!l.t||!dateNewer(t,l.t))continue;
  s.k.push({t,o:x[4],h:x[5],l:x[6],c:x[7],v:x[9]});if(s.k.length>135)s.k.shift()}}
// 精選名單：優先讀 data 分支的 watchlist.json（可自行編輯，格式見檔案）；讀不到就沿用本檔內建的 RAW。
async function loadWatchlist(){try{const w=await getJSON('watchlist.json',3e5);
 const next={TW:{},US:{}};let n=0;
 for(const m of ['TW','US'])for(const i in (w[m]||{})){next[m][i]={};for(const sub in w[m][i]){const v=w[m][i][sub],a=(Array.isArray(v)?v:String(v).split(',')).map(x=>String(x).trim()).filter(Boolean);
  next[m][i][sub]=a.map(x=>{const j=x.indexOf(' ');return j<0?[x,x]:[x.slice(0,j),x.slice(j+1).trim()]});n+=a.length}}
 if(!n)return;
 for(const key of Object.keys(S))if(!S[key].snap)delete S[key];   // 換掉由內建 RAW 建立的示範股票
 for(const m of ['TW','US']){TREE[m]={};for(const i in next[m]){TREE[m][i]={};for(const sub in next[m][i])TREE[m][i][sub]=next[m][i][sub].map(([c,nm])=>mk(m,c,nm,i,sub))}}
 recalc()
 }catch(e){console.warn('watchlist.json 載入失敗，使用內建精選名單',e)}}
// history.json 沒有的精選股票（已下市、代號錯誤、或剛加入還沒抓過 K 線）只剩示範用的隨機 K 線，不能當真實資料顯示：
// 先移除，再讓 universe 的快照資料接手（名單查得到的會以快照顯示，查不到的就不顯示）。
function pruneCurated(){if(!real)return;
 const miss=new Set(UMISSING.map(c=>'TW'+c));
 for(const key of Object.keys(S)){const s=S[key];if(s.snap)continue;if(!HIST.has(key)||miss.has(key))delete S[key]}
 buildSnaps()}
let UROWS={TW:[],US:[]},UMISSING=[];
// 把 universe 裡「還不在畫面上」的股票建成快照股票（精選名單裡已有的不重複建立）
function buildSnaps(){
 const add=(m,x,mother,sub)=>{const key=m+x[0],c=x[7];if(S[key]||!c)return;const s={m,code:x[0],name:x[1],i:mother,sub,snap:1,qd:x[10]||'',r:hs(x[0]),k:[{t:'',o:c-x[8],h:c-x[8],l:c-x[8],c:c-x[8],v:0},{t:'',o:x[4],h:x[5],l:x[6],c,v:x[9]}]};
  S[key]=s};
 UROWS.TW.forEach(x=>add('TW',x,x[3]=='ETF'?'ETF':(x[2]=='R'||x[3]=='興櫃')?'興櫃':MAP[x[3]]||'傳產',x[3]=='興櫃'?'興櫃':x[3]));
 UROWS.US.forEach(x=>add('US',x,USMAP[x[2]]||x[2],x[3]));
 for(const m of ['TW','US']){const a=all().filter(s=>s.snap&&s.m==m).sort((p,q)=>p.k[1].c*p.k[1].v-q.k[1].c*q.k[1].v);a.forEach((s,i)=>s.tp=i/(a.length||1))}
 rebuildDynamicTree();recalc();render()}
async function loadUniverse(){try{const u=await getJSON('universe.json');UT=u.updated||'';updateDataBanner();UROWS={TW:u.data.TW||[],US:u.data.US||[]};UMISSING=u.data.MISSING||[];for(const m of ['TW','US'])for(const x of UROWS[m])noteDataDate(m,x[10]);DATA_VER++;
 buildSnaps()
 }catch(e){console.warn('universe.json 載入失敗，只顯示精選名單',e)}}
let LAST={src:'',t:''};
const POLL_TICKS=10;  // live.json 輪詢間隔：10 個 tick × 1 秒 = 10 秒（cache bucket 5 秒，配合後端約 30 秒發佈）
// 美股假日/提早收盤規則（與 fetch_data.py 同邏輯）；台股假日不硬編，改用資料日期判斷（isTrading）
const nthWd=(y,m,wd,n)=>{const d=new Date(Date.UTC(y,m-1,1));d.setUTCDate(1+(wd-d.getUTCDay()+7)%7+7*(n-1));return d};
const lastWd=(y,m,wd)=>{const d=new Date(Date.UTC(y,m,0));d.setUTCDate(d.getUTCDate()-(d.getUTCDay()-wd+7)%7);return d};
const observed=d=>{const w=d.getUTCDay();if(w==6)d.setUTCDate(d.getUTCDate()-1);else if(w==0)d.setUTCDate(d.getUTCDate()+1);return d};
const goodFriday=y=>{const a=y%19,b=Math.floor(y/100),c=y%100,d=Math.floor(b/4),e=b%4,f=Math.floor((b+8)/25),
 g=Math.floor((b-f+1)/3),h=(19*a+b-d-g+15)%30,i=Math.floor(c/4),k=c%4,l=(32+2*e+2*i-h-k)%7,
 mm=Math.floor((a+11*h+22*l)/451),mo=Math.floor((h+l-7*mm+114)/31),da=(h+l-7*mm+114)%31+1;
 return new Date(Date.UTC(y,mo-1,da-2))};
const isoD=d=>d.toISOString().slice(0,10);
function usHoliday(iso){const y=+iso.slice(0,4);
 if(iso==y+'-12-31'&&new Date(Date.UTC(y+1,0,1)).getUTCDay()==6)return true;
 return [observed(new Date(Date.UTC(y,0,1))),observed(new Date(Date.UTC(y,5,19))),
  observed(new Date(Date.UTC(y,6,4))),observed(new Date(Date.UTC(y,11,25))),
  nthWd(y,1,1,3),nthWd(y,2,1,3),goodFriday(y),lastWd(y,5,1),nthWd(y,9,1,1),nthWd(y,11,4,4)]
  .some(d=>isoD(d)==iso)}
function usEarlyClose(iso){const y=+iso.slice(0,4),d=new Date(iso+'T00:00:00Z');
 if([0,6].includes(d.getUTCDay())||usHoliday(iso))return false;
 const tg=nthWd(y,11,4,4);tg.setUTCDate(tg.getUTCDate()+1);
 return iso==isoD(tg)||iso.slice(5)=='12-24'||iso.slice(5)=='07-03'}
const tzParts=(m,d=new Date())=>Object.fromEntries(new Intl.DateTimeFormat('en-US',{timeZone:m=='TW'?'Asia/Taipei':'America/New_York',weekday:'short',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).formatToParts(d).map(x=>[x.type,x.value]));
// 開盤時段（含前後 5 分鐘緩衝）；美股含假日與提早收盤
function isOpen(m,d=new Date()){const p=tzParts(m,d);
 if(p.weekday=='Sat'||p.weekday=='Sun')return false;
 const t=(+p.hour%24)*60+ +p.minute,iso=p.year+'-'+p.month+'-'+p.day;
 if(m=='US'){if(usHoliday(iso))return false;return t>=565&&t<=(usEarlyClose(iso)?785:965)}
 return t>=535&&t<=815}
// 是否真的在交易：時段內且資料日是今天。台股假日靠這個判斷——開盤 40 分鐘後仍無今日資料視為休市。
function isTrading(m){if(!isOpen(m))return false;
 const p=tzParts(m),today=p.year+'-'+p.month+'-'+p.day,t=(+p.hour%24)*60+ +p.minute,open=m=='TW'?540:570;
 if(t-open<40)return true;  // 剛開盤資料可能還沒到，先當交易中
 return !LD[m]||LD[m]>=today}
const marketLabel=m=>!isOpen(m)?'休市':isTrading(m)?'開盤中':'休市（今日無交易資料）';
document.addEventListener('visibilitychange',()=>{if(!document.hidden)tk=Math.ceil(tk/POLL_TICKS)*POLL_TICKS-1});
const ST={},QD={};let HU=''; // 代號 → 該檔 live.json 報價的抓取時間（毫秒）
const zp=(tz,d)=>Object.fromEntries(new Intl.DateTimeFormat('en-US',{timeZone:tz,year:'numeric',month:'2-digit',day:'2-digit',weekday:'short',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).formatToParts(d).map(x=>[x.type,x.value]));
const tsOf=s=>{if(!s)return 0;const t=Date.parse(s.replace(' ','T')+(s.length<=16?':00':'')+'+08:00');return isNaN(t)?0:t}; // 資料裡的時間都是台北時間
// 最近一次已經過去的收盤時間（毫秒；台股 13:30、美股 16:00 當地時間，略過週末）
function lastClose(m,now=Date.now()){const tz=m=='TW'?'Asia/Taipei':'America/New_York',cm=m=='TW'?810:960;
 for(let i=0;i<9;i++){const p=zp(tz,new Date(now-i*864e5));if(p.weekday=='Sat'||p.weekday=='Sun')continue;
  const w=Date.UTC(+p.year,+p.month-1,+p.day,Math.floor(cm/60),cm%60),q=zp(tz,new Date(w)),o=Date.UTC(+q.year,+q.month-1,+q.day,+q.hour%24,+q.minute,+q.second)-w,t=w-o;
  if(t<=now)return t}
 return 0}
// 這檔目前畫面上的價格來自哪個時間：live.json 的報價，或全市場名單（universe.json）的更新時間，取較新者
function fmtTP(ms){const p=Object.fromEntries(new Intl.DateTimeFormat('en-US',{timeZone:'Asia/Taipei',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).formatToParts(new Date(ms)).map(x=>[x.type,x.value]));return p.month+'-'+p.day+' '+(p.hour=='24'?'00':p.hour)+':'+p.minute}
// 詳情頁：這檔的價格是什麼時候更新的、來自哪個檔案、是不是最新。
// 來源判斷：有即時報價（live.json）且比底層資料新 → 即時報價；否則精選名單用 history.json 的日 K，其他股票用 universe.json 的收盤快照。
function updHtml(key){const s=S[key];if(!s)return '';const m=s.m,lv=ST[key]||0,base=s.snap?tsOf(UT):tsOf(HU);let src,t,d;
 if(lv&&lv>=base){src='即時報價（live.json）';t=lv;d=QD[key]||(s.snap?'':(s.k[s.k.length-1]||{}).t)||''}
 else if(s.snap){src='全市場收盤快照（universe.json）';t=base;d=s.qd||''}
 else{src='日 K 資料（history.json）';t=base;d=(s.k[s.k.length-1]||{}).t||''}
 const fresh=t&&(isTrading(m)?Date.now()-t<6e5:t>=lastClose(m)+3e5),age=t?Math.max(0,Math.round((Date.now()-t)/6e4)):0,
  ago=!t?'':age<1?'剛剛':age<60?age+' 分鐘前':age<1440?Math.floor(age/60)+' 小時前':Math.floor(age/1440)+' 天前',
  tag=!t?'':fresh?'<b>✓ 最新</b>':'<b style="color:#e5484d">⚠ 可能不是最新價格</b>';
 return `<div class="note" style="margin:6px 0">價格更新：${t?fmtTP(t)+'（台北時間，'+ago+'）':'—'} ・ 來源：${src}${d?' ・ 資料日 '+esc(normD(d)||d):''} ${tag}</div>`}
let STAMP_TXT='';
function stamp(src,t,warn){const e=$('stamp');if(!e)return;if(!warn){LAST={src,t}}
 const txt=src+'・最新抓取 '+(t||'—')+'・'+['TW','US'].map(m=>(m=='TW'?'台股':'美股')+marketLabel(m)).join('、');
 if(txt===STAMP_TXT&&!warn)return;STAMP_TXT=txt;e.style.color=warn?'#e5484d':'';e.textContent=txt}

// ── 資料狀態橫幅：示範資料（紅）與資料過舊（黃）──
let LOAD_DONE=false;
function updateDataBanner(){
 const b=$('dataBanner');if(!b)return;
 if(LOAD_DONE&&!real){
  b.className='data-banner show demo';
  b.textContent='⚠️ 示範資料：真實行情載入失敗，以下價格為隨機產生的範例，請勿作為投資依據';
  return;
 }
 // 過舊判斷：取所有資料檔最新更新時間，超過 4 天未更新才警示（週末休市 2 天、連假 3 天都正常，不誤報）
 const newest=Math.max(tsOf(HU),tsOf(UT),tsOf(LAST.t)); // 只看股票資料（markets 是另一支 workflow，不能掩蓋 stock-data 中斷）
 if(real&&newest&&Date.now()-newest>4*864e5){
  b.className='data-banner show stale';
  b.textContent='⚠️ 資料可能已過舊（最後更新：'+fmtTP(newest)+' 台北時間），自動更新（GitHub Actions）可能已中斷，請勿完全依賴以下行情';
  return;
 }
 b.className='data-banner';b.textContent='';
}
setInterval(updateDataBanner,3600e3); // 頁面開很久時，每小時重新檢查一次
let UT='';
function applyQ(q){for(const key in q.data){const s=S[key],x=q.data[key];if(!s)continue;if(s.snap&&UT&&x.ft&&x.ft<UT)continue;  // ft 與 updated 皆含秒，直接比完整時間（舊分鐘精度 updated 也相容）
   if(s.snap){const l=s.k[1];if(x.pc){const b=s.k[0];b.o=b.h=b.l=b.c=x.pc}l.o=x.o;l.c=x.p;l.h=x.h;l.l=x.l;l.v=x.v;s._sourceMeta={quote:'Yahoo Finance',fetched:q.updated||'',compare:x.comparison||null};continue}
   if(x.comparison)s._sourceMeta={quote:'Yahoo Finance',fetched:q.updated||'',compare:x.comparison};
   const l=s.k[s.k.length-1];
   if(!sameDay(l.t,x.t)){s.k.push({t:x.t,o:x.o,h:x.h,l:x.l,c:x.p,v:x.v});if(s.k.length>135)s.k.shift()}
   else{l.t=x.t;l.c=x.p;l.h=Math.max(l.h,x.h);l.l=Math.min(l.l,x.l);l.v=x.v}}}
// ───────── 金融行情：匯率 / 加密貨幣 / 全球市場（資料來自 data 分支的 markets.json） ─────────
const FIN={FX:['主要貨幣','亞洲鄰近','國際匯率','多來源比對','換算器'],CR:['加密貨幣'],GL:['股市指數','商品','利率']};
const M={};let MD=null,MU='',SIG='';
const BN={MOP:'澳門幣',INR:'印度盧比',USD:'美金',JPY:'日圓',EUR:'歐元',CNY:'人民幣',HKD:'港幣',GBP:'英鎊',AUD:'澳幣',KRW:'韓元',SGD:'新加坡幣',THB:'泰銖',CAD:'加幣',NZD:'紐幣',CHF:'瑞士法郎',VND:'越南盾',MYR:'馬來幣',PHP:'菲律賓披索',IDR:'印尼盾',SEK:'瑞典幣',ZAR:'南非幣'};
const FG={'Extreme Fear':'極度恐慌','Fear':'恐慌','Neutral':'中立','Greed':'貪婪','Extreme Greed':'極度貪婪'};
const fp=v=>v==null?'—':Math.abs(v)>=1000?v.toLocaleString('en',{maximumFractionDigits:2}):Math.abs(v)>=100?v.toFixed(2):Math.abs(v)>=1?v.toFixed(3):Math.abs(v)>=.1?v.toFixed(4):v.toFixed(5);
const fa=v=>Math.abs(v)>=1000?Math.round(v).toLocaleString('en'):fp(v);
const pc=v=>v==null?'<span class="mu">—</span>':`<span class="${v>=0?'up':'dn'}">${v>=0?'+':''}${v.toFixed(2)}%</span>`;
const big=v=>v==null?'—':v>=1e12?(v/1e12).toFixed(2)+' 兆':v>=1e9?(v/1e9).toFixed(1)+' B':(v/1e6).toFixed(0)+' M';
const chgTxt=s=>s.sub=='利率'?(s.chg>=0?'+':'')+s.chg.toFixed(3)+' pt':(s.chg>=0?'▲ ':'▼ ')+Math.abs(s.chg).toFixed(2)+'%';
function spark(s,n=30){const a=s.k.slice(-n).map(x=>x.c);if(a.length<2)return'';const lo=Math.min(...a),hi=Math.max(...a),w=84,h=24;
 return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" class="${cls(s,a[a.length-1]-a[0])}" aria-hidden="true"><polyline fill="none" stroke="currentColor" stroke-width="1.5" points="${a.map((v,i)=>(i/(a.length-1)*w).toFixed(1)+','+(h-2-(v-lo)/(hi-lo||1)*(h-4)).toFixed(1)).join(' ')}"/></svg>`}
function frow(s,mid=''){return `<tr class="r" tabindex="0" data-k="${esc(s.code)}" aria-label="${esc(s.name)}，按 Enter 看詳情"><td><b>${esc(s.name)}</b><span class="tag">${esc(s.code.replace(/=X|=F|\^/g,''))}</span></td><td>${fp(s.p)}</td><td class="${cls(s,s.chg)}">${chgTxt(s)}</td>${mid}<td>${spark(s)}</td></tr>`}
const sec=(t,n,h)=>`<div class="sec"><h2>${t}<small>${n||''}</small></h2>${h}</div>`;
const tbl=(heads,rows)=>`<div class="tw"><table><tr>${heads.map(x=>`<th scope="col">${x}</th>`).join('')}</tr>${rows}</table></div>`;
const CUR=()=>['TWD',...Object.keys(M).filter(k=>/^[A-Z]{3}TWD=X$/.test(k)).map(k=>k.slice(0,3))];
const twd=c=>c=='TWD'?1:(M[c+'TWD=X']||{}).p||null;
function cvtCalc(){const a=+$('ca').value,f=twd($('cf').value),t=twd($('ct').value);$('cr').innerHTML=f&&t&&isFinite(a)?`${a.toLocaleString()} ${$('cf').value} ≈ <b>${(a*f/t).toLocaleString('en',{maximumFractionDigits:4})} ${$('ct').value}</b>`:'—'}
function renderFin(){RENDER_SIG='';const tabs=FIN[mkt];if(!tabs.includes(ind))ind=tabs[0];
 const sig=mkt+ind+q+MU;if(sig==SIG&&$('main').firstChild)return;SIG=sig;
 $('inds').innerHTML=tabs.map(x=>`<button class="chip ${x==ind?'on':''}" data-i="${esc(x)}" aria-pressed="${x==ind}">${esc(x)}</button>`).join('');
 const m=$('main');if(!MD){m.innerHTML='<p class="empty">金融行情載入中…（markets.json 由 GitHub Actions 約每 10 分鐘更新）</p>';return}
 $('stamp').textContent='Yahoo Finance／CoinGecko／臺灣銀行・最新抓取 '+MU;
 const hit=s=>!q||(s.code+s.name).toLowerCase().includes(q.toLowerCase()),L=sub=>Object.values(M).filter(s=>s.sub==sub&&hit(s));
 const H=['名稱','現價','漲跌幅','30日走勢'];let h='';
 if(ind=='主要貨幣'||ind=='亞洲鄰近'||ind=='國際匯率'){const sub=ind=='國際匯率'?'國際':ind;h=sec(ind,sub=='國際'?'國際主要貨幣對與美元指數':'1 單位外幣可換多少台幣（中間價，非銀行牌告）',tbl(H,L(sub).map(s=>frow(s)).join('')))}
 else if(ind=='多來源比對'){const A=MD.alt||{},src=[['yh','Yahoo'],['er','open.er-api'],['oss','currency-api'],['rt','rter.info']],cs=Object.keys(M).filter(k=>/^[A-Z]{3}TWD=X$/.test(k)).map(k=>k.slice(0,3));
  const rows=cs.map(c=>{const v=[M[c+'TWD=X'].p,...['er','oss','rt'].map(k=>(A[k]||{})[c])],ok=v.filter(x=>x!=null),sp=ok.length>1?(Math.max(...ok)/Math.min(...ok)-1)*100:null;
   return `<tr><td><b>${esc(BN[c]||c)}</b><span class="tag">${esc(c)}</span></td>${v.map(x=>`<td>${x==null?'—':fp(x)}</td>`).join('')}<td class="mu">${sp==null?'—':sp.toFixed(2)+'%'}</td></tr>`}).join('');
  h=sec('多來源參考匯率','1 單位外幣＝多少台幣。皆為中間價，不是銀行買賣價（銀行牌告通常有約 1～3% 價差，換匯請以銀行公告為準，例如 <a href="https://rate.bot.com.tw/xrt?Lang=zh-TW" target="_blank" rel="noopener">臺灣銀行牌告</a>）',A.er||A.oss||A.rt?`<div class="tw"><table class="tt"><tr><th scope="col">幣別</th>${src.map(x=>`<th scope="col">${x[1]}</th>`).join('')}<th scope="col">來源差距</th></tr>${rows}</table></div>${(A.errs||[]).length?`<p class="mu" style="padding:0 20px 16px;font-size:12px">部分來源暫時抓不到：${esc(A.errs.join('；'))}</p>`:''}`:`<p class="empty">其他來源暫時抓不到：${esc((A.errs||[]).join('；'))}</p>`)}
 else if(ind=='換算器'){h=sec('匯率換算','依 Yahoo Finance 中間價換算，不含銀行手續費與買賣價差',`<div class="row" id="cvt" style="padding:0 20px 8px"><input id="ca" type="number" inputmode="decimal" value="1000" aria-label="金額"><select id="cf" aria-label="從">${CUR().map(c=>`<option value="${c}" ${c=='USD'?'selected':''}>${c} ${BN[c]||(c=='TWD'?'台幣':'')}</option>`).join('')}</select><span class="mu">換成</span><select id="ct" aria-label="到">${CUR().map(c=>`<option value="${c}" ${c=='TWD'?'selected':''}>${c} ${BN[c]||(c=='TWD'?'台幣':'')}</option>`).join('')}</select></div><div class="px" id="cr" style="padding:0 20px;margin-bottom:24px"></div>`);m.innerHTML=h;['ca','cf','ct'].forEach(i=>$(i).oninput=$(i).onchange=cvtCalc);cvtCalc();return}
 else if(mkt=='CR'){const cg=MD.cg||{},C=cg.coins||{},f=(MD.fng||[])[0],u=twd('USD');
  const kv=[cg.mcap?`<div><b>全球加密市值</b>${big(cg.mcap)} USD</div><div><b>市值 24h 變動</b>${pc(cg.chg)}</div><div><b>BTC 市占</b>${cg.btcd.toFixed(1)}%</div>`:'',f?`<div><b>恐懼與貪婪指數</b>${esc(f[0])} ${esc(FG[f[1]]||f[1])}</div>`:''].join('');
  const rows=L('加密貨幣').sort((a,b)=>((C[a.code.split('-')[0]]||[999])[0])-((C[b.code.split('-')[0]]||[999])[0])).map(s=>{const c=C[s.code.split('-')[0]]||[];
   return `<tr class="r" tabindex="0" data-k="${esc(s.code)}" aria-label="${esc(s.name)}，按 Enter 看詳情"><td><span class="rk">${esc(c[0]||'')}</span><b>${esc(s.name)}</b><span class="tag">${esc(s.code.split('-')[0])}</span></td><td>${fp(s.p)}${u?`<br><small class="mu">NT$ ${(s.p*u).toLocaleString('en',{maximumFractionDigits:s.p*u<10?3:0})}</small>`:''}</td><td>${pc(c[4]!=null?c[4]:s.chg)}</td><td>${pc(c[5])}</td><td>${big(c[1])}</td><td>${spark(s)}</td></tr>`}).join('');
  h=(kv?`<div class="sec" style="padding:4px 20px 12px"><div class="kv">${kv}</div></div>`:'')+sec('加密貨幣','美元計價・24 小時交易；漲跌幅為 24 小時',tbl(['幣種','價格（USD）','24h','7日','市值','30日走勢'],rows))}
 else{h=sec(ind,ind=='利率'?'殖利率（%），漲跌為百分點':'',tbl(H,L(ind).map(s=>frow(s)).join('')))}
 m.innerHTML=h||'<p class="empty">沒有符合的項目</p>'}
function finDetail(key,range=90){const s=M[key];if(!s)return;range=Math.min(range,s.k.length);const R=s.k.slice(-range),hi=Math.max(...R.map(x=>x.h)),lo=Math.min(...R.map(x=>x.l));
 $('md').innerHTML=`<div class="mh"><div><b class="mt">${esc(s.name)}</b><br><span class="tag nm">${esc(s.code)} ・ ${esc(s.sub)}</span></div><button class="chip md-close" aria-label="關閉詳細資訊">✕ 關閉</button></div>
 <div class="px ${cls(s,s.chg)}">${fp(s.p)} <small>${chgTxt(s)}</small></div>
 <div class="row rg">${[30,60,90].map(n=>`<button class="chip ${n==range?'on':''}" data-r="${n}" aria-pressed="${n==range}">${n}日</button>`).join('')}<small class="mu"><span style="color:#c8963e">━</span> 5日 <span style="color:#5b86a8">━</span> 20日 <span style="color:#8f7aa8">━</span> 60日</small></div><canvas class="kchart" role="img" aria-label="${esc(s.name)} 走勢圖"></canvas>${chartSummary(s,range)}
 <div class="kv"><div><b>前一日收盤</b>${fp(s.pv)}</div><div><b>${range}日最高</b>${fp(hi)}</div><div><b>${range}日最低</b>${fp(lo)}</div></div>
 <p class="mu" style="font-size:12px">資料：Yahoo Finance，由 GitHub Actions 約每 10 分鐘更新（可能有延遲）。加密貨幣以 UTC 日界線計算日 K。</p>`;
 openModal();draw(s,range);cur=null;
 $('md').onclick=e=>{const t=e.target;if(t.classList&&t.classList.contains('md-close'))closeModal();else if(t.dataset.r)finDetail(key,+t.dataset.r)}}
async function loadMarkets(){try{const d=await getJSON('markets.json',6e4);MD=d.data;MU=d.updated;updateDataBanner();
  for(const x of MD.items){const[p,pv]=[x[4],x[5]];M[x[0]]={m:x[2],code:x[0],name:x[1],sub:x[3],p,pv,chg:x[3]=='利率'?p-pv:pv?(p/pv-1)*100:0,k:x[6].map(a=>({t:a[0],o:a[1],h:a[2],l:a[3],c:a[4],v:0}))}}
  if(FIN[mkt]){if(ind=='換算器'&&$('cvt')){SIG=mkt+ind+q+MU;cvtCalc()}else render()}}
 catch(e){console.warn('markets.json 載入失敗',e);if(FIN[mkt]&&!MD)$('main').innerHTML='<p class="empty">金融行情暫時無法載入：markets-data 工作流程可能還沒執行過，請到 GitHub Actions 手動執行一次。</p>'}}
setInterval(()=>{if(!document.hidden&&liveOn&&FIN[mkt])loadMarkets()},6e4);
// 回到前景/視窗聚焦時立即刷新，不必手動重新整理
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&liveOn)refreshAll()});
window.addEventListener('focus',()=>{if(liveOn)refreshAll()});
let REFRESHING=false;
async function refreshAll(){if(REFRESHING)return;REFRESHING=true;try{if(await loadQuotes()){recalc();if($('ov').style.display!='block')render()}if(FIN[mkt])await loadMarkets();if(mkt=='CAL')await loadCal()}finally{REFRESHING=false}}
// ───────── 三大法人、行事曆（資料來自 data 分支的 chips.json、calendar.json） ─────────
let CHD=null,CHU='',CHLOAD=0,CHK='A',CHETF=false,CD=null,CU='',ECO={imp:'M',c:''};
const CT=['經濟數據','除權息','財報'],TZ_='Asia/Taipei',tdy=()=>new Date().toLocaleDateString('sv',{timeZone:TZ_});
const CN2={USD:'美國',EUR:'歐元區',JPY:'日本',GBP:'英國',CNY:'中國',AUD:'澳洲',CAD:'加拿大',CHF:'瑞士',NZD:'紐西蘭'},IMPN={High:'高',Medium:'中',Low:'低',Holiday:'假日'};
async function loadChips(){CHLOAD=1;try{const d=await getJSON('chips.json',3e5);CHD=d.data;CHU=d.updated}catch(e){CHD={err:'三大法人資料暫時無法載入：chips.json 還沒產生。請到 GitHub Actions 手動執行一次 stock-data（mode 填 chips 或 daily），之後每個交易日 18:30 會自動更新。'}}if(mkt=='TW'&&ind=='🏛 三大法人')render()}
function chipsHtml(){if(!CHD){if(!CHLOAD)loadChips();return '<p class="empty">三大法人資料載入中…</p>'}
 if(CHD.err)return `<div class="sec"><p class="empty">${esc(CHD.err)}</p></div>`;
 const D=CHD,k={A:5,F:2,T:3,D:4}[CHK],rows=D.rows.filter(r=>CHETF||!r[0].startsWith('00')),top=[...rows].sort((a,b)=>b[k]-a[k]).slice(0,20),bot=[...rows].sort((a,b)=>a[k]-b[k]).slice(0,20);
 const n=v=>`<span class="${v>=0?'up':'dn'}">${v>0?'+':''}${v.toLocaleString()}</span>`,
  tb=(t,a)=>sec(t,'單位：張',`<div class="tw"><table class="tt"><tr><th scope="col">股票</th><th scope="col">外資</th><th scope="col">投信</th><th scope="col">自營商</th><th scope="col">合計</th></tr>${a.map(r=>`<tr class="r" tabindex="0" data-k="TW${esc(r[0])}" aria-label="${esc(r[0])} ${esc(r[1])}，按 Enter 看詳情"><td><span class="cd">${esc(r[0])}</span>${esc(r[1])}</td><td>${n(r[2])}</td><td>${n(r[3])}</td><td>${n(r[4])}</td><td>${n(r[5])}</td></tr>`).join('')}</table></div>`),
  kv=(D.total||[]).map(x=>`<div><b>${esc(x[0])}</b>${n(x[1])} 億</div>`).join('');
 return `<div class="sec" style="padding:16px 20px 8px"><div class="row" style="margin-bottom:8px">${[['A','三大法人合計'],['F','外資'],['T','投信'],['D','自營商']].map(([v,t])=>`<button class="chip ${v==CHK?'on':''}" data-ck="${v}" aria-pressed="${v==CHK}">${t}</button>`).join('')}<button class="chip ${CHETF?'on':''}" data-etf="1" aria-pressed="${CHETF}">含 ETF</button><small class="mu">資料日期 ${esc(D.date)}（僅上市；上櫃法人買賣超未含）</small></div>${kv?`<div class="kv">${kv}</div>`:''}</div><div class="industry-grid">${tb('買超 Top 20',top)}${tb('賣超 Top 20',bot)}</div>`}
async function loadCal(){try{const d=await getJSON('calendar.json',3e5);CD=d.data;CU=d.updated}catch(e){if(!CD)CD={err:1}}if(mkt=='CAL'){SIG='';render()}}
function renderCal(){RENDER_SIG='';const sig='CAL'+ind+q+CU+ECO.imp+ECO.c+(CD?1:0);if(sig==SIG&&$('main').firstChild)return;SIG=sig;if(!CT.includes(ind))ind=CT[0];
 $('inds').innerHTML=CT.map(x=>`<button class="chip ${x==ind?'on':''}" data-i="${x}" aria-pressed="${x==ind}">${x}</button>`).join('');
 const m=$('main');if(!CD){m.innerHTML='<p class="empty">行事曆載入中…</p>';return}
 if(CD.err){m.innerHTML='<p class="empty">行事曆暫時無法載入：calendar.json 還沒產生。請到 GitHub Actions 手動執行一次 stock-data（mode 填 calendar），或等 markets-data 整點更新。</p>';return}
 $('stamp').textContent='ForexFactory／證交所／Yahoo Finance・最新抓取 '+CU;
 const ER=CD.errs||{},t0=tdy(),hit=(c,nm)=>!q||(c+nm).toLowerCase().includes(q.toLowerCase()),L='text-align:left;white-space:normal';let h='';
 if(ind=='經濟數據'){const E=(CD.eco||[]).filter(e=>(ECO.imp=='A'||e[3]=='High'||(ECO.imp=='M'&&e[3]=='Medium'))&&(!ECO.c||e[1]==ECO.c)&&hit(e[1],e[2])),cs=[...new Set((CD.eco||[]).map(e=>e[1]))];
  let last='',rows='';for(const e of E){const d=new Date(e[0]),ds=d.toLocaleDateString('zh-TW',{timeZone:TZ_,month:'numeric',day:'numeric',weekday:'short'}),dk=d.toLocaleDateString('sv',{timeZone:TZ_});
   if(ds!=last){last=ds;rows+=`<tr><td colspan="7" style="${L};font-weight:600;background:var(--gut)">${ds}${dk==t0?'　今天':''}</td></tr>`}
   const col=({High:'var(--up)',Medium:'#d9a441'})[e[3]]||'var(--mu)';
   rows+=`<tr style="${d<Date.now()?'opacity:.55':''}"><td>${isNaN(d)?'—':d.toLocaleTimeString('zh-TW',{timeZone:TZ_,hour:'2-digit',minute:'2-digit',hour12:false})}</td><td style="${L}">${esc(CN2[e[1]]||e[1])}</td><td style="${L}">${esc(e[2])}</td><td><span style="color:${col}">●</span> ${IMPN[e[3]]||esc(e[3])}</td><td>${esc(e[4])||'—'}</td><td>${esc(e[5])||'—'}</td><td>${esc(e[6])||'—'}</td></tr>`}
  h=`<div class="sec" style="padding:16px 20px 12px"><div class="row" style="margin-bottom:8px">${[['H','僅高重要性'],['M','中以上'],['A','全部']].map(([v,t])=>`<button class="chip ${v==ECO.imp?'on':''}" data-ei="${v}" aria-pressed="${v==ECO.imp}">${t}</button>`).join('')}</div><div class="row">${[['','全部國家'],...cs.map(c=>[c,CN2[c]||c])].map(([v,t])=>`<button class="chip ${v==ECO.c?'on':''}" data-ec="${esc(v)}" aria-pressed="${v==ECO.c}">${esc(t)}</button>`).join('')}</div></div>`
   +sec('經濟數據日曆','時間為台北時間；事件名稱為英文原文；來源 ForexFactory（非官方），僅供參考',rows?tbl(['時間','國家','事件','重要性','預測','前值','公布'],rows):'<p class="empty">沒有符合條件的事件'+(ER.eco?'<br><small>'+esc(ER.eco)+'</small>':'')+'</p>')}
 else if(ind=='除權息'){const E=(CD.exdiv||[]).filter(x=>x[0]>=t0&&hit(x[1],x[2])),f4=v=>v==null?'—':+(+v).toFixed(4);
  h=sec('除權息預告','上市＋上櫃。配息率＝本次現金股利÷近四季 EPS（Yahoo，僅供參考；季配、半年配的公司會偏低）；殖利率＝本次現金股利÷股價（單次，非全年）；ETF 沒有 EPS。金額尚未公布者顯示「—」，有歷史配息的會顯示「上次」金額'+(ER.exdiv&&E.length?'　（部分來源失敗：'+esc(ER.exdiv)+'）':''),E.length?tbl(['日期','股票','類型','現金股利','配股／現增','配息率','殖利率'],E.map(x=>{const c=x[4],eps=x[6],px=x[7],po=c&&eps>0?c/eps*100:null,yl=c&&px>0?c/px*100:null;
   return `<tr class="r" tabindex="0" data-k="TW${esc(x[1])}" aria-label="${esc(x[1])} ${esc(x[2])}，按 Enter 看詳情"><td style="${L}">${esc(x[0])}${x[0]==t0?'　今天':''}</td><td style="${L}"><span class="cd">${esc(x[1])}</span>${esc(x[2])} <span class="tag">${x[8]=='TPEx'?'上櫃':'上市'}</span></td><td>${x[3]=='息'?'除息':x[3]=='權'?'除權':x[3]=='權息'?'除權息':esc(x[3])}</td><td>${c!=null?f4(c):x[9]?`<span class="mu">上次 ${f4(x[9])}</span>`:'—'}</td><td>${x[5]?'每千股配 '+Math.round(x[5]*1000)+' 股':x[10]&&x[10][0]?'現增 $'+f4(x[10][0])+(x[10][1]?'・每千股認購 '+Math.round(x[10][1]*1000)+' 股':''):'—'}</td><td>${po==null?'—':`<span class="${po>100?'up':''}">${po.toFixed(1)}%</span>`}</td><td>${yl==null?'—':yl.toFixed(2)+'%'}</td></tr>`}).join('')):'<p class="empty">目前沒有符合的除權息預告'+(ER.exdiv?'<br><small>'+esc(ER.exdiv)+'</small>':'')+'</p>')+(CD.dbg&&Object.keys(CD.dbg).length?`<details class="mu" style="padding:0 20px 16px;font-size:12px"><summary>欄位診斷（資料對不上時請把這段貼給開發者）</summary><pre style="white-space:pre-wrap">${esc(JSON.stringify(CD.dbg,null,1))}</pre></details>`:'')}
 else{const E=[...(CD.tw||[]),...(CD.us||[])].filter(x=>x[0]>=t0&&hit(x[2],x[3])).sort((a,b)=>a[0]<b[0]?-1:1).slice(0,300);
  h=sec('財報與申報日','台股為法定申報期限（個別公司公告日可能更早）；美股為精選名單的財報日（Yahoo，可能是預估）',E.length?tbl(['日期','市場','標的','說明'],E.map(x=>`<tr${x[1]=='US'&&x[2]?` class="r" tabindex="0" data-k="US${esc(x[2])}" aria-label="${esc(x[2])} ${esc(x[3])}，按 Enter 看詳情"`:''}><td style="${L}">${esc(x[0])}${x[0]==t0?'　今天':''}</td><td>${x[1]=='US'?'美股':'台股'}</td><td style="${L}">${x[2]?`<span class="cd">${esc(x[2])}</span>`:''}${esc(x[3])}</td><td style="${L}">${esc(x[4])}</td></tr>`).join('')):'<p class="empty">沒有符合的項目</p>')}
 m.innerHTML=h}
document.addEventListener('click',e=>{const t=e.target;
 if(t.dataset.ck){CHK=t.dataset.ck;render()}else if(t.dataset.etf){CHETF=!CHETF;render()}
 else if(t.dataset.ei){ECO.imp=t.dataset.ei;render()}else if(t.dataset.ec!==undefined){ECO.c=t.dataset.ec;render()}});
setInterval(()=>{if(!document.hidden&&liveOn&&mkt=='CAL')loadCal()},3e5);
ind='🔥 全市場熱門';render();parseHash();  // 深連結還原市場（個股等資料載入後開）
loadWatchlist().then(()=>Promise.allSettled([loadHistory(),loadUniverse()])).then(async()=>{
 try{pruneCurated();mergeUniverseIntoCurated()}catch(e){console.warn('整理精選名單／合併 universe 失敗',e)}
 LOAD_DONE=true;DATA_VER++;updateDataBanner();await loadQuotes();recalc();render();
 if(pendingHash){const p=pendingHash;pendingHash=null;
  if(FIN[p.mk]){await loadMarkets();if(M[p.code]){curKey=p.code;finDetail(p.code)}}
  else if(S[p.mk+p.code]){curKey=p.mk+p.code;detail(p.mk+p.code)}}});
