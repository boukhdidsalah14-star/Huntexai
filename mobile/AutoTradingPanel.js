// Spider Wallet, the delegated (unattended) trading wallet: status, limits, wallet link and stop controls.
// Every rule is enforced by the server; this screen never says ACTIVE unless the server can actually execute.
import React,{useEffect,useState} from "react";
import {View,Pressable,StyleSheet,Alert} from "react-native";
import {Text,TextInput} from "./Typography";

const LIMITS=[
 ["max_trade_usd","Maximum per trade (USD)",true],["daily_spend_limit_usd","Daily spend limit (USD)",true],
 ["max_open_positions","Maximum open positions",true],["max_slippage_bps","Maximum slippage (%)",true],
 ["min_liquidity_usd","Minimum pool liquidity (USD)",true],["stop_loss_pct","Stop loss (%)",true],
 ["take_profit_pct","Take profit (%) · optional",false],["min_score","Minimum safety score · optional",false]];

export default function AutoTradingPanel({api,authToken,paid,onConfirmIdentity}){
 const [data,setData]=useState(null),[form,setForm]=useState({}),[org,setOrg]=useState(""),[wallet,setWallet]=useState("");
 const [accepted,setAccepted]=useState(false),[busy,setBusy]=useState(false),[status,setStatus]=useState("");
 const [spider,setSpider]=useState(null);
 async function spiderCall(method){
  const response=await fetch(api+"/me/spider-wallet",{method,headers:{Authorization:"Bearer "+authToken,Accept:"application/json"}});
  const json=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(typeof json.detail==="string"?json.detail:"Request failed ("+response.status+")");
  setSpider(json);
 }
 async function call(path,method="GET",body){
  const response=await fetch(api+"/me/auto-trading"+path,{method,headers:{Authorization:"Bearer "+authToken,Accept:"application/json","Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
  const json=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(typeof json.detail==="string"?json.detail:"Request failed ("+response.status+")");
  return json;
 }
 async function load(){
  try{
   const next=await call("");
   setData(next);
   const config=next.config||{};
   setForm(Object.fromEntries(LIMITS.map(([key])=>[key,config[key]==null?"":String(key==="max_slippage_bps"?config[key]/100:config[key])])));
   setWallet(next.linked_wallet||"");
   setStatus("");
   await spiderCall("GET").catch(()=>setSpider(null));
  }catch(error){setStatus(String(error.message));}
 }
 useEffect(()=>{setData(null);setSpider(null);setAccepted(false);if(authToken)load();},[authToken]);
 async function run(work,done){
  setBusy(true);
  try{await work();await load();setStatus(done);}catch(error){setStatus(String(error.message));}
  finally{setBusy(false);}
 }
 function save(){
  const body={};
  for(const [key,label] of LIMITS){
   const text=String(form[key]||"").trim();
   if(!text){if(key==="take_profit_pct"||key==="min_score")body[key]=null;continue}
   const value=Number(text);
   if(!Number.isFinite(value)||value<=0){setStatus(label+": enter a positive number.");return}
   body[key]=key==="max_slippage_bps"?Math.round(value*100):key==="max_open_positions"?Math.floor(value):value;
  }
  run(()=>call("/config","PUT",body),"Automation limits saved.");
 }
 // Starting or resuming spends money later, so it needs the device check. Stopping never does.
 async function guarded(work,done){
  if(onConfirmIdentity&&!(await onConfirmIdentity())){setStatus("Verification not completed. Nothing changed.");return}
  run(work,done);
 }
 if(!authToken)return <Text style={p.muted}>Sign in to see automatic trading.</Text>;
 if(!data)return <View>
  <Text style={p.muted}>{status||"Loading automation status…"}</Text>
  {!!status&&<Pressable style={p.secondary} onPress={load}><Text style={p.secondaryText}>RETRY</Text></Pressable>}
 </View>;
 const running=data.engine_enabled&&data.status==="ACTIVE";
 const names={PAUSED:"NEW BUYS STOPPED",EXIT_ONLY:"EXITS ONLY",HALTED:"EMERGENCY SHUTDOWN",REVOKED:"REVOKED",EXPIRED:"EXPIRED",ACTIVE:"NOT RUNNING"};
 const headline=running?"ACTIVE":names[data.status]||"OFF";
 const open=data.open_positions||0;
 const live=["ACTIVE","PAUSED","EXIT_ONLY"].includes(data.status);
 const confirm=(title,message,onPress)=>Alert.alert(title,message,[{text:"CANCEL",style:"cancel"},{text:"CONFIRM",style:"destructive",onPress}]);
 const halt=()=>confirm("Emergency shutdown?","HUNTX stops signing everything, including stop-loss and take-profit sales. "+open+" open position(s) will be unprotected.",()=>run(()=>call("/halt","POST"),"Shut down. Nothing will be signed."));
 const revoke=()=>confirm("Revoke Spider Wallet access?","This unlinks the wallet. "+open+" open position(s) will have no stop-loss. Also remove the API user in Turnkey.",()=>run(()=>call("/revoke","POST",{confirm_unprotected:true}),"Access revoked. Also remove the API user in Turnkey."));
 const action=(label,onPress,style=p.button,textStyle=p.buttonText,disabled=false)=>
  <Pressable disabled={busy||disabled} onPress={onPress} style={[style,(busy||disabled)&&p.disabled]}><Text style={textStyle}>{label}</Text></Pressable>;
 return <View>
  <View style={p.card}>
   <Text style={p.eyebrow}>AUTOMATIC EXECUTION</Text>
   <Text style={[p.headline,{color:running?"#65efb1":"#ffc16a"}]}>{headline}</Text>
   <Text style={p.muted}>{data.notice}</Text>
   {data.status==="ACTIVE"&&!data.engine_enabled&&<Text style={p.warn}>Your authorisation is saved, but the server cannot execute right now. No automatic orders are being placed.</Text>}
   {data.status==="ACTIVE"&&!!data.expires_at&&<Text style={p.muted}>New buys end {new Date(data.expires_at).toLocaleString()}. Stop-loss and take-profit continue after that.</Text>}
   {live&&!data.exits_active&&<Text style={p.warn}>Stop-loss and take-profit are NOT running: the server cannot execute right now.</Text>}
   {live&&data.exits_active&&<Text style={p.muted}>Stop-loss and take-profit are watching {open} open position(s). A sale can still fail or fill below the stop price.</Text>}
   {(data.status==="HALTED"||data.status==="EXPIRED")&&<Text style={p.warn}>Nothing is being signed. Open positions have no stop-loss.</Text>}
   {data.status==="ACTIVE"&&action("STOP NEW BUYS",()=>run(()=>call("/pause","POST"),"New buys stopped. Exits stay on."),p.secondary,p.secondaryText)}
   {data.status==="PAUSED"&&action("RESUME NEW BUYS",()=>guarded(()=>call("/resume","POST"),"Resumed."))}
   {data.status==="HALTED"&&action("RESTORE EXITS ONLY",()=>guarded(()=>call("/resume","POST"),"Exits restored. New buys are still stopped."))}
   {live&&action("EMERGENCY SHUTDOWN",halt,p.danger,p.dangerText)}
   {data.status!=="REVOKED"&&!!data.linked_wallet&&action("REVOKE SPIDER WALLET ACCESS",revoke,p.danger,p.dangerText)}
  </View>
  <Text style={p.section}>AUTOMATION LIMITS</Text>
  {LIMITS.map(([key,label])=><View key={key}>
   <Text style={p.label}>{label}</Text>
   <TextInput value={form[key]||""} onChangeText={value=>setForm(f=>({...f,[key]:value}))} keyboardType="decimal-pad" placeholder="Not set" placeholderTextColor="#7a70a8" style={p.input}/>
  </View>)}
  {action("SAVE AUTOMATION LIMITS",save)}
  {action(data.sell_on_exit_signal?"SELL ON EXIT SIGNAL: ON":"SELL ON EXIT SIGNAL: OFF",()=>data.sell_on_exit_signal?run(()=>call("/config","PUT",{sell_on_exit_signal:false}),"Exit signals will not trigger sales."):guarded(()=>call("/config","PUT",{sell_on_exit_signal:true}),"A fresh exit signal will now sell the position."),p.secondary,p.secondaryText)}
  <Text style={p.section}>SPIDER WALLET · TURNKEY</Text>
  <Text style={p.muted}>Spider Wallet is your dedicated automated-trading wallet, separate from Phantom and the Device Wallet. Enter only its public identifiers. Never paste a private key or recovery phrase.</Text>
  {!!spider?.wallet_address&&<Text selectable style={p.muted}>Your Spider Wallet: {spider.wallet_address}</Text>}
  {!!spider?.notice&&<Text style={p.warn}>{spider.notice}</Text>}
  {spider?.can_create&&action("CREATE MY SPIDER WALLET",()=>guarded(()=>spiderCall("POST"),"Spider Wallet created."),p.button,p.buttonText,!paid)}
  <TextInput value={org} onChangeText={setOrg} autoCapitalize="none" autoCorrect={false} placeholder="Turnkey organization ID" placeholderTextColor="#7a70a8" style={p.input}/>
  <TextInput value={wallet} onChangeText={setWallet} autoCapitalize="none" autoCorrect={false} placeholder="Public Solana address" placeholderTextColor="#7a70a8" style={p.input}/>
  {action("LINK WALLET",()=>run(()=>call("/wallet","PUT",{organization_id:org.trim(),wallet_address:wallet.trim()}),"Wallet linked."),p.secondary,p.secondaryText,!paid)}
  {data.status!=="ACTIVE"&&<>
   <Pressable accessibilityRole="checkbox" accessibilityState={{checked:accepted}} onPress={()=>setAccepted(v=>!v)} style={p.check}>
    <Text style={p.checkText}>{accepted?"☑":"☐"}  I understand HUNTX will trade with real money while my phone is closed, that token checks cannot catch every scam, that stop-loss keeps selling after my authorisation expires or I stop new buys, and that I can lose it all.</Text>
   </Pressable>
   {action("ACTIVATE FOR 7 DAYS",()=>guarded(()=>call("/activate","POST",{session_wallet:data.linked_wallet,acknowledge_risk:true}),"Activated."),p.button,p.buttonText,!paid||!accepted||!data.engine_enabled||!data.linked_wallet)}
  </>}
  <Text style={p.status}>{status}</Text>
  <Text style={p.section}>RECENT AUTOMATIC ORDERS</Text>
  {(data.jobs||[]).map(job=><View key={job.id} style={p.job}>
   <Text style={p.jobTitle}>{job.side} · {String(job.mint).slice(0,8)}… · {job.status}</Text>
   {!!job.detail&&<Text style={p.muted}>{job.detail}</Text>}
  </View>)}
  {!(data.jobs||[]).length&&<Text style={p.muted}>No automatic orders yet.</Text>}
  {action("REFRESH",load,p.secondary,p.secondaryText)}
 </View>;
}

const p=StyleSheet.create({
 card:{padding:14,borderRadius:14,borderWidth:1,borderColor:"#7a70a8",backgroundColor:"#17141f",marginTop:14},
 eyebrow:{color:"#968dbd",fontSize:9,fontWeight:"900",letterSpacing:1.5},
 headline:{fontSize:20,fontWeight:"900",marginVertical:6},
 muted:{color:"#968dbd",fontSize:11,lineHeight:17,marginTop:4},
 warn:{color:"#ffc16a",fontSize:11,lineHeight:17,marginTop:8},
 section:{color:"#d9ccff",fontWeight:"900",letterSpacing:1.6,marginTop:22,marginBottom:8,fontSize:10},
 label:{color:"#f6f3ff",fontSize:11,fontWeight:"600",marginTop:8},
 input:{color:"#f6f3ff",backgroundColor:"#0c0a12",borderColor:"#2c2739",borderWidth:1,borderRadius:14,padding:13,marginTop:8,fontSize:13},
 button:{backgroundColor:"#9d5cff",padding:15,borderRadius:14,alignItems:"center",marginTop:12},
 buttonText:{color:"#17141f",fontWeight:"900",fontSize:11},
 secondary:{backgroundColor:"#221e2e",padding:14,borderRadius:14,alignItems:"center",marginTop:12},
 secondaryText:{color:"#7dd3fc",fontWeight:"900",fontSize:11},
 danger:{borderWidth:1,borderColor:"#ff6680",padding:14,borderRadius:14,alignItems:"center",marginTop:12},
 dangerText:{color:"#ff9aab",fontWeight:"900",fontSize:11},
 disabled:{opacity:.45},
 check:{marginTop:16},
 checkText:{color:"#d9ccff",fontSize:11,lineHeight:17},
 status:{color:"#7dd3fc",fontSize:11,marginTop:10},
 job:{paddingVertical:10,borderBottomWidth:1,borderBottomColor:"#2c2739"},
 jobTitle:{color:"#f6f3ff",fontSize:11,fontWeight:"600"}
});
