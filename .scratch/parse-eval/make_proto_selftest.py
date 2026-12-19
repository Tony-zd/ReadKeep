from pathlib import Path

root = Path(__file__).resolve().parents[2]
src = root / "docs/design/ReadKeep完整交互原型-2026-12-19.html"
html = src.read_text(encoding="utf-8")

test = r"""
<script>
window.__ERRS__=[];
window.addEventListener('error',e=>window.__ERRS__.push(e.message));
download=function(){return true};
(async function(){
 const out=[]; const sleep=ms=>new Promise(r=>setTimeout(r,ms));
 const q=s=>document.querySelector(s), qa=s=>[...document.querySelectorAll(s)];
 const ok=(n,c)=>out.push((c?'PASS':'FAIL')+' '+n);
 const click=s=>{const e=q(s);if(e)e.click();return !!e};
 try{
  ok('shelf renders cards', qa('#app .acard').length===4);
  ok('tabbar has 4 tabs', qa('#tabbar .tb').length===4);

  click('[data-act="search-open"]');
  ok('search tab opened', S.tab==='search');
  const inp=q('#q'); inp.value='离线'; inp.dispatchEvent(new Event('input',{bubbles:true}));
  ok('search instant result', qa('#sres .acard').length===1 && !!q('#sres mark.q'));
  click('[data-act="scope"][data-v="anno"]');
  ok('scope switch to anno', S.scope==='anno');

  click('[data-act="tab"][data-tab="notes"]');
  out.push('DBG notes tab='+S.tab+' anno='+qa('#app .anno').length+' cards='+qa('#app .acard').length+' html='+q('#app').innerHTML.slice(0,60));
  ok('notes tab opened', S.tab==='notes' && qa('#app .anno').length===2);
  const before=ANN.length;
  click('[data-act="del-anno"]');
  ok('annotation delete', ANN.length===before-1);

  click('[data-act="tab"][data-tab="settings"]');
  click('[data-act="set-theme"][data-v="dark"]');
  ok('dark theme applied', phone.dataset.theme==='dark');
  click('[data-act="set-theme"][data-v="light"]');
  ok('light theme restored', phone.dataset.theme==='light');
  const fs0=S.rd.fs; click('[data-act="set-fs"][data-v="1"]');
  ok('default font size +1', S.rd.fs===fs0+1);

  click('[data-act="tab"][data-tab="shelf"]');
  click('#app .acard');
  ok('reader opened', S.reader && q('#reader').classList.contains('on'));
  ok('reader title correct', q('#rdTitle').textContent.includes('慢下来'));
  click('[data-act="reader-turn"]');
  ok('tapzone next page', q('#rdInfo').textContent.includes('2 / 5'));
  click('[data-act="reader-toc"]');
  ok('toc drawer open', q('#drawer').classList.contains('on'));
  click('[data-act="rd-jump"][data-v="3"]');
  ok('toc jump to page 4', q('#rdInfo').textContent.includes('4 / 5'));
  click('[data-act="reader-type"]');
  ok('type panel open', q('#typePanel').classList.contains('on'));
  const fs1=S.rd.fs; click('[data-act="ty-fs"][data-v="1"]');
  ok('reader font +1', S.rd.fs===fs1+1);
  click('[data-act="ty-theme"][data-v="dark"]');
  ok('reader dark theme', phone.dataset.theme==='dark');
  click('[data-act="ty-theme"][data-v="light"]');

  const para=q('#rdArt p');
  const r=document.createRange(); r.selectNodeContents(para);
  const sel=window.getSelection(); sel.removeAllRanges(); sel.addRange(r);
  q('#rdArt').dispatchEvent(new MouseEvent('mouseup',{bubbles:true}));
  ok('highlight menu shown', q('#hlmenu').classList.contains('on'));
  click('[data-act="hl-color"][data-c="green"]');
  ok('green highlight applied', !!q('#rdArt mark.hl.green'));

  const para2=q('#rdArt p');
  const r2=document.createRange(); r2.selectNodeContents(para2);
  const sel2=window.getSelection(); sel2.removeAllRanges(); sel2.addRange(r2);
  q('#rdArt').dispatchEvent(new MouseEvent('mouseup',{bubbles:true}));
  click('[data-act="hl-note"]');
  ok('note editor opened', !!S.sheet && S.sheet.kind==='newnote');
  q('#newNoteText').value='测试批注';
  click('[data-act="note-save"]');
  ok('annotation saved with note', ANN.some(n=>n.note==='测试批注'));

  click('[data-act="reader-notes"]');
  ok('reader notes sheet', !!S.sheet && S.sheet.kind==='rdnotes');
  click('#scrim');
  click('[data-act="reader-back"]');
  ok('reader closed', !S.reader);

  click('[data-act="add"]');
  ok('capture sheet opened', !!S.sheet && S.sheet.kind==='capture');
  q('#capUrl').value='https://sspai.com/post/99999';
  click('[data-act="cap-submit"]');
  ok('parsing started', !!S.sheet && S.sheet.kind==='parsing');
  await sleep(3000);
  ok('parse success state', S.parse && S.parse.state==='ok');
  ok('article added to library', ARTICLES.length===9);
  click('[data-act="parse-done"]');
  ok('back to shelf after parse', S.tab==='shelf' && !S.sheet);

  click('[data-act="jump"][data-v="parse-fail"]');
  await sleep(1600);
  ok('anti-crawl failure detected', S.parse.state==='fail' && q('#sheet').textContent.includes('解析被拦截'));
  const n0=ARTICLES.length;
  click('[data-act="parse-snapshot"]');
  ok('snapshot saved', ARTICLES.length===n0+1);

  click('#app .acard [data-act="more"]');
  ok('more menu opened', !!S.sheet && S.sheet.kind==='more');
  click('[data-act="set-status"][data-v="read"]');
  ok('status changed to read', ARTICLES[0].status==='read');

  click('[data-act="jump"][data-v="info"]');
  ok('info sheet opened', !!S.sheet && S.sheet.kind==='info');
  click('[data-act="info-read"]');
  ok('info to reader', S.reader && q('#reader').classList.contains('on'));
  click('[data-act="rd-export"]');
  ok('export sheet opened', !!S.sheet && S.sheet.kind==='export');
  click('[data-act="fmt"][data-v="html"]');
  ok('format switch to html', q('[data-act="fmt"][data-v="html"]').classList.contains('on'));
  click('[data-act="do-export"]');
  ok('export triggered', q('#toast').textContent.includes('已生成'));

  click('#scrim');
  click('[data-act="reader-back"]');
  click('#app .acard [data-act="more"]');
  click('[data-act="ask-delete"]');
  ok('delete dialog shown', q('#dialog').classList.contains('on'));
  const n1=ARTICLES.length;
  click('[data-act="dialog-yes"]');
  ok('article deleted', ARTICLES.length===n1-1);

  ok('no runtime error', window.__ERRS__.length===0);
  if(window.__ERRS__.length) out.push('ERRORS '+window.__ERRS__.join(';'));
 }catch(e){ out.push('EXCEPTION '+e.message); }
 const d=document.createElement('div'); d.id='SELFTEST'; d.textContent=out.join(' | ');
 document.body.appendChild(d);
})();
</script>
"""

idx = html.rfind("</body>")
(root / ".scratch/parse-eval/proto-selftest.html").write_text(
    html[:idx] + test + html[idx:], encoding="utf-8"
)
print("selftest written")
