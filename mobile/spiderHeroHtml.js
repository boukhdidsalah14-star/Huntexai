// HUNTX signature mascot for the Home screen: a shaded 3D-style jumping spider.
// Self-contained canvas, separate from the original crawler (web/spider-crawler.html).
const SPIDER_HERO_HTML = `<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<style>html,body{margin:0;height:100%;background:#0c0815;overflow:hidden}canvas{display:block;width:100%;height:100%}</style></head><body><canvas id="c"></canvas><script>
var cv=document.getElementById('c'),g=cv.getContext('2d'),W,H,U;
var still=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
function size(){var d=Math.min(2,devicePixelRatio||1);W=innerWidth;H=innerHeight;cv.width=W*d;cv.height=H*d;g.setTransform(d,0,0,d,0,0);U=Math.min(W/300,H/230)}
function ease(t){return t*t*(3-2*t)}
function ball(x,y,rx,ry,light,mid,dark){var r=g.createRadialGradient(x-rx*.35,y-ry*.45,rx*.08,x,y,Math.max(rx,ry)*1.15);r.addColorStop(0,light);r.addColorStop(.45,mid);r.addColorStop(1,dark);g.fillStyle=r;g.beginPath();g.ellipse(x,y,rx,ry,0,0,7);g.fill()}
function fur(x,y,rx,ry,n,c){g.strokeStyle=c;g.lineWidth=U*.8;g.beginPath();for(var i=0;i<n;i++){var a=i/n*6.283,px=x+Math.cos(a)*rx,py=y+Math.sin(a)*ry,l=(3+(i*7%5))*U;g.moveTo(px,py);g.lineTo(px+Math.cos(a)*l,py+Math.sin(a)*l)}g.stroke()}
function limb(a,b,w,c){g.strokeStyle=c;g.lineWidth=w*U;g.lineCap='round';g.beginPath();g.moveTo(a[0],a[1]);g.lineTo(b[0],b[1]);g.stroke()}
function leg(cx,cy,floor,side,i,crouch,air){
 var hip=[cx+side*(i?20+i*5:38)*U,cy+(i?4+i*3:19)*U];
 var spread=[52,92,112,96][i],depth=[26,8,-10,-30][i];
 var foot=[cx+side*(spread-air*22+crouch*8)*U,floor+depth*U-air*(floor-cy-46*U)];
 var knee=[cx+side*(spread*.72+crouch*16)*U,cy-([-4,42,50,38][i]-crouch*14+air*6)*U];
 var shin=[(knee[0]+foot[0])/2+side*8*U,(knee[1]+foot[1])/2-6*U];
 g.shadowColor='#8b5cf6';g.shadowBlur=8*U;
 limb(hip,knee,11,'#3b2466');limb(knee,shin,8,'#4c2f86');limb(shin,foot,5,'#2c1b4d');g.shadowBlur=0;
 limb(hip,knee,2.4,'#b69aff');limb(knee,shin,1.8,'#9aeaff');
 g.fillStyle='#9aeaff';g.beginPath();g.arc(knee[0],knee[1],3.2*U,0,7);g.arc(foot[0],foot[1],2.4*U,0,7);g.fill();
}
function web(floor){g.strokeStyle='rgba(155,114,255,.22)';g.lineWidth=1;var cx=W/2;for(var r=1;r<=5;r++){g.beginPath();g.ellipse(cx,floor,r*34*U,r*9*U,0,0,7);g.stroke()}for(var a=0;a<12;a++){var t=a/12*6.283;g.beginPath();g.moveTo(cx,floor);g.lineTo(cx+Math.cos(t)*190*U,floor+Math.sin(t)*50*U);g.stroke()}}
function frame(now){
 var t=still?0:(now%3200)/3200,crouch=0,air=0;
 if(t>.50&&t<.62)crouch=ease((t-.50)/.12);
 else if(t>=.62&&t<.88){var j=(t-.62)/.26;air=Math.sin(Math.PI*j);crouch=Math.max(0,1-j*6)}
 else if(t>=.88)crouch=Math.sin(Math.PI*(t-.88)/.12)*.8;
 var floor=H-38*U,breathe=still?0:Math.sin(now/520)*2*U;
 var cx=W/2,cy=floor-60*U+crouch*16*U-air*62*U+breathe;
 g.clearRect(0,0,W,H);
 var bg=g.createRadialGradient(W/2,H*.5,10,W/2,H*.5,W*.7);bg.addColorStop(0,'#24134a');bg.addColorStop(1,'#0c0815');g.fillStyle=bg;g.fillRect(0,0,W,H);
 web(floor);
 g.fillStyle='rgba(0,0,0,'+(.55-air*.3)+')';g.beginPath();g.ellipse(cx,floor+4*U,(78-air*34)*U,(13-air*6)*U,0,0,7);g.fill();
 if(air>.05){g.strokeStyle='rgba(154,234,255,.55)';g.lineWidth=1;g.beginPath();g.moveTo(cx,floor);g.quadraticCurveTo(cx+14*U,(floor+cy)/2,cx,cy-20*U);g.stroke()}
 for(var i=3;i>=1;i--){leg(cx,cy,floor,-1,i,crouch,air);leg(cx,cy,floor,1,i,crouch,air)}
 ball(cx,cy-30*U,46*U,38*U,'#8a63e8','#33205c','#0d0818');fur(cx,cy-30*U,44*U,36*U,54,'rgba(182,154,255,.55)');
 ball(cx,cy-46*U,14*U,9*U,'#d9fbff','#3fc7ee','rgba(20,60,90,0)');
 ball(cx,cy+6*U,44*U,34*U,'#6f52b8','#2a1a4a','#0b0714');fur(cx,cy+6*U,42*U,32*U,48,'rgba(154,234,255,.4)');
 var blink=still?1:((now%4100)<130?.12:1),look=Math.sin(now/900)*2*U;
 [[-14,1,12],[14,1,12],[-32,-6,6],[32,-6,6]].forEach(function(e){var x=cx+e[0]*U,y=cy+e[1]*U,r=e[2]*U;g.shadowColor='#3fe8ff';g.shadowBlur=14*U;ball(x,y,r,r*blink,'#e9fdff','#35b9ee','#140b33');g.shadowBlur=0;if(blink===1){ball(x+look,y+r*.08,r*.5,r*.5,'#2a1650','#0b0618','#000');g.fillStyle='#fff';g.beginPath();g.arc(x-r*.3,y-r*.35,r*.2,0,7);g.fill()}});
 var chew=still?0:Math.sin(now/190)*1.6*U;
 [-1,1].forEach(function(s){ball(cx+s*9*U,cy+(27*U)+s*chew,7*U,11*U,'#9aeaff','#5b3aa8','#160d2c');limb([cx+s*24*U,cy+18*U],[cx+s*(31*U),cy+36*U-s*chew],7,'#3b2466')});
 leg(cx,cy,floor,-1,0,crouch,air);leg(cx,cy,floor,1,0,crouch,air);
 if(!still)requestAnimationFrame(frame);
}
addEventListener('resize',function(){size();if(still)frame(0)});size();requestAnimationFrame(frame);
</script></body></html>`;
export default SPIDER_HERO_HTML;
