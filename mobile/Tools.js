import React,{useEffect,useState} from "react";
import {View,Pressable,ScrollView,Linking,StyleSheet} from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import {Text} from "./Typography";
import {C,api,money,pct} from "./theme";
import {Card,Title,Hint,Stat,Stats,Field,Button,Row} from "./ui";
import {profit,fomo} from "./analysis";

const TABS=[["watch","Watchlist"],["journal","Journal"],["paper","Paper"],["calc","Calculator"],["fomo","Anti-FOMO"],["proof","Signal proof"],["dna","Wallet DNA"]];
const short=a=>a?String(a).slice(0,4)+"…"+String(a).slice(-4):"";
const when=v=>v?new Date(v).toLocaleString():"";

function useLoad(path,token){
 const [data,setData]=useState(null),[error,setError]=useState(""),[n,setN]=useState(0);
 useEffect(()=>{let live=true;setError("");if(!token){setData(null);return}
  api(path,token).then(d=>{if(live)setData(d)}).catch(e=>{if(live){setData(null);setError(e.message)}});
  return()=>{live=false}},[path,token,n]);
 return {data,error,reload:()=>setN(x=>x+1)};
}
const Status=({token,load,empty})=>!token?<Hint>Sign in on the Account screen to use this.</Hint>:load.error?<Hint style={{color:C.amber}}>{load.error}</Hint>:!load.data?<Hint>Loading…</Hint>:empty?<Hint>{empty}</Hint>:null;

function Watchlist({token,tokens}){
 const load=useLoad("/me/watchlist",token),[msg,setMsg]=useState("");
 const items=load.data?.items||[];
 const run=p=>p.then(()=>{setMsg("");load.reload()}).catch(e=>setMsg(e.message));
 const saved=new Set(items.map(i=>i.token_address));
 return <><Card><Title note={items.length?items.length+" saved":""}>Watchlist</Title>
  <Status token={token} load={load} empty={load.data&&!items.length?"Nothing saved yet. Add a token from the latest scan.":""}/>
  {!!msg&&<Hint style={{color:C.amber}}>{msg}</Hint>}
  {items.map(i=>{const live=tokens.find(t=>t.tokenAddress===i.token_address);return <Row key={i.id} title={i.symbol||short(i.token_address)} sub={i.chain_id+" · "+short(i.token_address)+(live?" · "+pct(live.change24h):"")} right="Remove" rightColor={C.red} onPress={()=>run(api("/me/watchlist/"+i.id,token,{method:"DELETE"}))}/>})}
 </Card>
 {!!token&&<Card><Title>From the latest scan</Title>{!tokens.length&&<Hint>Run a scan on the Spider screen first.</Hint>}
  {tokens.filter(t=>t.tokenAddress&&!saved.has(t.tokenAddress)).slice(0,10).map(t=><Row key={t.chainId+t.tokenAddress} title={t.symbol||short(t.tokenAddress)} sub={t.chainId+" · "+money(t.priceUsd)+" · "+pct(t.change24h)} right="+ Watch" onPress={()=>run(api("/me/watchlist",token,{method:"POST",body:{chain_id:t.chainId,token_address:t.tokenAddress,symbol:t.symbol,name:t.name,logo:t.logo}}))}/>)}
 </Card>}</>;
}

function Journal({token,paid}){
 const load=useLoad("/me/trades",paid?token:""),[notes,setNotes]=useState({}),[open,setOpen]=useState(null);
 const items=load.data?.items||[];
 useEffect(()=>{AsyncStorage.getItem("huntx_journal_notes").then(v=>{if(v)setNotes(JSON.parse(v))}).catch(()=>{})},[]);
 const save=(id,text)=>setNotes(old=>{const next={...old,[id]:text};AsyncStorage.setItem("huntx_journal_notes",JSON.stringify(next)).catch(()=>{});return next});
 return <Card><Title note="Confirmed trades only">Trade journal</Title>
  {!paid?<Hint>The journal of real trades needs an active premium plan. Paper trades are on the Paper tab.</Hint>:<Status token={token} load={load} empty={load.data&&!items.length?"No confirmed trades yet.":""}/>}
  {items.map(t=><View key={t.id}><Row title={(t.side||"")+" "+(t.symbol||short(t.token_address))} sub={(t.status||"")+" · "+when(t.opened_at||t.created_at)} right={t.pnl_usd!=null?money(t.pnl_usd):t.unrealized_pnl_usd!=null?money(t.unrealized_pnl_usd)+" open":"—"} rightColor={(t.pnl_usd??t.unrealized_pnl_usd??0)<0?C.red:C.green} onPress={()=>setOpen(open===t.id?null:t.id)}/>
   {open===t.id&&<View style={{paddingBottom:10}}><Hint>Entry {money(t.entry_price)} · Exit {money(t.exit_price)} · Quantity {t.quantity??"—"}</Hint>
    <Field label="Your note (saved on this device)" multiline value={notes[t.id]||""} onChangeText={v=>save(t.id,v)}/>
    {!!t.explorer_url&&<Button ghost label="View transaction" onPress={()=>Linking.openURL(t.explorer_url)}/>}</View>}
  </View>)}
 </Card>;
}

function Paper({token}){
 const load=useLoad("/paper/positions",token),[mint,setMint]=useState(""),[amount,setAmount]=useState(""),[msg,setMsg]=useState(""),[busy,setBusy]=useState(false);
 const items=load.data?.items||[];
 const run=async(path,body,ok)=>{setBusy(true);setMsg("");try{await api(path,token,{method:"POST",body});setMsg(ok);load.reload()}catch(e){setMsg(e.message)}finally{setBusy(false)}};
 return <><Card style={{borderColor:C.amber}}><Title note="SIMULATED">Paper trading</Title><Hint>Practice with live prices. No money moves and results never count in your real portfolio.</Hint>
   <Field label="Solana token mint" value={mint} onChangeText={setMint}/><Field label="Amount in USD" keyboardType="decimal-pad" value={amount} onChangeText={setAmount}/>
   <Button label="Open paper position" disabled={busy||!token} onPress={()=>run("/paper/open",{mint:mint.trim(),amount_usd:Number(amount)},"Paper position opened.")}/>
   <Button ghost label="Check stop-loss and take-profit" disabled={busy||!token} onPress={()=>run("/paper/check-exits",{},"Exits checked.")}/>
   {!!msg&&<Hint style={{color:C.amber}}>{msg}</Hint>}</Card>
  <Card><Title>Simulated positions</Title><Status token={token} load={load} empty={load.data&&!items.length?"No paper positions yet.":""}/>
   {items.map(p=><Row key={p.id} title={p.symbol||short(p.mint)} sub={p.status+" · cost "+money(p.cost_usd)+" · entry "+money(p.entry_price)} right={p.status==="OPEN"?"Close":money(p.pnl_usd)} rightColor={p.status==="OPEN"?C.blue:(p.pnl_usd<0?C.red:C.green)} onPress={p.status==="OPEN"&&!busy?()=>run("/paper/close",{position_id:p.id},"Paper position closed."):undefined}/>)}
  </Card></>;
}

function Calculator(){
 const [f,setF]=useState({amount:"100",entry:"",exit:"",feePct:"1",slippagePct:"1"});
 const set=k=>v=>setF(x=>({...x,[k]:v.replace(",",".")}));
 const r=f.entry&&f.exit?profit(f):null;
 return <Card><Title note="ESTIMATE">Profit calculator</Title>
  {[["amount","Investment (USD)"],["entry","Entry price (USD)"],["exit","Exit price (USD)"],["feePct","Fee per side (%)"],["slippagePct","Slippage per side (%)"]].map(([k,l])=><Field key={k} label={l} keyboardType="decimal-pad" value={f[k]} onChangeText={set(k)}/>)}
  {r?<><Stats><Stat label="Profit or loss" value={money(r.pnl)} color={r.pnl<0?C.red:C.green}/><Stat label="Return" value={pct(r.percent)} color={r.pnl<0?C.red:C.green}/></Stats>
   <Stats><Stat label="Tokens" value={r.quantity.toPrecision(5)}/><Stat label="Fees" value={money(r.fees)}/></Stats></>:<Hint>Enter both prices to see the estimate. Network fees are not included.</Hint>}
 </Card>;
}

function AntiFomo({tokens}){
 const colors={HIGH:C.red,CAUTION:C.amber,UNKNOWN:C.muted,"NO WARNING SIGNS":C.blue};
 return <Card><Title note="Latest scan">Anti-FOMO</Title><Hint>Check before you chase. These are warning signs from market data, not a safety verdict.</Hint>
  {!tokens.length&&<Hint>Run a scan on the Spider screen first.</Hint>}
  {tokens.slice(0,25).map((t,i)=>{const r=fomo(t);return <Row key={i} title={(t.symbol||short(t.tokenAddress))+"  "+pct(t.change24h)} sub={[...r.warnings,r.missing.length?"Not reported: "+r.missing.join(", "):""].filter(Boolean).join(" · ")} right={r.level==="NO WARNING SIGNS"?"OK":r.level} rightColor={colors[r.level]}/>})}
 </Card>;
}

function Proof({token,paid}){
 const load=useLoad("/me/signals/history",paid?token:""),items=load.data?.items||[];
 return <Card><Title note="Saved detections">Signal proof</Title><Hint>Every saved signal with its reference price and where the price is now. Losing signals stay listed.</Hint>
  {!paid?<Hint>Signal history needs an active premium plan.</Hint>:<Status token={token} load={load} empty={load.data&&!items.length?"No saved signals yet.":""}/>}
  {items.map(x=><Row key={x.id} title={(x.symbol||short(x.token_address))+" · "+String(x.setup||"").replace("_"," ")} sub={when(x.detected_at)+" · then "+money(x.reference_price)+" · now "+money(x.current_price)} right={x.return_percent!=null?pct(x.return_percent):x.outcome_status} rightColor={x.return_percent<0?C.red:C.green}/>)}
 </Card>;
}

function WalletDna({token}){
 const [address,setAddress]=useState(""),[data,setData]=useState(null),[msg,setMsg]=useState("");
 const go=async()=>{setMsg("Reading recorded history…");setData(null);try{const d=await api("/crawler/wallet-history/"+encodeURIComponent(address.trim()),token);setData(d);setMsg("")}catch(e){setMsg(e.message)}};
 const h=data?.history;
 return <Card><Title note="Observed by HUNTX">Wallet DNA</Title><Field label="Public wallet address" value={address} onChangeText={setAddress}/>
  <Button label="Analyze wallet" disabled={!token||!address.trim()} onPress={go}/>{!token&&<Hint>Sign in to analyze a wallet.</Hint>}{!!msg&&<Hint style={{color:C.amber}}>{msg}</Hint>}
  {!!h&&(h.totalTrades?<><Stats><Stat label="Trades" value={String(h.totalTrades)}/><Stat label="Pools" value={String(h.poolsObserved)}/></Stats><Stats><Stat label="Buys" value={String(h.buys)} color={C.green}/><Stat label="Sells" value={String(h.sells)} color={C.red}/></Stats><Stats><Stat label="Bought" value={money(h.buyVolumeUsd)}/><Stat label="Sold" value={money(h.sellVolumeUsd)}/></Stats><Hint>First seen {when(h.firstSeen)} · last seen {when(h.lastSeen)}</Hint></>:<Hint>HUNTX has not recorded any trades for this wallet yet.</Hint>)}
  {!!data?.notice&&<Hint style={{marginTop:8}}>{data.notice}</Hint>}
 </Card>;
}

export default function Tools({token,paid,tokens=[],initial="watch"}){
 const [tab,setTab]=useState(initial);
 return <View>
  <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{gap:8,paddingBottom:12}}>{TABS.map(([k,l])=><Pressable key={k} accessibilityRole="tab" accessibilityState={{selected:tab===k}} onPress={()=>setTab(k)} style={[t.chip,tab===k&&t.on]}><Text style={[t.chipText,tab===k&&{color:C.text}]}>{l}</Text></Pressable>)}</ScrollView>
  {tab==="watch"&&<Watchlist token={token} tokens={tokens}/>}{tab==="journal"&&<Journal token={token} paid={paid}/>}{tab==="paper"&&<Paper token={token}/>}
  {tab==="calc"&&<Calculator/>}{tab==="fomo"&&<AntiFomo tokens={tokens}/>}{tab==="proof"&&<Proof token={token} paid={paid}/>}{tab==="dna"&&<WalletDna token={token}/>}
 </View>;
}
const t=StyleSheet.create({chip:{paddingHorizontal:14,paddingVertical:9,borderRadius:20,borderWidth:1,borderColor:C.line,backgroundColor:C.surface},on:{backgroundColor:"#2c2739",borderColor:C.purple},chipText:{color:C.muted,fontSize:12,fontWeight:"600"}});
