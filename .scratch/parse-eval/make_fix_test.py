"""回归测试：目录可收回 / 正文可选中 / 菜单图标左对齐。
   构造测试副本，注入断言脚本，用无头 Edge dump-dom 执行。"""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
www = root / "android-app" / "www"
out = root / ".scratch" / "parse-eval" / "fix-selftest.html"

base = "file:///" + str(www).replace("\\", "/") + "/"
html = (www / "index.html").read_text(encoding="utf-8")
for tag in ('css/tokens.css', 'css/app.css', 'js/icons.js', 'js/db.js', 'js/parse.js', 'js/app.js'):
    html = html.replace(f'"{tag}"', f'"{base}{tag}"')

selftest = r"""
<script>
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const q=s=>document.querySelector(s),qa=s=>[...document.querySelectorAll(s)];
const out=[];const ok=(n,c)=>out.push((c?'PASS':'FAIL')+' '+n);
(async()=>{
  try{
    for(let i=0;i<40 && !(q('#view')&&q('#view').children.length);i++) await sleep(100);
    // 打开阅读器
    q('#tabbar [data-tab="shelf"]').click(); await sleep(100);
    q('#view .acard').click(); await sleep(200);
    ok('reader opened', !!(window.APP && APP.S && APP.S.reader));

    // 问题1：目录打开后可收回
    q('[data-act="reader-toc"]').click(); await sleep(60);
    ok('drawer opened', !q('#drawer').hidden && !q('#dmask').hidden);
    ok('dmask has data-act', q('#dmask').getAttribute('data-act')==='dmask-close');
    q('#dmask').click(); await sleep(60);
    ok('drawer closed by mask click', q('#drawer').hidden && q('#dmask').hidden);

    // 问题2：正文可选中（user-select:text）+ touchend 绑定
    const art=q('#rdArt');
    const cs=getComputedStyle(art);
    ok('rd-art user-select text', cs.userSelect==='text' || cs.webkitUserSelect==='text');

    // 问题3：菜单项图标左对齐（图标 span 不带 margin-left:auto）
    q('[data-act="reader-more"]').click(); await sleep(150);
    const entry=q('#sheet .entry');
    ok('entry exists', !!entry);
    if(entry){
      const ico=entry.querySelector('.i');
      const icoML=ico?getComputedStyle(ico).marginLeft:'';
      ok('icon not pushed right', icoML==='0px'||icoML==='');
      const txt=entry.textContent.trim();
      ok('entry text is label', txt.includes('标记已读'));
    }
    ok('no runtime error', (window.__ERRS__||[]).length===0);
  }catch(e){out.push('EXCEPTION '+e.message)}
  const d=document.createElement('div');d.id='SELFTEST';d.textContent=out.join(' | ');
  document.body.appendChild(d);
})();
</script>
"""
html = html.replace("</body>", selftest + "</body>")
out.write_text(html, encoding="utf-8")
print("written", out)
