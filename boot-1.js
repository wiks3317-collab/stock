/* 主題/風格 FOUC 防閃：CSS 套用前先讀 localStorage 設定 data-theme + data-style（與下方 applyTheme/applyStyle 共用 key） */
try{var _t=localStorage.getItem('tools-theme')||localStorage.getItem('stock-theme')||localStorage.getItem('diff-theme');
if(_t&&_t!=='system'&&['light','dark','sepia','forest','ocean','dracula'].includes(_t))document.documentElement.dataset.theme=_t;
var _s=localStorage.getItem('stock-style');
document.documentElement.dataset.style=['cute','tech','literary','industrial','minimal','retro'].includes(_s)?_s:'minimal'}catch(e){document.documentElement.dataset.style='minimal'}
