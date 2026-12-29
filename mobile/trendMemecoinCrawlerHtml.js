// Dedicated visual shell for the Trend-to-Memecoin crawler.
// Keep this HTML in sync with web/trend-to-memecoin-crawler.html.
const TREND_MEMECOIN_CRAWLER_HTML = String.raw`<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<meta name="theme-color" content="#05030b"><title>HUNTX Trend-to-Memecoin Crawler</title>
<style>
:root{color-scheme:dark;--violet:#9d5cff;--cyan:#7dd3fc;--pink:#ff70c8;--muted:#968dbd}
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#05030b;color:#f6f3ff;font-family:Inter,system-ui,Arial,sans-serif}
body{position:relative;background:radial-gradient(ellipse at 50% 48%,#1b1036 0,#090612 48%,#030208 100%)}
#stars{position:absolute;inset:0;width:100%;height:100%;opacity:.65}
.shell{position:absolute;inset:0;padding:18px 16px 14px;display:flex;flex-direction:column;gap:12px}
.top{display:flex;justify-content:space-between;align-items:center;gap:8px}.brand{font-size:11px;letter-spacing:3px;font-weight:900;color:#e9ddff}.brand b{color:var(--cyan)}
.tag{font-size:9px;letter-spacing:1.6px;color:var(--cyan);border:1px solid #345078;border-radius:99px;padding:6px 9px;background:#091426}
.stage{position:relative;flex:1;min-height:0;display:flex;align-items:center;justify-content:center}
.orbit{position:absolute;width:min(70vw,290px);aspect-ratio:1;border:1px solid #482d72;border-radius:50%;box-shadow:0 0 40px #6b21a833,inset 0 0 30px #6b21a822;animation:spin 24s linear infinite}
.orbit:before,.orbit:after{content:"";position:absolute;inset:12%;border:1px dashed #2e6b8b;border-radius:50%}.orbit:after{inset:27%;border-color:#8b3d9b;animation:spin 18s linear infinite reverse}
.core{position:relative;width:92px;height:92px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#d7f5ff 0,#7dd3fc 8%,#8b5cf6 34%,#241044 68%,#05030b 100%);box-shadow:0 0 24px #7dd3fcaa,0 0 70px #9d5cff77;animation:pulse 3s ease-in-out infinite}
.core:before,.core:after{content:"";position:absolute;inset:-14px;border:1px solid #7dd3fc66;border-radius:50%;transform:scaleX(1.5) rotate(28deg)}.core:after{transform:scaleX(1.5) rotate(-28deg);border-color:#ff70c866}
.node{position:absolute;width:8px;height:8px;border-radius:50%;background:var(--cyan);box-shadow:0 0 12px var(--cyan);animation:pulse 2s infinite}
.n1{top:18%;left:24%}.n2{top:22%;right:18%;background:var(--pink)}.n3{bottom:20%;left:17%}.n4{bottom:18%;right:23%;background:var(--pink)}
.scanline{position:absolute;left:0;right:0;height:1px;background:linear-gradient(90deg,transparent,#7dd3fc,transparent);box-shadow:0 0 14px #7dd3fc;top:0;animation:scan 4s linear infinite;opacity:.8}
.caption{position:absolute;bottom:7px;text-align:center;font-size:9px;letter-spacing:2px;color:#b9a8e8}
.bottom{display:flex;flex-direction:column;gap:7px}.status{font-size:10px;letter-spacing:1.2px;color:var(--cyan);font-weight:800}.query{font-size:18px;font-weight:900;letter-spacing:.4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.sub{font-size:10px;color:var(--muted);line-height:1.45}
.pips{display:flex;gap:5px}.pip{width:5px;height:5px;border-radius:50%;background:#4c3974}.pip.on{background:var(--cyan);box-shadow:0 0 9px var(--cyan)}
@keyframes spin{to{transform:rotate(360deg)}}@keyframes pulse{50%{transform:scale(1.08);opacity:.75}}@keyframes scan{to{top:100%}}
</style></head>
<body><canvas id="stars"></canvas>
<div class="shell">
 <div class="top"><div class="brand">HUNTX <b>AI</b> · TREND LAB</div><div class="tag">INDEPENDENT CRAWLER</div></div>
 <div class="stage"><div class="orbit"></div><div class="core"></div><i class="node n1"></i><i class="node n2"></i><i class="node n3"></i><i class="node n4"></i><div class="scanline"></div><div class="caption">PUBLIC WEB SIGNAL TRACE · EVIDENCE FIRST</div></div>
 <div class="bottom"><div class="status" id="status">TREND CRAWLER · STANDBY</div><div class="query" id="query">Awaiting a subject to investigate</div><div class="sub" id="detail">Search an animal, meme, character, phrase, event, object or any emerging internet subject.</div><div class="pips"><i class="pip on"></i><i class="pip"></i><i class="pip"></i><i class="pip"></i><i class="pip"></i></div></div>
</div>
<script>
(function(){
 const canvas=document.getElementById('stars'),ctx=canvas.getContext('2d');let w=0,h=0,stars=[];
 function resize(){w=canvas.width=innerWidth*devicePixelRatio;h=canvas.height=innerHeight*devicePixelRatio;stars=Array.from({length:55},()=>({x:Math.random()*w,y:Math.random()*h,r:Math.random()*1.4+.3,a:Math.random()*.55+.1}));}
 function draw(){ctx.clearRect(0,0,w,h);for(const p of stars){ctx.globalAlpha=p.a;ctx.fillStyle='#c7b8ff';ctx.beginPath();ctx.arc(p.x,p.y,p.r*devicePixelRatio,0,Math.PI*2);ctx.fill()}requestAnimationFrame(draw)}
 addEventListener('resize',resize);resize();draw();
 window.huntxTrendCrawlerSet=function(query,status,report){
  const q=document.getElementById('query'),s=document.getElementById('status'),d=document.getElementById('detail');
  q.textContent=query||'Awaiting a subject to investigate';s.textContent=status||'TREND CRAWLER · STANDBY';
  if(!report){d.textContent='Search an animal, meme, character, phrase, event, object or any emerging internet subject.';return}
  const count=(report.evidence||[]).length,src=(report.sources||[]).length;
  d.textContent=count+' evidence records · '+src+' independent source families · '+(report.momentum||'Momentum unverified')+'. Background and coin concepts are displayed in the app.';
 };
})();
</script></body></html>`;
export default TREND_MEMECOIN_CRAWLER_HTML;
