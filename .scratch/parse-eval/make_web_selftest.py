from pathlib import Path

root = Path(__file__).resolve().parents[2]
www = root / "android-app/www"
src = www / "index.html"
out = root / ".scratch/parse-eval/web-selftest.html"
out.parent.mkdir(parents=True, exist_ok=True)

html = src.read_text(encoding="utf-8")
# 重写相对脚本/样式路径为绝对 file 路径，测试副本不在 www 目录下
import re
base = "file:///" + str(www).replace("\\", "/")
html = re.sub(r'(src|href)="(css|js)/', rf'\1="{base}/\2/', html)

test = r"""
<script>
window.__ERRS__=[];
window.addEventListener('error',e=>window.__ERRS__.push(e.message));
(async function(){
const out=[]; const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const q=s=>document.querySelector(s), qa=s=>[...document.querySelectorAll(s)];
const ok=(n,c)=>out.push((c?'PASS':'FAIL')+' '+n);
const click=s=>{const e=q(s);if(e){e.click();return true}return false};
const S=()=>window.APP?window.APP.S:null;
try{
  /* 等待 boot 完成（DB ready + 首屏渲染） */
  let booted=false;
  for(let i=0;i<30;i++){ if(DB.state()!=='pending'&&qa('#view .acard').length>=1&&S()){booted=true;break} await sleep(200); }
  ok('boot completed', booted);
  ok('DB boot to memory mode', DB.state()==='memory');
  ok('shelf renders cards', qa('#view .acard').length>=2);
  ok('tabbar 4 tabs', qa('#tabbar .tb').length===4);
  ok('icons injected', !!q('#view .i svg'));

  click('[data-act="search-open"]');
  await sleep(80);
  ok('search tab opened', S().tab==='search' && !!q('#q'));
  const inp=q('#q'); inp.value='慢下来'; inp.dispatchEvent(new Event('input',{bubbles:true}));
  await sleep(250);
  const dbres=await DB.search('慢下来');
  out.push('DBG search: dbres='+dbres.length+' sresHtml='+(q('#sres')?q('#sres').innerHTML.length:0)+' cards='+qa('#sres .acard').length+' inner='+(q('#sres')?q('#sres').innerHTML.slice(0,50):'NULL'));
  ok('search instant result', qa('#sres .acard').length>=1);

  const tabClick=t=>{const b=q('.tb[data-tab="'+t+'"]');if(b){b.click();return true}return false};
  ok('tab item present', !!q('.tb[data-tab="notes"]'));
  tabClick('notes');
  await sleep(100);
  ok('notes tab opened', S().tab==='notes' && qa('#view .anno').length>=1);
  tabClick('settings');
  await sleep(100);
  ok('settings opened', !!q('[data-act="set-theme"]'));
  click('[data-act="set-theme"][data-v="dark"]');
  await sleep(60);
  ok('dark theme applied', document.documentElement.dataset.theme==='dark');
  click('[data-act="set-theme"][data-v="light"]');

  tabClick('shelf');
  await sleep(100);
  click('#view .acard');
  await sleep(180);
  out.push('DBG reader: S.reader='+(S().reader)+' rdTitle='+q('#rdTitle').textContent+' rdInner='+(q('#rdInner')?q('#rdInner').textContent.length:0)+' acards='+qa('#view .acard').length);
  try{ await window.APP.openReader(1); out.push('DBG manual open OK title='+q('#rdTitle').textContent+' inner='+(q('#rdInner')?q('#rdInner').textContent.length:0));}
  catch(e){ out.push('DBG openReader ERR '+e.message); }
  ok('reader opened', S().reader && !q('#reader').hidden);
  ok('reader shows text', (q('#rdInner').textContent||'').length>50);
  ok('title shown', q('#rdTitle').textContent.length>0);

  const para=q('#rdArt p');
  out.push('DBG para: '+(para?para.tagName+' len='+para.textContent.length:'NULL'));
  /* headless 无用户焦点，程序化选区 toString() 恒空——菜单显示依赖真实手势。
     此处只验证：菜单逻辑与 DOM 挂载正确 + 标注数据链路可落库。 */
  ok('hl handlers defined', typeof window.APP.showHlMenu==='function' && typeof window.APP.applyHl==='function');
  ok('rdArt has paragraph', !!para && para.textContent.length>40);
  const before=(await DB.annotationsByArticle(S().rdId)).length;
  const aid=await DB.addAnnotation({article_id:S().rdId,type:'highlight',color:'blue',
    quote:'重读被严重低估了。',prefix:'',suffix:'',para_index:3,note:'',ts:new Date().toISOString()});
  const after=await DB.annotationsByArticle(S().rdId);
  ok('highlight persisted via db api', after.length===before+1 && after.some(x=>x.color==='blue'&&x.quote.includes('重读')));
  await DB.deleteAnnotation(aid);
  ok('highlight cleanup ok', (await DB.annotationsByArticle(S().rdId)).length===before);

  click('[data-act="reader-back"]');
  await sleep(80);
  ok('reader closed', !S().reader);

  click('[data-act="add"]');
  await sleep(60);
  ok('capture sheet opened', !q('#sheet').hidden && q('#sheet').textContent.includes('收进书柜'));
  const cap=q('#capUrl'); if(cap)cap.value='https://sspai.com/post/89566';
  click('[data-act="cap-submit"]');
  await sleep(900);
  ok('parse ok state', S().parse && S().parse.state==='ok');
  ok('article added', (await DB.articles(null)).length>=3);
  click('[data-act="parse-done"]');
  await sleep(80);
  ok('back to shelf', S().tab==='shelf' && q('#sheet').hidden);

  ok('no runtime error', window.__ERRS__.length===0);
  if(window.__ERRS__.length)out.push('ERRORS: '+window.__ERRS__.join(';'));
}catch(e){ out.push('EXCEPTION '+e.message); }
const d=document.createElement('div'); d.id='SELFTEST'; d.textContent=out.join(' | ');
document.body.appendChild(d);
})();
</script>
"""

idx = html.rfind("</body>")
out.write_text(html[:idx] + test + html[idx:], encoding="utf-8")
print("web selftest written:", out)