// One palette for the whole app: deep indigo surfaces, purple and light blue identity, cyan highlights.
export const C={bg:"#070611",surface:"#0f0d1d",raised:"#16132a",line:"#28234a",purple:"#8b6cff",blue:"#7cc8ff",cyan:"#4fe3f0",
 text:"#f4f3ff",muted:"#a5a1c2",dim:"#726e90",green:"#3ddc97",red:"#ff6b8a",amber:"#ffc861",ink:"#0b0716"};
export const API="https://huntx-ai-api.onrender.com";
export const money=v=>{const n=Number(v);if(v===null||v===undefined||v===""||!Number.isFinite(n))return "—";const a=Math.abs(n),sign=n<0?"-":"";return sign+"$"+(a>=1e9?(a/1e9).toFixed(2)+"B":a>=1e6?(a/1e6).toFixed(2)+"M":a>=1e3?(a/1e3).toFixed(1)+"K":a>=1?a.toFixed(2):a.toPrecision(3))};
export const pct=v=>{const n=Number(v);return v===null||v===undefined||!Number.isFinite(n)?"—":(n>0?"+":"")+n.toFixed(2)+"%"};
export async function api(path,token,options={}){
 const headers={Accept:"application/json",...(token?{Authorization:"Bearer "+token}:{}),...(options.body?{"Content-Type":"application/json"}:{})};
 const r=await fetch(API+path,{...options,headers,body:options.body?JSON.stringify(options.body):undefined,cache:"no-store"});
 let d={};try{d=await r.json()}catch(e){}
 if(!r.ok){const x=d.detail;throw new Error(typeof x==="string"?x:x&&x.message?x.message+(x.reasons?" "+[].concat(x.reasons).join("; "):""):"Request failed ("+r.status+")")}
 return d;
}
