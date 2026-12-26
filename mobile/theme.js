// One palette for the whole app: black and black-violet surfaces, electric violet and sky blue light.
export const C={bg:"#05030b",surface:"#0e0a1c",raised:"#171030",line:"#2e2054",purple:"#9d5cff",blue:"#7dd3fc",cyan:"#38bdf8",
 text:"#f6f3ff",muted:"#b6afd6",dim:"#7a70a8",green:"#3ddc97",red:"#ff6b8a",amber:"#ffc861",ink:"#ffffff"};
// Gradients and glass used by cards, buttons and navigation.
export const G={button:["#7c3aed","#9d5cff","#38bdf8"],hero:["#2a1262","#140b33","#07182b"],glass:["rgba(92,56,178,0.30)","rgba(20,13,44,0.62)"],
 screen:["#160a35","#05030b","#05030b"],edge:"rgba(167,139,250,0.24)"};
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
