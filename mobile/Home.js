import React,{useEffect,useState} from "react";
import {View,Pressable,StyleSheet} from "react-native";
import {Text} from "./Typography";
import {C,api,money,pct} from "./theme";
import {Card,Title,Hint,Stat,Stats,Row} from "./ui";

const SHORTCUTS=[["spider","✦","AI Spider"],["command","◍","Assistant"],["wallet","◈","Wallets"],["signals","⌁","Signals"],["tools:watch","★","Watchlist"],["tools:journal","☰","Journal"],["tools:paper","◇","Paper"],["tools:calc","∑","Calculator"]];

export default function Home({token,paid,trial,daysLeft,tokens,signals,status,busy,go,openToken,crawler}){
 const [summary,setSummary]=useState(null);
 useEffect(()=>{let live=true;setSummary(null);if(token&&paid)api("/me/trades/summary",token).then(d=>{if(live)setSummary(d)}).catch(()=>{});return()=>{live=false}},[token,paid]);
 const ranked=tokens.filter(t=>t.change24h!=null&&Number.isFinite(Number(t.change24h))&&Number(t.liquidityUsd)>=5000).sort((a,b)=>Number(b.change24h)-Number(a.change24h));
 const gainers=ranked.filter(t=>Number(t.change24h)>0).slice(0,3),losers=ranked.filter(t=>Number(t.change24h)<0).slice(-3).reverse();
 const plan=!token?"Sign in to start your 10-day trial":paid?"Premium active":trial?daysLeft+" days left in your trial":"Trial ended";
 const mover=t=><Row key={t.chainId+t.tokenAddress} title={t.symbol||t.name} sub={t.chainId+" · "+money(t.priceUsd)+" · liquidity "+money(t.liquidityUsd)} right={pct(t.change24h)} rightColor={Number(t.change24h)<0?C.red:C.green} onPress={()=>openToken(t)}/>;
 return <View>
  <Card style={{borderColor:"#453889",backgroundColor:"#141033"}}>
   <Pressable onPress={()=>go("account")}><Text style={h.eyebrow}>{plan.toUpperCase()}</Text></Pressable>
   <Text style={h.big}>{summary?money(summary.realized_pnl_usd):"Hunt the signal."}</Text>
   <Hint>{summary?"Realised profit and loss from confirmed HUNTX trades":"Scan the chain, trace the evidence, then decide."}</Hint>
   {!!summary&&<Stats><Stat label="Today" value={money(summary.realized_today_usd)} color={summary.realized_today_usd<0?C.red:C.green}/><Stat label="Open positions" value={String(summary.open_positions)}/></Stats>}
  </Card>
  <View style={h.grid}>{SHORTCUTS.map(([k,g,l])=><Pressable key={k} accessibilityRole="button" onPress={()=>go(k)} style={h.tile}><Text style={h.glyph}>{g}</Text><Text numberOfLines={1} adjustsFontSizeToFit style={h.tileText}>{l}</Text></Pressable>)}</View>
  {crawler}
  <Hint style={{marginBottom:14,color:C.cyan}}>{status}</Hint>
  <Card><Title note={busy?"Scanning…":tokens.length?tokens.length+" found":""}>Top gainers</Title>{gainers.length?gainers.map(mover):<Hint>Waiting for live market data.</Hint>}</Card>
  <Card><Title>Top losers</Title>{losers.length?losers.map(mover):<Hint>Waiting for live market data.</Hint>}</Card>
  <Card><Title note="See all">Latest signals</Title>{!paid?<Hint>Trial signals arrive at 10:00 AM and 7:00 PM. Full signals need premium.</Hint>:!signals.length?<Hint>No confirmed setups in the latest scan.</Hint>:signals.slice(0,3).map((x,i)=><Row key={x.id||i} title={x.symbol||x.name||"Signal"} sub={String(x.setup||"").replace("_"," ")} right="Open" onPress={()=>go("signals")}/>)}</Card>
 </View>;
}
const h=StyleSheet.create({eyebrow:{color:C.cyan,fontSize:11,fontWeight:"700",letterSpacing:1.2},big:{color:C.text,fontSize:30,fontWeight:"700",marginTop:8},
 grid:{flexDirection:"row",flexWrap:"wrap",gap:8,marginBottom:14},tile:{width:"23%",flexGrow:1,alignItems:"center",paddingVertical:14,borderRadius:16,backgroundColor:C.surface,borderWidth:1,borderColor:C.line},
 glyph:{color:C.blue,fontSize:20},tileText:{color:C.muted,fontSize:11,marginTop:6,fontWeight:"600"}});
