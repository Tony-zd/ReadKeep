/* ReadKeep 解析适配层
   契约：parseURL(url) → Promise<{ok:true, article:{title,author,site,domain,abs,words,mins,imgs,content_html}} | {ok:false, error:'blocked'|'network'|'unsupported', url}>
   SERVICE_MODE:
     - mock  / local   → 内置样例数据（开发期，甲骨文未到位）
     - remote          → POST {service}/api/parse（甲骨文到位后启用，地址存设置） */
(function(){
'use strict';

const SAMPLE=[
  {
    urlPat:/sspai\.com/i,
    title:'我们为什么需要慢下来',author:'林一二',site:'少数派',domain:'sspai.com',
    abs:'把文章从信息流里抽出来，放进一个没有推荐、没有红点的地方。',
    words:3240,mins:8,imgs:12,
    content:[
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
    ],
    headings:['信息流的悖论','收集不等于阅读','注意力的价格','标注即思考','建一座自己的书柜']
  },
  {
    urlPat:/36kr\.com|36kr\//i,
    blocked:true
  },
  {
    urlPat:/./,
    title:'当算法开始替你决定读什么',author:'周虚拟',site:'爱范儿',domain:'ifanr.com',
    abs:'推荐系统解决了信息过载，也顺手拿走了选择权。',
    words:5120,mins:12,imgs:24,
    content:[
      '推荐系统把上百个选择压缩成一个「猜你喜欢」，代价是练习选择的肌肉被永久切除。我们不是在阅读，而是在跟算法对表：它递来下一块，我们就咽下下一块。',
      '选择权被拿走的那一刻你不会察觉，因为它裹着「效率」的外衣。真正的问题不是信息过载，而是信息路径的坍缩——所有路径都指向算法预设的出口。',
      '本地书柜之所以珍贵，是因为它把你从「被喂」重新变回「自己找」。离线不是限制，是夺回浏览的主动。'
    ],
    headings:['推荐系统的悖论','路径坍缩','书柜即主权']
  }
];

async function mockParse(url){
  for(const s of SAMPLE){
    if(s.urlPat.test(url)){
      if(s.blocked)return{ok:false,error:'blocked',url,html:''};
      const contentHtml='<h2>'+s.headings.map(h=>h).join('</h2><p></p><h2>')+'</h2>'+
        s.content.map(p=>'<p>'+p+'</p>').join('');
      return{ok:true,article:{title:s.title,author:s.author,site:s.site,domain:s.domain,
        abs:s.abs,words:s.words,mins:s.mins,imgs:s.imgs,content_html:contentHtml,url}};
    }
  }
  return{ok:false,error:'unsupported',url,html:''};
}

async function remoteParse(url,service){
  const res=await fetch(service.replace(/\/$/,'')+'/api/parse',{
    method:'POST',headers:authHeaders({'Content-Type':'application/json'}),
    body:JSON.stringify({url})
  });
  if(res.status===401)throw new Error('未授权（token 不正确）');
  if(!res.ok)throw new Error('HTTP '+res.status);
  const data=await res.json();
  if(!data.ok||!data.article)return{ok:false,error:'blocked',url};
  return{ok:true,article:data.article};
}

/* 服务地址默认走 HTTPS；旧版内嵌的 HTTP 地址在读取时自动迁移 */
const DEFAULT_SERVICE='https://161.33.136.63.sslip.io';
const LEGACY_SERVICE='http://161.33.136.63:3000';

function serviceUrl(){
  let url=(localStorage.getItem('rk_service_url')||DEFAULT_SERVICE).trim().replace(/\/+$/,'');
  if(url===LEGACY_SERVICE){
    url=DEFAULT_SERVICE;
    try{localStorage.setItem('rk_service_url',url)}catch(e){/* 隐私模式等场景下仅本次生效 */}
  }
  return url;
}
function serviceToken(){
  return (localStorage.getItem('rk_service_token')||'').trim();
}
function authHeaders(extra){
  const h=Object.assign({},extra||{});
  const token=serviceToken();
  if(token)h['Authorization']='Bearer '+token;
  return h;
}

/* 拉取 agent 待收队列（parsed 未投递） */
async function syncInbox(){
  const service=serviceUrl();
  const res=await fetch(service+'/api/inbox',{headers:authHeaders()});
  if(res.status===401)throw new Error('未授权（token 不正确）');
  if(!res.ok)throw new Error('HTTP '+res.status);
  const data=await res.json();
  if(!data.ok)throw new Error(data.message||data.error||'同步失败');
  return data.items||[];
}
/* 落库成功后 ACK，服务端标记 delivered */
async function ackInbox(ids){
  if(!ids||!ids.length)return 0;
  const service=serviceUrl();
  const res=await fetch(service+'/api/inbox/ack',{
    method:'POST',headers:authHeaders({'Content-Type':'application/json'}),
    body:JSON.stringify({ids})
  });
  if(!res.ok)throw new Error('HTTP '+res.status);
  const data=await res.json();
  return data.acked||0;
}

async function parse(url){
  const mode=(localStorage.getItem('rk_service_mode')||'remote');
  const service=serviceUrl();
  if(mode==='remote'&&service){
    try{return await remoteParse(url,service)}catch(e){
      return{ok:false,error:'network',url,message:String(e&&e.message||e)}
    }
  }
  await new Promise(r=>setTimeout(r,600));
  return mockParse(url);
}

window.ParseClient={
  serviceUrl,
  serviceToken,
  authHeaders,
  /* 微信图片走服务端代理，绕开 Referer 防盗链；已代理的地址原样返回 */
  imageProxy(url){
    return serviceUrl()+'/api/image?url='+encodeURIComponent(url);
  },
  parse,
  syncInbox,
  ackInbox
};
})();