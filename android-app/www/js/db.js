/* ReadKeep 数据层 —— 本地权威（ADR-0004）
   适配层设计：优先走 @capacitor-community/sqlite（Android 原生 SQLite + FTS5）；
   不可用时降级浏览器 localStorage 实现（桌面调试 / 预览），接口保持一致。
   说明：SQLite 插件 API 存在版本差异，此处运行时可探测；依赖装好后按
   node_modules 实际导出校准（避免凭空假设 API 签名）。 */
(function(root){
'use strict';

const DB_NAME='readkeep.db';
const DB_VERSION=1;

/* 演示正文（开发种子数据；正式版去除 seed 逻辑） */
const DEMO_BODY_1=[
  '我们每天划过的信息比过去任何一代人都多，但真正记住的却更少。信息流把世界摊开在指尖，代价是让每一段文字都只配得上零点几秒的注视。你以为自己在阅读，其实只是在筛选——筛掉绝大多数，留下极少数，然后再也找不到它们。',
  '于是我们开始收藏。稍后读、书签、剪藏，指尖一点，文章就进了某个永远不会被打开的文件夹。收藏带来的安心感，几乎等同于阅读本身。心理学称之为「认知卸载」：把记忆的任务交给工具，大脑便提前宣布任务完成。',
  '注意力是这个时代最昂贵的货币。一篇长文要求你连续投入二十分钟，而算法训练出的习惯是每四十秒切换一次。这不是意志力的失败，是环境设计的胜利。想重新读进去，唯一的办法是主动改造环境——把文章从信息流里抽出来，放进一个没有推荐、没有红点、没有下一条的地方。',
  '重读被严重低估了。第一遍你要对抗分心，第二遍才开始看见结构，第三遍才轮到那些藏在句子背面的意思。经典的阅读方法从来不是「读完」，而是「反复经过」。同一段话在不同人生阶段读，会得到完全不同的答案。',
  '标注是把别人的话变成自己的思考。高亮一个句子，写下一句反驳，看似只是几秒钟的动作，却迫使大脑从被动接收切换到主动判断。真正留下痕迹的从来不是读过的文章，而是那些被你划过、写过、反驳过的段落。',
  '离线不只是技术选项，是一种主权声明。网页会消失，链接会失效，平台会关停。把正文连同图片抓到本地，意味着这篇文章从此属于你——原链404了，它依然能打开；飞机上没信号，它依然能读。你的书柜不该租借自别人的服务器。',
  '排版不是装饰，是阅读的隐形骨架。行距太紧，眼睛每行都要重新定位；字号太小，大脑把力气花在辨认字形而不是理解内容。合适的行距、字距与页边距，能把阅读速度提升两成，而你可能完全意识不到它做了什么。',
  '墨水屏给了一个反向启示：去掉灰阶，去掉动画，去掉一切「顺滑」的过渡，阅读反而更快。闪烁的翻页提醒你正在移动，而不是在无限滚动里滑向未知。限制不是缺陷，它把注意力还给了文字本身。',
  '所以你需要一座自己的书柜。它不必很大，但必须安静；不必聪明到替你总结，但必须可靠到不丢东西。把好文章收进去，按自己的方式标注，隔几年再翻出来。工具的价值，最终要用「多少文字真正留在了你身上」来衡量。',
  '我们无法退还已经被切碎的时间，但可以从下一篇长文开始，给它二十分钟不被打断的注视。慢不是效率低，慢是让输入有机会变成理解。当一切都催你更快，愿意慢下来，本身就是一种清醒。'
];
const DEMO_BODY_2=[
  '推荐系统把上百个选择压缩成一个「猜你喜欢」，代价是练习选择的肌肉被永久切除。我们不是在阅读，而是在跟算法对表：它递来下一块，我们就咽下下一块。',
  '选择权被拿走的那一刻你不会察觉，因为它裹着「效率」的外衣。真正的问题不是信息过载，而是信息路径的坍缩——所有路径都指向算法预设的出口。',
  '本地书柜之所以珍贵，是因为它把你从「被喂」重新变回「自己找」。离线不是限制，是夺回浏览的主动。'
];
const bodyHtml=paras=>'<h2>正文</h2>'+paras.map(p=>'<p>'+p+'</p>').join('');

const DDL = [
  `CREATE TABLE IF NOT EXISTS articles(
     id INTEGER PRIMARY KEY AUTOINCREMENT,
     url TEXT, title TEXT NOT NULL, author TEXT, site TEXT,
     domain TEXT, abs TEXT, content_html TEXT, words INTEGER DEFAULT 0,
     mins INTEGER DEFAULT 0, imgs INTEGER DEFAULT 0,
     status TEXT DEFAULT 'inbox' CHECK(status IN ('inbox','later','read')),
     created_at TEXT, read_at TEXT
   )`,
  `CREATE TABLE IF NOT EXISTS annotations(
     id INTEGER PRIMARY KEY AUTOINCREMENT,
     article_id INTEGER NOT NULL, type TEXT CHECK(type IN ('highlight','note','summary')),
     color TEXT, quote TEXT, prefix TEXT, suffix TEXT, para_index INTEGER,
     note TEXT, ts TEXT,
     FOREIGN KEY(article_id) REFERENCES articles(id) ON DELETE CASCADE
   )`,
  `CREATE TABLE IF NOT EXISTS tags(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE)`,
  `CREATE TABLE IF NOT EXISTS article_tags(
     article_id INTEGER NOT NULL, tag_id INTEGER NOT NULL,
     PRIMARY KEY(article_id, tag_id),
     FOREIGN KEY(article_id) REFERENCES articles(id) ON DELETE CASCADE,
     FOREIGN KEY(tag_id) REFERENCES tags(id) ON DELETE CASCADE
   )`,
  `CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)`
];

/* FTS5：Android 部分环境的系统 SQLite 不带 fts5 模块，P0 搜索先用标准 LIKE
   （本地数百篇量级足够快）；FTS5 全文索引列为 P1 优化。 */

/* ---------------- 存储后端抽象（三态） ---------------- */
/* sqlite:    Capacitor SQLite 原生（真机）
   memory:    localStorage 降级（桌面调试）
   pending:   插件未就绪时的占位实现（静默失败，等待重试） */

function lsGet(k){try{return JSON.parse(root.localStorage.getItem('rk_'+k))}catch(e){return null}}
function lsSet(k,v){root.localStorage.setItem('rk_'+k,JSON.stringify(v))}

function makeMemoryBackend(){
  let articles=lsGet('articles')||[];
  let annotations=lsGet('annotations')||[];
  let tags=lsGet('tags')||['科技','生活','设计','工具','思考'];
  function save(){lsSet('articles',articles);lsSet('annotations',annotations);lsSet('tags',tags)}

  /* 与 SQLite 同一套列名，插值需转义 */
  const esc=s=>String(s==null?'':s).replace(/[\0\x08\x09\x1a\n\r"'\\%_]/g,c=>' ');

  return {
    mode:'memory',
    async init(){
      if(lsGet('seeded'))return;
      const demo=[
        {id:1,url:'https://sspai.com/post/89566',title:'我们为什么需要慢下来',author:'林一二',site:'少数派',domain:'sspai.com',abs:'把文章从信息流里抽出来，放进一个没有推荐、没有红点的地方。',words:3240,mins:8,imgs:12,status:'inbox',created_at:new Date().toISOString(),content_html:bodyHtml(DEMO_BODY_1)},
        {id:2,url:'https://ifanr.com/1586014',title:'当算法开始替你决定读什么',author:'周虚拟',site:'爱范儿',domain:'ifanr.com',abs:'推荐系统解决了信息过载，也顺手拿走了选择权。',words:5120,mins:12,imgs:24,status:'inbox',created_at:new Date().toISOString(),content_html:bodyHtml(DEMO_BODY_2)}
      ];
      articles=demo;
      annotations=[
        {id:1,article_id:1,type:'highlight',color:'yellow',quote:'收藏带来的安心感，几乎等同于阅读本身。',prefix:'',suffix:'',para_index:1,note:'',ts:new Date().toISOString()},
        {id:2,article_id:1,type:'note',color:'green',quote:'重读被严重低估了。',prefix:'',suffix:'',para_index:3,note:'一遍抗分心，二遍看结构，三遍读背后。',ts:new Date().toISOString()},
        {id:3,article_id:2,type:'summary',color:'',quote:'',prefix:'',suffix:'',para_index:-1,note:'推荐系统解决了信息过载，也顺手拿走了选择权。',ts:new Date().toISOString()}
      ];
      save();lsSet('seeded',1);
    },
    async articles(list){
      if(list==null)list=articles.slice();
      return list;
    },
    /* id 统一按字符串比较，兼容 UI 传入的 string id（data-id）与 number id（返回的 lastId） */
    async annotationsByArticle(id){return annotations.filter(a=>String(a.article_id)===String(id))},
    async addAnnotation(a){a.id=a.id||(Date.now()%1e9);annotations.unshift(a);save();
      return a.id},
    async updateAnnotation(a){const i=annotations.findIndex(x=>String(x.id)===String(a.id));if(i>=0){annotations[i]=a;save()}},
    async deleteAnnotation(id){annotations=annotations.filter(x=>String(x.id)!==String(id));save()},
    async setStatus(id,status){const a=articles.find(x=>String(x.id)===String(id));if(a){a.status=status;if(status==='read')a.read_at=new Date().toISOString();save()}},
    async tags(){return tags.slice()},
    async upsertTag(n){if(!tags.includes(n)){tags.push(n);save()}},
    async tagArticle(articleId,names){
      const a=articles.find(x=>String(x.id)===String(articleId));if(!a)return;
      a.tags=a.tags||[];
      (names||[]).forEach(raw=>{
        const n=String(raw||'').trim();if(!n)return;
        if(!tags.includes(n))tags.push(n);
        if(!a.tags.includes(n))a.tags.push(n);
      });
      save();
    },
    async deleteArticle(id){articles=articles.filter(x=>String(x.id)!==String(id));annotations=annotations.filter(x=>String(x.article_id)!==String(id));save()},
    async addArticle(a){a.id=a.id||Math.max(0,...articles.map(x=>x.id))+1;articles.unshift(a);save();return a.id},
    async search(q){
      q=esc(q).toLowerCase();if(!q)return[];
      return articles.filter(a=>(a.title+' '+a.abs).toLowerCase().includes(q));
    },
    async stats(){
      let imgs=0;articles.forEach(a=>imgs+=a.imgs||0);
      return {articles:articles.length,imgs,mb:(articles.length*0.4).toFixed(1)};
    }
  };
}

/* 预检：SQLite 插件就绪与否。真机优先级最高，各平台统一走同一接口。 */
async function detectPlugin(){
  try{
    const cap=root.Capacitor;
    if(!cap||!cap.Plugins)return null;
    const sqlite=cap.Plugins.SQLite||cap.Plugins['CapacitorSQLite'];
    if(!sqlite)return null;
    return sqlite;
  }catch(e){return null}
}

/* 数据库实例（延迟初始化替换） */
let backend=null;
let ready=false;

const API={
  state:()=>backend?backend.mode:'pending',
  async init(){
    const plugin=await detectPlugin();
    if(plugin){
      /* 真机原生调用可能因 bridge 未就绪 / API 差异抛异常，也可能永久挂起。
         两种都必须兜底：异常用 catch，挂起用超时竞速，否则 boot 卡死白屏。 */
      try{
        const native=makeNativeBackend(plugin);
        await Promise.race([
          native.init(),
          new Promise((_,rej)=>setTimeout(()=>rej(new Error('sqlite init timeout')),2500))
        ]);
        backend=native;
        ready=true;
        return backend.mode;
      }catch(e){
        console.warn('[ReadKeep] SQLite 原生初始化失败，降级 memory:',e&&e.message||e);
        root.__RK_SQLITE_ERR__=String(e&&e.message||e);
      }
    }
    backend=makeMemoryBackend();
    await backend.init();
    ready=true;
    return backend.mode;
  },
  isReady(){return ready},
  /* 转发到当前后端 */
  async articles(list){if(!ready)return[];return backend.articles(list)},
  async annotationsByArticle(id){if(!ready)return[];return backend.annotationsByArticle(id)},
  async addAnnotation(a){if(!ready)return null;return backend.addAnnotation(a)},
  async updateAnnotation(a){if(!ready)return;return backend.updateAnnotation(a)},
  async deleteAnnotation(id){if(!ready)return;return backend.deleteAnnotation(id)},
  async setStatus(id,status){if(!ready)return;return backend.setStatus(id,status)},
  async tags(){if(!ready)return[];return backend.tags()},
  async upsertTag(n){if(!ready)return;return backend.upsertTag(n)},
  async tagArticle(id,names){if(!ready)return;return backend.tagArticle(id,names)},
  async deleteArticle(id){if(!ready)return;return backend.deleteArticle(id)},
  async addArticle(a){if(!ready)return null;return backend.addArticle(a)},
  async search(q){if(!ready)return[];return backend.search(q)},
  async stats(){if(!ready)return{articles:0,imgs:0,mb:'0'};return backend.stats()}
};

/* SQLite 原生后端（经 7.0.3 definitions.d.ts 校准的真实 API）：
   CapacitorSQLite.createConnection(database,encrypted,mode,version,readonly) → SQLiteDBConnection
   conn.open() / conn.execute(sql) / conn.query(sql,values) → {values:[row,...]}
   conn.run(sql,values) → {changes:{changes,lastId}} / conn.executeSet(set) / conn.close() */
function makeNativeBackend(plugin){
  let db=null;
  const rows2arr=res=>((res&&res.values)||[]);
  const esc=s=>String(s==null?'':s);
  const row2a=r=>({
    id:r.id||r.article_id||r.rowid,
    url:r.url||'',title:esc(r.title),author:esc(r.author||''),site:esc(r.site||''),
    domain:esc(r.domain||''),abs:esc(r.abs||''),words:r.words||0,mins:r.mins||0,imgs:r.imgs||0,
    status:r.status||'inbox',created_at:r.created_at||'',
    content_html:r.content_html||''
  });
  return{
    mode:'sqlite',
    async init(){
      const isOpen=await plugin.isConnection(DB_NAME,false);
      if(isOpen&&isOpen.result)db=await plugin.retrieveConnection(DB_NAME,false);
      else db=await plugin.createConnection(DB_NAME,false,'no-encryption',DB_VERSION,false);
      const openRes=await db.open();
      if(!openRes||!openRes.result){throw new Error('sqlite open failed')}
      const stmts=DB._DDL.base.map(s=>s.replace(/\s+/g,' ').trim());
      for(const s of stmts){try{await db.execute(s)}catch(e){}}
      /* 首次种子数据（可选，正式版去除） */
      const cnt=rows2arr(await db.query('SELECT COUNT(*) AS c FROM articles'));
      if(!cnt[0]||!cnt[0].c){
        const now=new Date().toISOString();
        await db.run('INSERT INTO articles(url,title,author,site,domain,abs,words,mins,imgs,status,created_at,content_html) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
          ['https://sspai.com/post/89566','我们为什么需要慢下来','林一二','少数派','sspai.com','把文章从信息流里抽出来，放进一个没有推荐、没有红点的地方。',3240,8,12,'inbox',now,bodyHtml(DEMO_BODY_1)]);
      }
    },
    async articles(list){
      const arts=rows2arr(await db.query('SELECT * FROM articles ORDER BY created_at DESC')).map(row2a);
      if(list!=null)return arts;
      for(const a of arts){
        a.tags=rows2arr(await db.query(
          'SELECT t.name FROM article_tags at JOIN tags t ON at.tag_id=t.id WHERE at.article_id=?',[a.id])).map(r=>r.name);
      }
      return arts;
    },
    async annotationsByArticle(id){
      return rows2arr(await db.query(
        "SELECT * FROM annotations WHERE article_id=? ORDER BY type='summary', id DESC",[id])).map(r=>({
        id:r.id,article_id:r.article_id,type:r.type,color:r.color||'',quote:esc(r.quote||''),
        prefix:esc(r.prefix||''),suffix:esc(r.suffix||''),para_index:r.para_index==null?-1:r.para_index,
        note:esc(r.note||''),ts:r.ts||''}));
    },
    async addAnnotation(a){
      const r=await db.run(
        'INSERT INTO annotations(article_id,type,color,quote,prefix,suffix,para_index,note,ts) VALUES(?,?,?,?,?,?,?,?,?)',
        [a.article_id,a.type,a.color||'',a.quote||'',a.prefix||'',a.suffix||'',a.para_index==null?-1:a.para_index,a.note||'',a.ts||new Date().toISOString()]);
      return r.changes&&r.changes.lastId;
    },
    async updateAnnotation(a){
      await db.run('UPDATE annotations SET note=?,color=?,quote=?,para_index=? WHERE id=?',
        [a.note||'',a.color||'',a.quote||'',a.para_index==null?-1:a.para_index,a.id]);
    },
    async deleteAnnotation(id){await db.run('DELETE FROM annotations WHERE id=?',[id])},
    async setStatus(id,status){
      await db.run('UPDATE articles SET status=?, read_at=CASE WHEN ?="read" THEN ? ELSE read_at END WHERE id=?',
        [status,status,new Date().toISOString(),id]);
    },
    async tags(){return rows2arr(await db.query('SELECT name FROM tags ORDER BY name')).map(r=>r.name)},
    async upsertTag(n){await db.run('INSERT OR IGNORE INTO tags(name) VALUES(?)',[n])},
    async tagArticle(articleId,names){
      for(const raw of (names||[])){
        const name=String(raw||'').trim();if(!name)continue;
        await db.run('INSERT OR IGNORE INTO tags(name) VALUES(?)',[name]);
        const row=rows2arr(await db.query('SELECT id FROM tags WHERE name=?',[name]))[0];
        if(row)await db.run('INSERT OR IGNORE INTO article_tags(article_id,tag_id) VALUES(?,?)',[articleId,row.id]);
      }
    },
    async deleteArticle(id){await db.run('DELETE FROM articles WHERE id=?',[id])},
    async addArticle(a){
      const r=await db.run(
        'INSERT INTO articles(url,title,author,site,domain,abs,words,mins,imgs,status,created_at,content_html) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
        [a.url||'',a.title,a.author||'',a.site||'',a.domain||'',a.abs||'',a.words||0,a.mins||0,a.imgs||0,
         a.status||'inbox',a.created_at||new Date().toISOString(),a.content_html||'']);
      return r.changes&&r.changes.lastId;
    },
    async search(q){
      q=String(q||'').trim();if(!q)return[];
      const like=()=>`SELECT DISTINCT a.* FROM articles a WHERE a.title LIKE ? OR a.abs LIKE ? ORDER BY a.created_at DESC`;
      const r=rows2arr(await db.query(like(),['%'+q+'%','%'+q+'%'])).map(row2a);
      for(const a of r)a.tags=[];
      return r;
    },
    async stats(){
      const c=rows2arr(await db.query('SELECT COUNT(*) AS c FROM articles'))[0]||{c:0};
      const im=rows2arr(await db.query('SELECT COALESCE(SUM(imgs),0) AS s FROM articles'))[0]||{s:0};
      return{articles:c.c||0,imgs:im.s||0,mb:(c.c*0.4).toFixed(1)};
    }
  };
}

/* 导出 */
root.DB=API;
root.DB._DDL={base:DDL};
root.DB._fallback=makeMemoryBackend;   // 测试用
})(window);