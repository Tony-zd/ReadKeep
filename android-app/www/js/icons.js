/* ReadKeep 图标库 —— 内联 SVG，统一线性族 stroke 1.7
   注入方式：把带 data-i 的 .i 元素填充为 <svg> */
const ICONS = {
  back:'<svg viewBox="0 0 24 24"><path d="M15 18l-6-6 6-6"/></svg>',
  toc:'<svg viewBox="0 0 24 24"><path d="M4 6h16M4 12h16M4 18h10"/></svg>',
  type:'<svg viewBox="0 0 24 24"><path d="M4 20h7M4 20V6h9M13 20V6h7M13 13h7"/></svg>',
  notes:'<svg viewBox="0 0 24 24"><path d="M4 4h16v16l-8-4-8 4z"/></svg>',
  eye:'<svg viewBox="0 0 24 24"><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6z"/><circle cx="12" cy="12" r="2.5"/></svg>',
  more:'<svg viewBox="0 0 24 24"><circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/></svg>',
  search:'<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>',
  plus:'<svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>',
  shelf:'<svg viewBox="0 0 24 24"><path d="M4 5h6v14H4zM14 5h6v14h-6z"/></svg>',
  gear:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/></svg>',
  close:'<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  tag:'<svg viewBox="0 0 24 24"><path d="M20 12l-8 8H4V4h8z"/><circle cx="8" cy="8" r="1"/></svg>',
  clock:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
  link:'<svg viewBox="0 0 24 24"><path d="M10 13a5 5 0 007 0l2-2a5 5 0 00-7-7l-1 1"/><path d="M14 11a5 5 0 00-7 0l-2 2a5 5 0 007 7l1-1"/></svg>',
  clip:'<svg viewBox="0 0 24 24"><path d="M9 4h6v3H9zM7 7h10v13H7z"/><path d="M10 11h4M10 15h4"/></svg>',
  import:'<svg viewBox="0 0 24 24"><path d="M12 3v12M8 11l4 4 4-4M4 19h16"/></svg>',
  alert:'<svg viewBox="0 0 24 24"><path d="M12 3L2 20h20z"/><path d="M12 9v5M12 17h.01"/></svg>',
  refresh:'<svg viewBox="0 0 24 24"><path d="M20 6v5h-5M4 18v-5h5"/><path d="M6 9a7 7 0 0112-3l2 5M18 15a7 7 0 01-12 3l-2-5"/></svg>',
  check:'<svg viewBox="0 0 24 24"><path d="M4 12l5 5L20 6"/></svg>',
  trash:'<svg viewBox="0 0 24 24"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/></svg>',
  edit:'<svg viewBox="0 0 24 24"><path d="M4 20h4L20 8l-4-4L4 16z"/></svg>',
  download:'<svg viewBox="0 0 24 24"><path d="M12 3v9M8 9l4 4 4-4M4 19h16"/></svg>',
  info:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></svg>',
  text:'<svg viewBox="0 0 24 24"><path d="M4 6h16M4 12h16M4 18h11"/></svg>',
  book:'<svg viewBox="0 0 24 24"><path d="M4 4h7a3 3 0 013 3v13a3 3 0 00-3-3H4zM20 4h-3a3 3 0 00-3 3v13a3 3 0 013-3h3z"/></svg>',
  empty:'<svg viewBox="0 0 24 24"><path d="M4 7h16v13H4zM4 7l2-3h12l2 3"/><path d="M9 11h6"/></svg>',
  copy:'<svg viewBox="0 0 24 24"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/></svg>',
  share:'<svg viewBox="0 0 24 24"><circle cx="6" cy="12" r="2.6"/><circle cx="17" cy="5.5" r="2.6"/><circle cx="17" cy="18.5" r="2.6"/><path d="M8.4 10.7l6.3-3.9M8.4 13.3l6.3 3.9"/></svg>',
  chev:'<svg viewBox="0 0 24 24"><path d="M9 6l6 6-6 6"/></svg>'
};
function injectIcons(root){
  (root||document).querySelectorAll('.i[data-i]').forEach(el=>{
    if(el.dataset.painted)return;
    el.innerHTML=ICONS[el.dataset.i]||'';
    delete el.dataset.painted;
  });
}
window.ICONS=ICONS;window.injectIcons=injectIcons;