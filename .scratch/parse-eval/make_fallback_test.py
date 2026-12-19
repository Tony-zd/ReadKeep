"""构造测试副本：注入一个会抛异常的假 Capacitor SQLite 插件，
   验证 db.js 的降级路径 + app.js 的启动链不会白屏。"""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
www = root / "android-app" / "www"
out = root / ".scratch" / "parse-eval" / "fallback-selftest.html"

# 绝对路径改写脚本引用（测试副本在 .scratch 下，相对路径会 404）
base = "file:///" + str(www).replace("\\", "/") + "/"
html = (www / "index.html").read_text(encoding="utf-8")
html = html.replace('href="css/', f'href="{base}css/')
html = html.replace('href="css/tokens.css"', f'href="{base}css/tokens.css"')
html = html.replace('href="css/app.css"', f'href="{base}css/app.css"')
html = html.replace('src="js/', f'src="{base}js/')

# 在 db.js 之前注入假 Capacitor（SQLite 插件 createConnection 抛异常）
import sys
mode = sys.argv[1] if len(sys.argv) > 1 else "throw"
if mode == "hang":
    native_methods = """      isConnection:function(){return new Promise(function(){})},
      createConnection:function(){return new Promise(function(){})},
      retrieveConnection:function(){return new Promise(function(){})}
"""
else:
    native_methods = """      isConnection:async function(){return {result:false}},
      createConnection:async function(){throw new Error('SIMULATED_NATIVE_FAIL')},
      retrieveConnection:async function(){throw new Error('SIMULATED_NATIVE_FAIL')}
"""
inject = """<script>
window.__ERRS__=[];
window.addEventListener('error',function(e){window.__ERRS__.push(e.message)});
window.Capacitor={
  Plugins:{
    CapacitorSQLite:{
""" + native_methods + """    }
  }
};
</script>
"""
html = html.replace('<script src="', inject + '<script src="', 1)

selftest = r"""
<script>
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const q=s=>document.querySelector(s),qa=s=>[...document.querySelectorAll(s)];
const out=[];const ok=(n,c)=>out.push((c?'PASS':'FAIL')+' '+n);
(async()=>{
  try{
    // 等待 boot 完成（renderAll 后 view 有内容）
    for(let i=0;i<40 && !(q('#view')&&q('#view').children.length);i++) await sleep(100);
    const mode=window.DB?DB.state():'NO_DB';
    ok('DB degraded to memory', mode==='memory');
    ok('native error recorded', !!window.__RK_SQLITE_ERR__);
    ok('shelf rendered despite native fail', qa('#view .acard').length>=2);
    ok('icons injected', !!q('#view .i svg'));
    ok('tabbar 4 tabs', qa('#tabbar .tb').length===4);
    q('#tabbar [data-tab="notes"]').click(); await sleep(120);
    ok('tab switch works', q('#view').textContent.includes('标注'));
    ok('no fatal screen', !q('#view').dataset.fatal);
    ok('no runtime error', window.__ERRS__.length===0);
    if(window.__ERRS__.length)out.push('ERRS:'+window.__ERRS__.join(';'));
  }catch(e){out.push('EXCEPTION '+e.message)}
  const d=document.createElement('div');d.id='SELFTEST';d.textContent=out.join(' | ');
  document.body.appendChild(d);
})();
</script>
"""
html = html.replace("</body>", selftest + "</body>")
out.write_text(html, encoding="utf-8")
print("written", out)
