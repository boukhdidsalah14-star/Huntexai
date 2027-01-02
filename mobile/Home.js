import React,{useEffect,useState} from "react";
import {View,Pressable,StyleSheet} from "react-native";
import {Text} from "./Typography";
import {LinearGradient} from "expo-linear-gradient";
import Icon from "./Icon";
import {C,G,api,money,pct} from "./theme";
import {Card,Title,Hint,Stat,Stats,Row} from "./ui";

const SHORTCUTS=[["spider","spider","AI Spider"],["command","robot-happy-outline","Assistant"],["wallet","wallet-outline","Wallet Search"],["signals","lightning-bolt-outline","Signals"],["tools:watch","star-four-points-outline","Watchlist"],["tools:journal","notebook-outline","Journal"],["tools:paper","flask-outline","Paper"],["tools:calc","calculator-variant-outline","Calculator"]];

export default function Home({token,paid,trial,daysLeft,tokens,signals,status,busy,go,openToken,crawler}){
 const [summary,setSummary]=useState(null);
 useEffect(()=>{let live=true;setSummary(null);if(token&&paid)api("/me/trades/summary",token).then(d=>{if(live)setSummary(d)}).catch(()=>{});return()=>{live=false}},[token,paid]);
 const ranked=tokens.filter(t=>t.change24h!=null&&Number.isFinite(Number(t.change24h))&&Number(t.liquidityUsd)>=5000).sort((a,b)=>Number(b.change24h)-Number(a.change24h));
 const gainers=ranked.filter(t=>Number(t.change24h)>0).slice(0,3),losers=ranked.filter(t=>Number(t.change24h)<0).slice(-3).reverse();
 const plan=!token?"Sign in to start your 48-hour trial":paid?"Premium active":trial?daysLeft+" days left in your trial":"Trial ended";
 const mover=t=><Row key={t.chainId+t.tokenAddress} title={t.symbol||t.name} sub={t.chainId+" · "+money(t.priceUsd)+" · liquidity "+money(t.liquidityUsd)} right={pct(t.change24h)} rightColor={Number(t.change24h)<0?C.red:C.green} onPress={()=>openToken(t)}/>;
 return <View>
  <View style={h.hero}>
   <LinearGradient pointerEvents="none" colors={G.hero} start={{x:0,y:0}} end={{x:1,y:1}} style={h.fill}/>
   <Pressable onPress={()=>go("account")} style={h.pill}><View style={h.dot}/><Text style={h.eyebrow}>{plan.toUpperCase()}</Text></Pressable>
   <Text style={h.big}>{summary?money(summary.realized_pnl_usd):"Hunt the signal."}</Text>
   <Hint>{summary?"Realised profit and loss from confirmed HUNTX trades":"Scan the chain, trace the evidence, then decide."}</Hint>
   {!!summary&&<Stats><Stat label="Today" value={money(summary.realized_today_usd)} color={summary.realized_today_usd<0?C.red:C.green}/><Stat label="Open positions" value={String(summary.open_positions)}/></Stats>}
  </View>
  <View style={h.grid}>{SHORTCUTS.map(([k,g,l])=><Pressable key={k} accessibilityRole="button" onPress={()=>go(k)} style={h.tile}><View style={h.iconWrap}><LinearGradient pointerEvents="none" colors={G.button} start={{x:0,y:0}} end={{x:1,y:1}} style={h.fill}/><Icon name={g} size={22} color="#fff"/></View><Text numberOfLines={1} adjustsFontSizeToFit style={h.tileText}>{l}</Text></Pressable>)}</View>
  {crawler}
  <Hint style={{marginBottom:14,color:C.cyan}}>{status}</Hint>
  <Card><Title note={busy?"Scanning…":tokens.length?tokens.length+" found":""}>Top gainers</Title>{gainers.length?gainers.map(mover):<Hint>Waiting for live market data.</Hint>}</Card>
  <Card><Title>Top losers</Title>{losers.length?losers.map(mover):<Hint>Waiting for live market data.</Hint>}</Card>
  <Card><Title note="See all">Latest signals</Title>{!paid?<Hint>Up to two qualified trial signals per day, whenever fresh evidence is available. No fixed times or forced calls.</Hint>:!signals.length?<Hint>No confirmed setups in the latest scan.</Hint>:signals.slice(0,3).map((x,i)=><Row key={x.id||i} title={x.symbol||x.name||"Signal"} sub={String(x.setup||"").replace("_"," ")} right="Open" onPress={()=>go("signals")}/>)}</Card>
 </View>;
}
const h=StyleSheet.create({fill:{position:"absolute",top:0,left:0,right:0,bottom:0},
 hero:{borderRadius:28,padding:20,marginBottom:14,overflow:"hidden",borderWidth:1,borderColor:G.edge,backgroundColor:C.raised},
 pill:{flexDirection:"row",alignItems:"center",alignSelf:"flex-start",gap:7,paddingHorizontal:11,paddingVertical:7,borderRadius:20,backgroundColor:"rgba(255,255,255,0.07)",borderWidth:1,borderColor:G.edge},
 dot:{width:7,height:7,borderRadius:4,backgroundColor:C.cyan},eyebrow:{color:C.blue,fontSize:10,fontWeight:"700",letterSpacing:1.2},
 big:{color:C.text,fontSize:34,fontWeight:"700",marginTop:14,letterSpacing:-.8},
 grid:{flexDirection:"row",flexWrap:"wrap",gap:8,marginBottom:14},tile:{width:"23%",flexGrow:1,alignItems:"center",paddingVertical:13,borderRadius:18,backgroundColor:C.surface,borderWidth:1,borderColor:G.edge},
 iconWrap:{width:42,height:42,borderRadius:14,overflow:"hidden",alignItems:"center",justifyContent:"center",backgroundColor:"#7c3aed",shadowColor:"#9d5cff",shadowOpacity:.7,shadowRadius:10,shadowOffset:{width:0,height:0},elevation:6},
 tileText:{color:C.muted,fontSize:11,marginTop:8,fontWeight:"600"}});
