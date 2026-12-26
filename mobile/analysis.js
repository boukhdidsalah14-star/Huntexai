// Pure calculations, kept apart from the screens so they can be tested with Node.
function profit({amount,entry,exit,feePct=1,slippagePct=1}){
 const a=Number(amount),e=Number(entry),x=Number(exit),f=Number(feePct)/100,s=Number(slippagePct)/100;
 if(!(a>0&&e>0&&x>=0&&f>=0&&f<1&&s>=0&&s<1))return null;
 const quantity=a*(1-f)/(e*(1+s)),proceeds=quantity*x*(1-s)*(1-f),pnl=proceeds-a;
 return {quantity,proceeds,pnl,percent:pnl/a*100,fees:a*f+quantity*x*(1-s)*f};
}
// Warning signs built only from fields the market provider returned; a missing field is reported, never assumed.
function fomo(t){
 const warnings=[],missing=[],num=v=>v===null||v===undefined||v===""||!Number.isFinite(Number(v))?null:Number(v);
 const ch=num(t.change24h),liq=num(t.liquidityUsd),vol=num(t.volume24h),age=num(t.ageMinutes),buys=num(t.buys1h),sells=num(t.sells1h);
 if(ch===null)missing.push("24h change");else if(ch>=100)warnings.push("Price is up "+ch.toFixed(0)+"% in 24h");else if(ch<=-40)warnings.push("Price is down "+Math.abs(ch).toFixed(0)+"% in 24h");
 if(liq===null)missing.push("liquidity");else if(liq<20000)warnings.push("Thin liquidity: under $20K");
 if(vol===null)missing.push("volume");else if(liq&&vol/liq>=10)warnings.push("24h volume is "+(vol/liq).toFixed(0)+"x liquidity");
 if(age===null)missing.push("pool age");else if(age<60)warnings.push("Pool is less than one hour old");
 if(buys===null||sells===null)missing.push("1h buys and sells");else if(buys+sells>=20&&buys/(buys+sells)>=.8)warnings.push("Heavy one-sided buying in the last hour");
 const level=warnings.length>=3?"HIGH":warnings.length?"CAUTION":missing.length?"UNKNOWN":"NO WARNING SIGNS";
 return {level,warnings,missing};
}
module.exports={profit,fomo};
