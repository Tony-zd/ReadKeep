/* ReadKeep 应用主逻辑 —— 单页 Shell
   职责：状态管理 / 四主屏渲染 / 阅读器 / 覆盖层 / 事件委托 / 数据服务编排 */
/* 顶层兜底：任何未捕获异常都可视化，杜绝静默白屏 */
window.addEventListener('error',function(e){
  var v=document.getElementById('view');
  if(v&&!v.dataset.fatal){v.dataset.fatal='1';
    v.innerHTML='<div style="padding:28px 22px;font-family:system-ui;color:#5a4f3f">'
      +'<h2 style="font-size:19px;margin:0 0 12px">启动失败</h2>'
      +'<pre style="font-size:11px;line-height:1.6;white-space:pre-wrap;word-break:break-all;background:#efe9da;padding:12px;border-radius:6px">'
      +String(e.message||e.error||e)+'</pre>'
      +'<p style="font-size:12px;line-height:1.7;color:#8a7f6d;margin-top:14px">请把此页截图反馈。</p></div>';}
});
(function(){
'use strict';

/* ============ 状态 ============ */
const S={
  tab:'shelf', filter:'inbox', tag:null, q:'', scope:'all', notesTab:'highlight',
  theme:localStorage.getItem('rk_theme')||'light',
  reader:false, rdId:null, rdPage:0, fs:18, lh:1.95, ls:0, pad:26, font:'serif',
  turnMode:localStorage.getItem('rk_turn_mode')||'page',
  sheet:null, dialog:null, parse:null, syncing:false, history:(()=>{try{return JSON.parse(localStorage.getItem('rk_history'))||[]}catch(e){return[]}})(),
  toastTimer:null
};
const $=s=>document.querySelector(s);
const APP_VERSION='1.0.19 (20)';
/* 开源默认服务地址占位值；实际地址在「设置 → 解析服务」中配置并保存在本机 */
const DEFAULT_SERVICE_URL='https://readkeep.example.com';
const view=$('#view');
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const reEsc=s=>String(s).replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
const icon=i=>`<span class="i" data-i="${i}"></span>`;
function applyNativeSafeTop(){
  try{
    const v=window.ReadKeepNative?.getStatusBarHeightCss?.();
    if(typeof v==='number'&&v>0)document.documentElement.style.setProperty('--safe-top',v+'px');
  }catch(err){/* 浏览器预览无原生桥接时使用 CSS 回退值 */}
}
applyNativeSafeTop();

/* ============ 主题 ============ */
function applyTheme(){document.documentElement.dataset.theme=S.theme;document.body.dataset.theme=S.theme}

/* ============ 渲染调度 ============ */
async function renderAll(){
  applyTheme();
  renderTabbar();
  await renderView();
  if(S.reader)await renderReader();
  await renderSheetState();
  renderDialog();
  injectIcons(document);
}
function renderTabbar(){
  $('#tabbar').querySelectorAll('.tb').forEach(b=>{
    b.setAttribute('aria-current',b.dataset.tab===S.tab?'true':'false');
  });
}
async function renderView(){
  let html;
  if(S.tab==='shelf')html=await viewShelf();
  else if(S.tab==='search')html=await viewSearch();
  else if(S.tab==='notes')html=await viewNotes();
  else html=await viewSettings();
  view.innerHTML=html;
  injectIcons(view);
}
function toast(msg){
  const t=$('#toast');t.textContent=msg;t.classList.add('on');
  clearTimeout(S.toastTimer);S.toastTimer=setTimeout(()=>t.classList.remove('on'),2200);
}

/* ============ 书柜 ============ */
async function viewShelf(){
  let list=await DB.articles(null);
  list=list.filter(a=>(S.filter===null||a.status===S.filter)&&(!S.tag||(a.tags&&a.tags.includes(S.tag))));
  const fs=[['inbox','收件箱'],['later','稍后读'],['read','已读'],[null,'全部']];
  const all=await DB.articles(null);
  const unread=all.filter(a=>a.status!=='read').length;
  const cnt=st=>st===null?all.length:all.filter(a=>a.status===st).length;
  return `<div class="page">
    <div class="ptr" id="ptr" aria-hidden="true">${icon('refresh')}<span id="ptrText">下拉同步</span></div>
    <div class="ph"><div><h2>书柜</h2><div class="sub">${all.length} 篇 · ${unread} 篇未读</div></div>
      <button class="icobtn" data-act="add" aria-label="添加文章">${icon('plus')}</button></div>
    <button class="sbox static" data-act="search-open">${icon('search')}<span>搜索正文、标题、标注…</span></button>
    <div class="chips">${fs.map(([v,n])=>`<button class="chip ${S.filter===v?'on':''}" data-act="filter" data-v="${v||'all'}">${n}<em>${cnt(v)}</em></button>`).join('')}</div>
    <div class="chips">${['all',...(await DB.tags())].map(t=>`<button class="chip ${(S.tag||'all')===t?'on':''}" data-act="tag" data-v="${t}">${t==='all'?'全部标签':t}</button>`).join('')}</div>
    <div class="sec-t">${list.length} 篇</div>
    ${list.length?list.map(card).join(''):cardEmpty()}
  </div>`;
}
function card(a){
  return `<div class="acard" data-act="open" data-id="${a.id}" role="button" tabindex="0">
    <div class="row1"><span class="site">${esc((a.site||'?').slice(0,1))}</span><span class="domain">${esc(a.domain||'')}</span>${a.status!=='read'?'<span class="unread"></span>':''}</div>
    <h3>${esc(a.title)}</h3><div class="abs">${esc(a.abs||'')}</div>
    <div class="row3"><span>${a.mins||0} 分钟</span><span>·</span><span>${(a.words||0).toLocaleString()} 字</span>
      ${(a.tags||[]).slice(0,2).map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</div>
    <button class="more" data-act="more" data-id="${a.id}" aria-label="更多">${icon('more')}</button></div>`;
}
function cardEmpty(){
  return `<div class="empty">${icon('empty')}<h4>这里还空着</h4><p>当前筛选下没有文章。换个筛选，或先收一篇进来。</p>
    <button class="btn primary" data-act="add">收进书柜</button></div>`;
}

/* ============ 搜索 ============ */
async function viewSearch(){
  const scopes=[['all','全部'],['title','标题'],['body','正文'],['tag','标签'],['anno','标注'],['summary','摘要']];
  const sres=S.q.trim()?await searchResultsHtml():searchEmpty();
  return `<div class="page"><div class="ph"><div><h2>搜索</h2><div class="sub">正文 · 标题 · 标签 · 标注 · 摘要</div></div></div>
    <div class="sbox">${icon('search')}<input id="q" data-act="search-input" value="${esc(S.q)}" placeholder="输入关键词即时检索" aria-label="搜索关键词"></div>
    <div class="chips">${scopes.map(([v,n])=>`<button class="chip ${S.scope===v?'on':''}" data-act="scope" data-v="${v}">${n}</button>`).join('')}</div>
    <div id="sres">${sres}</div></div>`;
}
function searchEmpty(){
  return S.history.length?
    `<div class="sec-t">最近搜索</div>${S.history.map(h=>`<button class="hrow" data-act="history" data-v="${esc(h)}">${icon('search')}<span style="flex:1">${esc(h)}</span>${icon('chev')}</button>`).join('')}
     <p class="hint" style="margin-top:16px">搜索范围覆盖已离线保存的正文与标注，不需要联网。</p>`:
    `<div class="empty">${icon('search')}<h4>按内容检索</h4><p>输入关键词，正文、标题、标注与摘要都能命中。</p></div>`;
}
function hlq(text,q){
  const s=esc(text);if(!q)return s;
  return s.replace(new RegExp(reEsc(esc(q)),'gi'),m=>`<mark class="q">${m}</mark>`);
}
async function searchResultsHtml(){
  const q=S.q.trim().toLowerCase();if(!q)return searchEmpty();
  const arts=await DB.search(q);
  if(!arts.length)return `<div class="empty">${icon('search')}<h4>没有命中</h4><p>换个关键词，或把范围切到「全部」。</p></div>`;
  return `<div class="sec-t">${arts.length} 条结果</div>`+arts.slice(0,20).map(a=>
    `<div class="acard" data-act="open" data-id="${a.id}"><div class="row1"><span class="tag">文章</span></div>
     <h3>${hlq(a.title,q)}</h3><div class="abs">${hlq(a.abs,q)}</div></div>`).join('');
}

/* ============ 标注 ============ */
async function viewNotes(){
  const tabs=[['highlight','高亮'],['note','批注'],['summary','摘要']];
  let groups=[];
  const arts=await DB.articles(null);
  for(const a of arts){
    const anns=await DB.annotationsByArticle(a.id);
    anns.filter(x=>x.type===S.notesTab).forEach(x=>groups.push({a,x}));
  }
  const counts={};await Promise.all((await DB.articles(null)).map(async a=>{
    const anns=await DB.annotationsByArticle(a.id);
    anns.forEach(x=>counts[x.type]=(counts[x.type]||0)+1);
  }));
  return `<div class="page"><div class="ph"><div><h2>标注</h2><div class="sub">共 ${(counts.highlight||0)+(counts.note||0)+(counts.summary||0)} 条 · 点击可跳回原文</div></div>
    <button class="btn sm" data-act="export-annos">${icon('download')}导出标注</button></div>
    <div class="chips">${tabs.map(([v,n])=>`<button class="chip ${S.notesTab===v?'on':''}" data-act="notes-tab" data-v="${v}">${n}<em>${counts[v]||0}</em></button>`).join('')}</div>
    ${groups.length?groups.map(({a,x})=>`<div class="anno-group"><div class="anno-head"><b>${esc(a.title)}</b><span>${esc(fmtTime(x.ts))}</span></div>
      <div class="anno" data-act="jump-anno" data-id="${x.id}" role="button" tabindex="0">
        ${x.quote?`<blockquote>${esc(x.quote)}</blockquote>`:''}
        ${x.note?`<div class="mine">${esc(x.note)}</div>`:''}
        <div class="meta2">${x.color||x.type} · TextQuote 锚定</div>
        <button class="del" data-act="del-anno" data-id="${x.id}" aria-label="删除标注">${icon('trash')}</button>
      </div></div>`).join(''):cardEmpty()}</div>`;
}
function fmtTime(iso){
  if(!iso)return'';
  try{const d=new Date(iso);return `${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`}catch(e){return''}
}
/* ============ 标注导出（Markdown） ============ */
const ANNO_COLOR_LABEL={yellow:'黄色',green:'绿色',blue:'蓝色',pink:'粉色'};
const ANNO_TYPE_LABEL={highlight:'高亮',note:'批注',summary:'摘要'};
function sortAnnos(anns){
  return anns.slice().sort((x,y)=>{
    const sx=x.type==='summary'?1:0,sy=y.type==='summary'?1:0;
    if(sx!==sy)return sx-sy;
    const px=+x.para_index||0,py=+y.para_index||0;
    if(px!==py)return px-py;
    return String(x.ts||'').localeCompare(String(y.ts||''));
  });
}
function mdQuote(text){
  return String(text||'').split('\n').map(l=>'> '+l).join('\n');
}
function annotationLinesMd(x){
  const lines=[];
  const color=x.color&&ANNO_COLOR_LABEL[x.color]?'（'+ANNO_COLOR_LABEL[x.color]+'）':'';
  const when=x.ts?' · '+fmtTime(x.ts):'';
  if(x.type==='summary'){
    lines.push('**摘要**'+when);lines.push('');
    lines.push(String(x.note||'').trim());lines.push('');
  }else if(x.type==='note'){
    lines.push('**批注**'+color+when);lines.push('');
    if(x.quote)lines.push(mdQuote(x.quote));
    if(x.note)lines.push((x.quote?'\n':'')+'批注：'+String(x.note).trim());
    lines.push('');
  }else{
    lines.push('**高亮**'+color+when);lines.push('');
    if(x.quote)lines.push(mdQuote(x.quote));lines.push('');
  }
  return lines;
}
function annotationsLinesMd(anns){
  const lines=[];
  sortAnnos(anns).forEach(x=>{annotationLinesMd(x).forEach(l=>lines.push(l))});
  return lines;
}
async function buildAnnotationsMarkdown(){
  const arts=await DB.articles(null);
  const counts={highlight:0,note:0,summary:0};
  const sections=[];
  let total=0,artCount=0;
  for(const a of arts){
    const anns=await DB.annotationsByArticle(a.id);
    if(!anns.length)continue;
    artCount++;total+=anns.length;
    anns.forEach(x=>{counts[x.type]=(counts[x.type]||0)+1});
    const meta=[];if(a.site)meta.push(a.site);if(a.domain)meta.push(a.domain);
    const out=['## '+String(a.title||'未命名').replace(/\n+/g,' '),''];
    if(meta.length)out.push('- 来源：'+meta.join(' · '));
    if(a.url)out.push('- 原文：'+a.url);
    if(meta.length||a.url)out.push('');
    annotationsLinesMd(anns).forEach(l=>out.push(l));
    sections.push(out.join('\n').trim());
  }
  const now=new Date();
  const ts=`${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')} ${String(now.getHours()).padStart(2,'0')}:${String(now.getMinutes()).padStart(2,'0')}`;
  const head=[
    '# ReadKeep 标注导出','',
    `导出时间：${ts}`,
    `统计：${artCount} 篇文章 · ${total} 条标注（高亮 ${counts.highlight||0} · 批注 ${counts.note||0} · 摘要 ${counts.summary||0}）`,
    '','---','',''
  ].join('\n');
  return head+(sections.length?sections.join('\n\n---\n\n')+'\n':'（还没有标注）\n');
}

/* ============ 设置 ============ */
async function viewSettings(){
  const stats=await DB.stats();
  const svcMode=localStorage.getItem('rk_service_mode')||'remote';
  const svcUrl=localStorage.getItem('rk_service_url')||DEFAULT_SERVICE_URL;
  return `<div class="page"><div class="ph"><div><h2>设置</h2><div class="sub">仅本机数据 · 无账号</div></div></div>
    <div class="sec-t">阅读偏好</div><div class="setgroup">
      <div class="setrow"><div class="lbl">默认字号<small>阅读器初始值</small></div><div class="stepper"><button data-act="set-fs" data-v="-1">−</button><b>${S.fs}</b><button data-act="set-fs" data-v="1">+</button></div></div>
      <div class="setrow"><div class="lbl">默认主题</div><div class="seg">${[['light','日间'],['dark','夜间'],['eink','墨屏']].map(([v,n])=>`<button data-act="set-theme" data-v="${v}" class="${S.theme===v?'on':''}">${n}</button>`).join('')}</div></div>
      <div class="setrow"><div class="lbl">阅读方式<small>分页翻页或连续上滑</small></div><div class="seg">${[['page','分页'],['scroll','连续']].map(([v,n])=>`<button data-act="set-turn" data-v="${v}" class="${S.turnMode===v?'on':''}">${n}</button>`).join('')}</div></div>
      <div class="setrow"><div class="lbl">行距</div><div class="seg">${[[1.7,'紧'],[1.95,'标准'],[2.2,'宽']].map(([v,n])=>`<button data-act="set-lh" data-v="${v}" class="${S.lh==v?'on':''}">${n}</button>`).join('')}</div></div>
    </div>
    <div class="sec-t">数据</div><div class="setgroup">
      <div class="stat"><div><b>${stats.articles}</b><span>篇文章</span></div><div><b>${stats.imgs}</b><span>张图片</span></div><div><b>${stats.mb}</b><span>MB</span></div></div>
      <div class="setrow"><div class="lbl">导出全部数据<small>JSON，可直接备份带走</small></div><button class="btn sm" data-act="export-all">${icon('download')}导出</button></div>
      <div class="setrow"><div class="lbl">导出全部标注<small>Markdown，按文章分组</small></div><button class="btn sm" data-act="export-annos">${icon('download')}导出</button></div>
      <div class="setrow"><div class="lbl">解析服务<small>${svcMode==='remote'?'当前：远端 '+esc(svcUrl):'当前：内置样例（mock）'}</small></div><button class="btn sm" data-act="service">设置</button></div>
    </div>
    <div class="sec-t">关于</div><div class="setgroup">
      <div class="setrow"><div class="lbl">版本</div><div class="val">${APP_VERSION}</div></div>
      <div class="setrow"><div class="lbl">选区菜单内核</div><div class="val">ReaderWebView</div></div>
      <div class="setrow"><div class="lbl">数据权威</div><div class="val">本地优先</div></div>
    </div></div>`;
}

/* ============ Agent 待收队列同步 ============ */
function markSyncUi(){
  const ptr=$('#ptr');if(ptr)ptr.classList.toggle('busy',!!S.syncing);
  document.querySelectorAll('[data-act="sync-now"]').forEach(b=>{b.disabled=!!S.syncing});
}
async function syncInbox({manual=false}={}){
  if(S.syncing)return;
  const mode=localStorage.getItem('rk_service_mode')||'remote';
  if(mode!=='remote'){
    if(manual)toast('当前为内置样例模式，无法同步');
    return;
  }
  if(!window.ParseClient||typeof ParseClient.syncInbox!=='function'){
    if(manual)toast('同步能力不可用');
    return;
  }
  S.syncing=true;markSyncUi();
  let added=0,skipped=0;const acked=[];
  try{
    const items=await ParseClient.syncInbox();
    const existing=await DB.articles(null);
    const known=new Set(existing.map(a=>String(a.url||'').trim()).filter(Boolean));
    for(const item of (items||[])){
      if(!item||item.id==null)continue;
      const url=String(item.url||'').trim();
      if(!url)continue;
      acked.push(item.id);
      if(known.has(url)){skipped++;continue}
      const art=item.article||{};
      const status=['inbox','later','read'].includes(item.article_status)?item.article_status:'inbox';
      const newId=await DB.addArticle({
        url,
        title:art.title||item.title||'未命名文章',
        author:art.author||'',site:art.site||'',domain:art.domain||'',
        abs:art.abs||'',words:art.words||0,mins:art.mins||0,imgs:art.imgs||0,
        status,created_at:item.created_at||new Date().toISOString(),
        content_html:art.content_html||''
      });
      if(newId==null)continue;
      known.add(url);
      const tags=['agent'].concat(Array.isArray(item.tags)?item.tags:[]);
      if(DB.tagArticle)await DB.tagArticle(newId,tags);
      /* Agent 投稿只入库正文、标签与状态，不生成批注（避免污染阅读器的标注体系） */
      added++;
    }
    if(acked.length){
      try{await ParseClient.ackInbox(acked)}catch(e){/* ACK 失败不阻塞：下次同步会重拉并由本地去重跳过 */}
    }
    localStorage.setItem('rk_last_sync',new Date().toISOString());
    if(added>0)await renderView();
    if(manual||added>0)toast(added>0?('已同步 '+added+' 篇'+(skipped?('，跳过 '+skipped+' 篇重复'):'')):'没有新文章');
  }catch(e){
    if(manual)toast('同步失败：'+(e&&e.message?e.message:e));
  }finally{
    S.syncing=false;markSyncUi();
    if(S.sheet&&S.sheet.kind==='service')sheetService();
  }
}

/* ============ 书柜下拉刷新同步 ============ */
const PTR_THRESHOLD=56,PTR_MAX=96;
let ptrStartY=null,ptrPull=0,ptrArmed=false;
function setPtr(h,{dragging=false,text=''}={}){
  const el=$('#ptr');if(!el)return;
  el.classList.toggle('dragging',!!dragging);
  el.style.height=Math.max(0,h)+'px';
  if(text){const t=$('#ptrText');if(t)t.textContent=text}
}
function ptrAtTop(){return (view.scrollTop||0)<=0}
async function triggerPullSync(){
  const el=$('#ptr');if(!el)return;
  el.classList.remove('dragging');el.classList.add('on','busy');
  el.style.height='44px';
  const t=$('#ptrText');if(t)t.textContent='同步中…';
  try{await syncInbox({manual:true})}catch(e){/* 错误由 syncInbox 以 toast 呈现 */}
  const cur=$('#ptr');
  if(cur){cur.classList.remove('busy','on');cur.style.height='0px'}
  ptrPull=0;ptrArmed=false;
}
function endPull(){
  if(ptrStartY==null)return;
  ptrStartY=null;
  if(ptrArmed){ptrArmed=false;triggerPullSync()}
  else{ptrPull=0;setPtr(0)}
}
view.addEventListener('touchstart',e=>{
  if(S.tab!=='shelf'||S.reader||S.sheet||S.dialog||S.syncing)return;
  if(e.touches.length!==1||!ptrAtTop())return;
  ptrStartY=e.touches[0].clientY;ptrPull=0;ptrArmed=false;
},{passive:true});
view.addEventListener('touchmove',e=>{
  if(ptrStartY==null)return;
  if(!ptrAtTop()){ptrStartY=null;ptrArmed=false;setPtr(0);return}
  const dy=e.touches[0].clientY-ptrStartY;
  if(dy<=0){ptrPull=0;ptrArmed=false;setPtr(0,{dragging:true});return}
  ptrPull=Math.min(PTR_MAX,dy*0.55);
  ptrArmed=ptrPull>=PTR_THRESHOLD;
  setPtr(ptrPull,{dragging:true,text:ptrArmed?'松开同步':'下拉同步'});
  if(e.cancelable)e.preventDefault();
},{passive:false});
view.addEventListener('touchend',endPull,{passive:true});
view.addEventListener('touchcancel',()=>{ptrStartY=null;ptrArmed=false;ptrPull=0;setPtr(0)},{passive:true});

/* ============ 阅读器 ============ */
const PAGE_GAP=36;
const WECHAT_IMG_RE=/(^|\.)(qpic\.cn|qlogo\.cn)$/i;
/* 微信图片有 Referer 防盗链：已由服务端重写的保持不动，旧文章在此兜底改写 */
function proxiedImgSrc(raw){
  const s=String(raw||'').trim();
  if(!/^https?:\/\//i.test(s))return s;
  try{
    const u=new URL(s);
    if(/\/api\/image$/i.test(u.pathname)){
      /* 图片代理地址跟随当前配置的解析服务，不写死 IP */
      const svc=window.ParseClient&&window.ParseClient.serviceUrl?window.ParseClient.serviceUrl():'';
      if(svc){try{const base=new URL(svc);if(base.origin!==u.origin)return base.origin+u.pathname+u.search}catch(e){}}
      return s;
    }
    if(WECHAT_IMG_RE.test(u.hostname)&&window.ParseClient&&window.ParseClient.imageProxy){
      return window.ParseClient.imageProxy(s);
    }
  }catch(e){}
  return s;
}
function blocksOf(a){
  if(a._blocks)return a._blocks;
  const box=document.createElement('div');box.innerHTML=a.content_html||'';
  const blocks=[];let pi=0;
  const addText=raw=>{
    const text=String(raw||'').replace(/\s+/g,' ').trim();
    if(!text)return;
    blocks.push({type:'p',text,pi:pi++});
  };
  const addImg=raw=>{
    const src=proxiedImgSrc(raw);
    if(src&&!/^data:/i.test(src))blocks.push({type:'img',src});
  };
  const visit=node=>{
    Array.from(node.children).forEach(el=>{
      const tag=el.tagName;
      if(tag==='P'||tag==='H2'||tag==='H3'||tag==='H4'||tag==='H5'||tag==='LI'||tag==='BLOCKQUOTE'){
        addText(el.textContent);
        el.querySelectorAll('img').forEach(im=>addImg(im.getAttribute('src')));
      }else if(tag==='FIGURE'){
        el.querySelectorAll('img').forEach(im=>addImg(im.getAttribute('src')));
        const cap=el.querySelector('figcaption');if(cap)addText(cap.textContent);
      }else if(tag==='IMG'){
        addImg(el.getAttribute('src'));
      }else{
        visit(el);
      }
    });
  };
  visit(box);
  if(!blocks.some(b=>b.type==='p'))blocks.unshift({type:'p',text:'（暂无正文，正在解析…）',pi:0});
  a._blocks=blocks;
  return blocks;
}
function parasOf(a){
  if(a._paras)return a._paras;
  a._paras=blocksOf(a).filter(b=>b.type==='p').map(b=>b.text);
  if(!a._paras.length)a._paras=['（暂无正文，正在解析…）'];
  return a._paras;
}
function decorateText(text,pi,anns){
  let out=esc(text);
  /* 单段标注：quote 为整段内文本；跨段标注：quote 用 \n 分隔各段，按起始 para_index 偏移取本段片段 */
  anns.filter(x=>x.type!=='summary'&&x.quote).forEach(x=>{
    const segs=String(x.quote).split('\n');
    const idx=pi-(+x.para_index);
    const q=segs.length===1?(idx===0?segs[0]:''):(idx>=0&&idx<segs.length?segs[idx]:'');
    if(!q)return;
    const eq=esc(q);
    if(eq&&out.includes(eq))out=out.replace(eq,`<mark class="hl ${x.color||'yellow'}" data-act="show-anno" data-id="${x.id}">${eq}</mark>`);
  });
  return out;
}
function pageStep(){
  const inner=$('#rdInner');
  return (parseFloat(inner.style.getPropertyValue('--page-w'))||0)+PAGE_GAP;
}
function pageOfEl(el){
  const inner=$('#rdInner'),step=pageStep();
  if(!el||!step)return 0;
  return Math.max(0,Math.floor((el.getBoundingClientRect().left-inner.getBoundingClientRect().left)/step));
}
function updatePageUi(){
  if(S.turnMode==='scroll'){updateScrollProgress();return}
  const pages=S._pages||1;
  $('#rdBar').style.width=(((S.rdPage+1)/pages)*100)+'%';
  $('#rdInfo').innerHTML=`<button class="rd-pg" data-act="rd-prev" ${S.rdPage<=0?'disabled':''} aria-label="上一页">‹</button><span>${S.rdPage+1} / ${pages}</span><button class="rd-pg" data-act="rd-next" ${S.rdPage>=pages-1?'disabled':''} aria-label="下一页">›</button>`;
  if(!$('#drawer').hidden){
    $('#drawer').querySelectorAll('[data-p]').forEach(btn=>{
      const el=$('#rdInner').querySelector(`p[data-p="${btn.dataset.p}"]`);
      btn.classList.toggle('on',!!el&&pageOfEl(el)===S.rdPage);
    });
  }
}
function applyPageTransform(animate=true){
  const inner=$('#rdInner');
  if(animate===false)inner.style.transition='none';
  inner.style.transform=`translateX(-${S.rdPage*pageStep()}px)`;
  if(animate===false){void inner.offsetWidth;inner.style.transition='';}
}
function layoutPages(){
  if(!S.reader)return;
  const art=$('#rdArt'),inner=$('#rdInner');
  if(S.turnMode==='scroll'){updateScrollProgress();return}
  const side=Math.max(16,Math.min(40,+S.pad||26));
  const pageW=Math.max(180,art.clientWidth-side*2);
  inner.style.setProperty('--side-pad',side+'px');
  inner.style.setProperty('--page-w',pageW+'px');
  inner.style.setProperty('--page-gap',PAGE_GAP+'px');
  inner.style.transition='none';
  inner.style.transform='translateX(0)';
  void inner.offsetWidth;
  const mark=inner.querySelector('#rdEndMark');
  let pages=1;
  if(mark){
    const step=pageW+PAGE_GAP;
    const rel=mark.getBoundingClientRect().left-inner.getBoundingClientRect().left;
    pages=Math.max(1,Math.floor(rel/step)+1);
  }
  S._pages=pages;
  S.rdPage=Math.max(0,Math.min(S.rdPage,pages-1));
  applyPageTransform(false);
  inner.style.transition='';
  updatePageUi();
}
function goPage(pg){
  if(S.turnMode!=='page')return;
  const pages=S._pages||1,next=Math.max(0,Math.min(pages-1,pg));
  if(next===S.rdPage)return;
  S.rdPage=next;
  hideHlMenu();window.getSelection()?.removeAllRanges();
  applyPageTransform(true);updatePageUi();
  saveReadPos();
  /* 翻到最后一页即视为读完，自动标记已读 */
  if(next>=pages-1)markReadDone();
}
/* 读完自动已读：分页模式翻到最后一页 / 连续模式滚动到底（≥98%）触发一次。
   只对未读文章生效，且每篇阅读会话最多标记一次，不重复写库刷 toast。 */
function markReadDone(){
  if(S._readMarked||!S.reader||S.rdId==null)return;
  S._readMarked=true;
  (async()=>{
    try{
      const arts=await DB.articles(null);
      const a=arts.find(x=>String(x.id)===String(S.rdId));
      if(!a||a.status==='read')return;
      await DB.setStatus(S.rdId,'read');
      toast('已读完 · 标记为已读');
    }catch(e){/* 标记失败不打断阅读 */}
  })();
}
/* 阅读位置按文章独立保存，避免上一篇的页码/滚动位置串到下一篇 */
const READ_POS_KEY='rk_read_pos';
let rdPosSaveAt=0;
function readPosMap(){
  try{const m=JSON.parse(localStorage.getItem(READ_POS_KEY));return m&&typeof m==='object'?m:{}}catch(e){return{}}
}
function readPosOf(id){return readPosMap()[String(id)]||null}
function saveReadPos(){
  if(!S.reader||S.rdId==null)return;
  const m=readPosMap(),art=$('#rdArt');
  m[String(S.rdId)]={page:S.rdPage||0,scroll:art?Math.max(0,art.scrollTop||0):0,mode:S.turnMode,ts:Date.now()};
  const keys=Object.keys(m);
  if(keys.length>200){
    keys.sort((a,b)=>(m[a].ts||0)-(m[b].ts||0)).slice(0,keys.length-200).forEach(k=>delete m[k]);
  }
  try{localStorage.setItem(READ_POS_KEY,JSON.stringify(m))}catch(e){}
  rdPosSaveAt=Date.now();
}
async function openReader(id,page){
  if(S.reader&&S.rdId!=null&&String(S.rdId)!==String(id))saveReadPos();
  const saved=readPosOf(id);
  S.reader=true;S.rdId=id;
  S._readMarked=false; /* 每篇阅读会话重置「读完已标记」标志 */
  S.rdPage=page!=null?page:Math.max(0,(saved&&saved.page)||0);
  S._pendingScroll=page!=null?0:Math.max(0,(saved&&saved.scroll)||0);
  setTypePanel(false);
  $('#reader').hidden=false;
  const art=$('#rdArt');if(art)art.scrollTop=0;
  await renderReader();
}
function closeReader(){
  if(S.reader)saveReadPos();
  S.reader=false;setTypePanel(false);hideHlMenu();$('#reader').hidden=true;closeSheet();revokeReaderBlobs();
}
function updateScrollProgress(){
  const art=$('#rdArt');if(!art)return;
  const max=art.scrollHeight-art.clientHeight;
  const pct=max>0?Math.min(100,Math.max(0,art.scrollTop/max*100)):100;
  $('#rdBar').style.width=pct+'%';
  $('#rdInfo').textContent=`连续阅读 · ${Math.round(pct)}% · 上滑阅读`;
  /* 滚动到底（≥98%）视为读完，自动标记已读 */
  if(pct>=98)markReadDone();
}
async function renderReader(){
  if(!S.reader||!S.rdId)return;
  const arts=await DB.articles(null);
  const a=arts.find(x=>String(x.id)===String(S.rdId));if(!a){closeReader();return}
  $('#rdTitle').textContent=a.title;
  const blocks=blocksOf(a),anns=await DB.annotationsByArticle(a.id);
  const art=$('#rdArt');
  const pending=S._pendingScroll;S._pendingScroll=null;
  const prevScroll=pending!=null?pending:(art.scrollTop||0);
  const scrollMode=S.turnMode==='scroll',reader=$('#reader');
  reader.classList.toggle('page-mode',!scrollMode);
  reader.classList.toggle('scroll-mode',scrollMode);
  const titleHtml=`<div class="rd-title">${esc(a.title)}</div><div class="rd-meta">${esc(a.site||'')} · ${esc(a.author||'')} · ${a.mins||0} 分钟 · ${(a.words||0).toLocaleString()} 字</div>`;
  const sum=anns.find(x=>x.type==='summary');
  const summaryHtml=`<div class="rd-end">这一篇的摘要<textarea id="rdSummary" data-act="rd-summary" placeholder="写下这篇让你停下来的地方…">${esc(sum?sum.note:'')}</textarea></div>`;
  const renderBlock=isFirst=>b=>{
    if(b.type==='img')return `<figure class="rd-fig"><img data-src="${esc(b.src)}" alt="" decoding="async" referrerpolicy="no-referrer"></figure>`;
    return `<p${isFirst&&b.pi===0?' class="ni"':''} data-p="${b.pi}">${decorateText(b.text,b.pi,anns)}</p>`;
  };
  const html=titleHtml+blocks.map(renderBlock(true)).join('')+summaryHtml+'<span id="rdEndMark" aria-hidden="true" style="display:inline-block;width:1px;height:1px;visibility:hidden"></span>';
  $('#rdInner').innerHTML=html;
  wireReaderImages();
  $('#drawer').innerHTML='<h4>章节目录</h4>'+blocks.map(b=>{
    if(b.type!=='p')return '';
    return `<button class="di" data-act="rd-jump" data-p="${b.pi}">${b.pi+1}. 第 ${b.pi+1} 节</button>`;
  }).join('');
  renderTypePanel();
  applyRdStyle();
  if(scrollMode){
    art.scrollTop=0;
    updateScrollProgress();
    /* 同步恢复：仅恢复本篇文章自己的位置（或 0），不再用 rAF 以免覆盖随后的跳转定位 */
    if(prevScroll>0){art.scrollTop=prevScroll;updateScrollProgress();}
  }else{
    art.scrollTop=0;
    layoutPages();
  }
}
function applyRdStyle(){
  const art=$('#rdArt');art.style.setProperty('--fs',S.fs+'px');
  art.style.setProperty('--lh',S.lh);art.style.setProperty('--ls',S.ls+'px');
  $('#rdInner').style.setProperty('--col',S.pad<=22?'340px':S.pad<=26?'310px':'270px');
}
/* 图片加载：只加载当前页附近可见的图片（懒加载，避免整篇十几张图同时下载堵住带宽）；
   <img> 直连失败时用 fetch 取回 Blob 再显示（真机 WebView 偶发拦截图片时的兜底），
   仍失败则显示可点击重试的占位，不静默隐藏。 */
const RD_IMG_CONCURRENCY=3,RD_IMG_TIMEOUT=60000;
let rdFetchQueue=[],rdFetchActive=0,rdImgObserver=null;
function disconnectReaderImages(){
  if(rdImgObserver){try{rdImgObserver.disconnect()}catch(e){} rdImgObserver=null;}
}
function revokeReaderBlobs(){
  disconnectReaderImages();
  rdFetchQueue=[];
  document.querySelectorAll('#rdArt img[data-blob]').forEach(img=>{
    try{URL.revokeObjectURL(img.dataset.blob)}catch(e){}
    delete img.dataset.blob;
  });
}
function queueFigureFetch(fig){
  if(!fig||fig.dataset.fetching==='1')return;
  fig.dataset.fetching='1';
  rdFetchQueue.push(fig);
  pumpFigureFetch();
}
function pumpFigureFetch(){
  while(rdFetchActive<RD_IMG_CONCURRENCY && rdFetchQueue.length){
    const fig=rdFetchQueue.shift();
    if(!fig||!fig.isConnected){if(fig)delete fig.dataset.fetching;continue}
    rdFetchActive++;
    fetchFigureWithRetry(fig).finally(()=>{rdFetchActive--;pumpFigureFetch()});
  }
}
async function fetchFigureWithRetry(fig){
  const img=fig&&fig.querySelector('img');
  try{
    if(!img)return;
    const src=img.dataset.src||img.getAttribute('src');
    if(!src){fig.classList.add('broken');return}
    img.dataset.src=src;
    fig.classList.remove('broken');
    for(let attempt=0;attempt<3;attempt++){
      const ctrl=new AbortController();
      const timer=setTimeout(()=>ctrl.abort(),RD_IMG_TIMEOUT);
      try{
        const res=await fetch(src,{mode:'cors',signal:ctrl.signal});
        if(!res.ok)throw new Error('HTTP '+res.status);
        const blob=await res.blob();
        const url=URL.createObjectURL(blob);
        const old=img.dataset.blob;
        img.dataset.blob=url;
        if(old){try{URL.revokeObjectURL(old)}catch(e){}}
        img.src=url;
        fig.classList.remove('broken');
        clearTimeout(timer);
        return;
      }catch(e){
        clearTimeout(timer);
        if(attempt<2)await new Promise(r=>setTimeout(r,800*(attempt+1)));
      }
    }
    if(fig.isConnected)fig.classList.add('broken');
  }finally{
    if(fig)delete fig.dataset.fetching;
  }
}
/* 给重试 URL 加一次性参数：绕过 WebView 对失败请求的缓存/记忆，强制重新发起请求 */
function buildRetrySrc(src,n){
  try{
    if(!/^https?:\/\//i.test(src))return src;
    const u=new URL(src);u.searchParams.set('_rk_r',String(n||1));return u.toString();
  }catch(e){return src}
}
function loadFigureImage(fig,{force=false}={}){
  const img=fig&&fig.querySelector('img');if(!img)return;
  if(!force&&(img.dataset.loading==='1'||img.getAttribute('src')))return;
  const base=img.dataset.src||img.getAttribute('src')||'';
  if(!base){fig.classList.add('broken');return}
  img.dataset.src=base;
  const n=force?(+img.dataset.rkRetry||0)+1:(+img.dataset.rkRetry||0);
  if(force)img.dataset.rkRetry=String(n);
  img.dataset.loading='1';
  img.src=n?buildRetrySrc(base,n):base;
}
function wireReaderImages(){
  disconnectReaderImages();
  const art=$('#rdArt');if(!art)return;
  const figs=Array.from(art.querySelectorAll('figure.rd-fig'));
  figs.forEach(fig=>{
    const img=fig.querySelector('img');if(!img||img.dataset.wired==='1')return;
    img.dataset.wired='1';
    img.dataset.src=img.dataset.src||img.getAttribute('src')||'';
    img.removeAttribute('src');
    img.addEventListener('error',()=>{
      if(!img.getAttribute('src'))return; /* 懒加载尚未开始 */
      /* 首次失败：先换 nonce 重试一次原生 <img>，绕过失败请求缓存 */
      if(img.dataset.nativeRetry!=='1'){
        img.dataset.nativeRetry='1';
        loadFigureImage(fig,{force:true});
        return;
      }
      if(img.dataset.fetchTried==='1'){fig.classList.add('broken');return}
      img.dataset.fetchTried='1';
      queueFigureFetch(fig);
    });
  });
  if(!('IntersectionObserver' in window)){figs.forEach(loadFigureImage);return;}
  const scrollMode=S.turnMode==='scroll';
  const margin=scrollMode?700:900;
  /* 首屏附近图片立即加载，不等观察器回调，避免首屏空白闪烁 */
  const rootRect=art.getBoundingClientRect();
  const nearRoot=fig=>{
    const r=fig.getBoundingClientRect();
    return scrollMode
      ?(r.bottom>=rootRect.top-margin && r.top<=rootRect.bottom+margin)
      :(r.right>=rootRect.left-margin && r.left<=rootRect.right+margin);
  };
  /* 分页模式横向预加载前后约一页；连续模式纵向预加载上下约一屏 */
  rdImgObserver=new IntersectionObserver(entries=>{
    entries.forEach(en=>{
      if(!en.isIntersecting)return;
      if(rdImgObserver)rdImgObserver.unobserve(en.target);
      loadFigureImage(en.target);
    });
  },{root:art,rootMargin:scrollMode?'700px 0px 700px 0px':'0px 900px 0px 900px',threshold:0});
  figs.forEach(fig=>{
    if(nearRoot(fig)){loadFigureImage(fig);return;}
    rdImgObserver.observe(fig);
  });
}
function retryFigure(fig){
  const img=fig&&fig.querySelector('img');if(!img)return;
  /* 点击重试：先走原生 <img>（新 nonce，无需等整图 fetch 完成），失败再进入 fetch 兜底 */
  fig.classList.remove('broken');
  delete img.dataset.fetchTried;
  delete img.dataset.nativeRetry;
  delete img.dataset.loading;
  loadFigureImage(fig,{force:true});
}
function renderTypePanel(){
  const seg=(act,opts)=>`<div class="seg">${opts.map(([v,n])=>{
    const cur=act==='ty-theme'?S.theme:S[act.slice(3)];
    return `<button data-act="${act}" data-v="${v}" class="${String(cur)===String(v)?'on':''}">${n}</button>`;
  }).join('')}</div>`;
  $('#typePanel').innerHTML=`<div class="phead"><h5>排版</h5><button class="pclose" data-act="reader-type-close">完成</button></div>
    <div class="prow"><label>字号</label><div class="stepper"><button data-act="ty-fs" data-v="-1">A−</button><b>${S.fs}</b><button data-act="ty-fs" data-v="1">A+</button></div></div>
    <div class="prow"><label>行距</label>${seg('ty-lh',[[1.7,'紧'],[1.95,'标准'],[2.2,'宽']])}</div>
    <div class="prow"><label>页边距</label>${seg('ty-pad',[[22,'窄'],[26,'标准'],[32,'宽']])}</div>
    <div class="prow"><label>字体</label>${seg('ty-font',[['serif','宋体'],['sans','黑体']])}</div>
    <div class="prow"><label>主题</label>${seg('ty-theme',[['light','日间'],['dark','夜间'],['eink','墨屏']])}</div>
    <div class="prow"><label>阅读方式</label>${seg('ty-turnMode',[['page','分页'],['scroll','连续']])}</div>`;
}
function setTypePanel(open){
  const panel=$('#typePanel');
  panel.hidden=!open;
  document.querySelectorAll('[data-act="reader-type"]').forEach(b=>{
    b.classList.toggle('on',open);
    b.setAttribute('aria-expanded',open?'true':'false');
  });
  if(open)renderTypePanel();
}
async function turn(){
  if(S.turnMode!=='page')return;
  const pages=S._pages||1;
  goPage((S.rdPage+1)%pages);
}
let rdScrollRaf=0;
$('#rdArt')?.addEventListener('scroll',()=>{
  if(!S.reader||S.turnMode!=='scroll'||rdScrollRaf)return;
  rdScrollRaf=requestAnimationFrame(()=>{
    rdScrollRaf=0;updateScrollProgress();
    if(Date.now()-rdPosSaveAt>500)saveReadPos();
  });
},{passive:true});
$('#rdArt')?.addEventListener('error',e=>{
  if(e.target&&e.target.tagName==='IMG'&&S.reader&&S.turnMode==='page')scheduleLayoutPages();
},true);
let rdLayoutRaf=0;
function scheduleLayoutPages(){
  if(rdLayoutRaf)return;
  rdLayoutRaf=requestAnimationFrame(()=>{rdLayoutRaf=0;if(S.reader&&S.turnMode==='page')layoutPages()});
}
window.addEventListener('resize',()=>{if(S.reader&&S.turnMode==='page')scheduleLayoutPages()});
let rdTouchStart=null,rdSuppressClickUntil=0;
$('#rdArt')?.addEventListener('touchstart',e=>{
  if(S.turnMode!=='page'||e.touches.length!==1){rdTouchStart=null;return}
  rdTouchStart={x:e.touches[0].clientX,y:e.touches[0].clientY,t:Date.now()};
},{passive:true});
$('#rdArt')?.addEventListener('touchend',e=>{
  if(!rdTouchStart||S.turnMode!=='page')return;
  const t=e.changedTouches[0],dx=t.clientX-rdTouchStart.x,dy=t.clientY-rdTouchStart.y,dt=Date.now()-rdTouchStart.t;
  rdTouchStart=null;
  if(window.getSelection()&&window.getSelection().toString()){rdSuppressClickUntil=Date.now()+350;return}
  if(dt>450){rdSuppressClickUntil=Date.now()+450;return}
  if(Math.abs(dx)<58||Math.abs(dx)<Math.abs(dy)*1.5)return;
  rdSuppressClickUntil=Date.now()+350;
  goPage(S.rdPage+(dx<0?1:-1));
},{passive:true});

/* ============ 覆盖层 ============ */
async function openSheet(kind,payload){S.sheet={kind,payload};await renderSheetState()}
async function closeSheet(){
  const cancelNote=!!(S.sheet&&S.sheet.kind==='newnote'&&S._pendingHl);
  S.sheet=null;
  await renderSheetState();
  if(cancelNote){S._pendingHl=null;if(S.reader)await renderReader();}
}
async function renderSheetState(){
  const on=!!S.sheet;
  $('#scrim').hidden=!on;$('#sheet').hidden=!on;
  if(!on){$('#sheet').innerHTML='';return}
  const {kind,payload}=S.sheet;
  if(kind==='capture')await sheetCapture();
  else if(kind==='parsing')await sheetParsing();
  else if(kind==='info')await sheetInfo(payload);
  else if(kind==='export')await sheetExport(payload);
  else if(kind==='more')await sheetMore(payload);
  else if(kind==='manual')await sheetManual();
  else if(kind==='service')sheetService();
  else if(kind==='newnote')sheetNewNote();
  else if(kind==='rdnotes2')await sheetRdNotes();
  if(S.sheet&&S.sheet.kind===kind)injectIcons($('#sheet'));
}
async function sheetCapture(){
  $('#sheet').innerHTML=`<div class="grip"></div><h3>收进书柜</h3>
    <div class="lead">剪藏要快。复制链接后打开此页，或直接粘贴。</div>
    <input class="field" id="capUrl" data-act="cap-url" placeholder="粘贴文章链接，输入 36kr.com 可查看反爬失败分支">
    <button class="btn primary block" data-act="cap-submit">${icon('link')}解析并收藏</button>
    <div class="sec-t">其他方式</div>
    <button class="entry" data-act="manual">${icon('text')}手动补录正文<span>登录态内容</span></button>
    <button class="entry" data-act="import-bookmarks">${icon('import')}导入书签 HTML<span>P1</span></button>`;
}
async function sheetParsing(){
  const p=S.parse;
  const steps=[['抓取页面','获取原始 HTML'],['提取正文','trafilatura 静态提取'],['解析图片','保留图文顺序'],['存入书柜','生成元数据']];
  if(p.state==='fail'){
    $('#sheet').innerHTML=`<div class="grip"></div><h3>解析被拦截</h3>
      <div class="alert">${icon('alert')}<div>返回的是安全检测页，不是正文。已按反爬页识别规则判定失败。</div></div>
      <div class="kv"><span>来源</span><span>${esc(p.url)}</span></div>
      <div style="height:14px"></div>
      <button class="btn primary block" data-act="parse-snapshot">${icon('book')}保存原始快照</button>
      <div style="height:8px"></div><button class="btn block" data-act="parse-manual">${icon('edit')}手动补录正文</button>`;
    return;
  }
  if(p.state==='ok'){
    $('#sheet').innerHTML=`<div class="grip"></div><h3>已收进书柜</h3>
      <div class="lead">正文与图片已保存到本地，原链失效仍可读。</div>
      <div class="acard"><div class="row1"><span class="site">新</span><span class="domain">${esc(p.domain)}</span></div>
      <h3>${esc(p.title)}</h3><div class="abs">${(p.words||0).toLocaleString()} 字</div></div>
      <div style="height:12px"></div>
      <button class="btn primary block" data-act="parse-read">立即阅读</button>
      <div style="height:8px"></div><button class="btn block" data-act="parse-done">完成</button>`;
    return;
  }
  $('#sheet').innerHTML=`<div class="grip"></div><h3>正在解析</h3><div class="lead">${esc(p.url)}</div>`+
    steps.map((s,i)=>`<div class="step ${i<p.step?'done':i===p.step?'active':''}"><i>${i<p.step?'✓':i+1}</i><div><div>${s[0]}</div><div style="font-size:10.5px;opacity:.7">${s[1]}</div></div></div>`).join('');
}
async function sheetInfo(id){
  const arts=await DB.articles(null);const a=arts.find(x=>String(x.id)===String(id));if(!a)return;
  const anns=await DB.annotationsByArticle(id);
  $('#sheet').innerHTML=`<div class="grip"></div><h3>${esc(a.title)}</h3><div class="lead">${esc(a.domain||'')} · 离线副本已保存</div>
    <div class="kv"><span>作者</span><span>${esc(a.author||'')}</span></div>
    <div class="kv"><span>字数 / 阅读</span><span>${(a.words||0).toLocaleString()} 字 · ${a.mins||0} 分钟</span></div>
    <div class="kv"><span>本地图片</span><span>${a.imgs||0} 张</span></div>
    <div class="sec-t">摘要</div><textarea class="field" id="infoSum" data-act="info-sum" placeholder="手写摘要…">${esc((anns.find(x=>x.type==='summary')||{}).note||'')}</textarea>
    <button class="btn primary block" data-act="into-read">开始阅读</button>
    <div style="height:8px"></div><button class="btn block" data-act="into-export">导出 Markdown / HTML</button>`;
}
async function sheetExport(id){
  const arts=await DB.articles(null);const a=arts.find(x=>String(x.id)===String(id));if(!a)return;
  $('#sheet').innerHTML=`<div class="grip"></div><h3>导出</h3><div class="lead">${esc(a.title)}</div>
    <div class="sec-t">格式</div><div class="chips">
      <button class="chip on" data-act="fmt" data-v="md">Markdown</button><button class="chip" data-act="fmt" data-v="html">HTML</button></div>
    <div style="height:14px"></div>
    <button class="btn primary block" data-act="do-export">生成文件</button>`;
}
async function sheetMore(id){
  const arts=await DB.articles(null);const a=arts.find(x=>String(x.id)===String(id));if(!a)return;
  const st={inbox:'收件箱',later:'稍后读',read:'已读'}[a.status];
  $('#sheet').innerHTML=`<div class="grip"></div><h3>${esc(a.title)}</h3><div class="lead">当前状态：${st}</div>
    <button class="entry" data-act="set-status" data-id="${id}" data-v="read">${icon('check')}标记已读</button>
    <button class="entry" data-act="set-status" data-id="${id}" data-v="later">${icon('clock')}加入稍后读</button>
    <button class="entry" data-act="open-info" data-id="${id}">${icon('info')}条目详情</button>
    <button class="entry" data-act="open-export" data-id="${id}">${icon('download')}导出</button>
    <button class="entry" data-act="share" data-id="${id}">${icon('share')}分享原文链接</button>
    <button class="entry" data-act="ask-delete" data-id="${id}" style="color:var(--ink)">${icon('trash')}删除条目</button>`;
}
async function sheetManual(){
  $('#sheet').innerHTML=`<div class="grip"></div><h3>手动补录正文</h3>
    <div class="lead">用于登录态内容。粘贴正文后仍可高亮、批注、离线搜索。</div>
    <input class="field" id="manTitle" placeholder="标题">
    <textarea class="field" id="manText" placeholder="把选中的正文粘贴到这里…"></textarea>
    <button class="btn primary block" data-act="man-save">保存到书柜</button>`;
}
function sheetService(){
  const mode=localStorage.getItem('rk_service_mode')||'remote';
  const url=localStorage.getItem('rk_service_url')||DEFAULT_SERVICE_URL;
  const token=localStorage.getItem('rk_service_token')||'';
  const last=localStorage.getItem('rk_last_sync')||'';
  $('#sheet').innerHTML=`<div class="grip"></div><h3>解析服务</h3><div class="lead">remote：自建解析服务（静态正文提取）；mock：内置样例数据。</div>
    <div class="seg" style="margin-bottom:12px">${[['mock','内置样例'],['remote','远端服务']].map(([v,n])=>`<button data-act="svc-mode" data-v="${v}" class="${mode===v?'on':''}">${n}</button>`).join('')}</div>
    <input class="field" id="svcUrl" value="${esc(url)}" placeholder="解析服务地址，如 https://readkeep.example.com">
    <input class="field" id="svcToken" value="${esc(token)}" placeholder="访问 token（服务端未配置可留空）" autocomplete="off">
    <div class="lead" style="margin-top:-4px">上次同步：${last?fmtTime(last):'尚未同步'}</div>
    <button class="btn primary block" data-act="svc-save">保存</button>
    <div style="height:8px"></div>
    <button class="btn block" data-act="sync-now" ${S.syncing?'disabled':''}>立即同步</button>`;
}
function sheetNewNote(){
  const quote=(S.sheet&&S.sheet.quote)||'';
  $('#sheet').innerHTML=`<div class="grip"></div><h3>写批注</h3>
    <div class="lead">锚定方式：quote + 前后文 + 段序，正文重解析后不错位。</div>
    <div class="alert" style="border-left-color:var(--accent)">${icon('notes')}<div>${esc(quote)}</div></div>
    <textarea class="field" id="newNoteText" placeholder="你的想法…"></textarea>
    <div style="display:flex;gap:8px;margin-top:4px">
      <button class="btn" style="flex:1" data-act="note-cancel">取消</button>
      <button class="btn primary" style="flex:1" data-act="note-save">保存批注</button>
    </div>`;
}
async function sheetRdNotes(){
  const anns=S.rdId?await DB.annotationsByArticle(S.rdId):[];
  $('#sheet').innerHTML=`<div class="grip"></div><h3>本篇标注</h3><div class="lead">${anns.length} 条 · 点击可跳转原文</div>`+
    (anns.length?anns.map(n=>`<div class="anno" data-act="jump-anno" data-id="${n.id}">
      <blockquote>${esc(n.quote||'（摘要）')}</blockquote>${n.note?`<div class="mine">${esc(n.note)}</div>`:''}
      <div class="meta2">${esc(n.type)} · ${esc(fmtTime(n.ts))}</div></div>`).join(''):'<p class="hint">还没有标注。选中正文试试。</p>');
}

/* ============ 对话框 / 导出 ============ */
function showDialog(title,msg,yes){S.dialog={title,msg,yes};renderDialog()}
function showInfo(title,msg){S.dialog={title,msg,okOnly:true};renderDialog()}
function renderDialog(){
  $('#dialog').hidden=!S.dialog;
  if(!S.dialog)return;
  $('#dialog').innerHTML=`<h4>${esc(S.dialog.title)}</h4><p>${esc(S.dialog.msg)}</p><div class="btns">${
    S.dialog.okOnly
      ? `<button class="btn primary" data-act="dialog-no">知道了</button>`
      : `<button class="btn" data-act="dialog-no">取消</button><button class="btn primary" data-act="dialog-yes">确认删除</button>`}</div>`;
}
function saveSummary(id,val){
  if(!val)return;
  (async()=>{
    const anns=await DB.annotationsByArticle(id);
    const i=anns.find(x=>x.type==='summary');
    if(i)await DB.updateAnnotation({...i,note:val});
    else await DB.addAnnotation({article_id:id,type:'summary',color:'',quote:'',prefix:'',suffix:'',para_index:-1,note:val,ts:new Date().toISOString()});
  })();
}
/* 导出落盘：Android 走原生写入公共 Download/ReadKeep，桌面浏览器回退 a[download] */
function sanitizeFileName(name){
  const s=String(name||'').replace(/[\\/:*?"<>|\r\n\t]/g,'_').replace(/^\.+/,'').trim();
  return s.slice(0,80)||'readkeep-export.txt';
}
function b64encodeUtf8(text){
  const bytes=new TextEncoder().encode(text);
  let bin='';
  const chunk=0x8000;
  for(let i=0;i<bytes.length;i+=chunk){
    bin+=String.fromCharCode.apply(null,bytes.subarray(i,i+chunk));
  }
  return btoa(bin);
}
function saveExportFile(fileName,mime,text){
  const name=sanitizeFileName(fileName);
  const native=window.ReadKeepNative;
  if(native&&typeof native.saveFile==='function'){
    try{
      const path=String(native.saveFile(name,mime,b64encodeUtf8(text))||'');
      if(path.startsWith('ERR:')){
        showInfo('导出失败',path.slice(4)||'无法写入文件');
        return null;
      }
      showInfo('导出成功','已保存到：\n'+path+'\n可在「文件管理 → 下载」中查看');
      return path;
    }catch(e){
      showInfo('导出失败',String(e&&e.message||e));
      return null;
    }
  }
  /* 桌面浏览器 / 开发环境兜底 */
  const blob=new Blob([text],{type:mime});
  const url=URL.createObjectURL(blob),dl=document.createElement('a');
  dl.href=url;dl.download=name;document.body.appendChild(dl);dl.click();dl.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  return name;
}
function doExport(){
  (async()=>{
    const id=S.sheet.payload,arts=await DB.articles(null);const a=arts.find(x=>String(x.id)===String(id));if(!a)return;
    const fmt=$('[data-act="fmt"].on')?$('[data-act="fmt"].on').dataset.v:'md';
    const anns=await DB.annotationsByArticle(id);
    let body;
    if(fmt==='html'){
      const annoHtml=anns.length?'<h2>标注</h2>'+sortAnnos(anns).map(x=>{
        if(x.type==='summary')return '<h3>摘要</h3><p>'+esc(x.note||'')+'</p>';
        const label=(ANNO_TYPE_LABEL[x.type]||x.type)+(x.color&&ANNO_COLOR_LABEL[x.color]?'（'+ANNO_COLOR_LABEL[x.color]+'）':'');
        return '<h3>'+esc(label)+'</h3>'+(x.quote?'<blockquote>'+esc(x.quote)+'</blockquote>':'')+(x.note?'<p>批注：'+esc(x.note)+'</p>':'');
      }).join(''):'';
      body='<h1>'+esc(a.title)+'</h1>'+esc(a.abs||'')+'<p>'+parasOf(a).map(esc).join('</p><p>')+'</p>'+annoHtml;
    }else{
      const annoMd=anns.length?'\n\n---\n\n## 标注\n\n'+annotationsLinesMd(anns).join('\n').trim():'';
      body='# '+a.title+'\n\n> '+(a.domain||'')+'\n\n'+parasOf(a).join('\n\n')+annoMd;
    }
    const mime=fmt==='html'?'text/html;charset=utf-8':'text/markdown;charset=utf-8';
    closeSheet();
    saveExportFile((a.title||'article')+'.'+fmt,mime,body);
  })();
}

/* 分享原文链接：Android 走原生系统分享面板（MainActivity.shareLink）；
   无原生桥接的开发环境回退 Web Share API，仍不可用则复制链接 */
async function shareArticle(id){
  const arts=await DB.articles(null);
  const a=arts.find(x=>String(x.id)===String(id));
  if(!a)return;
  const url=String(a.url||'').trim();
  if(!url){toast('本地补录文章无原文链接');return}
  const title=String(a.title||'').trim();
  const native=window.ReadKeepNative;
  if(native&&typeof native.shareLink==='function'){
    const res=String(native.shareLink(title,url)||'');
    if(res.startsWith('ERR:'))toast(res.slice(4)||'分享失败');
    return;
  }
  try{
    if(navigator.share){await navigator.share({title:title||undefined,url});return}
  }catch(e){if(e&&e.name==='AbortError')return /* 用户取消分享面板，不算失败 */}
  const ok=await copyText(url);
  toast(ok?'已复制原文链接':'复制失败，请手动复制');
}

/* ============ 采集 ============ */
async function startParse(url){
  S.parse={url,domain:(url.match(/https?:\/\/([^\/]+)/)||[])[1]||'',step:0,state:'run'};
  openSheet('parsing');
  /* 通过适配层解析 */
  const res=await ParseClient.parse(url);
  if(res.ok){
    S.parse.state='ok';S.parse.title=res.article.title;S.parse.domain=res.article.domain;
    S.parse.words=res.article.words;S.parse.imgs=res.article.imgs;
    await DB.addArticle({url,title:res.article.title,author:res.article.author,site:res.article.site,
      domain:res.article.domain,abs:res.article.abs,words:res.article.words,mins:res.article.mins,
      imgs:res.article.imgs,status:'inbox',created_at:new Date().toISOString(),content_html:res.article.content_html});
  }else{
    S.parse.state='fail';
  }
  await renderSheetState();renderView();
}

/* ============ 事件（全局委托） ============ */
const $el=document.body;
$el.addEventListener('click',async e=>{
  let t=e.target.closest('[data-act]');
  if(!$('#typePanel').hidden&&!e.target.closest('#typePanel')&&!e.target.closest('[data-act="reader-type"]'))setTypePanel(false);
  if(!$('#hlmenu').hidden&&!e.target.closest('#hlmenu')&&!e.target.closest('mark'))hideHlMenu();
  /* 底部导航没有 data-act，只有 data-tab */
  if(!t){const tb=e.target.closest('.tb');if(tb)t=tb}
  if(!t||t.disabled)return;
  const act=t.dataset.act||'tab',v=t.dataset.v,id=t.dataset.id;
  /* 导航 */
  if(act==='tab'){S.tab=(t.dataset.tab||v||'shelf');closeSheet();await renderAll();return}
  if(act==='search-open'){S.tab='search';S.reader=false;$('#reader').hidden=true;await renderAll();
    setTimeout(()=>$('#q')?.focus(),60);return}
  /* 书柜 */
  if(act==='filter'){S.filter=v==='all'?null:v;await renderView();return}
  if(act==='tag'){S.tag=v==='all'?null:v;await renderView();return}
  if(act==='add'){openSheet('capture');return}
  if(act==='open'){await openReader(id);return}
  if(act==='more'){e.stopPropagation();openSheet('more',id);return}
  /* 搜索 */
  if(act==='search-input')return;
  if(act==='scope'){S.scope=v;await renderView();return}
  if(act==='history'){S.q=v;await renderView();setTimeout(()=>$('#q')?.focus(),30);return}
  /* 标注 */
  if(act==='notes-tab'){S.notesTab=v;await renderView();return}
  if(act==='del-anno'){e.stopPropagation();await DB.deleteAnnotation(id);await renderAll();toast('标注已删除');return}
  if(act==='jump-anno'){
    const arts=await DB.articles(null);
    for(const a of arts){
      const anns=await DB.annotationsByArticle(a.id);
      const found=anns.find(x=>String(x.id)===String(id));
      if(found){closeSheet();await openReader(a.id);
        if(S.turnMode==='scroll'){
          const el=$('#rdArt').querySelector(`p[data-p="${found.para_index}"]`);
          el?.scrollIntoView({block:'start'});updateScrollProgress();
        }else{
          const el=$('#rdArt').querySelector(`p[data-p="${found.para_index}"]`);
          if(el)goPage(pageOfEl(el));
        }
        toast('已跳回原文');return}
    }
    return;
  }
  /* 设置 */
  if(act==='set-fs'){S.fs=Math.max(14,Math.min(26,S.fs+(+v)));await renderView();return}
  if(act==='set-theme'){S.theme=v;localStorage.setItem('rk_theme',v);await renderAll();return}
  if(act==='set-turn'){S.turnMode=v==='scroll'?'scroll':'page';localStorage.setItem('rk_turn_mode',S.turnMode);await renderView();return}
  if(act==='set-lh'){S.lh=+v;await renderView();return}
  if(act==='export-all'){
    const arts=await DB.articles(null);
    const stamp=new Date().toISOString().slice(0,16).replace(/[-:T]/g,'');
    saveExportFile('readkeep-backup-'+stamp+'.json','application/json;charset=utf-8',JSON.stringify(arts,null,2));
    return;
  }
  if(act==='export-annos'){
    const md=await buildAnnotationsMarkdown();
    const stamp=new Date().toISOString().slice(0,16).replace(/[-:T]/g,'');
    saveExportFile('readkeep-annotations-'+stamp+'.md','text/markdown;charset=utf-8',md);
    return;
  }
  if(act==='service'){openSheet('service');return}
  /* 阅读器 */
  if(act==='reader-back'){closeReader();await renderView();return}
  if(act==='reader-turn'){await turn();return}
  if(act==='rd-prev'){goPage(S.rdPage-1);return}
  if(act==='rd-next'){goPage(S.rdPage+1);return}
  if(act==='reader-toc'){setTypePanel(false);$('#drawer').hidden=false;$('#dmask').hidden=false;if(S.turnMode==='page')updatePageUi();return}
  if(act==='dmask-close'){$('#drawer').hidden=true;$('#dmask').hidden=true;return}
  if(act==='rd-jump'){
    const pi=+t.dataset.p;
    $('#drawer').hidden=true;$('#dmask').hidden=true;
    if(S.turnMode==='scroll'){
      const el=$('#rdArt').querySelector(`p[data-p="${pi}"]`);
      el?.scrollIntoView({block:'start'});updateScrollProgress();
    }else{
      const el=$('#rdArt').querySelector(`p[data-p="${pi}"]`);
      if(el)goPage(pageOfEl(el));
    }
    return;
  }
  if(act==='reader-type'){setTypePanel($('#typePanel').hidden);return}
  if(act==='reader-type-close'){setTypePanel(false);return}
  if(act==='reader-more'){setTypePanel(false);openSheet('more',S.rdId);return}
  if(act==='reader-notes'){setTypePanel(false);openSheet('rdnotes2');return}
  if(act==='reader-immersive'){setTypePanel(false);$('#reader').classList.toggle('hidechrome');return}
  if(act==='ty-fs'){S.fs=Math.max(14,Math.min(26,S.fs+(+v)));renderTypePanel();applyRdStyle();if(S.turnMode==='page')layoutPages();else updateScrollProgress();return}
  if(act.startsWith('ty-')){
    const key=act.slice(3);
    if(key==='turnMode'){
      S.turnMode=v==='scroll'?'scroll':'page';
      localStorage.setItem('rk_turn_mode',S.turnMode);
      await renderReader();
      return;
    }
    S[key]=key==='font'||key==='theme'?v:+v;
    if(key==='theme'){S.theme=v;localStorage.setItem('rk_theme',v);applyTheme();renderTypePanel();return}
    renderTypePanel();applyRdStyle();if(S.turnMode==='page')layoutPages();else updateScrollProgress();return;
  }
  if(act==='hl-color'){
    const color=t.dataset.c;
    if(S._annoId){
      const aid=S._annoId,anns=await DB.annotationsByArticle(S.rdId);
      const found=anns.find(x=>String(x.id)===String(aid));
      if(found){await DB.updateAnnotation({...found,color});hideHlMenu();await renderReader();toast('已更新标记颜色')}
      return;
    }
    applyHl(color,false);return;
  }
  if(act==='hl-remove'){
    const aid=S._annoId;
    if(aid==null)return;
    S._annoId=null;
    await DB.deleteAnnotation(aid);
    hideHlMenu();
    await renderReader();
    toast('已取消标记');
    return;
  }
  if(act==='hl-note'){applyHl('yellow',true);return}
  if(act==='hl-copy'){
    const r=activeHlRange();
    const txt=(S._hlQuote||(r&&r.toString())||window.getSelection().toString()).trim();
    const ok=await copyText(txt);
    window.getSelection()?.removeAllRanges();
    hideHlMenu();
    toast(ok?'已复制':'复制失败，请手动选择');
    return;
  }
  if(act==='note-cancel'){await closeSheet();toast('已取消批注');return}
  if(act==='note-save'){
    const val=($('#newNoteText')||{}).value?.trim();
    if(!val){toast('批注不能为空');return}
    if(!S._pendingHl){closeSheet();toast('批注已保存 · TextQuote 锚定');return}
    S._pendingHl.note=val;
    if(S._pendingHl.id==null)await DB.addAnnotation(S._pendingHl);
    else await DB.updateAnnotation(S._pendingHl);
    S._pendingHl=null;closeSheet();await renderReader();toast('批注已保存 · TextQuote 锚定');return;
  }
  if(act==='show-anno'){
    const anns=await DB.annotationsByArticle(S.rdId);
    const found=anns.find(x=>String(x.id)===String(id));
    if(found&&t.tagName==='MARK')showAnnoMenu(found,t);
    return;
  }
  /* 覆盖层 */
  if(act==='cap-url')return;
  if(act==='cap-submit'){
    const url=($('#capUrl')||{}).value?.trim();if(!url){toast('请先粘贴链接');return}
    S.history=[url,...S.history].slice(0,8);localStorage.setItem('rk_history',JSON.stringify(S.history));
    await startParse(url);return;
  }
  if(act==='manual'){S.sheet={kind:'manual'};await renderSheetState();return}
  if(act==='parse-done'){closeSheet();S.filter='inbox';await renderAll();toast('已收进收件箱');return}
  if(act==='parse-read'){const arts=await DB.articles(null);closeSheet();await openReader(arts[0]?.id);return}
  if(act==='parse-snapshot'){
    await DB.addArticle({url:S.parse.url,title:'（快照）'+(S.parse.url||''),site:'原始快照',domain:S.parse.domain,
      abs:'安全检测页快照，正文待补录。',words:0,mins:0,imgs:0,status:'inbox',created_at:new Date().toISOString(),content_html:''});
    closeSheet();S.filter='inbox';await renderAll();toast('已保存原始快照');return;
  }
  if(act==='parse-manual'){S.sheet={kind:'manual'};await renderSheetState();return}
  if(act==='man-save'){
    const ti=($('#manTitle')||{}).value?.trim()||'手动补录的文章';
    const tx=($('#manText')||{}).value?.trim();
    if(!tx){toast('正文不能为空');return}
    const words=tx.length;
    await DB.addArticle({url:'',title:ti,site:'手动补录',domain:'本地',abs:tx.slice(0,44),
      words,mins:Math.max(1,Math.round(words/400)),imgs:0,status:'inbox',created_at:new Date().toISOString(),content_html:'<p>'+esc(tx).replace(/\n+/g,'</p><p>')+'</p>'});
    closeSheet();S.filter='inbox';await renderAll();toast('已保存到书柜');return;
  }
  if(act==='set-status'){await DB.setStatus(id,v);closeSheet();await renderView();toast(v==='read'?'已标记已读':'已加入稍后读');return}
  if(act==='share'){const sid=id||S.rdId;closeSheet();await shareArticle(sid);return}
  if(act==='open-info'){openSheet('info',id);return}
  if(act==='open-export'){openSheet('export',id);return}
  if(act==='into-read'){const rid=S.sheet.payload;closeSheet();await openReader(rid);return}
  if(act==='into-export'){openSheet('export',S.sheet.payload);return}
  if(act==='fmt'){$('#sheet').querySelectorAll('[data-act="fmt"]').forEach(b=>b.classList.remove('on'));t.classList.add('on');return}
  if(act==='do-export'){doExport();return}
  if(act==='ask-delete'){showDialog('删除这篇文章？','正文、图片与全部标注将一并移除，无法撤销。',id);return}
  if(act==='dialog-no'){S.dialog=null;renderDialog();return}
  if(act==='dialog-yes'){
    await DB.deleteArticle(S.dialog.yes);S.dialog=null;renderDialog();closeSheet();
    if(S.reader)closeReader();
    await renderAll();toast('已删除');return;
  }
  if(act==='svc-mode'){$('#sheet').querySelectorAll('[data-act="svc-mode"]').forEach(b=>b.classList.remove('on'));t.classList.add('on');return}
  if(act==='svc-save'){
    const mode=$('#sheet').querySelector('[data-act="svc-mode"].on').dataset.v;
    const url=($('#svcUrl')||{}).value?.trim();
    const token=($('#svcToken')||{}).value?.trim()||'';
    localStorage.setItem('rk_service_mode',mode);
    if(url)localStorage.setItem('rk_service_url',url);
    localStorage.setItem('rk_service_token',token);
    closeSheet();toast('解析服务已保存');return;
  }
  if(act==='sync-now'){
    /* 设置弹层里点：先把输入框里的地址/token 落盘；书柜按钮点：直接用已保存配置 */
    if($('#svcUrl'))localStorage.setItem('rk_service_url',$('#svcUrl').value.trim()||DEFAULT_SERVICE_URL);
    if($('#svcToken'))localStorage.setItem('rk_service_token',$('#svcToken').value.trim());
    if(S.sheet&&S.sheet.kind==='service')localStorage.setItem('rk_service_mode','remote');
    await syncInbox({manual:true});
    return;
  }
});

/* 输入事件 */
$el.addEventListener('input',e=>{
  const act=e.target.dataset.act;
  if(act==='search-input'){S.q=e.target.value;const sres=$('#sres');
    if(sres)sres.innerHTML='<p class="hint">检索中…</p>';
    searchResultsHtml().then(h=>{if($('#sres'))$('#sres').innerHTML=h;injectIcons($('#sres'))});
  }
});

/* 选择文本 → 应用内高亮菜单 */
function setNativeSelectionFlag(active){
  try{window.ReadKeepNative?.setReaderSelectionActive?.(!!active)}catch(err){/* 浏览器/测试环境无桥接时忽略 */}
}

let hlArmTimer=0;

function hideHlMenu(){
  $('#hlmenu').hidden=true;
  S._hlRange=null;
  S._hlQuote='';
  S._annoId=null;
  clearTimeout(hlArmTimer);
  setNativeSelectionFlag(false);
}
function placeHlMenu(menu,rect){
  const pr=$('#shell').getBoundingClientRect();
  const mw=menu.offsetWidth||284,mh=menu.offsetHeight||52;
  menu.style.left=Math.max(8,Math.min(pr.width-mw-8,rect.left-pr.left))+'px';
  menu.style.top=Math.max(64,Math.min(pr.height-mh-80,rect.top-pr.top-mh-8))+'px';
}

function activeHlRange(){
  const saved=S._hlRange;
  if(saved&&saved.commonAncestorContainer&&document.contains(saved.commonAncestorContainer))return saved;
  const sel=window.getSelection();
  return sel&&!sel.isCollapsed?sel.getRangeAt(0):null;
}

function showHlMenu(){
  if(S._annoId)return; // 已标记菜单打开时，选区折叠不要把它隐藏掉
  const menu=$('#hlmenu'),art=$('#rdArt');
  const sel=window.getSelection();
  if(!S.reader||!art||!sel||sel.isCollapsed||!sel.toString().trim()){hideHlMenu();return}
  const r=sel.getRangeAt(0);
  if(!art.contains(r.commonAncestorContainer)){hideHlMenu();return}
  const quote=sel.toString().trim();
  if(!quote){hideHlMenu();return}

  /* 通知原生层拦截系统 ActionMode；只在阅读器正文选区有效时置位 */
  setNativeSelectionFlag(true);

  /* 保存 Range：点击菜单按钮时 WebView 可能先让 selection 折叠 */
  S._hlRange=r.cloneRange();
  S._hlQuote=quote;
  S._annoId=null;

  menu.innerHTML=
    `<div class="hl-swatches" role="group" aria-label="高亮颜色">
       <button class="hl-sw${S._hlColor==='yellow'?' on':''}" data-act="hl-color" data-c="yellow" title="黄色高亮"><i style="background:var(--hl)"></i><span>黄</span></button>
       <button class="hl-sw${S._hlColor==='green'?' on':''}" data-act="hl-color" data-c="green" title="绿色高亮"><i style="background:var(--green)"></i><span>绿</span></button>
       <button class="hl-sw${S._hlColor==='blue'?' on':''}" data-act="hl-color" data-c="blue" title="蓝色高亮"><i style="background:var(--blue)"></i><span>蓝</span></button>
       <button class="hl-sw${S._hlColor==='pink'?' on':''}" data-act="hl-color" data-c="pink" title="粉色高亮"><i style="background:var(--pink)"></i><span>粉</span></button>
     </div>
     <span class="hl-div" aria-hidden="true"></span>
     <div class="hl-actions">
       <button data-act="hl-note" title="写批注">${icon('edit')}<span>批注</span></button>
       <button data-act="hl-copy" title="复制选中文字">${icon('copy')}<span>复制</span></button>
     </div>`;
  injectIcons(menu);
  menu.hidden=false;
  placeHlMenu(menu,r.getBoundingClientRect());
}
function showAnnoMenu(anno,anchor){
  const menu=$('#hlmenu');
  S._hlRange=null;S._hlQuote='';S._annoId=anno.id;
  const color=anno.color||'yellow';
  const label=anno.type==='note'?'取消批注':'取消标记';
  menu.innerHTML=
    `<div class="hl-swatches" role="group" aria-label="修改高亮">
       <button class="hl-sw${color==='yellow'?' on':''}" data-act="hl-color" data-c="yellow" title="黄色高亮"><i style="background:var(--hl)"></i><span>黄</span></button>
       <button class="hl-sw${color==='green'?' on':''}" data-act="hl-color" data-c="green" title="绿色高亮"><i style="background:var(--green)"></i><span>绿</span></button>
       <button class="hl-sw${color==='blue'?' on':''}" data-act="hl-color" data-c="blue" title="蓝色高亮"><i style="background:var(--blue)"></i><span>蓝</span></button>
       <button class="hl-sw${color==='pink'?' on':''}" data-act="hl-color" data-c="pink" title="粉色高亮"><i style="background:var(--pink)"></i><span>粉</span></button>
     </div>
     <span class="hl-div" aria-hidden="true"></span>
     <div class="hl-actions">
       <button data-act="hl-remove" title="${label}">${icon('trash')}<span>${label}</span></button>
     </div>`;
  injectIcons(menu);
  menu.hidden=false;
  placeHlMenu(menu,anchor.getBoundingClientRect());
}

/* 真机：必须在系统 ActionMode 拉起前就置位，不能等 selectionchange 防抖 */
function armSelectionSuppression(){
  setNativeSelectionFlag(true);
  clearTimeout(hlArmTimer);
  hlArmTimer=setTimeout(()=>{if(!S._hlRange)setNativeSelectionFlag(false)},900);
}

let hlMenuTimer=0;
function scheduleHlMenu(){
  clearTimeout(hlMenuTimer);
  hlMenuTimer=setTimeout(showHlMenu,80);
}
document.addEventListener('selectionchange',()=>{
  if(!S.reader)return;
  setNativeSelectionFlag(true); // 同步置位，晚于 touchstart 也不至于错过
  scheduleHlMenu();
});
$('#rdArt')?.addEventListener('touchstart',armSelectionSuppression,{passive:true});
$('#rdArt')?.addEventListener('mousedown',armSelectionSuppression);
$('#rdArt')?.addEventListener('mouseup',scheduleHlMenu);
$('#rdArt')?.addEventListener('touchend',scheduleHlMenu);
$('#rdArt')?.addEventListener('contextmenu',e=>{
  if(!S.reader)return;
  e.preventDefault(); // DOM 层辅助拦截初始长按菜单
  setNativeSelectionFlag(true);
  scheduleHlMenu();
});

/* 跨段落选区：按段落拆出各段被选中的文本（pi 连续递增），用于标注锚定与重新渲染 */
function selectionSegments(range){
  const art=$('#rdArt');if(!art||!range)return [];
  const segs=[];
  art.querySelectorAll('p[data-p]').forEach(p=>{
    let hit=false;
    try{hit=range.intersectsNode(p)}catch(e){hit=false}
    if(!hit)return;
    try{
      const pr=document.createRange();pr.selectNodeContents(p);
      const sub=document.createRange();
      if(range.compareBoundaryPoints(Range.START_TO_START,pr)<=0)sub.setStart(pr.startContainer,pr.startOffset);
      else sub.setStart(range.startContainer,range.startOffset);
      if(range.compareBoundaryPoints(Range.END_TO_END,pr)>=0)sub.setEnd(pr.endContainer,pr.endOffset);
      else sub.setEnd(range.endContainer,range.endOffset);
      const txt=String(sub.toString()||'').replace(/\s+/g,' ').trim();
      if(txt)segs.push({pi:+p.dataset.p,text:txt});
    }catch(e){/* 段落边界计算失败时忽略该段 */}
  });
  return segs;
}
function applyHl(color,withNote){
  const r=activeHlRange();
  if(!r||!S.rdId)return;
  const segs=selectionSegments(r);
  let quote='',pi=0,multi=false;
  if(segs.length){
    quote=segs.map(s=>s.text).join('\n');
    pi=segs[0].pi;
    multi=segs.length>1;
  }else{
    quote=(S._hlQuote||r.toString()||'').trim();
    const sn=r.startContainer,startEl=sn.nodeType===3?sn.parentElement:sn;
    const pEl=startEl&&startEl.closest?startEl.closest('p[data-p]'):null;
    pi=pEl?+pEl.dataset.p:0;
  }
  if(!quote)return;

  /* 单段：直接包裹 DOM 即时反馈；跨段：surroundContents 会破坏段落结构，保存后整篇重渲染按段绘制 */
  let mark=null;
  if(!multi){
    mark=document.createElement('mark');mark.className='hl '+color;
    try{r.surroundContents(mark)}catch(err){const f=r.extractContents();mark=document.createElement('mark');mark.className='hl '+color;mark.appendChild(f);r.insertNode(mark)}
  }
  S._hlColor=color;
  window.getSelection()?.removeAllRanges();
  hideHlMenu();

  (async()=>{
    const now=new Date().toISOString();
    S._pendingHl={article_id:S.rdId,type:withNote?'note':'highlight',color,
      quote,prefix:'',suffix:'',para_index:pi,note:'',ts:now,id:undefined};
    if(withNote){S.sheet={kind:'newnote',quote};await renderSheetState();toast('批注待保存')}
    else{
      const newId=await DB.addAnnotation({...S._pendingHl,ts:now});
      S._pendingHl=null;
      if(multi){
        await renderReader();
        toast('已高亮 · 跨段标注已保存');
      }else{
        if(mark&&mark.isConnected&&newId!=null){mark.dataset.act='show-anno';mark.dataset.id=String(newId)}
        toast('已高亮 · 锚定已保存');
      }
    }
  })();
}

async function copyText(text){
  try{
    if(navigator.clipboard&&navigator.clipboard.writeText){await navigator.clipboard.writeText(text);return true}
  }catch(err){/* WebView 权限受限时走 execCommand 兜底 */}
  try{
    const ta=document.createElement('textarea');
    ta.value=text;ta.setAttribute('readonly','');
    ta.style.position='fixed';ta.style.top='-1000px';ta.style.opacity='0';
    document.body.appendChild(ta);ta.select();
    const ok=document.execCommand('copy');ta.remove();return ok;
  }catch(err){return false}
}

/* 覆盖层遮罩关闭 */
$('#scrim').addEventListener('click',()=>{
  if(S.dialog)return;if(S.sheet&&S.sheet.kind==='parsing'&&S.parse.state==='run')return;
  closeSheet();
});

/* 阅读器正文点击 / 键盘 */
$('#rdArt')?.addEventListener('click',e=>{
  const brokenFig=e.target.closest('.rd-fig.broken');
  if(brokenFig){retryFigure(brokenFig);return}
  if(e.target.closest('[data-act]')||e.target.closest('mark'))return;
  if(!$('#typePanel').hidden)return;
  if(Date.now()<rdSuppressClickUntil)return;
  if(window.getSelection().toString())return;
  if(S.turnMode==='page'){
    const rect=$('#rdArt').getBoundingClientRect(),x=e.clientX-rect.left;
    if(x<rect.width*0.35){goPage(S.rdPage-1);return}
    if(x>rect.width*0.65){goPage(S.rdPage+1);return}
  }
  $('#reader').classList.toggle('hidechrome');
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){if(S.dialog){S.dialog=null;renderDialog()}
    else if(S.sheet)closeSheet();
    else if(!$('#typePanel').hidden)setTypePanel(false);
    else if($('#reader').classList.contains('hidechrome'))$('#reader').classList.remove('hidechrome')}
});

/* ============ 启动 ============ */
/* 兜底错误页：任何启动异常都可见，绝不静默白屏 */
function fatalScreen(step,err){
  console.error('[ReadKeep] boot failed at '+step,err);
  const msg=String(err&&err.stack||err&&err.message||err||'未知错误');
  const view=document.getElementById('view');
  if(view){
    view.innerHTML='<div style="padding:28px 22px;font-family:system-ui;color:#5a4f3f">'
      +'<h2 style="font-size:19px;margin:0 0 12px">启动失败</h2>'
      +'<p style="font-size:13px;line-height:1.7;color:#8a7f6d;word-break:break-all">环节：'+step+'</p>'
      +'<pre style="font-size:11px;line-height:1.6;white-space:pre-wrap;word-break:break-all;background:#efe9da;padding:12px;border-radius:6px">'
      +esc(msg)+'</pre>'
      +'<p style="font-size:12px;line-height:1.7;color:#8a7f6d;margin-top:14px">请把此页截图反馈。</p></div>';
  }
}
(async function boot(){
  try{
    await DB.init();
  }catch(e){fatalScreen('数据层初始化',e);return}
  try{
    await renderAll();
  }catch(e){fatalScreen('界面渲染',e);return}
  /* 启动自动拉取 agent 推送（失败静默） */
  syncInbox({manual:false});
  console.log('[ReadKeep] boot ok, mode='+DB.state());
})();
document.addEventListener('visibilitychange',()=>{
  if(!document.hidden)syncInbox({manual:false});
});
/* 系统返回键：从最上层覆盖物开始逐级回退 */
function handleBack(){
  if(S.dialog){S.dialog=null;renderDialog();return true}
  if(S.sheet){closeSheet();return true}
  if(!$('#typePanel').hidden){setTypePanel(false);return true}
  if(!$('#hlmenu').hidden){hideHlMenu();return true}
  if(!$('#drawer').hidden){$('#drawer').hidden=true;$('#dmask').hidden=true;return true}
  if(S.reader){closeReader();renderView();return true}
  if(S.tab!=='shelf'){S.tab='shelf';closeSheet();renderAll();return true}
  if(S.filter!=='inbox'||S.tag){S.filter='inbox';S.tag=null;renderView();return true}
  return false;
}

/* 调试/测试句柄（只读用途） */
window.APP={
  get S(){return S},
  get DB(){return window.DB},
  renderAll, renderView, openReader, closeReader, showHlMenu, applyHl, blocksOf, handleBack,
  saveExportFile, sanitizeFileName, wireReaderImages, retryFigure, syncInbox, triggerPullSync,
  buildAnnotationsMarkdown, loadFigureImage, saveReadPos,
  markReadDone, shareArticle, goPage, updateScrollProgress
};
})();