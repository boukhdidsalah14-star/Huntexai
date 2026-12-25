// Animated Spider AI presence (face or orb). The app sets the state; nothing here talks to a network.
const AVATAR_HTML = `<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<style>html,body{margin:0;height:100%;background:#0c0815;overflow:hidden}canvas{display:block;width:100%;height:100%}</style></head><body><canvas id="c"></canvas><script>
var cv=document.getElementById('c'),g=cv.getContext('2d'),W,H,U;
var st={avatar:'orb',a:'#22d3ee',b:'#8b5cf6',mode:'idle'};
window.huntxAvatar=function(n){for(var k in n)st[k]=n[k];if(still)draw(0)};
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
function face(cx,cy,t){
 var turn=Math.sin(t*.55)*.28,f=function(x,y){var bulge=Math.max(0,1-(x*x/4900+y*y/8100));return[cx+(x+turn*34*bulge)*U,cy+y*U]};
 var head=[[-38,-70],[0,-82],[38,-70],[62,-36],[60,6],[40,52],[14,76],[-14,76],[-40,52],[-60,6],[-62,-36],[-38,-70]].map(function(p){return f(p[0],p[1])});
 g.shadowColor=st.a;g.shadowBlur=14*U;line(head,2.2,st.a,.95);g.shadowBlur=0;
 var mesh=[[[-62,-36],[-20,-44],[0,-82]],[[62,-36],[20,-44],[0,-82]],[[-20,-44],[20,-44]],[[-60,6],[-30,18],[-14,76]],[[60,6],[30,18],[14,76]],[[-20,-44],[0,8],[20,-44]],[[-30,18],[0,8],[30,18]],[[-30,18],[-18,44],[18,44],[30,18]],[[-38,-70],[-20,-44],[-62,-36]],[[38,-70],[20,-44],[62,-36]]];
 mesh.forEach(function(m){line(m.map(function(p){return f(p[0],p[1])}),1,st.b,.55)});
 var blink=(t%4.2)<.14?.12:1,look=st.mode==='busy'?Math.sin(t*5)*4:turn*8;
 [-25,25].forEach(function(x){var e=f(x,-16);g.shadowColor=st.a;g.shadowBlur=18*U;g.fillStyle=st.a;g.beginPath();g.moveTo(e[0]-14*U,e[1]);g.quadraticCurveTo(e[0],e[1]-11*U*blink,e[0]+14*U,e[1]-2*U);g.quadraticCurveTo(e[0],e[1]+8*U*blink,e[0]-14*U,e[1]);g.fill();g.shadowBlur=0;g.fillStyle='#fff';g.beginPath();g.ellipse(e[0]+look*U,e[1]-U,3*U,3*U*blink,0,0,7);g.fill()});
 var open=st.mode==='speaking'?3+11*Math.abs(Math.sin(t*11)*Math.sin(t*4.3)):1.2;
 for(var i=-4;i<=4;i++){var m=f(i*5,44),h=Math.max(1.2,open*(1-Math.abs(i)/5)*(.6+.4*Math.abs(Math.sin(t*9+i))));g.fillStyle=st.a;g.fillRect(m[0]-1.4*U,m[1]-h*U,2.8*U,h*2*U)}
 var sy=((t*34)%170)-85;line([f(-55,sy),f(55,sy)],1,st.a,.22);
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
