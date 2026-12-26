import React,{useEffect,useState} from "react";
import {View,Pressable,StyleSheet} from "react-native";
import {Text} from "./Typography";
import Icon from "./Icon";
import {C,api,money,pct} from "./theme";
import {Card,Title,Hint,Stat,Stats,Row} from "./ui";

const SHORTCUTS=[["spider","spider","AI Spider"],["command","robot-happy-outline","Assistant"],["wallet","wallet-outline","Wallets"],["signals","lightning-bolt-outline","Signals"],["tools:watch","star-four-points-outline","Watchlist"],["tools:journal","notebook-outline","Journal"],["tools:paper","flask-outline","Paper"],["tools:calc","calculator-variant-outline","Calculator"]];

export default function Home({token,paid,trial,daysLeft,tokens,signals,status,busy,go,openToken,crawler,wallet}){
 const [summary,setSummary]=useState(null);
 useEffect(()=>{let live=true;setSummary(null);if(token&&paid)api("/me/trades/summary",token).then(d=>{if(live)setSummary(d)}).catch(()=>{});return()=>{live=false}},[token,paid]);
 const ranked=tokens.filter(t=>t.change24h!=null&&Number.isFinite(Number(t.change24h))&&Number(t.liquidityUsd)>=5000).sort((a,b)=>Number(b.change24h)-Number(a.change24h));
 const gainers=ranked.filter(t=>Number(t.change24h)>0).slice(0,3),losers=ranked.filter(t=>Number(t.change24h)<0).slice(-3).reverse();
 const plan=!token?"Sign in to start your 10-day trial":paid?"Premium active":trial?daysLeft+" days left in your trial":"Trial ended";
 const mover=t=><Row key={t.chainId+t.tokenAddress} title={t.symbol||t.name} sub={t.chainId+" · "+money(t.priceUsd)+" · liquidity "+money(t.liquidityUsd)} right={pct(t.change24h)} rightColor={Number(t.change24h)<0?C.red:C.green} onPress={()=>openToken(t)}/>;
 return <View>
  {wallet}
  <Card>
   <Pressable onPress={()=>go("account")}><Title note={summary?"Open positions: "+summary.open_positions:""}>{plan}</Title></Pressable>
   {summary?<Stats><Stat label="Realised P/L" value={money(summary.realized_pnl_usd)} color={summary.realized_pnl_usd<0?C.red:C.green}/><Stat label="Today" value={money(summary.realized_today_usd)} color={summary.realized_today_usd<0?C.red:C.green}/></Stats>:<Hint>Scan the chain, trace the evidence, then decide.</Hint>}
  </Card>
  <View style={h.grid}>{SHORTCUTS.map(([k,g,l])=><Pressable key={k} accessibilityRole="button" onPress={()=>go(k)} style={h.tile}><View style={h.iconWrap}><Icon name={g} size={22} color={C.purple}/></View><Text numberOfLines={1} adjustsFontSizeToFit style={h.tileText}>{l}</Text></Pressable>)}</View>
  {crawler}
  <Hint style={{marginBottom:14,color:C.cyan}}>{status}</Hint>
  <Card><Title note={busy?"Scanning…":tokens.length?tokens.length+" found":""}>Top gainers</Title>{gainers.length?gainers.map(mover):<Hint>Waiting for live market data.</Hint>}</Card>
  <Card><Title>Top losers</Title>{losers.length?losers.map(mover):<Hint>Waiting for live market data.</Hint>}</Card>
  <Card><Title note="See all">Latest signals</Title>{!paid?<Hint>Trial signals arrive at 10:00 AM and 7:00 PM. Full signals need premium.</Hint>:!signals.length?<Hint>No confirmed setups in the latest scan.</Hint>:signals.slice(0,3).map((x,i)=><Row key={x.id||i} title={x.symbol||x.name||"Signal"} sub={String(x.setup||"").replace("_"," ")} right="Open" onPress={()=>go("signals")}/>)}</Card>
 </View>;
}
const h=StyleSheet.create({
 grid:{flexDirection:"row",flexWrap:"wrap",gap:8,marginBottom:14},tile:{width:"23%",flexGrow:1,alignItems:"center",paddingVertical:13,borderRadius:18,backgroundColor:C.surface},
 iconWrap:{width:42,height:42,borderRadius:21,alignItems:"center",justifyContent:"center",backgroundColor:C.raised},
 tileText:{color:C.muted,fontSize:11,marginTop:8,fontWeight:"600"}});
