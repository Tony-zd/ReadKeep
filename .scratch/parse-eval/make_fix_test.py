"""回归测试：目录可收回 / 正文可选中 / 菜单图标左对齐。
   构造测试副本，注入断言脚本，用无头 Edge dump-dom 执行。"""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
www = root / "android-app" / "www"
out = root / ".scratch" / "parse-eval" / "fix-selftest.html"

base = "file:///" + str(www).replace("\\", "/") + "/"
html = (www / "index.html").read_text(encoding="utf-8")

# 原生层静态断言：系统 ActionMode 必须被禁用，否则 Web 菜单会被原生菜单盖住。
java = (root / "android-app" / "android" / "app" / "src" / "main" / "java" /
        "com" / "readkeep" / "app" / "MainActivity.java").read_text(encoding="utf-8")
assert "addJavascriptInterface" in java and "setReaderSelectionActive" in java, "MainActivity 未暴露选区桥接"
assert "getStatusBarHeightCss" in java and "status_bar_height" in java, "MainActivity 未暴露状态栏高度"
assert "OnBackPressedCallback" in java and "handleSystemBack" in java and "handleBack" in java, "MainActivity 未接系统返回键"
webview_java = (root / "android-app" / "android" / "app" / "src" / "main" / "java" /
                "com" / "readkeep" / "app" / "ReaderWebView.java").read_text(encoding="utf-8")
layout = (root / "android-app" / "android" / "app" / "src" / "main" / "res" /
          "layout" / "capacitor_bridge_layout_main.xml").read_text(encoding="utf-8")
assert "extends CapacitorWebView" in webview_java, "ReaderWebView 未继承 CapacitorWebView"
assert "startActionMode(ActionMode.Callback callback, int type)" in webview_java, "ReaderWebView 未拦截 ActionMode 重载"
assert "if (selectionMenuSuppressed) return sentinelActionMode();" in webview_java, "ReaderWebView 未启用哨兵 ActionMode"
assert "if (selectionMenuSuppressed) return null;" not in webview_java, "抑制分支禁止返回 null，否则取消选区"
assert "new ActionMode()" in webview_java and "getMenu() { return menu; }" in webview_java, "哨兵 ActionMode 未实现"
assert "com.readkeep.app.ReaderWebView" in layout, "Capacitor 布局未替换为 ReaderWebView"
appjs = (www / "js" / "app.js").read_text(encoding="utf-8")
gradle = (root / "android-app" / "android" / "app" / "build.gradle").read_text(encoding="utf-8")
assert "APP_VERSION='1.0.19 (20)'" in appjs, "应用内版本号未更新"
assert "function markReadDone" in appjs and "S._readMarked=false" in appjs, "读完自动已读未实现"
assert "if(next>=pages-1)markReadDone()" in appjs, "分页翻到最后一页未触发已读"
assert "if(pct>=98)markReadDone()" in appjs, "连续模式滚动到底未触发已读"
assert "function shareArticle" in appjs and "shareLink" in appjs, "分享原文链接未实现"
assert "分享原文链接" in appjs, "更多面板缺分享入口"
assert "share:" in (www / "js" / "icons.js").read_text(encoding="utf-8"), "缺 share 图标"
assert 'data-act="share"' in html and "分享原文链接" in html, "阅读器顶栏缺分享按钮"
assert "shareLink" in java and "Intent.ACTION_SEND" in java and "Intent.createChooser" in java, "原生分享桥接未实现"
assert "EXTRA_TEXT" in java and "runOnUiThread" in java, "原生分享未带链接文本或未切 UI 线程"
assert "syncInbox" in appjs and "markSyncUi" in appjs and "rk_last_sync" in appjs, "App 端同步逻辑未实现"
assert "tagArticle" in appjs and "tagArticle" in (www / "js" / "db.js").read_text(encoding="utf-8"), "同步标签落库未实现"
_parsejs=(www / "js" / "parse.js").read_text(encoding="utf-8")
assert "syncInbox" in _parsejs and "ackInbox" in _parsejs and "rk_service_token" in _parsejs, "ParseClient 同步/鉴权未实现"
assert "Authorization" in _parsejs and "Bearer" in _parsejs, "token 请求头未实现"
assert "wireReaderImages" in appjs and "queueFigureFetch" in appjs and "retryFigure" in appjs, "图片加载兜底/占位重试未实现"
assert "IntersectionObserver" in appjs and 'data-src="${esc(b.src)}"' in appjs, "阅读器图片懒加载未实现"
assert "filter:'inbox'" in appjs, "首页默认未进入收件箱"
assert "function selectionSegments" in appjs and "split('\\n')" in appjs, "跨段落标注未实现"
assert ".ptr{" in (www/"css"/"app.css").read_text(encoding="utf-8") and "triggerPullSync" in appjs and "view.addEventListener('touchstart'" in appjs, "下拉刷新同步未实现"
assert "sync-link" not in appjs and "sec-row" not in appjs, "旧同步胶囊按钮应已移除"
assert "Agent 投稿只入库正文、标签与状态，不生成批注" in appjs, "Agent 同步仍在写批注"
assert "saveReadPos" in appjs and "READ_POS_KEY" in appjs and "readPosOf" in appjs, "阅读位置未按文章独立保存"
assert "buildAnnotationsMarkdown" in appjs and "annotationLinesMd" in appjs and "export-annos" in appjs, "标注导出未实现"
assert "buildRetrySrc" in appjs and "_rk_r" in appjs and "RD_IMG_TIMEOUT=60000" in appjs, "图片重试链路未修复"
assert "fetch(src,{mode:'cors',signal:ctrl.signal})" in appjs, "图片 fetch 兜底未实现"
assert "AbortController" in appjs and "RD_IMG_CONCURRENCY" in appjs, "图片并发队列/超时未实现"
service=(root/"server"/"parse-service"/"readkeep-parse.service").read_text(encoding="utf-8")
assert "--timeout 300" in service and "--worker-class gthread" in service, "gunicorn 长传输超时未修复"
assert 'loading="lazy"' not in appjs, "图片懒加载已移除，避免真机 WebView 不触发"
manifest=(root/"android-app"/"android"/"app"/"src"/"main"/"AndroidManifest.xml").read_text(encoding="utf-8")
assert 'usesCleartextTraffic="false"' in manifest and 'tools:replace="android:usesCleartextTraffic"' in manifest, "Manifest 未禁止明文流量"
assert ".rd-fig.broken::after" in (www/"css"/"app.css").read_text(encoding="utf-8"), "图片失败占位样式未实现"
assert "saveFile" in java and "MediaStore.Downloads" in java and "RELATIVE_PATH" in java, "MainActivity 未实现导出落盘"
assert "saveExportFile" in appjs and "b64encodeUtf8" in appjs and "showInfo" in appjs, "Web 层导出落盘/提示未实现"
assert "applyNativeSafeTop" in appjs and "getStatusBarHeightCss" in appjs, "未接入原生状态栏安全区"
assert "injectIcons(menu)" in appjs, "标注菜单未注入图标"
assert "showAnnoMenu" in appjs and "hl-remove" in appjs, "已有标记点击菜单/取消标记未实现"
assert "function handleBack()" in appjs, "Web 层 handleBack 未实现"
assert "note-cancel" in appjs, "批注缺少取消入口"
assert "rect.width*0.35" in appjs and "rect.width*0.65" in appjs, "未实现左右分块点击翻页"
assert "touchstart',armSelectionSuppression" in appjs, "未在 touchstart 预置位抑制标志"
assert "contextmenu" in appjs and "e.preventDefault()" in appjs, "未加 contextmenu 辅助拦截"
assert "https://readkeep.example.com" in appjs and "DEFAULT_SERVICE_URL" in appjs, "应用内默认服务地址未配置为开源占位值"
assert "turnMode:localStorage.getItem('rk_turn_mode')||'page'" in appjs, "未增加阅读方式配置"
assert "ty-turnMode" in appjs and "set-turn" in appjs, "阅读方式配置入口缺失"
assert "blocksOf(a)" in appjs and "rd-fig" in appjs, "阅读器未支持图文块"
assert "function layoutPages()" in appjs and "applyPageTransform" in appjs and "rd-pg" in appjs, "满屏分栏分页未实现"
assert "reader-type-close" in appjs and "setTypePanel" in appjs, "排版面板收放未实现"
assert "tapzone" not in (www / "index.html").read_text(encoding="utf-8"), "隐形翻页热区未移除"
parsejs = (www / "js" / "parse.js").read_text(encoding="utf-8")
assert "https://readkeep.example.com" in parsejs and "LEGACY_SERVICE" not in parsejs, "ParseClient 默认地址未脱敏"
assert "versionCode 20" in gradle and 'versionName "1.0.19"' in gradle, "APK 版本号未升级"
assert "proxiedImgSrc" in appjs and "WECHAT_IMG_RE" in appjs, "微信图片代理重写未实现"
assert "base.origin+u.pathname+u.search" in appjs, "图片代理 host 未按服务地址重写"
parsejs = (www / "js" / "parse.js").read_text(encoding="utf-8")
assert "imageProxy" in parsejs and "/api/image?url=" in parsejs, "ParseClient 未提供图片代理地址"
serverpy = (root / "server" / "parse-service" / "app.py").read_text(encoding="utf-8")
assert '"/api/image"' in serverpy and "mp.weixin.qq.com" in serverpy and "_proxy_image_url" in serverpy, "服务端图片代理未实现"
assert "too_large" in serverpy and "MAX_IMAGE_BYTES = 12 * 1024 * 1024" in serverpy, "服务端超限图片未拒绝（禁止截断）"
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
    APP.S.turnMode='page';
    ok('shelf defaults to inbox', APP.S.filter==='inbox' && !!q('.chip[data-act="filter"][data-v="inbox"].on'));
    ok('shelf has pull refresh indicator', !!q('#ptr') && !q('.ph #syncBtn'));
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

    // 新增：选中正文后弹出应用内标注菜单（不是系统菜单）
    const p=q('#rdArt p[data-p]');
    let nativeFlag=null;
    window.ReadKeepNative={setReaderSelectionActive:v=>{nativeFlag=v}};
    if(p){
      const range=document.createRange();range.selectNodeContents(p);
      const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);
      q('#hlmenu').hidden=true;
      document.dispatchEvent(new Event('selectionchange')); await sleep(120);
      ok('selectionchange opens menu', !q('#hlmenu').hidden);
      ok('native selection flag on', nativeFlag===true);
      ok('highlight has 4 colors', qa('#hlmenu [data-act="hl-color"]').length===4);
      ok('highlight has note and copy', !!q('#hlmenu [data-act="hl-note"]') && !!q('#hlmenu [data-act="hl-copy"]'));
      ok('menu action icons injected', !!q('#hlmenu [data-act="hl-note"] svg') && !!q('#hlmenu [data-act="hl-copy"] svg'));
      ok('menu uses token surface', getComputedStyle(q('#hlmenu')).backgroundColor!=='rgb(32, 36, 43)');
      ok('menu has swatch group', !!q('#hlmenu .hl-swatches') && !!q('#hlmenu .hl-div'));
      const mrect=q('#hlmenu').getBoundingClientRect();
      ok('highlight menu in viewport', mrect.left>=0 && mrect.right<=window.innerWidth);
      q('#hlmenu [data-c="yellow"]').click(); await sleep(160);
      ok('yellow mark created', !!q('#rdArt mark.hl.yellow'));
      ok('native selection flag off', nativeFlag===false);
      const anns=await APP.DB.annotationsByArticle(APP.S.rdId);
      ok('highlight persisted', anns.some(x=>x.type==='highlight'&&x.color==='yellow'));
      const ymark=q('#rdArt mark.hl.yellow');
      if(ymark){
        const mid=ymark.dataset.id;
        ymark.click(); await sleep(140);
        ok('existing mark opens menu', !q('#hlmenu').hidden && !!q('#hlmenu [data-act="hl-remove"]'));
        q('#hlmenu [data-act="hl-remove"]').click(); await sleep(260);
        ok('remove mark clears DOM', !q('#rdArt mark.hl.yellow'));
        const afterDel=await APP.DB.annotationsByArticle(APP.S.rdId);
        ok('remove mark persists', mid!=null && !afterDel.some(x=>String(x.id)===String(mid)));
      }else{
        ok('existing mark exists for menu', false);
      }
      const p2=qa('#rdArt p[data-p]').find(x=>x!==p&&!x.querySelector('mark'));
      if(p2){
        const r2=document.createRange();r2.selectNodeContents(p2);
        const s2=window.getSelection();s2.removeAllRanges();s2.addRange(r2);
        q('#hlmenu').hidden=true;document.dispatchEvent(new Event('selectionchange'));await sleep(120);
        q('#hlmenu [data-act="hl-note"]').click(); await sleep(140);
        ok('note sheet has cancel', !!q('[data-act="note-cancel"]'));
        q('[data-act="note-cancel"]').click(); await sleep(240);
        ok('note cancel clears pending', !APP.S._pendingHl && !q('#newNoteText'));
      }else{
        ok('second paragraph exists for note cancel', false);
      }
      // 跨段落标注：选区从上一段尾部跨到下一段开头
      const plain=qa('#rdArt p[data-p]').filter(x=>!x.querySelector('mark') && x.firstChild && x.firstChild.nodeType===3);
      const pair=plain.find((x,i)=>plain[i+1] && +plain[i+1].dataset.p===+x.dataset.p+1 && x.textContent.length>8 && plain[i+1].textContent.length>8);
      if(pair){
        const next=plain[plain.indexOf(pair)+1];
        const r3=document.createRange();
        r3.setStart(pair.firstChild, pair.textContent.length-6);
        r3.setEnd(next.firstChild, 5);
        const s3=window.getSelection();s3.removeAllRanges();s3.addRange(r3);
        q('#hlmenu').hidden=true;document.dispatchEvent(new Event('selectionchange'));await sleep(120);
        ok('cross-paragraph menu opens', !q('#hlmenu').hidden);
        q('#hlmenu [data-c="green"]').click(); await sleep(360);
        const pA=pair.dataset.p,pB=next.dataset.p;
        ok('cross mark part A', !!q(`#rdArt p[data-p="${pA}"] mark.hl.green`));
        ok('cross mark part B', !!q(`#rdArt p[data-p="${pB}"] mark.hl.green`));
        const crossAnns=await APP.DB.annotationsByArticle(APP.S.rdId);
        const ca=crossAnns.find(x=>x.color==='green'&&String(x.quote||'').includes('\n'));
        ok('cross annotation multiline persisted', !!ca && +ca.para_index===+pA);
        if(ca){
          q(`#rdArt p[data-p="${pB}"] mark.hl.green`).click(); await sleep(160);
          ok('cross mark opens remove menu', !q('#hlmenu').hidden && !!q('#hlmenu [data-act="hl-remove"]'));
          q('#hlmenu [data-act="hl-remove"]').click(); await sleep(360);
          ok('cross mark removed from both paragraphs', !q(`#rdArt p[data-p="${pA}"] mark.hl.green`) && !q(`#rdArt p[data-p="${pB}"] mark.hl.green`));
        }
      }else{
        ok('two adjacent plain paragraphs for cross test', false);
      }
    }else{
      ok('reader paragraph exists', false);
    }

    // 新增：满屏分页 / 底部翻页 / 排版面板收放 / 图片块
    ok('legacy tapzone removed', !q('.tapzone'));
    ok('page mode class active', q('#reader').classList.contains('page-mode'));
    ok('page columns initialized', !!APP.S._pages && !!q('#rdInner').style.getPropertyValue('--page-w'));
    ok('footer pager exists', !!q('[data-act="rd-prev"]') && !!q('[data-act="rd-next"]'));
    const p0=APP.S.rdPage;
    if(APP.S._pages>1){q('[data-act="rd-next"]').click(); await sleep(300);}
    ok('pager next works', APP.S._pages<=1 || APP.S.rdPage===p0+1);
    if(APP.S.rdPage>0){q('[data-act="rd-prev"]').click(); await sleep(300);}
    ok('pager prev works', APP.S.rdPage===0);
    const ar=art.getBoundingClientRect();
    if(APP.S._pages>1){
      art.dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:ar.right-24,clientY:ar.top+80}));
      await sleep(320);
      ok('tap right block turns next', APP.S.rdPage===1);
      art.dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:ar.left+24,clientY:ar.top+80}));
      await sleep(320);
      ok('tap left block turns prev', APP.S.rdPage===0);
    }else{
      ok('tap blocks need multiple pages', false);
    }
    const blk=APP.blocksOf({content_html:'<p>正文一</p><figure><img src="https://example.com/a.jpg"></figure><p>正文二</p>'});
    ok('image block parsed in order', blk.length===3 && blk[1].type==='img' && blk[2].pi===1);
    const wblk=APP.blocksOf({content_html:'<p>微信图</p><figure><img src="https://mmbiz.qpic.cn/mmbiz_png/abc/640?wx_fmt=png"></figure><figure><img src="https://example.com/b.jpg"></figure><figure><img src="https://readkeep.example.com/api/image?url=https%3A%2F%2Fmmbiz.qpic.cn%2Fx"></figure>'});
    ok('wechat image rewritten to proxy', wblk[1].type==='img' && wblk[1].src.startsWith('https://readkeep.example.com/api/image?url=') && wblk[1].src.includes(encodeURIComponent('https://mmbiz.qpic.cn/mmbiz_png/abc/640?wx_fmt=png')));
    ok('normal image untouched', wblk[2].type==='img' && wblk[2].src==='https://example.com/b.jpg');
    ok('proxied image not double-wrapped', wblk[3].type==='img' && wblk[3].src==='https://readkeep.example.com/api/image?url=https%3A%2F%2Fmmbiz.qpic.cn%2Fx');
    q('[data-act="reader-type"]').click(); await sleep(60);
    ok('type panel opens', !q('#typePanel').hidden);
    q('[data-act="reader-type"]').click(); await sleep(60);
    ok('type panel toggles closed', q('#typePanel').hidden);
    q('[data-act="reader-type"]').click(); await sleep(60);
    ok('turn mode control exists', !!q('[data-act="ty-turnMode"][data-v="scroll"]'));
    q('[data-act="ty-turnMode"][data-v="scroll"]').click(); await sleep(220);
    ok('scroll mode active', APP.S.turnMode==='scroll' && q('#reader').classList.contains('scroll-mode'));
    ok('scroll renders full text', qa('#rdArt p[data-p]').length>2);
    ok('scroll hides pager', !q('[data-act="rd-next"]'));
    q('[data-act="reader-type-close"]').click(); await sleep(60);
    ok('type panel closes via done', q('#typePanel').hidden);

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
    const hb1=APP.handleBack(); await sleep(160);
    ok('system back closes sheet', hb1===true && q('#sheet').hidden);
    const hb2=APP.handleBack(); await sleep(220);
    ok('system back closes reader', hb2===true && !APP.S.reader);

    // 导出落盘：原生桥接写公共下载目录，并明确显示保存位置
    let savedCall=null;
    window.ReadKeepNative={saveFile:(name,mime,b64)=>{
      const bytes=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));
      savedCall={name,mime,text:new TextDecoder().decode(bytes)};
      return 'Download/ReadKeep/'+name;
    }};
    const expPath=APP.saveExportFile('我的/文章:测试.md','text/markdown;charset=utf-8','# 标题\n正文内容');
    ok('export calls native bridge', !!savedCall && savedCall.name==='我的_文章_测试.md' && savedCall.mime.startsWith('text/markdown'));
    ok('export content roundtrip', !!savedCall && savedCall.text==='# 标题\n正文内容');
    ok('export returns saved path', expPath==='Download/ReadKeep/我的_文章_测试.md');
    ok('export shows saved location', !q('#dialog').hidden && q('#dialog').textContent.includes('Download/ReadKeep/我的_文章_测试.md') && q('#dialog').textContent.includes('导出成功'));
    q('[data-act="dialog-no"]').click(); await sleep(80);
    ok('export notice dismissible', q('#dialog').hidden);
    const errPath=(function(){
      window.ReadKeepNative={saveFile:()=> 'ERR:无法写入下载文件'};
      return APP.saveExportFile('x.json','application/json','{}');
    })();
    ok('export error surfaced', errPath===null && q('#dialog').textContent.includes('导出失败') && q('#dialog').textContent.includes('无法写入下载文件'));
    q('[data-act="dialog-no"]').click(); await sleep(80);
    delete window.ReadKeepNative;

    // 图片加载：直连失败转 fetch 兜底，仍失败显示可点击重试的占位
    const badId=await APP.DB.addArticle({url:'https://example.com/bad',title:'坏图测试',status:'inbox',
      words:2,mins:1,created_at:new Date().toISOString(),
      content_html:'<p>段一</p><figure class="rd-fig"><img src="http://127.0.0.1:9/blocked.png"></figure>'});
    await APP.openReader(badId);
    for(let i=0;i<90 && !q('#rdArt .rd-fig.broken');i++) await sleep(100);
    ok('broken image shows placeholder', !!q('#rdArt .rd-fig.broken'));
    const afterContent=getComputedStyle(q('#rdArt .rd-fig.broken'),'::after').content||'';
    ok('placeholder has retry label', afterContent.includes('点击重试'));
    const pngBytes=Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='),c=>c.charCodeAt(0));
    const origFetch=window.fetch;
    window.fetch=async()=>({ok:true,blob:async()=>new Blob([pngBytes],{type:'image/png'})});
    q('#rdArt .rd-fig.broken').click();
    for(let i=0;i<50;i++){await sleep(100);if(!q('#rdArt .rd-fig.broken'))break}
    window.fetch=origFetch;
    const fixedImg=q('#rdArt .rd-fig img');
    ok('retry uses fetch fallback', !!fixedImg && (fixedImg.getAttribute('src')||'').startsWith('blob:'));
    ok('placeholder cleared after retry', !q('#rdArt .rd-fig.broken'));
    APP.closeReader(); await sleep(120);
    ok('reader blob urls revoked', !q('#rdArt img[data-blob]'));

    // Agent 同步：拉取 → 写库（状态/标签/note）→ ACK → 本地去重
    const countBefore=(await APP.DB.articles(null)).length;
    const syncAck=[];let syncCalled=0;
    const origSync=window.ParseClient.syncInbox,origAck=window.ParseClient.ackInbox;
    window.ParseClient.syncInbox=async()=>{syncCalled++;return [
      {id:101,url:'https://example.com/agent-1',title:'Agent 文章一',tags:['AI'],note:'agent 笔记',article_status:'later',created_at:'2026-12-25T01:00:00Z',
        article:{title:'Agent 文章一',author:'作者',site:'示例',domain:'example.com',abs:'摘要',words:10,mins:1,imgs:0,content_html:'<p>Agent 正文</p>'}},
      {id:102,url:'https://example.com/agent-1',title:'重复 URL 不同 id',tags:[],article_status:'inbox',
        article:{title:'重复',content_html:'<p>x</p>'}},
      {id:103,url:'https://sspai.com/post/89566',title:'本地已有',tags:[],article_status:'inbox',
        article:{title:'本地已有',content_html:'<p>old</p>'}}
    ]};
    window.ParseClient.ackInbox=async ids=>{syncAck.push(...ids);return ids.length};
    localStorage.setItem('rk_service_mode','remote');
    await APP.syncInbox({manual:true});
    await sleep(200);
    const artsAfter=await APP.DB.articles(null);
    const agentArt=artsAfter.find(a=>a.url==='https://example.com/agent-1');
    ok('sync adds remote article', !!agentArt && artsAfter.length===countBefore+1);
    ok('sync applies status and tags', !!agentArt && agentArt.status==='later' && (agentArt.tags||[]).includes('agent') && (agentArt.tags||[]).includes('AI'));
    const syncAnns=agentArt?await APP.DB.annotationsByArticle(agentArt.id):[];
    ok('sync skips agent note annotation', !syncAnns.some(x=>x.type==='note'||x.note==='agent 笔记'));
    ok('sync acks all fetched ids', syncAck.includes(101)&&syncAck.includes(102)&&syncAck.includes(103));
    ok('sync dedupes batch and local urls', artsAfter.filter(a=>a.url==='https://example.com/agent-1').length===1 && artsAfter.filter(a=>a.url==='https://sspai.com/post/89566').length===1);
    ok('sync records last time', !!localStorage.getItem('rk_last_sync'));
    // 并发保护：同步进行中再次触发不会重复请求
    const beforeGuard=syncCalled;
    const p1=APP.syncInbox({manual:true});APP.syncInbox({manual:true});
    await p1;await sleep(120);
    ok('sync single-flight guard', syncCalled===beforeGuard+1);
    window.ParseClient.syncInbox=origSync;window.ParseClient.ackInbox=origAck;
    // 下拉刷新同步：触发指示器后调用同步并收起
    let pullSync=0;const origPullSync=window.ParseClient.syncInbox;
    window.ParseClient.syncInbox=async()=>{pullSync++;return []};
    APP.S.tab='shelf';await APP.renderView();await sleep(120);
    await APP.triggerPullSync();await sleep(160);
    ok('pull to refresh triggers sync', pullSync===1);
    ok('pull indicator collapses after sync', !!q('#ptr') && q('#ptr').style.height==='0px');
    window.ParseClient.syncInbox=origPullSync;
    // 设置弹层：token 输入与立即同步按钮
    APP.S.tab='settings';await APP.renderView();await sleep(120);
    q('[data-act="service"]').click();await sleep(150);
    ok('service sheet has token field', !!q('#svcToken') && !!q('#svcUrl') && !!q('#sheet [data-act="sync-now"]'));
    APP.handleBack();await sleep(120);
    APP.S.tab='shelf';await APP.renderView();await sleep(120);
    // 每篇文章阅读位置独立：连续模式下互不串位，各自恢复
    const allArts=await APP.DB.articles(null);
    const artA=allArts.slice().sort((a,b)=>String(b.content_html||'').length-String(a.content_html||'').length)[0];
    const artB=allArts.find(a=>String(a.id)!==String(artA.id));
    APP.S.turnMode='scroll';await APP.renderView();await sleep(80);
    try{localStorage.removeItem('rk_read_pos')}catch(e){}
    await APP.openReader(artA.id);await sleep(260);
    const scA=q('#rdArt');
    const maxSc=Math.max(0,scA.scrollHeight-scA.clientHeight);
    const targetSc=Math.min(140,maxSc);
    scA.scrollTop=targetSc;scA.dispatchEvent(new Event('scroll'));await sleep(700);
    const savedScroll=scA.scrollTop;
    APP.closeReader();await sleep(80);
    await APP.openReader(artB.id);await sleep(260);
    ok('second article scroll starts at top', q('#rdArt').scrollTop===0);
    APP.closeReader();await sleep(80);
    await APP.openReader(artA.id);await sleep(260);
    ok('first article resumes its own scroll pos', targetSc>0 && Math.abs(q('#rdArt').scrollTop-savedScroll)<10);
    APP.closeReader();APP.S.turnMode='page';await APP.renderView();await sleep(80);

    // 读完自动已读：分页翻到最后一页 → status 变 read
    /* DB.addArticle 返回的是新文章 id 数字本身 */
    const finishArtId=await APP.DB.addArticle({url:'https://example.com/finish-1',title:'读完自动已读',status:'inbox',
      words:600,mins:2,created_at:new Date().toISOString(),
      content_html:Array.from({length:12},(_,i)=>'<p>这是第'+(i+1)+'段正文内容，用来撑出多页分页布局。</p>').join('')});
    await APP.openReader(finishArtId);await sleep(300);
    ok('auto-read starts unmarked', APP.S._readMarked===false);
    APP.goPage(APP.S._pages-1);await sleep(400);
    const finArts=await APP.DB.articles(null);
    const fa=finArts.find(a=>String(a.id)===String(finishArtId));
    ok('page to last page marks read', !!fa && fa.status==='read');
    APP.closeReader();await sleep(80);
    // 连续模式：滚动到底 → 已读，且会话内只标记一次
    const finishArt2Id=await APP.DB.addArticle({url:'https://example.com/finish-2',title:'滚动到底自动已读',status:'inbox',
      words:600,mins:2,created_at:new Date().toISOString(),
      content_html:Array.from({length:12},(_,i)=>'<p>滚动模式第'+(i+1)+'段，内容足够长以产生纵向滚动条。</p>').join('')});
    APP.S.turnMode='scroll';await APP.renderView();await sleep(80);
    await APP.openReader(finishArt2Id);await sleep(300);
    const sArt2=q('#rdArt');
    sArt2.scrollTop=sArt2.scrollHeight;
    /* 无头虚拟时间下 rAF 不执行，直接驱动滚动进度判定（与 scroll 事件回调同一函数） */
    APP.updateScrollProgress();await sleep(400);
    const finArts2=await APP.DB.articles(null);
    const fa2=finArts2.find(a=>String(a.id)===String(finishArt2Id));
    ok('scroll to bottom marks read', !!fa2 && fa2.status==='read');
    ok('read-mark guard fires once', APP.S._readMarked===true);
    APP.closeReader();APP.S.turnMode='page';await APP.renderView();await sleep(80);

    // 分享原文链接：阅读器顶栏与更多面板走原生桥接，无链接文章被拦截
    let shareCall=null;
    window.ReadKeepNative={shareLink:(t,u)=>{shareCall={t,u};return 'OK'}};
    await APP.openReader(finishArtId);await sleep(200);
    q('#reader [data-act="share"]').click();await sleep(150);
    ok('reader share calls native bridge', !!shareCall && shareCall.u==='https://example.com/finish-1');
    ok('share payload carries title', !!shareCall && shareCall.t==='读完自动已读');
    ok('reader top bar has share icon', !!q('#reader [data-act="share"] svg'));
    q('[data-act="reader-more"]').click();await sleep(150);
    ok('more sheet has share entry', !!q('#sheet [data-act="share"]'));
    APP.handleBack();await sleep(120);
    APP.closeReader();await sleep(80);
    const noUrlArtId=await APP.DB.addArticle({url:'',title:'手动补录无链接',status:'inbox',words:5,mins:1,created_at:new Date().toISOString(),content_html:'<p>本地正文</p>'});
    shareCall=null;
    await APP.shareArticle(noUrlArtId);await sleep(120);
    ok('no-url article share blocked', shareCall===null && q('#toast').textContent.includes('无原文链接'));
    delete window.ReadKeepNative;

    // 标注导出：全部标注 Markdown + 单篇导出含标注
    const annoMd=await APP.buildAnnotationsMarkdown();
    ok('annotation export has header and stats', annoMd.includes('# ReadKeep 标注导出') && annoMd.includes('条标注'));
    ok('annotation export includes highlight quote', annoMd.includes('收藏带来的安心感') && annoMd.includes('**高亮**'));
    ok('annotation export includes note text', annoMd.includes('一遍抗分心') && annoMd.includes('**批注**'));
    ok('annotation export includes summary', annoMd.includes('**摘要**'));
    const decodeB64=b=>new TextDecoder().decode(Uint8Array.from(atob(b),c=>c.charCodeAt(0)));
    let savedAnno=null;
    window.ReadKeepNative={saveFile:(name,mime,b64)=>{savedAnno={name,mime,text:decodeB64(b64)};return 'Download/ReadKeep/'+name}};
    APP.S.tab='notes';await APP.renderView();await sleep(150);
    ok('notes page has export button', !!q('[data-act="export-annos"]'));
    q('[data-act="export-annos"]').click();await sleep(220);
    ok('notes export writes markdown file', !!savedAnno && savedAnno.name.startsWith('readkeep-annotations-') && savedAnno.name.endsWith('.md') && savedAnno.mime.startsWith('text/markdown') && savedAnno.text.includes('收藏带来的安心感'));
    q('[data-act="dialog-no"]').click();await sleep(80);
    savedAnno=null;
    APP.S.tab='shelf';await APP.renderView();await sleep(80);
    const seedArt=allArts.find(a=>String(a.id)==='1')||artA;
    await APP.openReader(seedArt.id);await sleep(200);
    q('[data-act="reader-more"]').click();await sleep(150);
    q('#sheet [data-act="open-export"]').click();await sleep(150);
    q('[data-act="do-export"]').click();await sleep(220);
    ok('single article export includes annotations', !!savedAnno && savedAnno.name.endsWith('.md') && savedAnno.text.includes('## 标注') && savedAnno.text.includes('收藏带来的安心感'));
    q('[data-act="dialog-no"]').click();await sleep(80);
    APP.closeReader();await APP.renderView();await sleep(80);
    delete window.ReadKeepNative;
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
