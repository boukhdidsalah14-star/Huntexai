// Animated Spider AI presence (face or orb). The app sets the state; nothing here talks to a network.
const AVATAR_HTML = `<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<style>html,body{margin:0;height:100%;background:#05030b;overflow:hidden}canvas{display:block;width:100%;height:100%}</style></head><body><canvas id="c"></canvas><script>
var cv=document.getElementById('c'),g=cv.getContext('2d'),W,H,U;
var st={avatar:'face',a:'#22d3ee',b:'#8b5cf6',mode:'idle'};
window.huntxAvatar=function(n){for(var k in n)st[k]=n[k];if(n.beat)pulse=.45;if(still)draw(0)};
var still=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
function size(){var d=Math.min(2,devicePixelRatio||1);W=innerWidth;H=innerHeight;cv.width=W*d;cv.height=H*d;g.setTransform(d,0,0,d,0,0);U=Math.min(W,H)/240}
var pts=[];for(var i=0;i<150;i++){var y=1-(i+.5)/75,r=Math.sqrt(1-y*y),p=i*2.39996;pts.push([Math.cos(p)*r,y,Math.sin(p)*r])}
var level=0;
function line(a,w,c,al){g.globalAlpha=al;g.strokeStyle=c;g.lineWidth=w*U;g.beginPath();g.moveTo(a[0][0],a[0][1]);for(var i=1;i<a.length;i++)g.lineTo(a[i][0],a[i][1]);g.stroke();g.globalAlpha=1}
function ring(cx,cy,r,t,amp,c,al,n){var a=[];for(var i=0;i<=90;i++){var q=i/90*6.2832,w=r+Math.sin(q*n+t)*amp+Math.sin(q*(n+3)-t*1.7)*amp*.5;a.push([cx+Math.cos(q)*w,cy+Math.sin(q)*w])}line(a,1.4,c,al)}
function orb(cx,cy,t,spin){
 var R=(62+level*10)*U,c=Math.cos(spin),s=Math.sin(spin),tilt=.38,ct=Math.cos(tilt),stl=Math.sin(tilt);
 var core=g.createRadialGradient(cx,cy,2,cx,cy,R);core.addColorStop(0,'#ffffff');core.addColorStop(.12,st.a);core.addColorStop(.55,st.b+'66');core.addColorStop(1,'rgba(0,0,0,0)');g.fillStyle=core;g.beginPath();g.arc(cx,cy,R,0,7);g.fill();
 for(var i=0;i<pts.length;i++){var p=pts[i],x=p[0]*c-p[2]*s,z=p[0]*s+p[2]*c,y=p[1]*ct-z*stl;z=p[1]*stl+z*ct;var k=1+level*.16*Math.sin(t*6+i);g.globalAlpha=.25+.75*(z+1)/2;g.fillStyle=i%3?st.a:st.b;g.beginPath();g.arc(cx+x*R*k,cy+y*R*k,(1+1.3*(z+1)/2)*U,0,7);g.fill()}
 g.globalAlpha=1;
}
var mouth=0,gaze={x:0,y:0,nx:0,ny:0,next:0},blinkAt=2,pulse=0;
function path(pts){g.beginPath();g.moveTo(pts[0][0],pts[0][1]);for(var i=1;i<pts.length;i+=2)g.quadraticCurveTo(pts[i][0],pts[i][1],pts[i+1][0],pts[i+1][1]);g.closePath()}
function face(cx,cy,t){
 var m=st.mode;
 if(t>gaze.next){gaze.next=t+1.2+Math.random()*2.2;gaze.nx=(Math.random()-.5)*2;gaze.ny=(Math.random()-.5)*1.2;if(m!=='idle'){gaze.nx*=.35;gaze.ny*=.35}}
 gaze.x+=(gaze.nx-gaze.x)*.08;gaze.y+=(gaze.ny-gaze.y)*.08;
 var turn=Math.sin(t*.6)*.5+gaze.x*.5,nod=Math.sin(t*.9)*1.5+(m==='speaking'?Math.sin(t*5)*1.2:0);
 function P(x,y,z){return[cx+(x+turn*(z||0))*U,cy+(y+nod)*U]}
 g.save();g.translate(cx,cy);g.rotate(Math.sin(t*.45)*.025);g.translate(-cx,-cy);
 /* neck */
 var neck=g.createLinearGradient(cx,cy+60*U,cx,cy+104*U);neck.addColorStop(0,'#1b1138');neck.addColorStop(1,'rgba(27,17,56,0)');g.fillStyle=neck;g.fillRect(cx-22*U,cy+64*U,44*U,40*U);
 /* side discs */
 [-1,1].forEach(function(d){var e=P(d*72,0,-4);g.fillStyle='#1d1240';g.beginPath();g.ellipse(e[0],e[1],11*U,22*U,0,0,7);g.fill();g.strokeStyle=st.b;g.lineWidth=2*U;g.stroke();g.strokeStyle=st.a;g.globalAlpha=.4+level*.6;g.beginPath();g.ellipse(e[0],e[1],5*U,11*U,0,0,7);g.stroke();g.globalAlpha=1});
 /* smooth round helmet */
 var shell=[P(-70,-8),P(-72,-86),P(0,-88),P(72,-86),P(70,-8),P(68,58),P(30,74),P(0,84),P(-30,74),P(-68,58),P(-70,-8)];
 var metal=g.createLinearGradient(cx-70*U,cy-86*U,cx+60*U,cy+80*U);metal.addColorStop(0,'#5b4a96');metal.addColorStop(.35,'#261a52');metal.addColorStop(1,'#0b0720');
 g.shadowColor=st.b;g.shadowBlur=26*U;g.fillStyle=metal;path(shell);g.fill();g.shadowBlur=0;g.strokeStyle=st.a;g.lineWidth=1.6*U;g.stroke();
 /* dark face glass */
 var glass=[P(-55,-6,8),P(-55,-52,8),P(0,-52,10),P(55,-52,8),P(55,-6,8),P(52,48,8),P(0,64,10),P(-52,48,8),P(-55,-6,8)];
 var deep=g.createLinearGradient(cx,cy-50*U,cx,cy+62*U);deep.addColorStop(0,'#120a2c');deep.addColorStop(1,'#04020c');g.fillStyle=deep;path(glass);g.fill();g.strokeStyle=st.b;g.globalAlpha=.7;g.stroke();g.globalAlpha=1;
 /* eight sensor lights, a nod to the spider */
 for(var k=0;k<8;k++){var col=k%4,row=k>>2,q=P((col-1.5)*9+(row?0:0),-68+row*7+Math.abs(col-1.5)*2,12);g.fillStyle=st.a;g.globalAlpha=.35+.65*Math.abs(Math.sin(t*(m==='busy'?7:1.4)+k*.8));g.beginPath();g.arc(q[0],q[1],1.9*U,0,7);g.fill()}g.globalAlpha=1;
 /* round iris eyes */
 if(t>blinkAt+.16)blinkAt=t+2+Math.random()*3.5;
 var lid=(t>blinkAt&&t<blinkAt+.16)?.08:(m==='listening'?1.12:1);
 [-25,25].forEach(function(x){var e=P(x,-14,16),r=14*U;g.save();g.translate(e[0],e[1]);g.scale(1,lid);
  var halo=g.createRadialGradient(0,0,1,0,0,r*1.9);halo.addColorStop(0,st.a+'cc');halo.addColorStop(1,'rgba(0,0,0,0)');g.fillStyle=halo;g.beginPath();g.arc(0,0,r*1.9,0,7);g.fill();
  g.strokeStyle=st.a;g.lineWidth=2.4*U;g.beginPath();g.arc(0,0,r,0,7);g.stroke();
  g.strokeStyle=st.b;g.lineWidth=2*U;var spin=t*(m==='busy'?5:.8)*(x<0?1:-1);for(var i=0;i<3;i++){g.beginPath();g.arc(0,0,r*.68,spin+i*2.09,spin+i*2.09+1.2);g.stroke()}
  var px=gaze.x*4*U,py=gaze.y*3*U;g.fillStyle=st.a;g.beginPath();g.arc(px,py,(5+level*1.8)*U,0,7);g.fill();g.fillStyle='#fff';g.beginPath();g.arc(px-1.6*U,py-1.6*U,2*U,0,7);g.fill();g.restore()});
 /* mouth: a soft voice wave shaped by syllables while speaking */
 pulse*=.86;
 var target=m==='speaking'?Math.min(1,Math.max(0,Math.sin(t*12.5)*.55+Math.sin(t*7.3)*.35+Math.sin(t*3.1)*.35+.25)+pulse):0;
 mouth+=(target-mouth)*.35;
 g.lineCap='round';g.shadowColor=st.a;g.shadowBlur=9*U;g.strokeStyle=st.a;g.lineWidth=2.4*U;
 [-1,1].forEach(function(side){g.beginPath();for(var i=0;i<=24;i++){var u=i/24,x=-24+u*48,env=Math.sin(u*Math.PI),y=34+side*env*(mouth*11)+Math.sin(u*14+t*9)*env*mouth*2.2+(side>0?0:0),q=P(x,y,14);if(i)g.lineTo(q[0],q[1]);else g.moveTo(q[0],q[1])}g.stroke()});
 g.shadowBlur=0;g.lineCap='butt';g.restore();
}
function draw(now){
 var t=now/1000,m=st.mode,target=m==='speaking'?.9:m==='listening'?.7:m==='busy'?.45:.12;
 level+=(target-level)*.08;
 g.clearRect(0,0,W,H);var cx=W/2,cy=H/2;
 var glow=g.createRadialGradient(cx,cy,4,cx,cy,125*U);glow.addColorStop(0,st.b+'40');glow.addColorStop(1,'rgba(0,0,0,0)');g.fillStyle=glow;g.fillRect(0,0,W,H);
 ring(cx,cy,100*U,t*(m==='busy'?5:2),level*9*U,st.a,.8,6);
 ring(cx,cy,110*U,-t*1.4,level*6*U,st.b,.55,9);
 for(var i=0;i<3;i++){var from=t*(m==='busy'?3:.6)+i*2.094;g.strokeStyle=i%2?st.b:st.a;g.lineWidth=2.5*U;g.beginPath();g.arc(cx,cy,(91+i*0)*U,from,from+.55);g.stroke()}
 if(m==='listening')for(var k=0;k<3;k++){var q=(t*.8+k/3)%1;g.globalAlpha=(1-q)*.5;g.strokeStyle=st.a;g.lineWidth=1.5*U;g.beginPath();g.arc(cx,cy,(120-q*40)*U,0,7);g.stroke();g.globalAlpha=1}
 if(st.avatar==='face')face(cx,cy,t);else orb(cx,cy,t,t*(m==='busy'?2.6:.55));
}
function loop(now){draw(now);if(!still)requestAnimationFrame(loop)}
addEventListener('resize',function(){size();if(still)draw(0)});size();requestAnimationFrame(loop);
</script></body></html>`;
export default AVATAR_HTML;
