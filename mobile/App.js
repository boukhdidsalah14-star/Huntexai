import "./setupPolyfill";
import {Buffer} from "buffer";
import * as ExpoLinking from "expo-linking";
import {PhantomProvider,usePhantom} from "@phantom/react-native-wallet-sdk";
import {Connection,Keypair,PublicKey,SystemProgram,TransactionMessage,VersionedTransaction,LAMPORTS_PER_SOL} from "@solana/web3.js";
import React,{useState,useEffect,useRef} from "react";
import {SafeAreaView,ScrollView,View,Image,Pressable,Linking,BackHandler,StyleSheet,Animated,Easing,Modal,Share} from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import * as SecureStore from "expo-secure-store";
import * as Notifications from "expo-notifications";
import * as LocalAuthentication from "expo-local-authentication";
import Constants from "expo-constants";
import * as Speech from "expo-speech";
import {StatusBar} from "expo-status-bar";
import {ExpoSpeechRecognitionModule,useSpeechRecognitionEvent} from "expo-speech-recognition";
import { Alert, AppState, Platform } from "react-native";
import { WebView } from "react-native-webview";
import DeleteAccount from "./DeleteAccount";
import NavBar from "./NavBar";
import {LinearGradient} from "expo-linear-gradient";
import Icon from "./Icon";
import {G} from "./theme";
import CRAWLER_HTML from "./crawlerHtml";
import TREND_MEMECOIN_CRAWLER_HTML from "./trendMemecoinCrawlerHtml";
import X_SOCIAL_CRAWLER_HTML from "./xSocialCrawlerHtml";
import GLOBAL_SEARCH_CRAWLER_HTML from "./globalSearchCrawlerHtml";
import WALLET_RESEARCH_CRAWLER_HTML from "./walletResearchCrawlerHtml";
import Home from "./Home";
import Tools from "./Tools";
import CandleChart from "./CandleChart";
import BubbleMap from "./BubbleMap";
import AutoTradingPanel from "./AutoTradingPanel";
import AVATAR_HTML from "./avatarHtml";
import {Text,TextInput} from "./Typography";
import {trialReminderTimes,TRIAL_REMINDER_PREFIX} from "./trialReminders";

Notifications.setNotificationHandler({handleNotification:async()=>({shouldShowAlert:true,shouldPlaySound:true,shouldSetBadge:false})});

const standard=["AI Spider Search Engine","Meme Coin Discovery","Trend-to-Memecoin Discovery","Wallet Analysis","Token Research","Market Intelligence","Portfolio Tools"];
const premium=["Trading Signals","Automatic Trading","Advanced Trading","Premium Analytics"];
const nodes=[{x:9,y:24},{x:25,y:70},{x:42,y:24},{x:59,y:70},{x:76,y:24},{x:92,y:70}];
const featuredCoins=[
 {symbol:"SHIB",logo:"https://assets.coingecko.com/coins/images/11939/large/shiba.png"},
 {symbol:"DOGE",logo:"https://assets.coingecko.com/coins/images/5/large/dogecoin.png"},
 {symbol:"FLOKI",logo:"https://assets.coingecko.com/coins/images/16746/large/PNG_image.png"},
 {symbol:"PEPE",logo:"https://assets.coingecko.com/coins/images/29850/large/pepe-token.jpeg"},
 {symbol:"BONK",logo:"https://assets.coingecko.com/coins/images/28600/large/bonk.jpg"},
 {symbol:"WIF",logo:"https://assets.coingecko.com/coins/images/33566/large/dogwifhat.jpg"}
];

function TokenLogo({uri,style,fallback=null}){
 const [failed,setFailed]=useState(null);
 return uri&&failed!==uri?<Image source={{uri}} style={style} onError={()=>setFailed(uri)}/>:fallback;
}
function BrandLogo(){return <View style={s.brandRow}><Image source={require("./assets/huntx-icon.png")} style={s.appMark} resizeMode="contain"/><Text style={s.logo}>HUNTX <Text style={{color:"#7dd3fc"}}>AI</Text></Text></View>;}

function SpiderRadar({tokens=[],records=null,mode="token",height=300,status="",busy=false}){
 // The original crawler (web/spider-crawler.html) is embedded in the app bundle via crawlerHtml.js,
 // so the installed APK never depends on a remote page or a stale WebView cache.
 const webRef=useRef(null);
 const [loaded,setLoaded]=useState(false);
 const feed=Array.isArray(records)?records:tokens;
 const payload=JSON.stringify(feed.slice(0,100)).replace(/</g,"\\u003c").replace(/\u2028|\u2029/g,"");
 const isError=/error|unavailable|failed|timed out|not configured|ended|required/i.test(status||"");
 const label=busy?"SEARCHING LIVE SOURCES…":(status||"");
 const sendFeed=()=>webRef.current?.injectJavaScript(`if(window.huntxSetStatus){window.huntxSetStatus(${JSON.stringify(label)},${isError&&!busy});}if(window.huntxSetDiscoveries){window.huntxSetDiscoveries(${payload},${JSON.stringify(mode)});}true;`);
 const latestFeed=useRef(sendFeed);latestFeed.current=sendFeed;
 useEffect(()=>{if(loaded)sendFeed()},[loaded,records,tokens,mode,status,busy]);
 return <View style={{height,width:"100%",overflow:"hidden",borderRadius:14,backgroundColor:"#000",borderWidth:1,borderColor:"#2e2054"}}>
  <WebView ref={webRef} source={{html:CRAWLER_HTML,baseUrl:"about:blank"}} style={{backgroundColor:"#000"}} javaScriptEnabled domStorageEnabled={false} scrollEnabled={false} bounces={false} originWhitelist={["about:*","data:*"]} onShouldStartLoadWithRequest={req=>req.url==="about:blank"||req.url.startsWith("data:")} onLoadEnd={()=>{setLoaded(true);setTimeout(()=>latestFeed.current(),120)}} />
 </View>;
}

function TrendMemecoinRadar({query,status,report,busy}){
 const webRef=useRef(null);
 const [loaded,setLoaded]=useState(false);
 const payload=JSON.stringify(report||null).replace(/</g,"\\u003c");
 const send=()=>webRef.current?.injectJavaScript("if(window.huntxTrendCrawlerSet){window.huntxTrendCrawlerSet("+JSON.stringify(query||"")+","+JSON.stringify(busy?"CRAWLING PUBLIC SOURCES…":status||"TREND CRAWLER · STANDBY")+","+payload+");}true;");
 const latest=useRef(send);latest.current=send;
 useEffect(()=>{if(loaded)send()},[loaded,query,status,report,busy]);
 return <View style={{height:300,width:"100%",overflow:"hidden",borderRadius:14,backgroundColor:"#05030b",borderWidth:1,borderColor:"#3d2864"}}>
  <WebView ref={webRef} source={{html:TREND_MEMECOIN_CRAWLER_HTML,baseUrl:"about:blank"}} style={{backgroundColor:"#05030b"}} javaScriptEnabled domStorageEnabled={false} scrollEnabled={false} bounces={false} originWhitelist={["about:*","data:*"]} onShouldStartLoadWithRequest={req=>req.url==="about:blank"||req.url.startsWith("data:")} onLoadEnd={()=>{setLoaded(true);setTimeout(()=>latest.current(),120)}}/>
 </View>;
}

function IndependentCrawlerRadar({html,records=[],status="",busy=false,height=300}){
 const webRef=useRef(null);
 const [loaded,setLoaded]=useState(false);
 const payload=JSON.stringify(Array.isArray(records)?records.slice(0,100):[]).replace(/</g,"\\u003c");
 const send=()=>webRef.current?.injectJavaScript("if(window.huntxCrawlerSet){window.huntxCrawlerSet("+payload+","+JSON.stringify(status||"") +","+JSON.stringify(!!busy)+");}true;");
 const latest=useRef(send);latest.current=send;
 useEffect(()=>{if(loaded)send()},[loaded,records,status,busy]);
 return <View style={{height,width:"100%",overflow:"hidden",borderRadius:14,backgroundColor:"#05030b",borderWidth:1,borderColor:"#3d2864"}}>
  <WebView ref={webRef} source={{html,baseUrl:"about:blank"}} style={{backgroundColor:"#05030b"}} javaScriptEnabled domStorageEnabled={false} scrollEnabled={false} bounces={false} originWhitelist={["about:*","data:*"]} onShouldStartLoadWithRequest={req=>req.url==="about:blank"||req.url.startsWith("data:")} onLoadEnd={()=>{setLoaded(true);setTimeout(()=>latest.current(),120)}}/>
 </View>;
}

function SubTabs({tabs,value,onChange}){
 return <View style={s.subTabs}>{tabs.map(([key,label])=><Pressable key={key} accessibilityRole="tab" accessibilityState={{selected:value===key}} onPress={()=>onChange(key)} style={[s.subTab,value===key&&s.subTabActive]}><Text numberOfLines={1} adjustsFontSizeToFit style={[s.subTabText,value===key&&s.subTabTextActive]}>{label}</Text></Pressable>)}</View>;
}

function CommandOrb({identity,avatar,listening,busy,speaking}){
 const webRef=useRef(null);
 const [loaded,setLoaded]=useState(false);
 const palette=identity==="OVERLORD"?["#ff4d5e","#8b1e3f"]:identity==="JARVIS"?["#38bdf8","#9d5cff"]:["#38bdf8","#9d5cff"];
 const mode=speaking?"speaking":busy?"busy":listening?"listening":"idle";
 const send=()=>webRef.current?.injectJavaScript(`if(window.huntxAvatar)window.huntxAvatar(${JSON.stringify({avatar,a:palette[0],b:palette[1],mode})});true;`);
 const latest=useRef(send);latest.current=send;
 useEffect(()=>{if(loaded)send()},[loaded,identity,avatar,mode]);
 return <View style={{alignItems:"center",paddingVertical:12}}>
  <View style={{width:"100%",height:320,borderRadius:24,overflow:"hidden",backgroundColor:"#05030b"}}>
   <WebView ref={webRef} source={{html:AVATAR_HTML,baseUrl:"about:blank"}} style={{backgroundColor:"#05030b"}} javaScriptEnabled scrollEnabled={false} bounces={false} originWhitelist={["about:*","data:*"]} onShouldStartLoadWithRequest={req=>req.url==="about:blank"||req.url.startsWith("data:")} onLoadEnd={()=>{setLoaded(true);setTimeout(()=>latest.current(),120)}}/>
  </View>
  <Text style={{color:palette[0],fontSize:11,fontWeight:"900",letterSpacing:3,marginTop:8}}>{speaking?"SPEAKING":busy?"PROCESSING":listening?"LISTENING":"STANDING BY"}</Text>
 </View>;
}

const API="https://huntx-ai-api.onrender.com";
const MORE=[["wallet","Wallets","Analysis, portfolio and spider wallet"],["signals","Signals","Setups and history"],["command","AI Assistant","Robot chat with voice: Neural, Atlas, Vexor"],["tools","Trading tools","Watchlist, journal, paper, calculator, Anti-FOMO, proof, Wallet DNA"],["twitter","X search","Public posts about tokens"],["global","Global search","Tokens and posts together"],["trends","Trend intelligence","Public RSS narratives with source evidence"],["trendlab","Trend-to-Memecoin","Discover viral subjects and coin concepts"],["account","Account","Plan, security and notifications"]];
// Stops this device receiving the signed-out account's alerts. Best effort: sign-out must work offline.
async function unregisterPush(authToken){
 try{
  const pushToken=await AsyncStorage.getItem("huntx_push_token");
  if(!pushToken||!authToken)return;
  await fetch(API+"/me/push/register?token="+encodeURIComponent(pushToken),{method:"DELETE",headers:{Authorization:"Bearer "+authToken}});
  await AsyncStorage.removeItem("huntx_push_token");
 }catch(error){}
}
const MORE_ICONS={wallet:"wallet-outline",signals:"lightning-bolt-outline",command:"robot-happy-outline",tools:"toolbox-outline",twitter:"post-outline",global:"earth",trends:"chart-timeline-variant",trendlab:"creation",account:"shield-account-outline"};
const CHAIN_LABELS={solana:"SOLANA",ethereum:"ETHEREUM",bsc:"BNB SMART CHAIN"};

// Trading switch, per-chain limits and the ETH/BNB wallet handoff. All limits are enforced by the server.
function TradingControls({authToken,paid,biometricEnabled,onConfirmIdentity}){
 const [stopped,setStopped]=useState(null),[chains,setChains]=useState({}),[status,setStatus]=useState("");
 const [chain,setChain]=useState("ethereum"),[token,setToken]=useState(""),[amount,setAmount]=useState(""),[busy,setBusy]=useState(false);
 async function call(path,method="GET",body){
  const response=await fetch(API+path,{method,headers:{Authorization:"Bearer "+authToken,Accept:"application/json","Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
  const data=await response.json();
  if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:(data.detail?.message||"Request failed"));
  return data;
 }
 async function load(){
  try{
   const stop=await call("/me/trading/emergency-stop");setStopped(!!stop.active);
   if(!paid)return;
   const data=await call("/me/risk-settings/chains");
   setChains(Object.fromEntries(data.chains.map(c=>[c.chain,{enabled:c.enabled,max:c.max_trade_usd==null?"":String(c.max_trade_usd),slip:c.max_slippage_bps==null?"":String(c.max_slippage_bps/100)}])));
  }catch(error){setStatus(String(error.message));}
 }
 useEffect(()=>{setStopped(null);setChains({});if(authToken)load();},[authToken,paid]);
 async function setStop(active){
  try{
   if(!active&&biometricEnabled&&!(await onConfirmIdentity())){setStatus("Verification not completed. Trading stays stopped.");return}
   await call("/me/trading/emergency-stop","POST",{active});setStopped(active);setStatus(active?"New buys are blocked. Sells stay available.":"Buys are enabled again.");
  }catch(error){setStatus(String(error.message));}
 }
 const edit=(name,patch)=>setChains(all=>({...all,[name]:{...all[name],...patch}}));
 async function saveChain(name){
  const c=chains[name];
  const bps=c.slip.trim()===""?null:Math.round(Number(c.slip)*100);
  if(bps!==null&&!Number.isFinite(bps)){setStatus("Enter slippage as a percentage, for example 1 or 2.5.");return}
  try{await call("/me/risk-settings/chains/"+name,"PUT",{enabled:c.enabled,max_trade_usd:c.max.trim()||null,max_slippage_bps:bps});setStatus(CHAIN_LABELS[name]+" settings saved.");}
  catch(error){setStatus(String(error.message));}
 }
 async function openSigningPage(side){
  setBusy(true);
  try{
   if(biometricEnabled&&!(await onConfirmIdentity())){setStatus("Verification not completed. No link was created.");return}
   const session=await call("/me/trading/evm/session","POST",{chain,side,token_address:token.trim(),amount:amount.trim()});
   await Share.share({message:API+session.path});
   setStatus("Open this link in your wallet app's browser (MetaMask or Trust Wallet) within 10 minutes. Do not send it to anyone else.");
  }catch(error){setStatus(String(error.message));}
  finally{setBusy(false);}
 }
 if(!authToken)return <Text style={s.mutedSmall}>Sign in to use the trading switch and per-chain limits.</Text>;
 return <View>
  <Text style={s.section}>TRADING SWITCH</Text>
  <Pressable disabled={stopped===null} onPress={()=>setStop(!stopped)} style={[s.button,{opacity:stopped===null?0.45:1,backgroundColor:stopped?"#6d263e":"#9d5cff"}]}><Text style={[s.btnText,stopped&&{color:"#ffe4ea"}]}>{stopped===null?"CHECKING…":stopped?"BUYING STOPPED · TAP TO ENABLE":"BUYING ENABLED · TAP TO STOP"}</Text></Pressable>
  {paid&&Object.keys(chains).map(name=><View key={name} style={[s.statusPanel,{marginTop:10}]}>
   <Pressable onPress={()=>edit(name,{enabled:!chains[name].enabled})}><Text style={s.feature}>{CHAIN_LABELS[name]} · {chains[name].enabled?"ON":"OFF"} (tap to change)</Text></Pressable>
   <TextInput value={chains[name].max} onChangeText={v=>edit(name,{max:v})} keyboardType="decimal-pad" placeholder="Max USD per trade (empty = global limit)" placeholderTextColor="#7a70a8" style={s.input}/>
   <TextInput value={chains[name].slip} onChangeText={v=>edit(name,{slip:v})} keyboardType="decimal-pad" placeholder="Slippage % (empty = 1%)" placeholderTextColor="#7a70a8" style={s.input}/>
   <Pressable style={s.button} onPress={()=>saveChain(name)}><Text style={s.btnText}>SAVE {CHAIN_LABELS[name]}</Text></Pressable>
  </View>)}
  {paid&&<View style={[s.statusPanel,{marginTop:10}]}>
   <Text style={s.statusEyebrow}>ETHEREUM + BNB · SIGN IN YOUR OWN WALLET</Text>
   <View style={{flexDirection:"row",gap:8,marginTop:8}}>{["ethereum","bsc"].map(name=><Pressable key={name} onPress={()=>setChain(name)} style={{paddingVertical:8,paddingHorizontal:12,borderRadius:8,borderWidth:1,borderColor:chain===name?"#9d5cff":"#2e2054"}}><Text style={s.feature}>{CHAIN_LABELS[name]}</Text></Pressable>)}</View>
   <TextInput value={token} onChangeText={setToken} autoCapitalize="none" autoCorrect={false} placeholder="Token contract address (0x…)" placeholderTextColor="#7a70a8" style={s.input}/>
   <TextInput value={amount} onChangeText={setAmount} keyboardType="decimal-pad" placeholder="BUY: ETH/BNB to spend · SELL: token quantity" placeholderTextColor="#7a70a8" style={s.input}/>
   <Pressable disabled={busy} style={s.button} onPress={()=>openSigningPage("BUY")}><Text style={s.btnText}>CREATE BUY LINK</Text></Pressable>
   <Pressable disabled={busy} style={[s.button,{marginTop:6,backgroundColor:"#171030"}]} onPress={()=>openSigningPage("SELL")}><Text style={[s.btnText,{color:"#7dd3fc"}]}>CREATE SELL LINK</Text></Pressable>
  </View>}
  <Text style={s.scanStatus}>{status}</Text>
 </View>;
}

// Price alert levels. The server checks them and only notifies; it never sells.
function AlertLevels({authToken,paid,trade}){
 const fields=trade?["stop_loss_pct","take_profit_pct"]:["stop_loss_pct","take_profit_pct","pnl_step_pct"];
 const labels={stop_loss_pct:"Stop-loss alert % below entry",take_profit_pct:"Take-profit alert % above entry",pnl_step_pct:"P/L update every % (optional)"};
 const [draft,setDraft]=useState({}),[status,setStatus]=useState("");
 async function call(path,method="GET",body){
  const response=await fetch(API+path,{method,headers:{Authorization:"Bearer "+authToken,Accept:"application/json","Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
  const data=await response.json();
  if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Request failed");
  return data;
 }
 const asDraft=data=>Object.fromEntries(fields.map(name=>[name,data[name]==null?"":String(data[name])]));
 useEffect(()=>{
  setDraft({});setStatus("");
  if(!authToken||!paid||trade)return;
  call("/me/alerts/settings").then(data=>setDraft(asDraft(data))).catch(error=>setStatus(String(error.message)));
 },[authToken,paid,trade?.id]);
 async function save(){
  try{
   const body=Object.fromEntries(fields.map(name=>[name,(draft[name]||"").trim()||null]));
   await call(trade?"/me/alerts/positions/"+trade.id:"/me/alerts/settings","PUT",body);
   setStatus("Alert levels saved. Alerts notify you; nothing is sold automatically.");
  }catch(error){setStatus(String(error.message));}
 }
 if(!authToken||!paid)return null;
 return <View style={[s.statusPanel,{marginTop:10}]}>
  <Text style={s.statusEyebrow}>{trade?"ALERTS FOR THIS POSITION ONLY":"PRICE ALERTS"}</Text>
  {fields.map(name=><TextInput key={name} value={draft[name]||""} onChangeText={value=>setDraft(all=>({...all,[name]:value}))} keyboardType="decimal-pad" placeholder={labels[name]} placeholderTextColor="#7a70a8" style={s.input}/>)}
  <Pressable style={s.button} onPress={save}><Text style={s.btnText}>SAVE ALERT LEVELS</Text></Pressable>
  <Text style={s.scanStatus}>{status}</Text>
 </View>;
}

// USDT TRC-20 subscription checkout. The backend verifies the exact TRON transfer before granting premium.
function SubscriptionControls({authToken,paid}){
 const [plan,setPlan]=useState(null),[subscription,setSubscription]=useState(null),[history,setHistory]=useState([]),[invoice,setInvoice]=useState(null),[txHash,setTxHash]=useState(""),[busy,setBusy]=useState(false),[status,setStatus]=useState("");
 async function call(path,method="GET",body){
  const response=await fetch(API+path,{method,headers:{Authorization:"Bearer "+authToken,Accept:"application/json","Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:(data.detail?.message||"Billing request failed"));
  return data;
 }
 async function refresh(){
  if(!authToken)return;
  const results=await Promise.allSettled([call("/billing/tron/plan"),call("/billing/subscription"),call("/billing/history")]);
  if(results[0].status==="fulfilled")setPlan(results[0].value);
  if(results[1].status==="fulfilled")setSubscription(results[1].value);
  if(results[2].status==="fulfilled")setHistory(results[2].value.items||[]);
  const failed=results.find(x=>x.status==="rejected");
  if(failed)setStatus(String(failed.reason?.message||"Could not load billing status."));
 }
 useEffect(()=>{setPlan(null);setSubscription(null);setHistory([]);setInvoice(null);setTxHash("");setStatus("");refresh();},[authToken]);
 async function createInvoice(){
  setBusy(true);setStatus("Creating a USDT TRC-20 invoice…");
  try{const value=await call("/billing/tron/invoice","POST",{});setInvoice(value);setTxHash("");setStatus("Invoice ready. Send the exact USDT amount on TRON (TRC-20) only.");}
  catch(error){setStatus(String(error.message));}
  finally{setBusy(false);}
 }
 async function sharePaymentDetails(){
  if(!invoice)return;
  const message="HUNTX Premium · "+invoice.amount+" USDT\nNetwork: TRON (TRC-20)\nRecipient: "+invoice.pay_to+"\nUSDT contract: "+invoice.token_contract+"\nReference: "+invoice.reference+"\nExpires: "+invoice.expires_at+"\n"+invoice.instructions+"\nNever send USDT on ERC-20, BEP-20 or another network.";
  try{await Share.share({message});setStatus("Payment details shared. Complete the transfer on TRON (TRC-20), then paste its transaction hash below.");}
  catch(error){setStatus(String(error.message||"Could not open the share sheet. Use the selectable invoice details above."));}
 }
 async function verifyPayment(){
  if(!invoice)return;
  if(!/^[0-9a-fA-F]{64}$/.test(txHash.trim().replace(/^0x/i,""))){setStatus("Enter the 64-character TRON transaction hash.");return;}
  setBusy(true);setStatus("VERIFYING FINALIZED TRON TRANSFER…");
  try{
   const result=await call("/billing/tron/submit","POST",{reference:invoice.reference,tx_hash:txHash.trim()});
   setStatus(result.status==="PAID"?"USDT payment verified. Premium access is active.":(result.message||"Payment has not been verified. Check the transaction and try again."));
   if(result.status==="PAID"){setInvoice(null);setTxHash("");await refresh();}
  }catch(error){setStatus(String(error.message));}
  finally{setBusy(false);}
 }
 if(!authToken)return null;
 return <View style={[s.statusPanel,{marginTop:12}]}>
  <Text style={s.statusEyebrow}>HUNTX PREMIUM · USDT ON TRON (TRC-20)</Text>
  <Text style={s.statusTitle}>{subscription?.active?"PREMIUM ACTIVE · "+Number(subscription.days_left||0).toFixed(1)+" DAYS LEFT":plan?.configured===false?"PAYMENTS NOT CONFIGURED":"SUBSCRIPTION CHECKOUT"}</Text>
  <Text style={s.mutedSmall}>{plan?.configured?("Plan: "+plan.price+" USDT for "+plan.days+" days · "+plan.network+". One-time payment; no automatic charges."):plan?.message||"Checking the configured USDT TRC-20 subscription plan…"}</Text>
  {subscription?.active&&<Text style={s.mutedSmall}>Access until {subscription.paid_until?new Date(subscription.paid_until).toLocaleString():"the recorded expiry"}.</Text>}
  {invoice?<View style={{marginTop:10,padding:10,borderRadius:9,borderWidth:1,borderColor:"#7a70a8",backgroundColor:"#0e0a1c"}}>
   <Text style={s.feature}>INVOICE · {invoice.amount} USDT</Text>
   <Text style={s.mutedSmall}>Network: TRON (TRC-20) only</Text>
   <Text selectable style={s.mutedSmall}>Recipient: {invoice.pay_to}</Text>
   <Text selectable style={s.mutedSmall}>USDT contract: {invoice.token_contract}</Text>
   <Text selectable style={s.mutedSmall}>Reference: {invoice.reference}</Text>
   <Text style={s.mutedSmall}>Expires: {invoice.expires_at}</Text>
   <Text style={s.mutedSmall}>{invoice.instructions}</Text>
   <Text style={{color:"#ffb36b",fontSize:10,fontWeight:"800",marginTop:6}}>Do not use ERC-20, BEP-20, Solana or another network. HUNTX verifies only the exact TRC-20 transfer.</Text>
   <Pressable disabled={busy} style={[s.button,{marginTop:8}]} onPress={sharePaymentDetails}><Text style={s.btnText}>SHARE PAYMENT DETAILS</Text></Pressable>
   <TextInput value={txHash} onChangeText={setTxHash} autoCapitalize="none" autoCorrect={false} placeholder="Paste TRON transaction hash (64 characters)" placeholderTextColor="#7a70a8" style={[s.input,{marginTop:10}]}/>
   <Pressable disabled={busy||!txHash.trim()} style={[s.button,{marginTop:6,backgroundColor:"#171030",opacity:busy||!txHash.trim()?0.5:1}]} onPress={verifyPayment}><Text style={[s.btnText,{color:"#7dd3fc"}]}>{busy?"VERIFYING…":"I PAID · VERIFY TRON HASH"}</Text></Pressable>
  </View>:<Pressable disabled={busy||plan?.configured!==true} style={[s.button,{marginTop:10,opacity:busy||plan?.configured!==true?0.45:1}]} onPress={createInvoice}><Text style={s.btnText}>{busy?"PLEASE WAIT…":subscription?.active?"CREATE RENEWAL INVOICE":"GET PREMIUM · CREATE USDT INVOICE"}</Text></Pressable>}
  <Pressable disabled={busy} onPress={refresh} style={{alignSelf:"flex-start",paddingVertical:9}}><Text style={{color:"#7dd3fc",fontSize:10,fontWeight:"900"}}>REFRESH BILLING STATUS</Text></Pressable>
  <Text style={s.scanStatus}>{status}</Text>
  {!!history.length&&<View style={{marginTop:8}}><Text style={s.statusEyebrow}>PAYMENT HISTORY</Text>{history.slice(0,5).map((item,i)=><View key={item.reference||i} style={{paddingVertical:6,borderTopWidth:1,borderTopColor:"#2e2054"}}><Text style={s.feature}>{item.amount} {item.currency||"USDT"} · {item.status}</Text><Text style={s.mutedSmall}>{item.network||"Payment network"} · {item.reference}</Text></View>)}</View>}
  <Text style={s.mutedSmall}>Never send a seed phrase or private key. HUNTX does not charge automatically. Do not pay an invoice twice; verify its status first.</Text>
 </View>;
}

async function cancelTrialSignalReminders(){
 try{
  const scheduled=await Notifications.getAllScheduledNotificationsAsync();
  for(const item of scheduled){if(item.content?.data?.huntxTrialSlot||String(item.identifier).startsWith(TRIAL_REMINDER_PREFIX))await Notifications.cancelScheduledNotificationAsync(item.identifier);}
 }catch(error){}
}

function AppContent({biometricEnabled=false,onEnableBiometric=async()=>{},onDisableBiometric=async()=>{},onConfirmIdentity=async()=>true}){
 const {phantom,isLoggedIn,addresses,showLoginOptions,logout}=usePhantom();
 const phantomSdkReady=!!process.env.EXPO_PUBLIC_PHANTOM_SDK_KEY;
 const [tradeTokenMint,setTradeTokenMint]=useState("");
 const [tradeAmountUsd,setTradeAmountUsd]=useState("2");
 const [tradeTokenAmount,setTradeTokenAmount]=useState("");
 const [tradeOrderBusy,setTradeOrderBusy]=useState(false);
 const [tradeOrderStatus,setTradeOrderStatus]=useState("CONNECT A SOLANA WALLET TO PREPARE A VERIFIED ORDER.");
 useEffect(()=>{const address=addresses?.find?.(x=>x?.solana)?.solana||addresses?.[0]?.solana||"";setWalletAddress(address)},[addresses]);
 const [activeTab,setActiveTab]=useState("home");
 const [toolsTab,setToolsTab]=useState("watch");
 const [globalQuery,setGlobalQuery]=useState("");
 const [globalResults,setGlobalResults]=useState([]);
 const [globalStatus,setGlobalStatus]=useState("");
 const [globalBusy,setGlobalBusy]=useState(false);
 const [globalHistory,setGlobalHistory]=useState([]);
 const [trendReport,setTrendReport]=useState(null);
 const [trendStatus,setTrendStatus]=useState("PUBLIC RSS TREND CRAWLER · READY");
 const [trendBusy,setTrendBusy]=useState(false);
 const [trendSubjectQuery,setTrendSubjectQuery]=useState("");
 const [trendSubjectReport,setTrendSubjectReport]=useState(null);
 const [trendSubjectStatus,setTrendSubjectStatus]=useState("TREND-TO-MEMECOIN CRAWLER · READY");
 const [trendSubjectBusy,setTrendSubjectBusy]=useState(false);
 useEffect(()=>{Promise.all([["huntx_global_search_history_v1",setGlobalHistory],["huntx_x_search_history_v1",setXSearchHistory],["huntx_wallet_search_history_v1",setWalletSearchHistory]].map(async([key,setter])=>{try{const raw=await AsyncStorage.getItem(key);if(raw){const rows=JSON.parse(raw);if(Array.isArray(rows))setter(rows.slice(0,10));}}catch(error){}}));},[]);
 const [trendSubjectHistory,setTrendSubjectHistory]=useState([]);
 useEffect(()=>{AsyncStorage.getItem("huntx_trend_memecoin_history_v1").then(raw=>{if(!raw)return;const rows=JSON.parse(raw);if(Array.isArray(rows))setTrendSubjectHistory(rows.slice(0,12));}).catch(()=>{});},[]);
 const [providerHealth,setProviderHealth]=useState(null),[providerHealthStatus,setProviderHealthStatus]=useState("NOT CHECKED"),[providerHealthBusy,setProviderHealthBusy]=useState(false);
 const [xQuery,setXQuery]=useState('$SOL meme coin');
 const [xPosts,setXPosts]=useState([]);
 const [xStatus,setXStatus]=useState("");
 const [xBusy,setXBusy]=useState(false);
 const [xSearchHistory,setXSearchHistory]=useState([]);
 const [spiderQuery,setSpiderQuery]=useState('');
 const [crawlerTokens,setCrawlerTokens]=useState([]);
 const [crawlerStatus,setCrawlerStatus]=useState("SIGN IN ON THE ACCOUNT TAB TO START LIVE DISCOVERY");
 const [crawlerBusy,setCrawlerBusy]=useState(false);
 const autoScanRef=useRef(()=>{}),pendingScanRef=useRef(false);
 const [marketMode,setMarketMode]=useState("gain");
 const [selectedToken,setSelectedToken]=useState(null);
 const [selectedTimeframe,setSelectedTimeframe]=useState("1h");
 const [chartCandles,setChartCandles]=useState([]);
 const [chartStatus,setChartStatus]=useState("");

 const [backtestResults,setBacktestResults]=useState({});
 const [liveSignals,setLiveSignals]=useState([]);
 const [signalHistory,setSignalHistory]=useState([]),[signalHistoryStatus,setSignalHistoryStatus]=useState("SIGNAL HISTORY SYNCS WITH PREMIUM ACCESS");
 const [tradeHistory,setTradeHistory]=useState([]),[tradeHistoryStatus,setTradeHistoryStatus]=useState("PREMIUM ACCOUNT REQUIRED");
 const [selectedTrade,setSelectedTrade]=useState(null),[tradeTimeframe,setTradeTimeframe]=useState("15m"),[tradeCandles,setTradeCandles]=useState([]),[tradeChartStatus,setTradeChartStatus]=useState("");
 const [signalStatus,setSignalStatus]=useState("PREMIUM ACCESS REQUIRED");
 const [signalBusy,setSignalBusy]=useState(false);
 const [signalTimeframe,setSignalTimeframe]=useState("1h");
 const [backtestBusy,setBacktestBusy]=useState({});
 const [tokenOnchainInfo,setTokenOnchainInfo]=useState(null),[tokenOnchainStatus,setTokenOnchainStatus]=useState("");
 const [dangerScan,setDangerScan]=useState(null),[dangerScanStatus,setDangerScanStatus]=useState("DANGER SCAN NOT RUN"),[dangerScanBusy,setDangerScanBusy]=useState(false);
 const [walletAddress,setWalletAddress]=useState('');
 const [walletChain,setWalletChain]=useState("solana");
 const [walletData,setWalletData]=useState(null);
 const [walletStatus,setWalletStatus]=useState('');
 const [walletBusy,setWalletBusy]=useState(false);
 const [walletSearchHistory,setWalletSearchHistory]=useState([]);
 const [walletMode,setWalletMode]=useState("analysis");
 const [spiderTab,setSpiderTab]=useState("overview");
 const [performance,setPerformance]=useState(null),[performanceStatus,setPerformanceStatus]=useState("");
 const [autoTab,setAutoTab]=useState("trade");
 const [spiderWalletAddress,setSpiderWalletAddress]=useState("");
 const [spiderWalletSecret,setSpiderWalletSecret]=useState("");
 const [spiderWalletBalance,setSpiderWalletBalance]=useState(null);
 const [spiderWalletBusy,setSpiderWalletBusy]=useState(false);
 const [spiderWalletStatus,setSpiderWalletStatus]=useState("SPIDER WALLET NOT CREATED ON THIS DEVICE");
 const [spiderWalletShowKey,setSpiderWalletShowKey]=useState(false);
 const [spiderWalletData,setSpiderWalletData]=useState(null);
 const [spiderTradeMint,setSpiderTradeMint]=useState("");
 const [spiderTradeUsd,setSpiderTradeUsd]=useState("");
 const [spiderTradeTokenAmount,setSpiderTradeTokenAmount]=useState("");
 const [spiderTradeBusy,setSpiderTradeBusy]=useState(false);
 const [spiderTradeStatus,setSpiderTradeStatus]=useState("SPIDER WALLET SWAPS REQUIRE PREMIUM ACCESS AND A CONFIGURED JUPITER API KEY.");
 const [spiderImportText,setSpiderImportText]=useState("");
 const [spiderSendAddress,setSpiderSendAddress]=useState("");
 const [spiderSendAmount,setSpiderSendAmount]=useState("");
 const [spiderSendBusy,setSpiderSendBusy]=useState(false);
 const [spiderSendStatus,setSpiderSendStatus]=useState("");
 const [portfolio,setPortfolio]=useState([]);
 const [portfolioSymbol,setPortfolioSymbol]=useState("");
 const [portfolioAmount,setPortfolioAmount]=useState("");
 const [portfolioStatus,setPortfolioStatus]=useState("");
 const [portfolioBusy,setPortfolioBusy]=useState(false);
 const [maxTradeUsd,setMaxTradeUsd]=useState(null),[maxOpenPositions,setMaxOpenPositions]=useState(null),[dailyLossLimitUsd,setDailyLossLimitUsd]=useState(null),[dailyProfitTargetUsd,setDailyProfitTargetUsd]=useState(null);
 const [riskDraft,setRiskDraft]=useState({maxTradeUsd:"",maxOpenPositions:"",dailyLossLimitUsd:"",dailyProfitTargetUsd:""});
 const [riskSettingsSaved,setRiskSettingsSaved]=useState(false),[riskSettingsScope,setRiskSettingsScope]=useState("DEVICE ONLY");
 const [paid,setPaid]=useState(false),[trial,setTrial]=useState(false),[daysLeft,setDaysLeft]=useState(0),[trialEndsAt,setTrialEndsAt]=useState(0);
 const [notificationsEnabled,setNotificationsEnabled]=useState(false),[notificationStatus,setNotificationStatus]=useState("NOTIFICATIONS OFF");
 const [remotePushStatus,setRemotePushStatus]=useState("REMOTE PUSH NOT CONFIGURED");
  const [trialRecommendations,setTrialRecommendations]=useState([]),[trialSignalStatus,setTrialSignalStatus]=useState("TWO DAILY LOCAL-TIME SLOTS · 10:00 AM AND 7:00 PM");
 const [reauth,setReauth]=useState(false);
 const [authOpen,setAuthOpen]=useState(false),[authUrl,setAuthUrl]=useState("https://huntx-ai-visual-preview.onrender.com/auth.html");
 const [authToken,setAuthToken]=useState(""),[authUser,setAuthUser]=useState(null),[authStatus,setAuthStatus]=useState("Sign in to start your secure 48-hour research trial.");
 const [assistantIdentity,setAssistantIdentity]=useState("HUNTX_NEURAL");
 const [assistantAvatar,setAssistantAvatar]=useState("face");
 const [assistantLanguage,setAssistantLanguage]=useState("en");
 const [assistantVoiceOutput,setAssistantVoiceOutput]=useState(true);
 const [assistantInput,setAssistantInput]=useState("");
 const [assistantMessages,setAssistantMessages]=useState([]);
 const [chatSessionId,setChatSessionId]=useState(""),[chatSessions,setChatSessions]=useState([]),[retryText,setRetryText]=useState("");
 const [assistantBusy,setAssistantBusy]=useState(false),[assistantListening,setAssistantListening]=useState(false),[assistantSpeaking,setAssistantSpeaking]=useState(false);
 const [assistantStatus,setAssistantStatus]=useState("READY · SIGN IN TO CONNECT YOUR PRIVATE COMMAND SESSION");
 useSpeechRecognitionEvent("start",()=>{setAssistantListening(true);setAssistantStatus("MICROPHONE ACTIVE · SPEAK YOUR REQUEST");});
 useSpeechRecognitionEvent("end",()=>{setAssistantListening(false);setAssistantStatus("VOICE CAPTURE ENDED · REVIEW THE TRANSCRIPT BEFORE SENDING");});
 useSpeechRecognitionEvent("result",event=>{const transcript=event.results?.[0]?.transcript;if(transcript)setAssistantInput(transcript);});
 useSpeechRecognitionEvent("error",event=>{setAssistantListening(false);setAssistantStatus("VOICE INPUT ERROR · "+String(event.message||event.error||"Speech recognition unavailable"));});
 async function registerRemotePush(token=authToken){
    if(!token)return;
    const projectId=Constants.easConfig?.projectId||Constants.expoConfig?.extra?.eas?.projectId||process.env.EXPO_PUBLIC_EAS_PROJECT_ID;
    if(Platform.OS==="web"||Constants.isDevice===false){setRemotePushStatus("REMOTE PUSH REQUIRES A PHYSICAL ANDROID / IOS DEVICE");return;}
    if(!projectId){setRemotePushStatus("LOCAL ALERTS ACTIVE · REMOTE PUSH NEEDS AN EAS PROJECT ID");return;}
    try{
      const permission=await Notifications.getPermissionsAsync();
      if(!permission.granted){setRemotePushStatus("REMOTE PUSH PERMISSION NOT GRANTED");return;}
      const result=await Notifications.getExpoPushTokenAsync({projectId});
      const response=await fetch("https://huntx-ai-api.onrender.com/me/push/register",{method:"POST",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json",Accept:"application/json"},body:JSON.stringify({token:result.data,platform:Platform.OS,prefs:{signals:true,trade_execution:true,trade_failures:true,stop_loss:true,take_profit:true,portfolio_pnl:true,new_launches:true,watchlist:true,system:true}})});
      const data=await response.json();
      if(!response.ok)throw new Error(data.detail||"Push token registration failed");
      await AsyncStorage.setItem("huntx_push_token",result.data);
      setRemotePushStatus("REMOTE PUSH TOKEN REGISTERED · EXPO FCM / APNS CREDENTIALS STILL REQUIRED");
    }catch(error){setRemotePushStatus("REMOTE PUSH NOT REGISTERED · "+String(error.message||"SETUP REQUIRED").slice(0,120));}
  }
  async function enableNotifications(){
   try{
     let permission=await Notifications.getPermissionsAsync();
     if(!permission.granted)permission=await Notifications.requestPermissionsAsync();
     if(!permission.granted){setNotificationStatus("PERMISSION NOT GRANTED");return;}
     if(Platform.OS==="android")await Notifications.setNotificationChannelAsync("huntx-alerts",{name:"HUNTX Alerts",importance:Notifications.AndroidImportance.HIGH,sound:"default"});
     await AsyncStorage.setItem("huntx_notifications_enabled","true");
     setNotificationsEnabled(true);setNotificationStatus("LOCAL ALERTS + TRIAL REMINDERS ENABLED");
     if(authToken)await registerRemotePush(authToken);
     await Notifications.scheduleNotificationAsync({content:{title:"HUNTX AI alerts enabled",body:"You'll receive alerts for signal scans and confirmed Phantom trades.",sound:"default"},trigger:null});
   }catch(error){setNotificationStatus(String(error.message||"Could not enable notifications."));}
 }
 async function scheduleTrialSignalReminders(){
   try{
     if(Platform.OS==="android")await Notifications.setNotificationChannelAsync("huntx-alerts",{name:"HUNTX Alerts",importance:Notifications.AndroidImportance.HIGH,sound:"default"});
     await cancelTrialSignalReminders();
     for(const item of trialReminderTimes(new Date(),trialEndsAt)){
       await Notifications.scheduleNotificationAsync({identifier:item.identifier,content:{title:"HUNTX · Daily trial signal",body:"Your local-time signal window is open. Open HUNTX to fetch today's high-priority market setup.",sound:"default",data:{huntxTrialSlot:item.slot}},trigger:{type:Notifications.SchedulableTriggerInputTypes.DATE,date:item.date,channelId:"huntx-alerts"}});
     }
   }catch(error){setNotificationStatus("LOCAL REMINDERS COULD NOT BE SCHEDULED · "+String(error.message||""));}
 }
 async function fetchTrialRecommendations(token=authToken){
   if(!token||!trial)return;
   try{
     const zone=Intl.DateTimeFormat().resolvedOptions().timeZone||"UTC";
     const response=await fetch("https://huntx-ai-api.onrender.com/me/trial/recommendations?timezone="+encodeURIComponent(zone),{headers:{Authorization:"Bearer "+token,Accept:"application/json"},cache:"no-store"});
     const data=await response.json();if(!response.ok)throw new Error(data.detail||"Trial signal check unavailable");
     const items=Array.isArray(data.recommendations)?data.recommendations:[];
     setTrialRecommendations(items);
     const seenRaw=await AsyncStorage.getItem("huntx_trial_signal_alerts_v1");
     const seen=new Set(seenRaw?JSON.parse(seenRaw):[]);
     const fresh=items.filter(item=>item.signal&&!seen.has(data.local_date+":"+item.slot));
     for(const item of fresh){
       const signal=item.signal;
       // Prefer the server-confirmed remote push; fall back to a local alert if no device accepted it.
       if(Number(item.notification?.accepted||0)===0){
         await sendLocalAlert("HUNTX · "+item.slot+" trial signal",String(signal.symbol||"Token")+" · "+String(signal.setup||"LONG_SETUP").replace("_"," ")+" · "+String(signal.timeframe||"1h"));
       }
       seen.add(data.local_date+":"+item.slot);
     }
     await AsyncStorage.setItem("huntx_trial_signal_alerts_v1",JSON.stringify(Array.from(seen).slice(-40)));
     setTrialSignalStatus(items.length?"TODAY'S TRIAL SIGNALS · "+items.length+" OF 2 SLOTS AVAILABLE":"WAITING FOR A QUALIFIED LIVE SETUP · NO SIGNALS ARE FABRICATED");
   }catch(error){setTrialSignalStatus(String(error.message||"Trial recommendations unavailable"));}
 }
 async function sendLocalAlert(title,body){
   if(!notificationsEnabled)return;
   try{await Notifications.scheduleNotificationAsync({content:{title,body,sound:"default"},trigger:null});}catch(error){}
 }
 useEffect(()=>{if(authToken&&notificationsEnabled)registerRemotePush(authToken);},[authToken,notificationsEnabled]);
 useEffect(()=>{AsyncStorage.getItem("huntx_notifications_enabled").then(async value=>{
   if(value==="true"){const p=await Notifications.getPermissionsAsync();if(p.granted){setNotificationsEnabled(true);setNotificationStatus("LOCAL ALERTS + TRIAL REMINDERS ENABLED");}}
 }).catch(()=>{});},[]);
 useEffect(()=>{
   if(!authToken||!trial)return;
   fetchTrialRecommendations(authToken);
   const subscription=AppState.addEventListener("change",state=>{if(state==="active"){fetchTrialRecommendations(authToken);if(notificationsEnabled)scheduleTrialSignalReminders();}});
   const timer=setInterval(()=>{if(AppState.currentState==="active")fetchTrialRecommendations(authToken);},60000);
   if(notificationsEnabled)scheduleTrialSignalReminders();
   return()=>{subscription.remove();clearInterval(timer);};
 },[authToken,trial,notificationsEnabled,trialEndsAt]);
 useEffect(()=>{
   if(activeTab!=="signals"||!paid||!authToken)return;
   loadSignalHistory(authToken);
   refreshLiveSignals();
   const timer=setInterval(()=>{if(AppState.currentState==="active")refreshLiveSignals();},300000);
   return()=>clearInterval(timer);
 },[activeTab,paid,authToken,signalTimeframe]);
 useEffect(()=>{
   if(activeTab!=="auto"||!paid||!authToken)return;
   loadTradeHistory(authToken);
   const timer=setInterval(()=>{if(AppState.currentState==="active")loadTradeHistory(authToken);},30000);
   return()=>clearInterval(timer);
 },[activeTab,paid,authToken]);
 async function loadEntitlements(token){
   const response=await fetch("https://huntx-ai-api.onrender.com/me/entitlements",{headers:{Authorization:"Bearer "+token,Accept:"application/json"},cache:"no-store"});
   const data=await response.json();if(!response.ok)throw Object.assign(new Error(data.detail||"Could not verify account access."),{status:response.status});
   setPaid(!!data.paid);setTrial(!!data.trial_active);setDaysLeft(Math.ceil(Number(data.trial_days||0)));
   // Paid members and ended trials get no trial reminders.
   const trialOnly=!!data.trial_active&&!data.paid;
   setTrialEndsAt(trialOnly?Date.now()+Number(data.trial_days||0)*86400000:0);
   if(!trialOnly)await cancelTrialSignalReminders();
   setAuthUser({id:data.id,email:data.email});setAuthStatus(data.paid?"PREMIUM SUBSCRIPTION ACTIVE":data.trial_active?"RESEARCH TRIAL ACTIVE":"TRIAL ENDED · PREMIUM REQUIRED");
   return data;
 }
 async function handleAuthMessage(event){
   try{
     const message=JSON.parse(event.nativeEvent.data||"{}");
     if(message.type==="authenticated"&&message.token){
       await SecureStore.setItemAsync("huntx_auth_token",message.token);setAuthToken(message.token);
       await AsyncStorage.removeItem("huntx_reauth_required");setReauth(false);
       setAuthUser(message.user||null);await loadEntitlements(message.token);setAuthOpen(false);
     }else if(message.type==="signed_out"){
       await unregisterPush(authToken);
       await cancelTrialSignalReminders();
       if(authToken){ // only when an account was actually signed in on this device
         await AsyncStorage.multiRemove(["huntx_portfolio_v1","huntx_risk_settings_v2","huntx_trial_signal_alerts_v1","huntx_last_signal_alert_ids"]);
         setPortfolio([]);setPortfolioStatus("");setTradeHistory([]);setSignalHistory([]);setLiveSignals([]);setSelectedTrade(null);setTrialRecommendations([]);
         setMaxTradeUsd(null);setMaxOpenPositions(null);setDailyLossLimitUsd(null);setDailyProfitTargetUsd(null);setRiskSettingsSaved(false);setRiskSettingsScope("DEVICE ONLY");
       }
       await SecureStore.deleteItemAsync("huntx_auth_token");setAuthToken("");setAuthUser(null);setPaid(false);setTrial(false);setDaysLeft(0);
       setAuthStatus("Signed out. Sign in to access your HUNTX account.");setAuthOpen(false);
     }
   }catch(error){setAuthStatus(String(error.message||"Could not process account session."));}
 }
 async function onAccountDeleted(message){
   await cancelTrialSignalReminders().catch(()=>{});
   await AsyncStorage.clear();
   await AsyncStorage.setItem("huntx_reauth_required","true");setReauth(true);
   await SecureStore.deleteItemAsync("huntx_auth_token");setAuthToken("");setAuthUser(null);setPaid(false);setTrial(false);setDaysLeft(0);
   setPortfolio([]);setPortfolioStatus("");setTradeHistory([]);setSignalHistory([]);setLiveSignals([]);setSelectedTrade(null);setTrialRecommendations([]);
   setMaxTradeUsd(null);setMaxOpenPositions(null);setDailyLossLimitUsd(null);setDailyProfitTargetUsd(null);setRiskSettingsSaved(false);setRiskSettingsScope("DEVICE ONLY");
   setAuthStatus(message);Alert.alert("Account deleted",message);
 }
 // After "sign in with email" from the lock screen, no saved web session may sign the user back in.
 useEffect(()=>{AsyncStorage.getItem("huntx_reauth_required").then(value=>{
   if(value!=="true")return;
   setReauth(true);setAuthOpen(true);setAuthStatus("App lock was reset. Sign in with your email and password.");
   Promise.resolve(logout?.()).catch(()=>{});
 }).catch(()=>{});},[]);
 useEffect(()=>{let alive=true;(async()=>{
   try{const token=await SecureStore.getItemAsync("huntx_auth_token");if(!token)return;
     if(alive){setAuthToken(token);await loadEntitlements(token);}
   }catch(error){if(!alive)return;
     if(error.status!==401){setAuthStatus("Could not reach HUNTX to verify your account. Reopen the app when you are online.");return;}
     await SecureStore.deleteItemAsync("huntx_auth_token");setAuthToken("");setAuthUser(null);setPaid(false);setTrial(false);setDaysLeft(0);setAuthStatus("Your session expired. Sign in again.");}
 })();return()=>{alive=false}},[]);
 useEffect(()=>{AsyncStorage.getItem("huntx_portfolio_v1").then(raw=>{if(raw){const parsed=JSON.parse(raw);if(Array.isArray(parsed))setPortfolio(parsed)}}).catch(()=>{});},[]);
 useEffect(()=>{AsyncStorage.getItem("huntx_risk_settings_v2").then(raw=>{if(!raw)return;const v=JSON.parse(raw);if(Number.isFinite(v.maxTradeUsd)&&v.maxTradeUsd>0)setMaxTradeUsd(v.maxTradeUsd);if(Number.isInteger(v.maxOpenPositions)&&v.maxOpenPositions>=1)setMaxOpenPositions(v.maxOpenPositions);if(Number.isFinite(v.dailyLossLimitUsd)&&v.dailyLossLimitUsd>0)setDailyLossLimitUsd(v.dailyLossLimitUsd);if(Number.isFinite(v.dailyProfitTargetUsd)&&v.dailyProfitTargetUsd>0)setDailyProfitTargetUsd(v.dailyProfitTargetUsd);}).catch(()=>{});},[]);
 useEffect(()=>{setRiskDraft({maxTradeUsd:String(maxTradeUsd??""),maxOpenPositions:String(maxOpenPositions??""),dailyLossLimitUsd:String(dailyLossLimitUsd??""),dailyProfitTargetUsd:String(dailyProfitTargetUsd??"")});},[maxTradeUsd,maxOpenPositions,dailyLossLimitUsd,dailyProfitTargetUsd]);
 async function saveRiskDraft(){
  const next={maxTradeUsd:Number(riskDraft.maxTradeUsd),maxOpenPositions:Number(riskDraft.maxOpenPositions),dailyLossLimitUsd:Number(riskDraft.dailyLossLimitUsd),dailyProfitTargetUsd:Number(riskDraft.dailyProfitTargetUsd)};
  if(!Number.isFinite(next.maxTradeUsd)||next.maxTradeUsd<=0||!Number.isSafeInteger(next.maxOpenPositions)||next.maxOpenPositions<1||!Number.isFinite(next.dailyLossLimitUsd)||next.dailyLossLimitUsd<=0||!Number.isFinite(next.dailyProfitTargetUsd)||next.dailyProfitTargetUsd<=0){setRiskSettingsSaved(false);setRiskSettingsScope("ENTER A POSITIVE MAXIMUM PER TRADE, DAILY LIMITS, AND A WHOLE NUMBER OF OPEN POSITIONS");return;}
  setMaxTradeUsd(next.maxTradeUsd);setMaxOpenPositions(next.maxOpenPositions);setDailyLossLimitUsd(next.dailyLossLimitUsd);setDailyProfitTargetUsd(next.dailyProfitTargetUsd);
  await saveRiskSettings(next);
 }
 async function saveRiskSettings(next){
   if(!Number.isFinite(Number(next.maxTradeUsd))||Number(next.maxTradeUsd)<=0){setRiskSettingsSaved(false);setRiskSettingsScope("ENTER A POSITIVE MAXIMUM PER TRADE");return;}
   try{
     await AsyncStorage.setItem("huntx_risk_settings_v2",JSON.stringify(next));
     if(authToken&&paid){
       const response=await fetch("https://huntx-ai-api.onrender.com/me/risk-settings",{method:"PUT",headers:{Authorization:"Bearer "+authToken,"Content-Type":"application/json",Accept:"application/json"},body:JSON.stringify({max_trade_usd:next.maxTradeUsd,max_open_positions:next.maxOpenPositions,daily_loss_limit_usd:next.dailyLossLimitUsd,daily_profit_target_usd:next.dailyProfitTargetUsd})});
       const data=await response.json();if(!response.ok)throw new Error(data.detail||"Could not sync risk settings");
       setRiskSettingsSaved(true);setRiskSettingsScope("ACCOUNT SYNC");
     }else{setRiskSettingsSaved(true);setRiskSettingsScope("DEVICE ONLY · PREMIUM SIGN-IN REQUIRED FOR SERVER SYNC");}
   }catch(e){setRiskSettingsSaved(false);setRiskSettingsScope(String(e.message||"RISK SETTINGS SYNC FAILED"));}
 }
 function updateRiskSetting(key,value){const next={maxTradeUsd,maxOpenPositions,dailyLossLimitUsd,dailyProfitTargetUsd,[key]:value};if(key==="maxTradeUsd")setMaxTradeUsd(value);if(key==="maxOpenPositions")setMaxOpenPositions(value);if(key==="dailyLossLimitUsd")setDailyLossLimitUsd(value);if(key==="dailyProfitTargetUsd")setDailyProfitTargetUsd(value);saveRiskSettings(next);}
 async function loadAccountRiskSettings(token){
   try{
     const response=await fetch("https://huntx-ai-api.onrender.com/me/risk-settings",{headers:{Authorization:"Bearer "+token,Accept:"application/json"},cache:"no-store"});
     const data=await response.json();if(!response.ok)throw new Error(data.detail||"Risk settings are not synced");
     let v=data.settings;
     if(!data.configured){
       const raw=await AsyncStorage.getItem("huntx_risk_settings_v2");
       if(!raw){setRiskSettingsSaved(false);setRiskSettingsScope("NOT SET · ENTER YOUR OWN LIMITS BEFORE BUYING");return;}
       const local=JSON.parse(raw);
       const save=await fetch("https://huntx-ai-api.onrender.com/me/risk-settings",{method:"PUT",headers:{Authorization:"Bearer "+token,"Content-Type":"application/json",Accept:"application/json"},body:JSON.stringify({max_trade_usd:Number(local.maxTradeUsd),max_open_positions:Number(local.maxOpenPositions),daily_loss_limit_usd:Number(local.dailyLossLimitUsd),daily_profit_target_usd:Number(local.dailyProfitTargetUsd)})});
       const saved=await save.json();if(!save.ok)throw new Error(saved.detail||"Could not migrate risk settings to your account");v=saved.settings;
     }
     if(v){setMaxTradeUsd(Number(v.max_trade_usd));setMaxOpenPositions(Number(v.max_open_positions));setDailyLossLimitUsd(Number(v.daily_loss_limit_usd));setDailyProfitTargetUsd(Number(v.daily_profit_target_usd));await AsyncStorage.setItem("huntx_risk_settings_v2",JSON.stringify({maxTradeUsd:Number(v.max_trade_usd),maxOpenPositions:Number(v.max_open_positions),dailyLossLimitUsd:Number(v.daily_loss_limit_usd),dailyProfitTargetUsd:Number(v.daily_profit_target_usd)}));setRiskSettingsSaved(true);setRiskSettingsScope("ACCOUNT SYNC");}
   }catch(e){setRiskSettingsScope(String(e.message||"ACCOUNT RISK SETTINGS NOT SYNCED"));}
 }
 async function savePortfolio(next){
   setPortfolio(next);
   try{
     await AsyncStorage.setItem("huntx_portfolio_v1",JSON.stringify(next));
     if(authToken){
       const items=next.map(item=>({chainId:item.chainId,tokenAddress:item.tokenAddress,symbol:item.symbol,name:item.name,logo:item.logo,amount:Number(item.amount),priceUsd:item.priceUsd==null?null:Number(item.priceUsd),change24h:item.change24h==null?null:Number(item.change24h)}));
       const response=await fetch("https://huntx-ai-api.onrender.com/me/portfolio",{method:"PUT",headers:{Authorization:"Bearer "+authToken,"Content-Type":"application/json",Accept:"application/json"},body:JSON.stringify({items})});
       const data=await response.json();if(!response.ok)throw new Error(data.detail||"Account portfolio sync failed");
       setPortfolioStatus("PORTFOLIO SAVED · ACCOUNT SYNC");
     }else setPortfolioStatus("PORTFOLIO SAVED ON THIS DEVICE · SIGN IN TO SYNC");
   }catch(e){setPortfolioStatus(String(e.message||"Could not save portfolio."));}
 }
 async function checkProviderHealth(){
  setProviderHealthBusy(true);setProviderHealthStatus("CHECKING PUBLIC MARKET DATA ENDPOINTS…");
  try{
   const response=await fetch(API+"/integrations/status?probe=true",{headers:{Accept:"application/json"},cache:"no-store"});
   const data=await response.json();
   if(!response.ok)throw new Error(data.detail||"Provider health check failed");
   setProviderHealth(data);setProviderHealthStatus("CHECK COMPLETED · "+new Date().toLocaleTimeString());
  }catch(error){setProviderHealthStatus(String(error.message||"Could not check provider status."));}
  finally{setProviderHealthBusy(false);}
 }
 async function apiFetch(url,options={}){
   const headers={Accept:"application/json",...(options.headers||{})};
   if(authToken)headers.Authorization="Bearer "+authToken;
   return fetch(url,{...options,headers});
 }
 const assistantLocale=assistantLanguage==="fr"?"fr-FR":assistantLanguage==="ar"?"ar-DZ":"en-US";
 async function saveAssistantPreferences(identityValue=assistantIdentity,languageValue=assistantLanguage){
  const prefs={identity:identityValue,language:languageValue};
  try{
   await AsyncStorage.setItem("huntx_assistant_preferences_v1",JSON.stringify({...prefs,avatar:assistantAvatar,voiceOutput:assistantVoiceOutput}));
   if(authToken){
    const response=await apiFetch("https://huntx-ai-api.onrender.com/me/assistant/preferences",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({preferences:prefs})});
    const data=await response.json();if(!response.ok)throw new Error(data.detail||"Could not sync assistant preferences");
    setAssistantStatus("PERSONA + LANGUAGE SAVED TO YOUR ACCOUNT");
   }else setAssistantStatus("PERSONA + LANGUAGE SAVED ON THIS DEVICE");
  }catch(error){setAssistantStatus(String(error.message||"Could not save assistant preferences"));}
 }
 useEffect(()=>{AsyncStorage.getItem("huntx_assistant_preferences_v1").then(raw=>{
  if(!raw)return;const p=JSON.parse(raw);
  if(["HUNTX_NEURAL","JARVIS","OVERLORD"].includes(p.identity))setAssistantIdentity(p.identity);
  if(["en","fr","ar"].includes(p.language))setAssistantLanguage(p.language);
  if(["orb","face"].includes(p.avatar))setAssistantAvatar(p.avatar);
  if(typeof p.voiceOutput==="boolean")setAssistantVoiceOutput(p.voiceOutput);
 }).catch(()=>{});},[]);
 useEffect(()=>{if(!authToken)return;apiFetch("https://huntx-ai-api.onrender.com/me/assistant/preferences").then(async response=>{
  const data=await response.json();if(!response.ok)throw new Error(data.detail||"Preference sync unavailable");
  const p=data.preferences||{};
  if(["HUNTX_NEURAL","JARVIS","OVERLORD"].includes(p.identity))setAssistantIdentity(p.identity);
  if(["en","fr","ar"].includes(p.language))setAssistantLanguage(p.language);
 }).catch(()=>{});},[authToken]);
 function speakReply(reply,mode){
  if(!assistantVoiceOutput||!reply)return;
  const style=assistantIdentity==="OVERLORD"?{rate:0.9,pitch:0.8}:assistantIdentity==="JARVIS"?{rate:1.0,pitch:0.95}:{rate:1.05,pitch:1.05};
  const spoken=mode==="AI"?reply:"Built-in reply, not A I. "+reply;
  Speech.stop();Speech.speak(spoken.slice(0,3500),{language:mode==="AI"?assistantLocale:"en-US",...style,onStart:()=>setAssistantSpeaking(true),onDone:()=>setAssistantSpeaking(false),onStopped:()=>setAssistantSpeaking(false),onError:()=>setAssistantSpeaking(false)});
 }
 async function loadChatSessions(){
  if(!authToken)return;
  try{const response=await apiFetch(API+"/me/chat/sessions");const data=await response.json();if(!response.ok)throw new Error(data.detail||"Chat history unavailable");setChatSessions(data.sessions||[]);}
  catch(error){setAssistantStatus(String(error.message));}
 }
 async function openChatSession(id){
  setAssistantBusy(true);setAssistantStatus("LOADING CONVERSATION…");
  try{const response=await apiFetch(API+"/me/chat/sessions/"+id);const data=await response.json();if(!response.ok)throw new Error(data.detail||"Could not load this chat");
   setChatSessionId(data.id);setAssistantMessages(data.messages);setRetryText("");setAssistantStatus("CONVERSATION LOADED");
  }catch(error){setAssistantStatus(String(error.message));}
  finally{setAssistantBusy(false);}
 }
 function newChatSession(){setChatSessionId("");setAssistantMessages([]);setRetryText("");setAssistantStatus("NEW CONVERSATION");}
 async function deleteChatSession(){
  if(!chatSessionId)return;
  try{const response=await apiFetch(API+"/me/chat/sessions/"+chatSessionId,{method:"DELETE"});if(!response.ok)throw new Error("Could not delete this chat");newChatSession();await loadChatSessions();}
  catch(error){setAssistantStatus(String(error.message));}
 }
 useEffect(()=>{setChatSessionId("");setChatSessions([]);setAssistantMessages([]);setRetryText("");if(authToken)loadChatSessions();},[authToken]);
 // Server-sent events read through XMLHttpRequest, because React Native's fetch cannot stream.
 function sendAssistantMessage(retry){
  const message=(typeof retry==="string"?retry:assistantInput).trim();if(!message||assistantBusy)return;
  if(/\b(seed phrase|recovery phrase|mnemonic|private key|secret key|password)\b/i.test(message)){setAssistantInput("");setAssistantStatus("SECURITY BLOCK · NEVER SEND WALLET SECRETS OR PASSWORDS TO CHAT");return;}
  if(!authToken){setAssistantStatus("SIGN IN REQUIRED · YOUR COMMANDS ARE PRIVATE TO YOUR ACCOUNT");return;}
  setAssistantInput("");setRetryText("");setAssistantBusy(true);setAssistantStatus("THINKING…");
  setAssistantMessages(prev=>[...prev,{role:"user",text:message},{role:"assistant",text:""}]);
  const xhr=new XMLHttpRequest();let seen=0,reply="",finished=false;
  const show=patch=>setAssistantMessages(prev=>prev.length?[...prev.slice(0,-1),{...prev[prev.length-1],...patch}]:prev);
  const fail=text=>{finished=true;setRetryText(message);setAssistantStatus(text);show(reply?{mode:"INCOMPLETE"}:{text,mode:"ERROR"});};
  const read=()=>{
   if(xhr.status!==200)return;
   let end;
   while((end=xhr.responseText.indexOf("\n\n",seen))>=0){
    const block=xhr.responseText.slice(seen,end);seen=end+2;
    const event=/^event: (.*)$/m.exec(block)?.[1],raw=/^data: (.*)$/m.exec(block)?.[1];
    if(!event||!raw)continue;
    const data=JSON.parse(raw);
    if(event==="session")setChatSessionId(data.id);
    else if(event==="delta"){reply+=data.text;show({text:reply});}
    else if(event==="tool")setAssistantStatus("CHECKING "+String(data.name).replace(/_/g," ").toUpperCase()+"…");
    else if(event==="error")fail(data.message);
    else if(event==="done"){finished=true;show({mode:data.mode});setAssistantStatus(data.mode==="AI"?"AI REPLY · "+data.model:"BUILT-IN REPLY, NOT AI · "+data.reason);speakReply(reply,data.mode);}
   }
  };
  xhr.open("POST",API+"/me/chat/stream");
  xhr.setRequestHeader("Authorization","Bearer "+authToken);xhr.setRequestHeader("Content-Type","application/json");xhr.setRequestHeader("Accept","text/event-stream");
  xhr.timeout=150000;xhr.onprogress=read;
  xhr.onload=()=>{
   if(xhr.status===200)read();
   else{let detail="Request failed ("+xhr.status+")";try{const body=JSON.parse(xhr.responseText);if(typeof body.detail==="string")detail=body.detail;}catch(e){}fail(detail);}
   if(!finished)fail("The connection closed before the reply finished.");
   setAssistantBusy(false);loadChatSessions();
  };
  xhr.onerror=xhr.ontimeout=()=>{fail("Could not reach HUNTX. Check your connection.");setAssistantBusy(false);};
  xhr.send(JSON.stringify({text:message,identity:assistantIdentity,language:assistantLanguage,session_id:chatSessionId||undefined}));
 }
 async function startAssistantVoice(){
  try{Speech.stop();setAssistantSpeaking(false); // or the microphone hears the assistant
   if(!ExpoSpeechRecognitionModule.isRecognitionAvailable()){setAssistantStatus("THIS PHONE HAS NO SPEECH RECOGNITION SERVICE · TYPE INSTEAD");return;}
   const permission=await ExpoSpeechRecognitionModule.requestPermissionsAsync();if(!permission.granted){setAssistantStatus("MICROPHONE / SPEECH PERMISSION NOT GRANTED");return;}
   setAssistantInput("");ExpoSpeechRecognitionModule.start({lang:assistantLocale,interimResults:true,continuous:false,maxAlternatives:1});
  }catch(error){setAssistantStatus("VOICE INPUT UNAVAILABLE · "+String(error.message||"Check the microphone permission"));}
 }
 function stopAssistantVoice(){try{ExpoSpeechRecognitionModule.stop();}catch(error){setAssistantListening(false);}}
 function setAssistantPersona(value){setAssistantIdentity(value);saveAssistantPreferences(value,assistantLanguage);}
 function setAssistantLang(value){setAssistantLanguage(value);saveAssistantPreferences(assistantIdentity,value);}

 useEffect(()=>{
   if(!authToken)return;
   let active=true;
   (async()=>{
     try{
       const response=await fetch("https://huntx-ai-api.onrender.com/me/portfolio",{headers:{Authorization:"Bearer "+authToken,Accept:"application/json"},cache:"no-store"});
       const data=await response.json();if(!response.ok)throw new Error(data.detail||"Account portfolio unavailable");
       if(!active)return;
       if(Array.isArray(data.items)&&data.items.length){
         const rows=data.items.map(item=>({...item,key:String(item.chainId)+":"+String(item.tokenAddress).toLowerCase()}));
         setPortfolio(rows);await AsyncStorage.setItem("huntx_portfolio_v1",JSON.stringify(rows));
         setPortfolioStatus("ACCOUNT PORTFOLIO SYNC · "+rows.length+" HOLDINGS");
       }else{
         const localRaw=await AsyncStorage.getItem("huntx_portfolio_v1");
         const localRows=localRaw?JSON.parse(localRaw):[];
         if(Array.isArray(localRows)&&localRows.length){
           const items=localRows.map(item=>({chainId:item.chainId,tokenAddress:item.tokenAddress,symbol:item.symbol,name:item.name,logo:item.logo,amount:Number(item.amount),priceUsd:item.priceUsd==null?null:Number(item.priceUsd),change24h:item.change24h==null?null:Number(item.change24h)}));
           const saved=await fetch("https://huntx-ai-api.onrender.com/me/portfolio",{method:"PUT",headers:{Authorization:"Bearer "+authToken,"Content-Type":"application/json",Accept:"application/json"},body:JSON.stringify({items})});
           if(!saved.ok){const error=await saved.json();throw new Error(error.detail||"Could not migrate local portfolio");}
           if(active){setPortfolio(localRows);setPortfolioStatus("LOCAL PORTFOLIO MIGRATED TO YOUR ACCOUNT");}
         }else setPortfolioStatus("ACCOUNT PORTFOLIO READY · NO HOLDINGS SAVED");
       }
     }catch(error){if(active)setPortfolioStatus(String(error.message||"Account portfolio sync unavailable"));}
   })();
   return()=>{active=false};
 },[authToken]);
 
 async function syncConnectedWalletPortfolio(){
   if(!authToken){setPortfolioStatus("SIGN IN TO SYNC YOUR PORTFOLIO TO YOUR ACCOUNT");return;}
   if(!phantomSdkReady){setPortfolioStatus("PHANTOM SDK KEY REQUIRED · ADD PHANTOM_SDK_KEY TO THE APP BUILD ENVIRONMENT");return;}
   if(!isLoggedIn){setPortfolioStatus("CONNECT PHANTOM FIRST TO SYNC ITS PUBLIC WALLET ADDRESS");return;}
   const address=addresses?.find?.(x=>x?.solana)?.solana||addresses?.[0]?.solana||"";
   if(!address){setPortfolioStatus("CONNECT PHANTOM FIRST · NO SOLANA WALLET ADDRESS FOUND");return;}
   setPortfolioBusy(true);setPortfolioStatus("READING CONNECTED PHANTOM WALLET ON SOLANA…");
   try{
     const response=await fetch("https://huntx-ai-api.onrender.com/wallet/solana/"+encodeURIComponent(address),{headers:{Authorization:"Bearer "+authToken,Accept:"application/json"},cache:"no-store"});
     const data=await response.json();if(!response.ok)throw new Error(data.detail||"Wallet portfolio unavailable");
     const rows=[];
     const wrappedSol="So11111111111111111111111111111111111111112";
     const wrappedHolding=(data.tokenHoldings||[]).find(item=>String(item.mint||"").toLowerCase()===wrappedSol.toLowerCase());
     const solAmount=Number(data.solBalance||0)+Number(wrappedHolding?.amount||0);
     if(solAmount>0)rows.push({key:"solana:"+wrappedSol.toLowerCase(),chainId:"solana",tokenAddress:wrappedSol,symbol:"SOL",name:"Solana",logo:null,amount:solAmount,priceUsd:data.solPriceUsd??wrappedHolding?.priceUsd??null,addedAt:Date.now()});
     for(const item of data.tokenHoldings||[]){
       if(!item.mint||!(Number(item.amount)>0)||String(item.mint).toLowerCase()===wrappedSol.toLowerCase())continue;
       rows.push({key:"solana:"+String(item.mint).toLowerCase(),chainId:"solana",tokenAddress:item.mint,symbol:item.symbol||item.name||item.mint.slice(0,6),name:item.name||item.symbol||"Solana token",logo:item.logo||null,amount:Number(item.amount),priceUsd:item.priceUsd==null?null:Number(item.priceUsd),change24h:item.change24h==null?null:Number(item.change24h),addedAt:Date.now()});
     }
     const preservedEvm=portfolio.filter(item=>["ethereum","bsc"].includes(String(item.chainId||"").toLowerCase()));
     const mergedPortfolio=[...preservedEvm,...rows];
     await savePortfolio(mergedPortfolio);
     setWalletData(data);setWalletAddress(address);
     setPortfolioStatus("PHANTOM WALLET SYNCED · "+rows.length+" ASSETS · "+(data.priceState==="PARTIAL"?"PARTIAL ESTIMATE · ":"ESTIMATED VALUE ")+(data.portfolioValueUsd==null?"UNAVAILABLE":"$"+Number(data.portfolioValueUsd).toFixed(2)));
   }catch(error){setPortfolioStatus(String(error.message||"Could not sync Phantom wallet holdings"));}
   finally{setPortfolioBusy(false);}
 }
 
 async function addPortfolioAsset(){
   if(!allowed){setPortfolioStatus(lockedMessage("Your 48-hour trial has ended. Subscribe to restore portfolio access."));return}
   const query=portfolioSymbol.trim(),amount=Number(portfolioAmount);
   if(!query||!Number.isFinite(amount)||amount<=0){setPortfolioStatus("Enter a token name or contract and a positive holding amount.");return}
   setPortfolioBusy(true);setPortfolioStatus("Finding the token's live market pair…");
   try{
     const response=await apiFetch("https://huntx-ai-api.onrender.com/crawler/search?q="+encodeURIComponent(query)+"&chain=all&limit=20");
     const data=await response.json();if(!response.ok)throw new Error(data.detail||"Token lookup unavailable");
     const token=(data.tokens||[]).find(t=>t.priceUsd&&t.tokenAddress);
     if(!token)throw new Error("No priced market pair found. Try its contract address.");
     const key=String(token.chainId)+":"+String(token.tokenAddress).toLowerCase();
     const existing=portfolio.find(x=>x.key===key);
     const next=existing?portfolio.map(x=>x.key===key?{...x,amount:Number(x.amount)+amount,priceUsd:Number(token.priceUsd),logo:token.logo||x.logo}:x):[...portfolio,{key,chainId:token.chainId,tokenAddress:token.tokenAddress,symbol:token.symbol||token.name,name:token.name||token.symbol,logo:token.logo||null,amount,priceUsd:Number(token.priceUsd),addedAt:Date.now()}];
     await savePortfolio(next);setPortfolioSymbol("");setPortfolioAmount("");
   }catch(error){setPortfolioStatus(String(error.message||"Could not add holding."))}
   finally{setPortfolioBusy(false)}
 }
 async function refreshPortfolio(){
   if(!allowed){setPortfolioStatus(lockedMessage("Your 48-hour trial has ended. Subscribe to restore portfolio access."));return}
   if(!portfolio.length)return;
   setPortfolioBusy(true);setPortfolioStatus("Refreshing market prices…");
   try{
     const next=await Promise.all(portfolio.map(async item=>{
       try{
         const r=await apiFetch("https://huntx-ai-api.onrender.com/crawler/search?q="+encodeURIComponent(item.tokenAddress)+"&chain=all&limit=20");
         const d=await r.json();const match=(d.tokens||[]).find(t=>String(t.tokenAddress).toLowerCase()===String(item.tokenAddress).toLowerCase()&&t.priceUsd);
         return match?{...item,priceUsd:Number(match.priceUsd),logo:match.logo||item.logo,change24h:match.change24h}:item;
       }catch(e){return item}
     }));
     await savePortfolio(next);setPortfolioStatus("Prices refreshed where live market data was available.");
   }finally{setPortfolioBusy(false)}
 }
 useEffect(()=>{if(authToken&&paid){loadSignalHistory(authToken);loadTradeHistory(authToken);loadAccountRiskSettings(authToken)}},[authToken,paid]);
 useEffect(()=>{if(!authToken||!paid)return;const timer=setInterval(()=>{loadTradeHistory(authToken)},30000);return()=>clearInterval(timer)},[authToken,paid]);
 useEffect(()=>{if(!selectedTrade){setTradeCandles([]);setTradeChartStatus("");return}let active=true;setTradeCandles([]);setTradeChartStatus("Loading real trade candles…");const pool=selectedTrade.pool_address||selectedTrade.poolAddress;const chain=selectedTrade.chain_id||selectedTrade.chainId;if(!pool||!chain){setTradeChartStatus("No indexed pool is linked to this trade.");return()=>{active=false}}const controller=new AbortController();apiFetch("https://huntx-ai-api.onrender.com/crawler/chart/"+encodeURIComponent(chain)+"/"+encodeURIComponent(pool)+"?timeframe="+encodeURIComponent(tradeTimeframe)+"&limit=120",{headers:{Accept:"application/json"},cache:"no-store",signal:controller.signal}).then(async r=>{const d=await r.json();if(!r.ok)throw new Error(d.detail||"Chart unavailable");return d}).then(d=>{if(active){const rows=(d.candles||[]).filter(c=>[c.open,c.high,c.low,c.close].every(v=>Number.isFinite(Number(v))));setTradeCandles(rows);setTradeChartStatus(rows.length?"REAL "+tradeTimeframe.toUpperCase()+" CANDLES":"No historical candles available.")}}).catch(e=>{if(active)setTradeChartStatus(String(e.message||"Trade chart unavailable"))});return()=>{active=false;controller.abort()}},[selectedTrade,tradeTimeframe]);
 const portfolioValue=portfolio.reduce((sum,item)=>sum+(Number(item.amount)||0)*(Number(item.priceUsd)||0),0);
 const allowed=paid||trial;
 const lockedMessage=trialMessage=>authToken?trialMessage:"Sign in from the Account tab to use this feature.";
 const marketFilteredTokens=crawlerTokens.filter(t=>marketMode==="gain"?t.change24h!=null&&Number.isFinite(Number(t.change24h))&&Number(t.change24h)>0&&Number(t.liquidityUsd)>=5000:marketMode==="loss"?t.change24h!=null&&Number.isFinite(Number(t.change24h))&&Number(t.change24h)<0&&Number(t.liquidityUsd)>=5000:marketMode==="new"?(t.isNew===true||(t.ageMinutes!=null&&Number.isFinite(Number(t.ageMinutes))&&Number(t.ageMinutes)<=1440)):marketMode==="trending"?Number.isFinite(Number(t.volume24h))&&Number(t.volume24h)>0:true);
 const marketSortedTokens=marketFilteredTokens.slice().sort((a,b)=>marketMode==="gain"?Number(b.change24h)-Number(a.change24h):marketMode==="loss"?Number(a.change24h)-Number(b.change24h):marketMode==="new"?Number(a.ageMinutes??999999)-Number(b.ageMinutes??999999):marketMode==="trending"?Number(b.volume24h||0)-Number(a.volume24h||0):Number(b.opportunityScore||0)-Number(a.opportunityScore||0));
 const marketRows=marketSortedTokens.slice(0,30);

 async function loadSpiderWallet(){
   try{const saved=await SecureStore.getItemAsync("huntx_spider_wallet_secret_v1");if(!saved)return;const kp=Keypair.fromSecretKey(Buffer.from(saved,"base64"));setSpiderWalletSecret(saved);setSpiderWalletAddress(kp.publicKey.toBase58());setSpiderWalletStatus("SPIDER WALLET RESTORED FROM THIS DEVICE SECURE STORAGE");}
   catch(error){setSpiderWalletStatus("Could not restore the saved Spider Wallet on this device.");}
 }
 useEffect(()=>{loadSpiderWallet();},[]);
useEffect(()=>{const subscription=AppState.addEventListener("change",state=>{if(state!=="active")setSpiderWalletShowKey(false);});return()=>subscription.remove();},[]);
 async function createSpiderWallet(){
   if(spiderWalletAddress)return;
   try{
     if(await SecureStore.getItemAsync("huntx_spider_wallet_secret_v1")){await loadSpiderWallet();return;}
     const kp=Keypair.generate();const secret=Buffer.from(kp.secretKey).toString("base64");await SecureStore.setItemAsync("huntx_spider_wallet_secret_v1",secret);setSpiderWalletSecret(secret);setSpiderWalletAddress(kp.publicKey.toBase58());setSpiderWalletBalance(null);setSpiderWalletShowKey(false);setSpiderWalletStatus("SPIDER WALLET CREATED · KEY STORED ONLY IN DEVICE SECURE STORAGE");}
   catch(error){setSpiderWalletStatus("Wallet creation failed: "+String(error.message||error));}
 }
 async function toggleSpiderWalletBackup(){
  if(spiderWalletShowKey){setSpiderWalletShowKey(false);return;}
  try{
    const result=await LocalAuthentication.authenticateAsync({promptMessage:"Unlock Spider Wallet private-key backup",cancelLabel:"CANCEL",disableDeviceFallback:false});
    if(!result.success){setSpiderWalletStatus("Private-key backup remains locked. Verify your device identity to reveal it.");return;}
    setSpiderWalletShowKey(true);
  }catch(error){setSpiderWalletShowKey(false);setSpiderWalletStatus("Could not authenticate to reveal the private-key backup.");}
}
async function refreshSpiderWallet(){
   if(!spiderWalletAddress)return;setSpiderWalletBusy(true);setSpiderWalletStatus("READING SPIDER WALLET ON SOLANA…");
   try{const response=await fetch(API+"/wallet/solana/"+encodeURIComponent(spiderWalletAddress),{headers:{Authorization:"Bearer "+authToken,Accept:"application/json"},cache:"no-store"});const data=await response.json();if(!response.ok)throw new Error(data.detail||"Balance lookup unavailable");setSpiderWalletBalance(Number(data.solBalance||0));setSpiderWalletData(data);setSpiderWalletStatus("LIVE PUBLIC-CHAIN BALANCE · "+(data.dataState||"DATA RETURNED"));}
   catch(error){setSpiderWalletStatus(String(error.message||"Could not refresh Spider Wallet balance."));}finally{setSpiderWalletBusy(false);}
 }
 async function sendSpiderWalletSol(){
   if(!spiderWalletSecret||!spiderWalletAddress){setSpiderSendStatus("Create or restore Spider Wallet first.");return;}
   const amount=Number(spiderSendAmount);
   if(!Number.isFinite(amount)||amount<=0){setSpiderSendStatus("Enter a positive SOL amount.");return;}
   let recipient;try{recipient=new PublicKey(spiderSendAddress.trim());}catch(error){setSpiderSendStatus("Enter a valid Solana recipient address.");return;}
   if(recipient.toBase58()===spiderWalletAddress){setSpiderSendStatus("Recipient is the same as Spider Wallet.");return;}
   setSpiderSendBusy(true);setSpiderSendStatus("Checking balance and preparing a locally signed SOL transfer…");
   let sendAttempted=false,signature="";
   try{
     if(biometricEnabled&&!(await onConfirmIdentity()))throw new Error("Device verification was not completed.");
     const keypair=Keypair.fromSecretKey(Buffer.from(spiderWalletSecret,"base64"));
     if(keypair.publicKey.toBase58()!==spiderWalletAddress)throw new Error("Spider Wallet key/address mismatch.");
     const rpcUrl=Constants.expoConfig?.extra?.solanaRpcUrl||"https://api.mainnet-beta.solana.com";
     const connection=new Connection(rpcUrl,"confirmed");
     const lamports=Math.floor(amount*LAMPORTS_PER_SOL);
     if(lamports<=0)throw new Error("Amount is below one lamport.");
     const balance=await connection.getBalance(keypair.publicKey,"confirmed");
     if(balance<lamports+10000)throw new Error("Insufficient SOL. Keep at least 0.00001 SOL available for network fees.");
     const blockhash=await connection.getLatestBlockhash("confirmed");
     const message=new TransactionMessage({payerKey:keypair.publicKey,recentBlockhash:blockhash.blockhash,instructions:[SystemProgram.transfer({fromPubkey:keypair.publicKey,toPubkey:recipient,lamports})]}).compileToV0Message();
     const transaction=new VersionedTransaction(message);transaction.sign([keypair]);
     sendAttempted=true;
     signature=await connection.sendRawTransaction(transaction.serialize(),{maxRetries:3,preflightCommitment:"confirmed"});
     const confirmed=await connection.confirmTransaction({signature,blockhash:blockhash.blockhash,lastValidBlockHeight:blockhash.lastValidBlockHeight},"confirmed");
     if(confirmed.value.err){sendAttempted=false;throw new Error("Solana reported a failed transfer: "+JSON.stringify(confirmed.value.err));}
     sendAttempted=false;
     setSpiderSendStatus("TRANSFER CONFIRMED · "+signature);
     setSpiderSendAmount("");await refreshSpiderWallet();
     await sendLocalAlert("Spider Wallet transfer confirmed",amount+" SOL sent to "+recipient.toBase58().slice(0,8)+"…");
   }catch(error){
     const rejected=!signature&&/simulation failed|preflight|insufficient|blockhash not found/i.test(String(error.message));
     if(sendAttempted&&!rejected){setSpiderSendAmount("");setSpiderSendStatus("STATUS UNKNOWN · The transfer may have been sent. Check your balance and a Solana explorer before sending again. "+(signature||""));}
     else setSpiderSendStatus(String(error.message||"SOL transfer failed."));
   }
   finally{setSpiderSendBusy(false);}
 }
 async function importSpiderWalletBackup(){
   if(spiderWalletAddress){setSpiderWalletStatus("A Spider Wallet already exists on this device. Import is disabled to prevent accidental replacement.");return;}
   try{
     if(await SecureStore.getItemAsync("huntx_spider_wallet_secret_v1"))throw new Error("A Spider Wallet key is already stored on this device. Nothing was replaced.");
     const parsed=JSON.parse(spiderImportText.trim());
     if(!Array.isArray(parsed)||parsed.length!==64||parsed.some(x=>!Number.isInteger(x)||x<0||x>255))throw new Error("Use the 64-number JSON backup exported by Spider Wallet.");
     const keypair=Keypair.fromSecretKey(Uint8Array.from(parsed));
     const encoded=Buffer.from(keypair.secretKey).toString("base64");
     await SecureStore.setItemAsync("huntx_spider_wallet_secret_v1",encoded);
     setSpiderWalletSecret(encoded);setSpiderWalletAddress(keypair.publicKey.toBase58());setSpiderImportText("");
     setSpiderWalletStatus("SPIDER WALLET RESTORED LOCALLY · VERIFY THE ADDRESS BEFORE FUNDING.");
   }catch(error){setSpiderWalletStatus("Import failed: "+String(error.message||"Invalid private-key backup."));}
 }
 async function executeSpiderWalletSwap(side){
   if(!paid||!authToken){setSpiderTradeStatus("Premium account access is required. No transaction was created.");return;}
   if(!spiderWalletSecret||!spiderWalletAddress){setSpiderTradeStatus("Create or restore Spider Wallet on this device first.");return;}
   if(!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(spiderTradeMint.trim())){setSpiderTradeStatus("Enter a valid Solana token mint.");return;}
   if(side==="BUY"&&(!(Number(spiderTradeUsd)>0)||!Number.isFinite(Number(spiderTradeUsd)))){setSpiderTradeStatus("Enter a positive USD amount for this BUY.");return;}
   if(side==="BUY"&&maxTradeUsd!=null&&Number(spiderTradeUsd)>maxTradeUsd){setSpiderTradeStatus("BUY blocked: amount exceeds your saved maximum per trade.");return;}
   if(side==="BUY"&&maxTradeUsd==null){setSpiderTradeStatus("Set and save your four risk limits before buying.");return;}
   if(side==="SELL"&&(!(Number(spiderTradeTokenAmount)>0)||!Number.isFinite(Number(spiderTradeTokenAmount)))){setSpiderTradeStatus("Enter a positive token amount to sell.");return;}
   setSpiderTradeBusy(true);let requestId="";let submitted=false;
   try{
     if(biometricEnabled&&!(await onConfirmIdentity()))throw new Error("Device verification was not completed.");
     const headers={Authorization:"Bearer "+authToken,"Content-Type":"application/json",Accept:"application/json"};
     const response=await fetch(API+"/me/trading/order",{method:"POST",headers,body:JSON.stringify({wallet_address:spiderWalletAddress,token_mint:spiderTradeMint.trim(),side,amount_usd:side==="BUY"?Number(spiderTradeUsd):undefined,token_amount:side==="SELL"?Number(spiderTradeTokenAmount):undefined})});
     const order=await response.json();if(!response.ok)throw new Error(typeof order.detail==="string"?order.detail:(order.detail?.message||"Jupiter could not prepare the Spider Wallet swap."));
     if(!order.transaction||!order.request_id)throw new Error("No signable Jupiter transaction was returned.");
     requestId=order.request_id;
     const keypair=Keypair.fromSecretKey(Buffer.from(spiderWalletSecret,"base64"));
     if(keypair.publicKey.toBase58()!==spiderWalletAddress)throw new Error("Spider Wallet key/address mismatch. Nothing was signed.");
     const tx=VersionedTransaction.deserialize(Buffer.from(order.transaction,"base64"));
     tx.sign([keypair]);
     const signed=Buffer.from(tx.serialize()).toString("base64");
     setSpiderTradeStatus("Signed locally by Spider Wallet. Submitting the exact quoted transaction…");
     submitted=true;
     const execResponse=await fetch(API+"/me/trading/execute",{method:"POST",headers,body:JSON.stringify({request_id:requestId,signed_transaction:signed})});
     const execution=await execResponse.json();if(!execResponse.ok)throw new Error(typeof execution.detail==="string"?execution.detail:(execution.detail?.message||"Transaction submission failed."));
     let record=execution.record||{};
     for(let attempt=0;record.pending&&attempt<10;attempt++){
       await new Promise(resolve=>setTimeout(resolve,3000));
       const confirmResponse=await fetch(API+"/me/trading/confirm",{method:"POST",headers,body:JSON.stringify({request_id:requestId,signature:record.tx_signature})});
       const confirmed=await confirmResponse.json();if(!confirmResponse.ok)throw new Error(typeof confirmed.detail==="string"?confirmed.detail:(confirmed.detail?.message||"Could not verify finality."));
       record=confirmed;
     }
     if(record.pending){setSpiderTradeStatus("SUBMITTED, NOT YET FINAL · "+String(record.tx_signature||"").slice(0,14)+"… Do not repeat this order. Refresh trade history later.");return;}
     setSpiderTradeStatus("FINALIZED · "+String(record.side||side)+" · "+String(record.tx_signature||execution.execution?.signature||"").slice(0,18)+"…");
     setSpiderTradeTokenAmount("");
     await refreshSpiderWallet();
     await loadTradeHistory(authToken);
     await sendLocalAlert("Spider Wallet swap confirmed",String(record.side||side)+" transaction finalized on Solana.");
   }catch(error){
     if(requestId&&!submitted){try{await fetch(API+"/me/trading/cancel",{method:"POST",headers:{Authorization:"Bearer "+authToken,"Content-Type":"application/json"},body:JSON.stringify({request_id:requestId})});}catch(cancelError){}}
     setSpiderTradeStatus(String(error.message||"Spider Wallet swap failed.")+(submitted?" · Do not repeat this order until you have checked trade history and your wallet.":""));
   }finally{setSpiderTradeBusy(false);}
 }
 async function analyzeWallet(overrideAddress=null,overrideChain=null){
   if(!allowed){setWalletStatus(lockedMessage("Your 48-hour trial has ended. Subscribe to restore wallet analysis."));return}
   const chain=overrideChain||walletChain;
   const address=String(overrideAddress||walletAddress).trim();
   if(!address){setWalletStatus("Enter a public "+chain.toUpperCase()+" wallet address.");return}
   if(chain==="solana"&&!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(address)){setWalletStatus("Enter a valid public Solana wallet address.");return}
   if(chain!=="solana"&&!/^0x[a-fA-F0-9]{40}$/.test(address)){setWalletStatus("Enter a valid public EVM wallet address (0x followed by 40 hexadecimal characters).");return}
   if(overrideAddress)setWalletAddress(address);
   setWalletChain(chain);setWalletBusy(true);setWalletData(null);setWalletStatus("Reading live "+chain.toUpperCase()+" public-chain data…");
   try{
     const path=chain==="solana"?"/wallet/solana/"+encodeURIComponent(address):"/wallet/evm/"+chain+"/"+encodeURIComponent(address);
     const response=await apiFetch("https://huntx-ai-api.onrender.com"+path);
     const data=await response.json();
     if(!response.ok)throw new Error(data.detail||"Wallet lookup failed");
     setWalletData(data);
     const historyItem={query:address,chain,scannedAt:data.scannedAt||new Date().toISOString(),count:data.tokenCount||data.tokenHoldings?.length||data.sentTransactionCount||0};
     const nextHistory=[historyItem,...walletSearchHistory.filter(item=>String(item.query||"").toLowerCase()!==address.toLowerCase()||(item.chain||"solana")!==chain)].slice(0,10);
     setWalletSearchHistory(nextHistory);AsyncStorage.setItem("huntx_wallet_search_history_v1",JSON.stringify(nextHistory)).catch(()=>{});
     setWalletStatus((data.dataState||"LIVE")+" "+chain.toUpperCase()+" WALLET SNAPSHOT READY · "+(chain==="solana"?"TOKEN PRICES "+(data.priceState||"UNKNOWN"):(data.indexer&&data.indexer!=="UNAVAILABLE"?"INDEXED TOKENS + RECENT OPERATIONS":"PUBLIC RPC FALLBACK · NATIVE BALANCE ONLY")));
   }catch(error){setWalletData(null);setWalletStatus(String(error.message||"Wallet analysis unavailable"))}
   finally{setWalletBusy(false)}
 }
 async function loadSolanaTokenDetails(token=selectedToken){
   if(!token||String(token.chainId).toLowerCase()!=="solana"){setTokenOnchainStatus("On-chain mint inspection is currently available for Solana tokens only.");return;}
   const mint=String(token.tokenAddress||"");
   if(!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(mint)){setTokenOnchainStatus("A valid Solana mint address is not available.");return;}
   setTokenOnchainInfo(null);setTokenOnchainStatus("READING SOLANA MINT + SUPPLY + TOP TOKEN ACCOUNTS…");
   try{
     const response=await apiFetch("https://huntx-ai-api.onrender.com/wallet/token/solana/"+encodeURIComponent(mint));
     const data=await response.json();if(!response.ok)throw new Error(data.detail||"Token information unavailable");
     setTokenOnchainInfo(data);setTokenOnchainStatus("LIVE SOLANA MINT DATA · "+(data.scannedAt||"timestamp unavailable"));
   }catch(error){setTokenOnchainStatus(String(error.message||"Token details unavailable"));}
 }
 
 async function runTokenDangerScan(token=selectedToken){
   if(!token){setDangerScanStatus("Select a token before running Rug Shield.");return;}
   const chain=String(token.chainId||"").toLowerCase();
   const address=String(token.tokenAddress||"").trim();
   let path="";
   if(chain==="solana"){
     if(!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(address)){setDangerScanStatus("A valid Solana mint address is not available.");return;}
     path="/intelligence/token/solana/"+encodeURIComponent(address);
   }else if(["ethereum","eth","1"].includes(chain)){
     if(!/^0x[a-fA-F0-9]{40}$/.test(address)){setDangerScanStatus("A valid Ethereum contract address is not available.");return;}
     path="/intelligence/token/ethereum/"+encodeURIComponent(address);
   }else if(["bsc","bnb","56"].includes(chain)){
     if(!/^0x[a-fA-F0-9]{40}$/.test(address)){setDangerScanStatus("A valid BNB Chain contract address is not available.");return;}
     path="/intelligence/token/bsc/"+encodeURIComponent(address);
   }else{
     setDangerScanStatus("Rug Shield supports Solana, Ethereum and BNB Chain tokens only.");return;
   }
   setDangerScan(null);setDangerScanBusy(true);setDangerScanStatus("VERIFYING "+chain.toUpperCase()+" CONTRACT, TRADING AND HOLDER RISKS…");
   try{
     const response=await apiFetch("https://huntx-ai-api.onrender.com"+path);
     const data=await response.json();if(!response.ok)throw new Error(data.detail||"Token danger scan unavailable");
     setDangerScan(data);setDangerScanStatus("SCAN COMPLETE · "+chain.toUpperCase()+" · "+String(data.data_state||"UNKNOWN")+" · "+String(data.data_source||"SECURITY PROVIDER"));
   }catch(error){setDangerScanStatus(String(error.message||"Token danger scan unavailable"));}
   finally{setDangerScanBusy(false);}
 }

 async function runTokenBacktest(token){
   if(!allowed){setBacktestResults(old=>({...old,[String(token.chainId)+":"+String(token.pairAddress||"")]:lockedMessage("Your 48-hour trial has ended. Subscribe to restore research tools.")}));return}
   const key=String(token.chainId)+":"+String(token.pairAddress||"");
   if(!token.pairAddress){setBacktestResults(old=>({...old,[key]:"No indexed pool address is available for this token."}));return}
   setBacktestBusy(old=>({...old,[key]:true}));
   setBacktestResults(old=>({...old,[key]:"Loading historical hourly candles…"}));
   try{
     const response=await apiFetch("https://huntx-ai-api.onrender.com/crawler/backtest/"+encodeURIComponent(token.chainId)+"/"+encodeURIComponent(token.pairAddress));
     const data=await response.json();if(!response.ok)throw new Error(data.detail||"Backtest unavailable");
     if(!data.available){setBacktestResults(old=>({...old,[key]:data.reason||"Not enough history."}));return}
     setBacktestResults(old=>({...old,[key]:data}));
   }catch(error){setBacktestResults(old=>({...old,[key]:String(error.message||"Backtest unavailable")}))}
   finally{setBacktestBusy(old=>({...old,[key]:false}))}
 }

 async function loadSignalHistory(token=authToken){
   if(!token){setSignalHistoryStatus("Sign in to sync signal history.");return}
   try{const r=await fetch("https://huntx-ai-api.onrender.com/me/signals/history?limit=100",{headers:{Authorization:"Bearer "+token,Accept:"application/json"},cache:"no-store"});const d=await r.json();if(!r.ok)throw new Error(d.detail||"Signal history unavailable");setSignalHistory(Array.isArray(d.items)?d.items:[]);setSignalHistoryStatus("ACCOUNT SYNC · "+Number(d.count||0)+" SAVED SIGNALS")}
   catch(e){setSignalHistoryStatus(String(e.message||"Signal history unavailable"))}
 }
 async function loadTradeHistory(token=authToken){
   if(!token){setTradeHistoryStatus("Sign in with premium access to view trade history.");return}
   try{const r=await fetch("https://huntx-ai-api.onrender.com/me/trades?limit=100",{headers:{Authorization:"Bearer "+token,Accept:"application/json"},cache:"no-store"});const d=await r.json();if(!r.ok)throw new Error(d.detail||"Trade history unavailable");setTradeHistory(Array.isArray(d.items)?d.items:[]);setTradeHistoryStatus("ACCOUNT SYNC · "+Number(d.count||0)+" CONFIRMED TRADE RECORDS")}
   catch(e){setTradeHistoryStatus(String(e.message||"Trade history unavailable"))}
 }
 async function executeWalletOrder(side){
   if(!paid||!authToken){setTradeOrderStatus("Verified premium sign-in is required for trading.");return}
   if(!phantomSdkReady){setTradeOrderStatus("Wallet connection is not configured yet. HUNTX needs its Phantom SDK key from the Phantom developer portal.");return}
   if(!isLoggedIn||!phantom){showLoginOptions();return}
   if(!walletAddress){setTradeOrderStatus("No Solana account was returned by Phantom.");return}
   if(!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(tradeTokenMint.trim())){setTradeOrderStatus("Enter a valid Solana token mint address.");return}
   if(side==="BUY"&&(!(Number(tradeAmountUsd)>0)||!Number.isFinite(Number(tradeAmountUsd)))){setTradeOrderStatus("Enter a positive USD buy amount.");return}
    if(side==="BUY"&&maxTradeUsd==null){setTradeOrderStatus("BUY BLOCKED · Set your own risk limits first (Auto Trader → Your risk settings).");return}
    if(side==="BUY"&&Number(tradeAmountUsd)>maxTradeUsd){setTradeOrderStatus("BUY BLOCKED · Your amount exceeds your saved per-trade maximum of $"+maxTradeUsd.toFixed(2)+". Update your risk settings or lower the order amount.");return}
   if(side==="SELL"&&(!(Number(tradeTokenAmount)>0)||!Number.isFinite(Number(tradeTokenAmount)))){setTradeOrderStatus("Enter a positive token amount to sell.");return}
   setTradeOrderBusy(true);setTradeOrderStatus("Checking account entitlement, wallet balance and server risk limits…");
   let pendingRequestId="";let executionSubmitted=false;
   if(biometricEnabled&&!(await onConfirmIdentity())){setTradeOrderStatus("Verification not completed. No order was created.");setTradeOrderBusy(false);return}
   try{
     const headers={Authorization:"Bearer "+authToken,"Content-Type":"application/json",Accept:"application/json"};
     const orderResponse=await fetch("https://huntx-ai-api.onrender.com/me/trading/order",{method:"POST",headers,body:JSON.stringify({wallet_address:walletAddress,token_mint:tradeTokenMint.trim(),side,amount_usd:side==="BUY"?Number(tradeAmountUsd):undefined,token_amount:side==="SELL"?Number(tradeTokenAmount):undefined})});
     const order=await orderResponse.json();
     if(!orderResponse.ok)throw new Error(typeof order.detail==="string"?order.detail:(order.detail?.message||"Jupiter could not prepare this order."));
     if(!order.transaction||!order.request_id)throw new Error("Jupiter did not return a signable transaction.");
     pendingRequestId=order.request_id;
     const feeEstimate=Number(order.estimated_huntx_fee_usd||0);
     const tradeEstimate=Number(order.estimated_trade_value_usd||0);
     setTradeOrderStatus("QUOTE · "+String(order.side||side)+" "+String(order.token_symbol||"TOKEN")+" · estimated value $"+tradeEstimate.toFixed(4)+" · HUNTX fee 1% = "+String(order.huntx_fee_sol)+" SOL (≈ $"+feeEstimate.toFixed(4)+"), included in this transaction · Solana mainnet · wallet "+walletAddress.slice(0,4)+"…"+walletAddress.slice(-4)+". Network fees are separate. Nothing is sent until you sign.");
     const unsigned=VersionedTransaction.deserialize(Buffer.from(order.transaction,"base64"));
     const signed=await phantom.providers.solana.signTransaction(unsigned);
     const signedTransaction=Buffer.from(signed.serialize()).toString("base64");
     executionSubmitted=true;
     setTradeOrderStatus("Wallet signed. Sending to Solana and waiting for finality…");
     const executeResponse=await fetch("https://huntx-ai-api.onrender.com/me/trading/execute",{method:"POST",headers,body:JSON.stringify({request_id:order.request_id,signed_transaction:signedTransaction})});
     const execution=await executeResponse.json();
     if(!executeResponse.ok)throw new Error(typeof execution.detail==="string"?execution.detail:(execution.detail?.message||"Jupiter could not confirm this trade."));
     let rec=execution.record||{};
     for(let attempt=0;rec.pending&&attempt<10;attempt++){
       await new Promise(resolve=>setTimeout(resolve,3000));
       const confirmResponse=await fetch("https://huntx-ai-api.onrender.com/me/trading/confirm",{method:"POST",headers,body:JSON.stringify({request_id:order.request_id,signature:rec.tx_signature})});
       const confirmed=await confirmResponse.json();
       if(!confirmResponse.ok)throw new Error(typeof confirmed.detail==="string"?confirmed.detail:(confirmed.detail?.message||"Could not verify this trade."));
       rec=confirmed;
     }
     if(rec.pending){setTradeOrderStatus("SUBMITTED, NOT YET FINAL · "+String(rec.tx_signature||"").slice(0,12)+"… Open trade history later to record it. Do not repeat the order.");return}
     const feeRecord=rec.huntx_fee||{};
     setTradeOrderStatus("FINALIZED ON-CHAIN · "+String(rec.side||side)+" "+String(rec.quantity||"")+" "+String(order.token_symbol||"TOKEN")+" · HUNTX 1% fee "+String(feeRecord.fee_amount_native||order.huntx_fee_sol)+" SOL ("+String(feeRecord.status||"already recorded")+") · "+String(rec.tx_signature||execution.execution?.signature||"").slice(0,12)+"…");
     setTradeTokenAmount("");
     await sendLocalAlert("HUNTX trade confirmed",String(rec.side||side)+" "+String(order.token_symbol||"TOKEN")+" was confirmed on Solana.");
     await loadTradeHistory(authToken);
   }catch(error){if(pendingRequestId&&!executionSubmitted){try{await fetch("https://huntx-ai-api.onrender.com/me/trading/cancel",{method:"POST",headers:{Authorization:"Bearer "+authToken,"Content-Type":"application/json",Accept:"application/json"},body:JSON.stringify({request_id:pendingRequestId})})}catch(cancelError){}}setTradeOrderStatus(String(error.message||"Order cancelled or failed.")+(executionSubmitted?" · Do not repeat this order until you have checked trade history and your wallet.":""))}
   finally{setTradeOrderBusy(false)}
 }
 async function refreshLiveSignals(){
   if(!paid){setSignalStatus("Full live signal feed and history require premium. Trial members receive two daily high-priority recommendations at 10:00 AM and 7:00 PM local time.");return}
   if(signalBusy)return;
   setSignalBusy(true);setSignalStatus("Scanning real market candles for technical setups…");
   try{
     const response=await apiFetch("https://huntx-ai-api.onrender.com/crawler/signals/live?limit=12&timeframe="+encodeURIComponent(signalTimeframe)+"",{headers:{Accept:"application/json",Authorization:"Bearer "+authToken},cache:"no-store"});
     const data=await response.json();
     if(!response.ok)throw new Error(data.detail||"Signal scan unavailable");
     setLiveSignals(Array.isArray(data.signals)?data.signals:[]);
     if(Array.isArray(data.signals)&&data.signals.length){
       const ids=data.signals.map(item=>String(item.id)+":"+String(item.setup)+":"+String(item.candleTime||""));
       const priorRaw=await AsyncStorage.getItem("huntx_last_signal_alert_ids");
       const prior=new Set(priorRaw?JSON.parse(priorRaw):[]);
       const fresh=data.signals.filter((item,index)=>!prior.has(ids[index]));
       await AsyncStorage.setItem("huntx_last_signal_alert_ids",JSON.stringify(ids));
     }
     const signalItems=(Array.isArray(data.signals)?data.signals:[]).map(item=>({...item,id:String(item.id)+":"+String(item.setup)+":"+String(item.candleTime||data.scannedAt||Date.now()),referencePrice:Number(item.priceUsd)||null,detectedAt:data.scannedAt||new Date().toISOString()}));
     if(signalItems.length){
       const saved=await fetch("https://huntx-ai-api.onrender.com/me/signals/history",{method:"POST",headers:{Authorization:"Bearer "+authToken,"Content-Type":"application/json",Accept:"application/json"},body:JSON.stringify({items:signalItems})});
       const sd=await saved.json();if(!saved.ok)throw new Error(sd.detail||"Could not save signal history");
       if(fresh.length&&Number(sd.notifications?.accepted||0)===0){
         await sendLocalAlert("HUNTX · "+fresh.length+" new signal(s)",fresh.slice(0,3).map(item=>(item.symbol||"Token")+" "+(item.setup==="LONG_SETUP"?"LONG SETUP":"EXIT SETUP")).join(" · "));
       }
     }
     await loadSignalHistory(authToken);
     setSignalStatus("LIVE "+signalTimeframe.toUpperCase()+" SCAN · "+Number(data.scannedCandidates||0)+" CANDIDATES · "+Number(data.count||0)+" SETUPS · AUTO-REFRESH 5 MIN");
   }catch(error){setLiveSignals([]);setSignalStatus(String(error.message||"Signal scan unavailable"))}
   finally{setSignalBusy(false)}
 }

 async function searchGlobal(overrideQuery=null){
   if(!allowed){setGlobalStatus(lockedMessage("Your 48-hour trial has ended. Subscribe to restore global search."));return}
   const query=String(overrideQuery||globalQuery).trim();if(query.length<2){setGlobalStatus("Enter at least two characters.");return}
   if(overrideQuery)setGlobalQuery(query);
   setGlobalBusy(true);setGlobalStatus("Searching token markets, public web, X and wallet records…");setGlobalResults([]);
   const results=[],failures=[];
   try{
     const jobs=await Promise.allSettled([
       apiFetch("https://huntx-ai-api.onrender.com/crawler/search?q="+encodeURIComponent(query)+"&chain=all&limit=30").then(async r=>{const d=await r.json();if(!r.ok)throw new Error(d.detail||"Token search unavailable");return d}),
       apiFetch("https://huntx-ai-api.onrender.com/crawler/x-search?q="+encodeURIComponent(query)+"&limit=15").then(async r=>{const d=await r.json();if(!r.ok)throw new Error(d.detail||"X search unavailable");return d}),
       apiFetch("https://huntx-ai-api.onrender.com/crawler/web?q="+encodeURIComponent(query)+"&limit=20").then(async r=>{const d=await r.json();if(!r.ok)throw new Error(d.detail||"Public web search unavailable");return d})
     ]);
     if(jobs[0].status==="fulfilled")results.push(...(jobs[0].value.tokens||[]).map(t=>({...t,type:"TOKEN",source:"LIVE TOKEN MARKET",scannedAt:jobs[0].value.scannedAt})));
     else failures.push("TOKEN MARKET: "+String(jobs[0].reason?.message||jobs[0].reason));
     if(jobs[1].status==="fulfilled")results.push(...(jobs[1].value.posts||[]).map(p=>({...p,type:"X POST",source:"X API v2",scannedAt:jobs[1].value.scannedAt})));
     else failures.push("X: "+String(jobs[1].reason?.message||jobs[1].reason));
     if(jobs[2].status==="fulfilled")results.push(...(jobs[2].value.results||[]).map(row=>({...row,type:"WEB",source:row.source||"PUBLIC WEB",scannedAt:jobs[2].value.scannedAt})));
     else failures.push("WEB: "+String(jobs[2].reason?.message||jobs[2].reason));
     if(/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(query)){
       try{const r=await apiFetch("https://huntx-ai-api.onrender.com/wallet/solana/"+encodeURIComponent(query));const d=await r.json();if(!r.ok)throw new Error(d.detail||"Wallet lookup unavailable");results.unshift({...d,type:"WALLET",source:"SOLANA PUBLIC RPC"});}
       catch(error){failures.push("SOLANA WALLET: "+String(error.message||error));}
     }else if(/^0x[a-fA-F0-9]{40}$/.test(query)){
       const evm=await Promise.allSettled(["ethereum","bsc"].map(async chain=>{const r=await apiFetch("https://huntx-ai-api.onrender.com/wallet/evm/"+chain+"/"+encodeURIComponent(query));const d=await r.json();if(!r.ok)throw new Error(d.detail||"Wallet lookup unavailable");return d;}));
       for(let i=0;i<evm.length;i++){if(evm[i].status==="fulfilled")results.unshift({...evm[i].value,type:"WALLET",source:evm[i].value.chain.toUpperCase()+" PUBLIC RPC"});else failures.push(["ETHEREUM","BNB"][i]+" WALLET: "+String(evm[i].reason?.message||evm[i].reason));}
     }
     setGlobalResults(results);
     const historyItem={query,scannedAt:new Date().toISOString(),count:results.length};
     const nextHistory=[historyItem,...globalHistory.filter(item=>String(item.query||"").toLowerCase()!==query.toLowerCase())].slice(0,10);
     setGlobalHistory(nextHistory);AsyncStorage.setItem("huntx_global_search_history_v1",JSON.stringify(nextHistory)).catch(()=>{});
     const sourceCount=jobs.filter(j=>j.status==="fulfilled").length+(results.some(item=>item.type==="WALLET")?1:0);
     setGlobalStatus("GLOBAL SEARCH · "+results.length+" RESULTS · "+sourceCount+" SOURCES"+(failures.length?" · PARTIAL: "+failures.join(" · "):""));
     if(!results.length)setGlobalStatus("NO MATCHING PUBLIC RECORDS · "+(failures.join(" · ")||"No records were returned."));
   }catch(error){setGlobalStatus("GLOBAL SEARCH ERROR · "+String(error.message||error))}
   finally{setGlobalBusy(false)}
 }

 async function refreshTrends(force=false){
   if(!allowed){setTrendStatus(lockedMessage("Your 48-hour trial has ended. Subscribe to restore trend intelligence."));return}
   setTrendBusy(true);setTrendStatus("Scanning permitted public RSS sources…");
   try{
     const response=await apiFetch(API+"/intelligence/trends?limit=30"+(force?"&refresh=true":""));
     const data=await response.json();
     if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Trend sources are unavailable.");
     setTrendReport(data);
     setTrendStatus((data.dataState||"UNKNOWN")+" · "+(data.sourceCount||0)+" sources · "+(data.articleCount||0)+" articles · "+(data.trendCount||0)+" candidates");
   }catch(error){setTrendReport(null);setTrendStatus(String(error.message||"Trend intelligence unavailable."));}
   finally{setTrendBusy(false)}
 }

 async function searchTrendSubject(force=false,overrideQuery=null){
   if(!allowed){setTrendSubjectStatus(lockedMessage("Your 48-hour trial has ended. Subscribe to restore Trend-to-Memecoin research."));return}
   const query=String(overrideQuery||trendSubjectQuery).trim();
   if(query.length<2){setTrendSubjectStatus("Enter at least two characters to start a subject crawl.");return}
   if(overrideQuery)setTrendSubjectQuery(query);
   setTrendSubjectBusy(true);setTrendSubjectStatus("Launching independent trend-to-memecoin crawler…");
   try{
     const response=await apiFetch(API+"/intelligence/memecoin-search?q="+encodeURIComponent(query)+(force?"&refresh=true":""));
     const data=await response.json();
     if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Trend subject search unavailable.");
     setTrendSubjectReport(data);
     const historyItem={query,scannedAt:data.scannedAt||new Date().toISOString(),resultCount:data.resultCount||0,dataState:data.dataState||"UNKNOWN"};
     const nextHistory=[historyItem,...trendSubjectHistory.filter(item=>String(item.query||"").toLowerCase()!==query.toLowerCase())].slice(0,12);
     setTrendSubjectHistory(nextHistory);
     AsyncStorage.setItem("huntx_trend_memecoin_history_v1",JSON.stringify(nextHistory)).catch(()=>{});
     setTrendSubjectStatus((data.dataState||"UNKNOWN")+" · "+(data.sourceCount||0)+" source families · "+(data.resultCount||0)+" evidence records · "+(data.momentum||"MOMENTUM UNKNOWN"));
   }catch(error){setTrendSubjectReport(null);setTrendSubjectStatus(String(error.message||"Trend subject search unavailable."));}
   finally{setTrendSubjectBusy(false)}
 }

 async function searchX(overrideQuery=null){
   if(!allowed){setXStatus(lockedMessage("Your 48-hour trial has ended. Subscribe to restore X research."));return}
   const query=String(overrideQuery||xQuery).trim();
   if(query.length<2){setXStatus("Enter at least two characters.");return}
   if(overrideQuery)setXQuery(query);
   setXBusy(true);setXStatus("Searching recent public X posts…");
   try{
     const response=await apiFetch("https://huntx-ai-api.onrender.com/crawler/x-search?q="+encodeURIComponent(query)+"&limit=20");
     const data=await response.json();
     if(!response.ok)throw new Error(data.detail||"X search unavailable");
     setXPosts(data.posts||[]);
     const historyItem={query,scannedAt:new Date().toISOString(),count:data.count||0};
     const nextHistory=[historyItem,...xSearchHistory.filter(item=>String(item.query||"").toLowerCase()!==query.toLowerCase())].slice(0,10);
     setXSearchHistory(nextHistory);AsyncStorage.setItem("huntx_x_search_history_v1",JSON.stringify(nextHistory)).catch(()=>{});
     setXStatus("LIVE X SEARCH · "+(data.count||0)+" POSTS");
   }catch(error){
     setXPosts([]);
     setXStatus(String(error.message||"X search unavailable"));
   }finally{setXBusy(false)}
 }
 function setTokens(rows){
   const normalized=(Array.isArray(rows)?rows:[]).map(token=>({...token,pool:token.pool||token.pairAddress||token.poolAddress||token.pair_address||null}));
   setCrawlerTokens(normalized);
 }

 async function scanSpider(modeOverride){
   const activeMode=modeOverride||marketMode;
   if(!allowed){setCrawlerStatus(lockedMessage("Your 48-hour trial has ended. Subscribe to restore spider search."));return}
   if(crawlerBusy){pendingScanRef.current=true;return}
   setCrawlerBusy(true);setCrawlerStatus("Connecting to HUNTX live discovery API…");
   const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),45000);
   try{
     const base="https://huntx-ai-api.onrender.com/crawler/";
     const url=spiderQuery.trim()?base+"search?q="+encodeURIComponent(spiderQuery.trim())+"&chain=all&limit=80":activeMode==="new"?base+"new-launches?limit=80&chain=all&max_age_hours=24":base+"scan?limit=80&chain=all&sort="+(["gain","loss","trending"].includes(activeMode)?activeMode:"");
     const response=await apiFetch(url,{headers:{Accept:"application/json"},cache:"no-store",signal:controller.signal});
     const data=await response.json();
     if(!response.ok)throw new Error(data.detail||"Crawler API HTTP "+response.status);
     if(data.ok===false)throw new Error(data.detail||"No public discovery feeds responded");
     const rows=Array.isArray(data.tokens)?data.tokens:[];
     setTokens(rows);
     const state=data.cacheHit?"CACHED":(data.dataState||"LIVE");
     const coverage=data.networkCoverage?(data.networkCoverage.sampledNetworks||[]).length+"/"+(data.networkCoverage.discoveredNetworks||"?")+" NETWORKS":"";
     setCrawlerStatus(state+" "+(spiderQuery.trim()?"TOKEN SEARCH":activeMode==="new"?"NEW-LAUNCH SCAN":"ETHEREUM + SOLANA + BNB SCAN")+" · "+rows.length+" TOKENS · "+(data.sourceCount??"")+" FEEDS · "+coverage+" · "+(data.durationMs??"")+"ms");
   }catch(error){
     const message=error.name==="AbortError"?"API request timed out after 45 seconds":String(error.message||"Unknown crawler error");
     setCrawlerStatus("CRAWLER ERROR · "+message);
   }finally{clearTimeout(timeout);setCrawlerBusy(false)}
 }

 useEffect(()=>{
   if(!selectedToken){setChartCandles([]);setChartStatus("");return}
   let active=true;
   setChartCandles([]);
   setChartStatus("Loading real "+selectedTimeframe+" OHLCV candles…");
   const pool=selectedToken.pool||selectedToken.pairAddress||selectedToken.poolAddress;
   if(!pool){setChartStatus("No indexed liquidity pool is available for this token yet.");return()=>{active=false}}
   const url="https://huntx-ai-api.onrender.com/crawler/chart/"+encodeURIComponent(selectedToken.chainId)+"/"+encodeURIComponent(pool)+"?timeframe="+encodeURIComponent(selectedTimeframe)+"&limit=120";
   const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),25000);
   apiFetch(url,{headers:{Accept:"application/json"},cache:"no-store",signal:controller.signal})
    .then(async response=>{const data=await response.json();if(!response.ok)throw new Error(data.detail||"Chart feed HTTP "+response.status);return data})
    .then(data=>{if(!active)return;const rows=(data.candles||[]).filter(c=>[c.open,c.high,c.low,c.close].every(v=>Number.isFinite(Number(v))));setChartCandles(rows);const state=data.stale?"DELAYED":data.cacheHit?"CACHED":(data.dataState||"LIVE");setChartStatus(rows.length?state+" · REAL "+selectedTimeframe.toUpperCase()+" HISTORY · "+rows.length+" CANDLES":"No completed "+selectedTimeframe+" candle history is available for this pool yet.")})
    .catch(error=>{if(active)setChartStatus(error.name==="AbortError"?"Chart request timed out after 25 seconds":String(error.message||"Historical chart feed unavailable."))})
    .finally(()=>clearTimeout(timeout));
   return()=>{active=false;clearTimeout(timeout);controller.abort()};
 },[selectedToken,selectedTimeframe]);
 autoScanRef.current=()=>{if(!spiderQuery.trim())scanSpider()};
 useEffect(()=>{if(!allowed||!authToken)return;scanSpider();const timer=setInterval(()=>{if(AppState.currentState==="active")autoScanRef.current()},90000);return()=>clearInterval(timer)},[allowed,authToken]);
 // A mode picked while a scan was running is scanned as soon as that scan ends.
 useEffect(()=>{if(!crawlerBusy&&pendingScanRef.current){pendingScanRef.current=false;scanSpider()}},[crawlerBusy]);
 // Android back: close the open detail, then return Home, then leave the app.
 useEffect(()=>{
   const subscription=BackHandler.addEventListener("hardwareBackPress",()=>{
     if(selectedToken){setSelectedToken(null);setChartCandles([]);setChartStatus("");return true;}
     if(selectedTrade){setSelectedTrade(null);return true;}
     if(activeTab!=="home"){setActiveTab("home");return true;}
     return false;
   });
   return()=>subscription.remove();
 },[selectedToken,selectedTrade,activeTab]);
 useEffect(()=>{
  setPerformance(null);setPerformanceStatus("");
  if(walletMode!=="portfolio"||activeTab!=="wallet"||!authToken||!paid)return;
  let stale=false;
  fetch(API+"/me/trades/summary",{headers:{Authorization:"Bearer "+authToken,Accept:"application/json"},cache:"no-store"})
   .then(async r=>{const d=await r.json();if(!r.ok)throw new Error(typeof d.detail==="string"?d.detail:"Trade performance unavailable");if(!stale)setPerformance(d)})
   .catch(e=>{if(!stale)setPerformanceStatus(String(e.message||"Trade performance unavailable"))});
  return()=>{stale=true};
 },[walletMode,activeTab,authToken,paid]);
 const trialPanel=trial&&!paid?<View style={[s.statusPanel,{marginTop:12,marginBottom:14,borderColor:"#9d5cff"}]}><Text style={s.statusEyebrow}>YOUR 48-HOUR TRIAL · DAILY SIGNALS</Text><Text style={s.statusTitle}>10:00 AM + 7:00 PM LOCAL TIME</Text><Text style={s.mutedSmall}>Two daily high-priority market-signal slots. HUNTX uses your device time zone and only shows real, liquid, unflagged technical setups. A slot may remain empty when no setup qualifies.</Text><Text style={s.scanStatus}>{trialSignalStatus}</Text>{trialRecommendations.map(item=><View key={item.slot} style={{paddingVertical:8,borderBottomWidth:1,borderBottomColor:"#2e2054"}}><Text style={s.feature}>{item.slot} · {item.signal?.symbol||"No qualifying signal"}</Text><Text style={s.mutedSmall}>{item.signal?String(item.signal.setup||"").replace("_"," ")+" · "+String(item.signal.timeframe||"1h")+" · Liquidity $"+Number(item.signal.liquidityUsd||0).toLocaleString():"No verified high-priority setup was available at the last check."}</Text></View>)}</View>:null;
 return <SafeAreaView style={s.root}><LinearGradient pointerEvents="none" colors={G.screen} style={s.ambient}/><View style={{flex:1,minHeight:0}}><ScrollView key={activeTab} horizontal={false} directionalLockEnabled={true} nestedScrollEnabled={true} showsHorizontalScrollIndicator={false} contentContainerStyle={[s.pad,{width:"100%",alignSelf:"stretch"}]}>
 <View style={s.brandHeader}><View style={{flex:1}}><BrandLogo/><Text style={s.sub}>MULTI-CHAIN INTELLIGENCE · MOBILE</Text></View><Pressable testID="open-assistant" accessibilityRole="button" accessibilityLabel="Open the AI assistant" onPress={()=>setActiveTab("command")} style={s.aiHeaderButton}><Icon name="robot-happy-outline" size={20} color="#7dd3fc"/><Text style={s.aiHeaderLabel}>AI CHAT</Text></Pressable></View>
 {activeTab!=="home"&&<View style={s.pageHeader}>
  <View style={{flex:1,minWidth:0}}>
   <Text style={s.pageKicker}>{({spider:"AI SPIDER",tools:"TOOLBOX",more:"EVERYTHING",home:"HOME",market:"MARKET RADAR",wallet:"WALLET SEARCH",twitter:"X INTELLIGENCE",global:"GLOBAL SEARCH",trends:"TREND INTELLIGENCE",signals:"PREMIUM SIGNALS",auto:"AUTOMATION",command:"FUTURE INTELLIGENCE",account:"YOUR HUNTX ACCOUNT"})[activeTab]}</Text>
   <Text style={s.screenTitle}>{({spider:"AI Spider",tools:"Trading tools",more:"More",home:"Command deck",market:"Market radar",wallet:"Wallet intelligence",twitter:"Social intelligence",global:"Search everything",trends:"Trend radar",trendlab:"Trend-to-Memecoin Lab",signals:"Signal center",auto:"Trade workspace",command:"Spider intelligence",account:"Your command profile"})[activeTab]}</Text>
   <Text style={s.screenSubtitle}>{({spider:"Live research across public market sources.",tools:"Plan, practise and review.",more:"Every part of HUNTX.",home:"Discover early. Verify evidence. Move with clarity.",market:"Live token movement across supported markets.",wallet:"Trace public wallet activity and token exposure.",twitter:"Follow public conversation and on-chain references.",global:"One search across tokens, wallets and public posts.",trends:"Emerging public narratives from permitted RSS sources, with linked evidence.",trendlab:"Search any emerging subject, verify its story and explore evidence-led memecoin concepts.",signals:"Evidence-led technical setups. No fabricated calls.",auto:"Your wallet. Your limits. Your approval.",command:"A conversational interface for your research.",account:"Security, access and subscription controls."})[activeTab]}</Text>
  </View>
  <View style={s.liveBadge}><View style={s.liveDot}/><Text style={s.liveBadgeText}>HUNTX</Text></View>
 </View>}
{activeTab==="home"&&<Home token={authToken} paid={paid} trial={trial} daysLeft={daysLeft} tokens={crawlerTokens} signals={liveSignals} status={crawlerStatus} busy={crawlerBusy}
  go={key=>{const [tab,sub]=key.split(":");if(sub)setToolsTab(sub);setSelectedToken(null);setActiveTab(tab)}}
  openToken={t=>{setSelectedToken(t);setActiveTab("market")}}
  crawler={<View style={{marginBottom:6}}><SpiderRadar tokens={crawlerTokens} height={260} status={crawlerStatus} busy={crawlerBusy}/></View>}/>}
{activeTab==="tools"&&<Tools key={toolsTab} initial={toolsTab} token={authToken} paid={paid} tokens={crawlerTokens}/>}
{activeTab==="more"&&<View>{MORE.map(([key,label,note])=><Pressable key={key} onPress={()=>setActiveTab(key)} style={s.moreRow}><View style={s.moreIcon}><Icon name={MORE_ICONS[key]} size={22} color="#d9ccff"/></View><View style={{flex:1}}><Text style={s.moreTitle}>{label}</Text><Text style={s.mutedSmall}>{note}</Text></View><Icon name="chevron-right" size={24} color="#7dd3fc"/></Pressable>)}</View>}
{activeTab==="spider"&&<><View style={s.hero}><Text style={s.h1}>Your on-chain radar.</Text><Text style={s.muted}>Your original HUNTX crawler traces real discovery records from live public sources. No demo activity or fabricated findings.</Text><SpiderRadar tokens={crawlerTokens} height={420} status={crawlerStatus} busy={crawlerBusy}/><Text style={s.scanStatus}>{crawlerStatus}</Text><Text style={s.h2}>AI Spider Search Engine</Text><Text style={s.muted}>Search new launches and indexed memecoins across supported chains. The crawler follows returned records and highlights evidence from public market feeds.</Text><View style={s.searchRow}><TextInput value={spiderQuery} onChangeText={setSpiderQuery} placeholder="Search ticker, token or contract" placeholderTextColor="#7a70a8" style={[s.input,{flex:1,minWidth:0,marginBottom:0}]}/><Pressable style={[s.scanButton,crawlerBusy&&{opacity:.55}]} disabled={crawlerBusy} onPress={()=>scanSpider()}><Text style={s.btnText}>{crawlerBusy?"…":"SCAN"}</Text></Pressable></View><Text style={s.scanStatus}>{crawlerStatus}</Text>{crawlerTokens.slice(0,12).map((t,i)=>{const key=String(t.chainId)+":"+String(t.pairAddress||"");const result=backtestResults[key];return <View key={(t.chainId||"")+":"+(t.tokenAddress||i)}><Pressable style={s.tokenRow} onPress={()=>t.url&&Linking.openURL(t.url)}><View style={s.tokenLogo}>{t.logo?<Image source={{uri:t.logo}} style={{width:34,height:34,borderRadius:17}}/>:<Text style={s.check}>✦</Text>}</View><View style={{flex:1}}><Text style={s.feature}>{t.symbol||t.name||"Unknown token"}</Text><Text style={s.mutedSmall}>{t.chainId||"Chain"} · {t.ageMinutes==null?"Age unknown":t.ageMinutes+"m old"} · {t.marketRiskLevel||"unrated"} · score {t.opportunityScore??"—"}/100</Text></View><View style={{alignItems:"flex-end"}}><Text style={{color:t.change24h==null?"#968dbd":Number(t.change24h)>=0?"#00e6a0":"#ff6680",fontWeight:"800"}}>{t.isNew===true?"NEW":t.change24h==null?"—":(Number(t.change24h)>=0?"+":"")+Number(t.change24h).toFixed(1)+"%"}</Text><Text style={s.mutedSmall}>Liq {t.liquidityUsd?("$"+Number(t.liquidityUsd).toLocaleString()):"—"}</Text></View></Pressable><Pressable onPress={()=>runTokenBacktest(t)} style={{alignSelf:"flex-end",paddingVertical:6,paddingHorizontal:10}}><Text style={{color:"#7dd3fc",fontSize:10,fontWeight:"900"}}>{backtestBusy[key]?"TESTING…":"RUN HISTORICAL BACKTEST"}</Text></Pressable>{result&&<View style={{padding:10,backgroundColor:"#05030b",borderRadius:10,marginBottom:8}}>{typeof result==="string"?<Text style={s.mutedSmall}>{result}</Text>:<><Text style={s.feature}>Historical {result.timeframe} · {result.strategy}</Text><Text style={s.mutedSmall}>Trades {result.trades} · Wins {result.wins} · Losses {result.losses}</Text><Text style={s.mutedSmall}>Win rate {result.winRatePct}% · Loss rate {result.lossRatePct}%</Text><Text style={s.mutedSmall}>Net {result.netReturnPct}% · Max drawdown {result.maxDrawdownPct}% · Profit factor {result.profitFactor}</Text><Text style={s.mutedSmall}>{result.disclaimer}</Text></>}</View>}</View>})}{!crawlerTokens.length&&!crawlerBusy&&<Text style={s.mutedSmall}>No tokens returned yet. Retry the scan.</Text>}<Text style={s.mutedSmall}>Public discovery feed only. Token listings are not safety certification or investment advice.</Text></View>

</>}
{activeTab==="market"&&<><View style={s.hero}>
  <Text style={s.h2}>LIVE TOKEN MARKET</Text>
  <Text style={s.muted}>Live multi-chain memecoin bubbles from public DEX discovery feeds. Tap any coin to inspect its market data and real historical candles.</Text>
  <SpiderRadar tokens={crawlerTokens} mode="token" height={420} status={crawlerStatus} busy={crawlerBusy}/>
  <View style={s.searchRow}><TextInput value={spiderQuery} onChangeText={setSpiderQuery} placeholder="Search token / contract" placeholderTextColor="#7a70a8" style={[s.input,{flex:1,minWidth:0,marginBottom:0,marginTop:10}]}/><Pressable style={[s.scanButton,crawlerBusy&&{opacity:.55}]} disabled={crawlerBusy} onPress={()=>scanSpider()}><Text style={s.btnText}>{crawlerBusy?"…":"SCAN"}</Text></Pressable></View>
  <View style={{flexDirection:"row",gap:7,marginVertical:12}}>
   {[["gain","GAINERS"],["loss","LOSERS"],["new","NEW"],["trending","TRENDING"],["discover","SCAN"]].map(([mode,label])=><Pressable key={mode} onPress={()=>{setMarketMode(mode);setSelectedToken(null);scanSpider(mode)}} style={{flex:1,minWidth:0,paddingVertical:10,paddingHorizontal:3,borderRadius:13,borderWidth:1,borderColor:marketMode===mode?"#9d5cff":"#2e2054",backgroundColor:marketMode===mode?"#9d5cff":"#0e0a1c",alignItems:"center",justifyContent:"center",shadowColor:marketMode===mode?"#9d5cff":"#000",shadowOpacity:marketMode===mode?.35:0,shadowRadius:8,elevation:marketMode===mode?2:0}}><Text numberOfLines={1} adjustsFontSizeToFit style={{fontSize:9,fontWeight:"900",color:marketMode===mode?"#0e0a1c":"#968dbd"}}>{label}</Text></Pressable>)}
  </View>
  <BubbleMap onPress={({token:t})=>{setSelectedToken(t);setTokenOnchainInfo(null);setTokenOnchainStatus("");setDangerScan(null);setDangerScanStatus("DANGER SCAN NOT RUN");setSelectedTimeframe("1h")}} items={marketRows.map((t,i)=>{
    const hasChange=t.change24h!=null&&Number.isFinite(Number(t.change24h));
    const positive=hasChange&&Number(t.change24h)>=0;
    const fresh=marketMode==="new"&&t.isNew;
    const tone=fresh?"#38bdf8":!hasChange?"#9d5cff":positive?"#00e6a0":"#ff5575";
    const change=fresh?"NEW":hasChange?(positive?"+":"")+Number(t.change24h).toFixed(1)+"%":"—";
    return {key:String(t.chainId)+":"+String(t.tokenAddress||i),token:t,weight:Number(t.volume24h)||0,tone,label:(t.symbol||t.name||"Token")+" "+change,
     selected:!!(selectedToken&&selectedToken.chainId===t.chainId&&selectedToken.tokenAddress===t.tokenAddress),
     content:<><TokenLogo uri={t.logo} style={{width:25,height:25,borderRadius:13,marginBottom:2}} fallback={<Text style={{color:"#7dd3fc",fontSize:18}}>✦</Text>}/>
      <Text numberOfLines={1} style={{color:"#f6f3ff",fontSize:10,fontWeight:"900",maxWidth:64}}>{t.symbol||t.name||"TOKEN"}</Text>
      <Text style={{color:tone,fontSize:9,fontWeight:"900"}}>{change}</Text></>};
   })}/>
  {!marketRows.length&&<Text style={s.mutedSmall}>{crawlerTokens.length?"No verified tokens match this market section yet. Try another section or refresh the scan.":"Waiting for the first live market scan. Use SCAN above to retry."}</Text>}
  {!!marketRows.length&&<Text style={[s.mutedSmall,{textAlign:"center"}]}>Bubble size = 24h volume · colour = 24h change · tap for chart</Text>}
  {selectedToken&&<View style={{marginTop:16,padding:12,borderRadius:13,borderWidth:1,borderColor:"#7a70a8",backgroundColor:"#05030b"}}>
   <View style={{flexDirection:"row",alignItems:"center",gap:9}}>
    <TokenLogo uri={selectedToken.logo} style={{width:38,height:38,borderRadius:19}} fallback={null}/>
    <View style={{flex:1}}><Text style={s.feature}>{selectedToken.symbol||selectedToken.name}</Text><Text style={s.mutedSmall}>{selectedToken.chainId} · {selectedToken.name||"Token"}</Text></View>
    <Pressable onPress={()=>setSelectedToken(null)}><Text style={{color:"#7dd3fc",fontWeight:"900"}}>CLOSE ✕</Text></Pressable>
   </View>
   <Text style={[s.mutedSmall,{marginTop:8}]}>Price {selectedToken.priceUsd?"$"+Number(selectedToken.priceUsd).toPrecision(7):"Not indexed"} · 24h {selectedToken.change24h==null?"—":Number(selectedToken.change24h).toFixed(2)+"%"} · Liquidity {selectedToken.liquidityUsd?"$"+Number(selectedToken.liquidityUsd).toLocaleString():"—"} · Volume {selectedToken.volume24h?"$"+Number(selectedToken.volume24h).toLocaleString():"—"} · Market cap {selectedToken.marketCap?"$"+Number(selectedToken.marketCap).toLocaleString():"—"}</Text>
   <Text style={s.mutedSmall}>Sources: {(selectedToken.sources||[selectedToken.source]).filter(Boolean).join(", ")||"Public market feed"} · Scanned: {selectedToken.scannedAt||"timestamp unavailable"}</Text>
   <View style={{flexDirection:"row",flexWrap:"wrap",gap:5,marginTop:12}}>
    {["1m","5m","15m","30m","1h","4h","12h","1d"].map(frame=><Pressable key={frame} onPress={()=>setSelectedTimeframe(frame)} style={{paddingVertical:7,paddingHorizontal:10,borderRadius:7,borderWidth:1,borderColor:selectedTimeframe===frame?"#9d5cff":"#2e2054",backgroundColor:selectedTimeframe===frame?"#2e2054":"#0e0a1c"}}><Text style={{color:"#7dd3fc",fontSize:10,fontWeight:"900"}}>{frame}</Text></Pressable>)}
   </View>
   <Text style={[s.scanStatus,{marginTop:8}]}>{chartStatus}</Text>
   <CandleChart candles={chartCandles} emptyText={chartStatus||"Select a token to load its real chart"}/>
   <Text style={s.mutedSmall}>Real OHLCV data from the public market-data provider. Missing history is shown as unavailable; no candles are fabricated.</Text>
   <Text style={s.mutedSmall}>Pool: {String(selectedToken.pool||selectedToken.pairAddress||"Not supplied")}</Text>
   {String(selectedToken.chainId).toLowerCase()==="solana"&&<Pressable onPress={()=>loadSolanaTokenDetails(selectedToken)} style={{marginTop:10,padding:11,borderRadius:9,backgroundColor:"#171030",borderWidth:1,borderColor:"#38bdf8"}}><Text style={{color:"#7dd3fc",fontSize:10,fontWeight:"900",textAlign:"center"}}>LOAD LIVE SOLANA TOKEN DETAILS</Text></Pressable>}
   {!!tokenOnchainStatus&&<Text style={s.scanStatus}>{tokenOnchainStatus}</Text>}
   <Pressable disabled={dangerScanBusy} onPress={()=>runTokenDangerScan(selectedToken)} style={{marginTop:9,padding:11,borderRadius:9,backgroundColor:"#171030",borderWidth:1,borderColor:"#9d5cff",opacity:dangerScanBusy?0.6:1}}><Text style={{color:"#d9ccff",fontSize:10,fontWeight:"900",textAlign:"center"}}>{dangerScanBusy?"SCANNING…":"RUN RUG SHIELD · "+String(selectedToken.chainId||"").toUpperCase()}</Text></Pressable>
   <Text style={s.scanStatus}>{dangerScanStatus}</Text>
   {dangerScan&&dangerScan.token?.tokenAddress===selectedToken.tokenAddress&&<View style={{marginTop:9,padding:10,borderRadius:9,backgroundColor:"#0e0a1c",borderWidth:1,borderColor:"#7a70a8"}}>
    <Text style={s.section}>TOKEN DANGER REPORT · {dangerScan.danger?.level||"UNKNOWN"}</Text>
    <Text style={s.mutedSmall}>Evidence coverage {dangerScan.danger?.verified_checks??0}/{dangerScan.danger?.total_checks??8} checks ({dangerScan.danger?.coverage_percent??0}%) · Score {dangerScan.danger?.score??"—"}/100</Text>
    <Text style={s.mutedSmall}>Critical {dangerScan.danger?.critical_count??0} · Warnings {dangerScan.danger?.warning_count??0} · Unverified {dangerScan.danger?.unverified_count??0}</Text>
    {(dangerScan.danger?.critical||[]).map((item,i)=><Text key={"crit"+i} style={{color:"#ff7b91",fontSize:10,marginTop:4}}>⚠ {item}</Text>)}
    {(dangerScan.danger?.warnings||[]).map((item,i)=><Text key={"warn"+i} style={{color:"#ffd18a",fontSize:10,marginTop:4}}>• {item}</Text>)}
    {(dangerScan.danger?.unverified||[]).map((item,i)=><Text key={"unv"+i} style={{color:"#968dbd",fontSize:10,marginTop:4}}>? {item} · UNVERIFIED</Text>)}
    <Text style={s.mutedSmall}>Provider: {dangerScan.data_source||"Unknown"} · {dangerScan.data_state||"UNKNOWN"}</Text>
    {!!dangerScan.report?.checks&&<View style={{marginTop:8,padding:8,borderRadius:8,backgroundColor:"#05030b"}}><Text style={s.section}>DETAILED PROVIDER CHECKS</Text>{Object.entries(dangerScan.report.checks).map(([key,check])=><Text key={key} style={s.mutedSmall}>{key.replace(/_/g," ").toUpperCase()} · {String(check.state||"UNVERIFIED")}{check.top10_percent!=null?" · TOP 10 "+Number(check.top10_percent).toFixed(2)+"%":check.percent!=null?" · "+Number(check.percent).toFixed(2)+"%":check.value_percent!=null?" · "+Number(check.value_percent).toFixed(2)+"%":check.pools_reported!=null?" · "+Number(check.pools_reported)+" POOLS":""}</Text>)}</View>}
    <Text style={[s.section,{marginTop:10}]}>SMART-WALLET EVIDENCE</Text>
    <Text style={s.mutedSmall}>{dangerScan.holder_intelligence?.smart_wallet_labels_configured?"Configured tracked-wallet label source":"No verified smart-wallet label source configured"}</Text>
    {(dangerScan.holder_intelligence?.smart_wallet_matches||[]).map((item,i)=><Text key={"smart"+i} style={{color:"#7dd3fc",fontSize:10,marginTop:4}}>{item.label} · {item.wallet_address} · {item.token_percent==null?"share unavailable":Number(item.token_percent).toFixed(2)+"% of supply"}</Text>)}
    <Text style={s.mutedSmall}>Top token accounts observed: {dangerScan.holder_intelligence?.holders?.length||0}. Large holders are not automatically labelled smart money.</Text>
    <Text style={[s.mutedSmall,{marginTop:7}]}>{dangerScan.danger?.notice}</Text>
    <Text style={s.mutedSmall}>{dangerScan.holder_intelligence?.notice}</Text>
   </View>}
   {tokenOnchainInfo&&tokenOnchainInfo.mint===selectedToken.tokenAddress&&<View style={{marginTop:9,padding:10,borderRadius:9,backgroundColor:"#05030b",borderWidth:1,borderColor:"#2e2054"}}>
    <Text style={s.section}>ON-CHAIN MINT INSPECTION</Text>
    <Text style={s.mutedSmall}>Supply {tokenOnchainInfo.supply==null?"Unavailable":Number(tokenOnchainInfo.supply).toLocaleString()} · Decimals {tokenOnchainInfo.decimals}</Text>
    <Text style={s.mutedSmall}>Mint authority {tokenOnchainInfo.mintAuthorityActive==null?"UNVERIFIED":tokenOnchainInfo.mintAuthorityActive?"ACTIVE":"REVOKED"}</Text>
    <Text style={s.mutedSmall}>Freeze authority {tokenOnchainInfo.freezeAuthorityActive==null?"UNVERIFIED":tokenOnchainInfo.freezeAuthorityActive?"ACTIVE":"REVOKED"}</Text>
    <Text style={s.mutedSmall}>Top 10 token accounts {tokenOnchainInfo.largest10TokenAccountsPercent==null?"UNAVAILABLE":Number(tokenOnchainInfo.largest10TokenAccountsPercent).toFixed(2)+"% of supply"}</Text>
    <Text style={s.mutedSmall}>{tokenOnchainInfo.notice}</Text>
   </View>}
  </View>}
  <Text style={[s.mutedSmall,{marginTop:10}]}>Source data may be incomplete or delayed. Market bubbles are discovery indicators, not investment recommendations.</Text>
 </View>

</>}
{activeTab==="wallet"&&<>
  <SubTabs tabs={[["analysis","ANALYSIS"],["portfolio","PORTFOLIO"],["spider","SPIDER WALLET"]]} value={walletMode} onChange={mode=>{setSpiderWalletShowKey(false);setWalletMode(mode)}}/>
  {walletMode==="spider"?<View style={s.hero}>
   <View style={{alignItems:"center",paddingVertical:14}}><View style={{width:82,height:82,borderRadius:42,backgroundColor:"#2e2054",borderWidth:2,borderColor:"#d9ccff",alignItems:"center",justifyContent:"center"}}><Image source={require("./assets/huntx-icon.png")} style={{width:58,height:58}} resizeMode="contain"/></View><Text style={{color:"#d9ccff",fontSize:23,fontWeight:"900",letterSpacing:2,marginTop:12}}>SPIDER WALLET</Text><Text style={{color:"#d9ccff",fontSize:9,fontWeight:"900",letterSpacing:2,marginTop:4}}>DEDICATED SPIDER WALLET · ON THIS DEVICE · SOLANA</Text></View>
   <View style={{backgroundColor:"#0e0a1c",borderColor:"#7a70a8",borderWidth:1,borderRadius:16,padding:16,marginTop:10}}><Text style={s.statusEyebrow}>TOTAL SOL BALANCE</Text><Text style={{color:"#f6f3ff",fontSize:32,fontWeight:"900",marginTop:8}}>{spiderWalletBalance==null?"—":spiderWalletBalance.toFixed(6)+" SOL"}</Text><Text style={s.mutedSmall}>Public-chain balance. Token prices and USD value are not yet included.</Text></View>
   {!spiderWalletAddress?<><Text style={s.muted}>Create a new Solana wallet dedicated to HUNTX. Its private key is generated on this device and stored in operating-system secure storage. It is not uploaded to HUNTX servers.</Text><Pressable style={s.button} onPress={()=>Alert.alert("Create Spider Wallet?","This creates a new self-custody Solana wallet on this device. Back up its private key securely before funding it. If you lose the key and this device, funds may be unrecoverable.",[{text:"CANCEL",style:"cancel"},{text:"CREATE WALLET",onPress:createSpiderWallet}])}><Text style={s.btnText}>CREATE SPIDER WALLET</Text></Pressable>
    <Text style={s.section}>RESTORE AN EXISTING SPIDER WALLET</Text>
    <Text style={s.mutedSmall}>Paste the 64-number JSON private-key backup previously exported by Spider Wallet. It is processed on this device only. Never paste a recovery phrase or share this data with anyone.</Text>
    <TextInput value={spiderImportText} onChangeText={setSpiderImportText} multiline secureTextEntry autoCapitalize="none" autoCorrect={false} placeholder="Paste private-key JSON array" placeholderTextColor="#968dbd" style={[s.input,{minHeight:76,textAlignVertical:"top"}]}/>
    <Pressable disabled={!spiderImportText.trim()} style={[s.button,{backgroundColor:"#2e2054"}]} onPress={()=>Alert.alert("Restore Spider Wallet?","This imports a private key on this device. Make sure you trust the source and verify the resulting public address.",[{text:"CANCEL",style:"cancel"},{text:"RESTORE WALLET",onPress:importSpiderWalletBackup}])}><Text style={[s.btnText,{color:"#f6f3ff"}]}>RESTORE FROM BACKUP</Text></Pressable></>:<>
    <SubTabs tabs={[["overview","OVERVIEW"],["send","SEND"],["swap","SWAP"],["backup","BACKUP"]]} value={spiderTab} onChange={tab=>{setSpiderWalletShowKey(false);setSpiderTab(tab)}}/>
    {spiderTab==="overview"&&<><Text style={s.section}>YOUR SOLANA ADDRESS</Text><Text selectable style={{color:"#d9ccff",fontSize:12,lineHeight:20,backgroundColor:"#0e0a1c",borderWidth:1,borderColor:"#7a70a8",borderRadius:10,padding:12}}>{spiderWalletAddress}</Text>
    <Pressable style={[s.button,{backgroundColor:"#5b3fb5"}]} onPress={()=>Share.share({message:"My Spider Wallet Solana address: "+spiderWalletAddress})}><Text style={[s.btnText,{color:"#fff"}]}>SHARE RECEIVE ADDRESS</Text></Pressable>
    <Pressable disabled={spiderWalletBusy} style={[s.button,{backgroundColor:"#171030",marginTop:10}]} onPress={refreshSpiderWallet}><Text style={[s.btnText,{color:"#f6f3ff"}]}>{spiderWalletBusy?"REFRESHING…":"REFRESH BALANCE"}</Text></Pressable><Text style={s.scanStatus}>{spiderWalletStatus}</Text>
    </>}
    {spiderTab==="send"&&<><Text style={s.section}>SEND SOL</Text>
    <TextInput value={spiderSendAddress} onChangeText={setSpiderSendAddress} autoCapitalize="none" autoCorrect={false} placeholder="Recipient Solana address" placeholderTextColor="#968dbd" style={s.input}/>
    <TextInput value={spiderSendAmount} onChangeText={setSpiderSendAmount} keyboardType="decimal-pad" placeholder="Amount in SOL" placeholderTextColor="#968dbd" style={s.input}/>
    <Pressable disabled={spiderSendBusy} style={[s.button,{backgroundColor:"#2e2054"}]} onPress={()=>Alert.alert("Confirm SOL transfer",spiderSendAmount+" SOL will be sent to "+spiderSendAddress.trim()+". Blockchain transfers cannot be reversed. Verify every character of the recipient address and the amount.",[{text:"CANCEL",style:"cancel"},{text:"SEND SOL",style:"destructive",onPress:sendSpiderWalletSol}])}><Text style={[s.btnText,{color:"#f6f3ff"}]}>{spiderSendBusy?"SENDING…":"CONFIRM & SEND SOL"}</Text></Pressable>
    <Text style={s.scanStatus}>{spiderSendStatus}</Text>
    </>}
    {spiderTab==="swap"&&<><Text style={s.section}>SPIDER WALLET SWAP · SOLANA</Text>
    <Text style={s.mutedSmall}>These are explicit, user-initiated swaps. Spider Wallet signs locally on this device; HUNTX never receives its private key. Premium access, your saved risk limits and the server's Jupiter configuration are required. Network fees apply.</Text>
    <TextInput value={spiderTradeMint} onChangeText={setSpiderTradeMint} autoCapitalize="none" autoCorrect={false} placeholder="Solana token mint address" placeholderTextColor="#968dbd" style={s.input}/>
    <TextInput value={spiderTradeUsd} onChangeText={setSpiderTradeUsd} keyboardType="decimal-pad" placeholder="BUY amount in USD" placeholderTextColor="#968dbd" style={s.input}/>
    <Pressable disabled={spiderTradeBusy} style={[s.button,{backgroundColor:"#5b3fb5"}]} onPress={()=>Alert.alert("Confirm Spider Wallet BUY","This will sign and submit a real Solana swap from your Spider Wallet. Check the token mint, amount and fee before continuing.",[{text:"CANCEL",style:"cancel"},{text:"SIGN & BUY",onPress:()=>executeSpiderWalletSwap("BUY")}])}><Text style={s.btnText}>{spiderTradeBusy?"PROCESSING…":"SIGN & BUY WITH SPIDER WALLET"}</Text></Pressable>
    <TextInput value={spiderTradeTokenAmount} onChangeText={setSpiderTradeTokenAmount} keyboardType="decimal-pad" placeholder="SELL token quantity" placeholderTextColor="#968dbd" style={s.input}/>
    <Pressable disabled={spiderTradeBusy} style={[s.button,{backgroundColor:"#2e2054",marginTop:6}]} onPress={()=>Alert.alert("Confirm Spider Wallet SELL","This will sign and submit a real Solana sale from your Spider Wallet. Check the token mint and quantity before continuing.",[{text:"CANCEL",style:"cancel"},{text:"SIGN & SELL",style:"destructive",onPress:()=>executeSpiderWalletSwap("SELL")}])}><Text style={[s.btnText,{color:"#f6f3ff"}]}>SIGN & SELL WITH SPIDER WALLET</Text></Pressable>
    <Text style={s.scanStatus}>{spiderTradeStatus}</Text>
    </>}
    {spiderTab==="overview"&&<><Text style={s.section}>TOKEN HOLDINGS · RECENT ACTIVITY</Text>
    {(spiderWalletData?.tokenHoldings||[]).slice(0,10).map(item=><View key={item.mint} style={s.row}><Text style={s.feature}>{item.symbol||String(item.mint).slice(0,8)+"…"}</Text><Text style={s.status}>{Number(item.amount||0).toLocaleString()}</Text></View>)}
    {(spiderWalletData?.recentTransactions||[]).slice(0,6).map(item=><View key={item.signature} style={s.row}><Text style={s.feature}>{String(item.signature||"").slice(0,10)}…</Text><Text style={s.status}>{item.success?"CONFIRMED":"FAILED"}</Text></View>)}
    </>}
    {spiderTab==="backup"&&<><Text style={s.section}>PRIVATE KEY BACKUP</Text><Text style={s.mutedSmall}>Your private key stays on this device. Back it up offline before funding the wallet. Anyone with this key can control its funds. Never send it to support, chat, or another person.</Text>
    <Pressable onPress={toggleSpiderWalletBackup} style={{padding:13,borderRadius:10,borderWidth:1,borderColor:"#968dbd",marginTop:10}}><Text style={{color:"#d9ccff",fontWeight:"900",textAlign:"center"}}>{spiderWalletShowKey?"HIDE PRIVATE KEY":"REVEAL PRIVATE KEY FOR OFFLINE BACKUP"}</Text></Pressable>
    {spiderWalletShowKey&&<Text selectable style={{color:"#ffd0df",fontSize:11,lineHeight:18,backgroundColor:"#0e0a1c",padding:12,borderRadius:10,marginTop:8}}>{spiderWalletSecret?JSON.stringify(Array.from(Buffer.from(spiderWalletSecret,"base64"))):"Unavailable"}</Text>}
    <View style={{padding:12,backgroundColor:"#0e0a1c",borderWidth:1,borderColor:"#8d6a32",borderRadius:10,marginTop:14}}><Text style={{color:"#ffd58a",fontWeight:"900"}}>MANUAL ACTIONS ONLY · NO AUTO-TRADING</Text><Text style={s.mutedSmall}>Sends and swaps are real Solana transactions and cannot be reversed. You confirm each one. Automatic signing is not enabled, and live-device testing is still pending, so keep only a small amount here.</Text></View>
    </>}
   </>}
  </View>:walletMode==="analysis"?<>

  <View style={s.hero}>
   <Text style={s.h2}>WALLET SEARCHER</Text><Text style={s.muted}>Read-only public wallet research across Solana, Ethereum and BNB Chain. Solana includes token holdings and recent activity. Ethereum/BNB currently return native balance and sent-transaction count only. Never enter a seed phrase or private key.</Text>
   <View style={{flexDirection:"row",gap:7,marginVertical:8}}>{[["solana","SOLANA"],["ethereum","ETHEREUM"],["bsc","BNB CHAIN"]].map(([chain,label])=><Pressable key={chain} onPress={()=>{setWalletChain(chain);setWalletData(null);setWalletStatus("");}} style={{flex:1,paddingVertical:9,borderRadius:9,borderWidth:1,borderColor:walletChain===chain?"#d9ccff":"#2e2054",backgroundColor:walletChain===chain?"#2e2054":"#0e0a1c"}}><Text style={{color:walletChain===chain?"#f6f3ff":"#7dd3fc",fontSize:9,fontWeight:"900",textAlign:"center"}}>{label}</Text></Pressable>)}</View>
   <TextInput value={walletAddress} onChangeText={setWalletAddress} autoCapitalize="none" autoCorrect={false} placeholder={walletChain==="solana"?"Enter public Solana address…":"Enter public 0x wallet address…"} placeholderTextColor="#7a70a8" style={s.input}/>
   <Pressable style={[s.button,walletBusy&&{opacity:.55}]} disabled={walletBusy} onPress={analyzeWallet}><Text style={s.btnText}>{walletBusy?"SEARCHING WALLET…":"SEARCH WALLET"}</Text></Pressable>
   <Text style={s.scanStatus}>{walletStatus||"WALLET CRAWLER · READY FOR PUBLIC ADDRESS"}</Text>
   {!!walletSearchHistory.length&&<View style={{marginBottom:8}}><Text style={s.section}>RECENT WALLET SEARCHES</Text>{walletSearchHistory.slice(0,5).map((item,i)=><Pressable key={item.query+"-"+i} onPress={()=>analyzeWallet(item.query,item.chain||"solana")} style={{paddingVertical:7,borderBottomWidth:1,borderBottomColor:"#171030"}}><Text style={s.feature}>{String(item.query).slice(0,8)}…{String(item.query).slice(-6)}</Text><Text style={s.mutedSmall}>{(item.chain||"solana").toUpperCase()} · {item.count} records · {new Date(item.scannedAt).toLocaleString()} · RE-SCAN</Text></Pressable>)}</View>}
   <IndependentCrawlerRadar html={WALLET_RESEARCH_CRAWLER_HTML} status={walletStatus} busy={walletBusy} records={walletData?[...(walletData.tokenHoldings||[]).map(item=>({...item,recordType:"TOKEN"})),...(walletData.recentTransactions||[]).map(item=>({...item,recordType:"TRANSACTION"}))]:[]}/>
   {walletData&&<>
    {walletData.chain==="solana"?<><View style={s.walletStats}><View style={s.walletStat}><Text style={s.walletStatValue}>{Number(walletData.solBalance).toFixed(4)}</Text><Text style={s.mutedSmall}>SOL balance</Text></View><View style={s.walletStat}><Text style={s.walletStatValue}>{walletData.tokenCount}</Text><Text style={s.mutedSmall}>Token holdings</Text></View><View style={s.walletStat}><Text style={s.walletStatValue}>{(walletData.portfolioValueUsd??walletData.tokenPortfolioValueUsd)==null?"—":"$"+Number(walletData.portfolioValueUsd??walletData.tokenPortfolioValueUsd).toFixed(0)}</Text><Text style={s.mutedSmall}>Portfolio value</Text></View></View><Text style={s.mutedSmall}>Token programs · SPL {walletData.tokenProgramCoverage?.["spl-token"]||"UNKNOWN"} · Token-2022 {walletData.tokenProgramCoverage?.["token-2022"]||"UNKNOWN"} · Priced {walletData.pricedTokenCount??"—"} · Unpriced {walletData.unpricedTokenCount??"—"}</Text>
    <Text style={s.section}>TOKEN HOLDINGS</Text>{(walletData.tokenHoldings||[]).slice(0,12).map(t=><View key={t.mint} style={s.row}><TokenLogo uri={t.logo} style={{width:28,height:28,borderRadius:14,marginRight:8}} fallback={null}/><Text style={s.feature}>{t.symbol||t.mint.slice(0,6)+"…"+t.mint.slice(-4)}</Text><Text style={s.status}>{t.estimatedValueUsd!=null?"$"+Number(t.estimatedValueUsd).toFixed(2):Number(t.amount).toLocaleString()}</Text></View>)}
    <Text style={s.section}>RECENT TRANSACTIONS</Text>{(walletData.recentTransactions||[]).slice(0,8).map(t=><View key={t.signature} style={s.row}><Text style={s.feature}>{String(t.signature||"").slice(0,8)}…{String(t.signature||"").slice(-6)}</Text><Text style={[s.status,{color:t.success?"#00e6a0":"#ff6680"}]}>{t.success?"CONFIRMED":"FAILED"}</Text></View>)}</>:<><View style={s.walletStats}><View style={s.walletStat}><Text style={s.walletStatValue}>{Number(walletData.nativeBalance||0).toFixed(5)} {walletData.asset}</Text><Text style={s.mutedSmall}>Native balance</Text></View><View style={s.walletStat}><Text style={s.walletStatValue}>{Number(walletData.transactionCount??walletData.sentTransactionCount??0).toLocaleString()}</Text><Text style={s.mutedSmall}>Indexed transactions</Text></View><View style={s.walletStat}><Text style={s.walletStatValue}>{Number(walletData.tokenCount||0)}</Text><Text style={s.mutedSmall}>Token holdings</Text></View></View>
    <Text style={s.section}>TOKEN HOLDINGS · {walletData.indexer||"PUBLIC INDEXER"}</Text>{(walletData.tokenHoldings||[]).slice(0,12).map((t,i)=><View key={t.address||i} style={s.row}><TokenLogo uri={t.logo} style={{width:28,height:28,borderRadius:14,marginRight:8}} fallback={null}/><Text style={s.feature}>{t.symbol||"UNKNOWN"} · {Number(t.amount||0).toLocaleString()}</Text><Text style={s.status}>{t.estimatedValueUsd!=null?"$"+Number(t.estimatedValueUsd).toFixed(2):"—"}</Text></View>)}
    <Text style={s.section}>RECENT INDEXED OPERATIONS</Text>{(walletData.recentTransactions||[]).slice(0,8).map((t,i)=><View key={t.signature||i} style={s.row}><View style={{flex:1}}><Text style={s.feature}>{String(t.type||"TRANSFER").toUpperCase()} · {t.tokenSymbol||walletData.asset}</Text><Text style={s.mutedSmall}>{String(t.signature||"").slice(0,10)}… · {t.timestamp?new Date(Number(t.timestamp)*1000).toLocaleString():"time unavailable"}</Text></View><Text style={[s.status,{color:t.success?"#00e6a0":"#ff6680"}]}>{t.status||"INDEXED"}</Text></View>)}
    {!walletData.tokenHoldings?.length&&!walletData.recentTransactions?.length&&<Text style={s.mutedSmall}>The indexer did not return token holdings or history. Only verified native RPC fields are shown.</Text>}</> }
    <Text style={s.mutedSmall}>{walletData.notice}</Text>
   </>}
  </View>
  </>:<>
   <View style={s.hero}><Text style={s.h2}>Trade performance</Text>
    {!paid?<Text style={s.mutedSmall}>Realised profit and loss from your HUNTX trades is a premium feature.</Text>:performance?<>
     <View style={s.walletStats}><View style={s.walletStat}><Text style={[s.walletStatValue,{color:performance.realized_pnl_usd<0?"#ff6680":"#00e6a0"}]}>{(performance.realized_pnl_usd<0?"-$":"$")+Math.abs(performance.realized_pnl_usd).toFixed(2)}</Text><Text style={s.mutedSmall}>Realised, all time</Text></View><View style={s.walletStat}><Text style={[s.walletStatValue,{color:performance.realized_today_usd<0?"#ff6680":"#00e6a0"}]}>{(performance.realized_today_usd<0?"-$":"$")+Math.abs(performance.realized_today_usd).toFixed(2)}</Text><Text style={s.mutedSmall}>Today (UTC)</Text></View><View style={s.walletStat}><Text style={s.walletStatValue}>{performance.open_positions}</Text><Text style={s.mutedSmall}>Open positions</Text></View></View>
     <Text style={s.mutedSmall}>{performance.sells} sells · {performance.winning_sells} in profit · {performance.losing_sells} at a loss · {performance.sells_without_cost_basis} without a recorded cost. {performance.notice}</Text>
    </>:<Text style={s.mutedSmall}>{performanceStatus||"Loading confirmed trades…"}</Text>}
   </View>
   <View style={s.hero}><Text style={s.h2}>Portfolio Intelligence</Text><Text style={s.muted}>Track your token quantities and estimated value using available live DEX prices. Holdings sync to your HUNTX account when signed in, with a local device cache. Phantom wallet sync imports public Solana balances; it never accesses private keys.</Text><Text style={s.section}>ESTIMATED PORTFOLIO VALUE</Text><Text style={{color:"#f6f3ff",fontSize:28,fontWeight:"900"}}>{"$"+portfolioValue.toLocaleString(undefined,{maximumFractionDigits:2})}</Text><TextInput value={portfolioSymbol} onChangeText={setPortfolioSymbol} autoCapitalize="none" placeholder="Token name, ticker or contract address" placeholderTextColor="#7a70a8" style={s.input}/><TextInput value={portfolioAmount} onChangeText={setPortfolioAmount} keyboardType="decimal-pad" placeholder="Quantity held" placeholderTextColor="#7a70a8" style={s.input}/><Pressable style={[s.button,portfolioBusy&&{opacity:.55}]} disabled={portfolioBusy} onPress={addPortfolioAsset}><Text style={s.btnText}>{portfolioBusy?"WORKING…":"ADD HOLDING"}</Text></Pressable><Pressable style={[s.button,{backgroundColor:"#2e2054",marginTop:10}]} disabled={portfolioBusy||!portfolio.length} onPress={refreshPortfolio}><Text style={[s.btnText,{color:"#7dd3fc"}]}>REFRESH MARKET PRICES</Text></Pressable><Pressable style={[s.button,{backgroundColor:"#171030",marginTop:10}]} disabled={portfolioBusy} onPress={syncConnectedWalletPortfolio}><Text style={[s.btnText,{color:"#7dd3fc"}]}>{portfolioBusy?"SYNCING WALLET…":"SYNC CONNECTED PHANTOM WALLET"}</Text></Pressable><Text style={s.scanStatus}>{portfolioStatus}</Text><Text style={s.mutedSmall}>Phantom sync refreshes Solana holdings from the connected public wallet and preserves manually tracked Ethereum holdings.</Text>{portfolio.map(item=><View key={item.key} style={s.tokenRow}>{item.logo?<Image source={{uri:item.logo}} style={{width:34,height:34,borderRadius:17}}/>:<View style={s.tokenLogo}><Text style={s.check}>✦</Text></View>}<View style={{flex:1}}><Text style={s.feature}>{item.symbol}</Text><Text style={s.mutedSmall}>{item.chainId} · {Number(item.amount).toLocaleString()} units</Text></View><View style={{alignItems:"flex-end"}}><Text style={s.status}>{item.priceUsd==null?"—":"$"+(Number(item.amount)*Number(item.priceUsd)).toLocaleString(undefined,{maximumFractionDigits:2})}</Text><Pressable onPress={()=>savePortfolio(portfolio.filter(x=>x.key!==item.key))}><Text style={{color:"#ff7890",fontSize:10,marginTop:5}}>REMOVE</Text></Pressable></View></View>)}{!portfolio.length&&<Text style={s.mutedSmall}>No holdings yet. Add a token to start tracking it.</Text>}<Text style={s.mutedSmall}>Values are estimates from indexed DEX prices and may be stale, incomplete or unavailable.</Text></View>
  </>}

 </>}
 {activeTab==="twitter"&&<>
  <View style={s.hero}>
   <Text style={s.h2}>X / TWITTER SEARCHER</Text><Text style={s.muted}>Search public X posts and trace authors, timestamps, engagement and token references. The crawler uses the connected public X API feed when configured.</Text>
   <TextInput value={xQuery} onChangeText={setXQuery} placeholder="Search ticker, wallet, project or phrase…" placeholderTextColor="#7a70a8" style={s.input}/>
   <Pressable style={[s.button,xBusy&&{opacity:.55}]} disabled={xBusy} onPress={searchX}><Text style={s.btnText}>{xBusy?"SEARCHING X…":"SEARCH X"}</Text></Pressable>
   <Text style={s.scanStatus}>{xStatus||"X CRAWLER · READY FOR A SEARCH"}</Text>
   {!!xSearchHistory.length&&<View style={{marginBottom:8}}><Text style={s.section}>RECENT X SEARCHES</Text>{xSearchHistory.slice(0,5).map((item,i)=><Pressable key={item.query+"-"+i} onPress={()=>searchX(item.query)} style={{paddingVertical:7,borderBottomWidth:1,borderBottomColor:"#171030"}}><Text style={s.feature}>{item.query}</Text><Text style={s.mutedSmall}>{item.count} posts · {new Date(item.scannedAt).toLocaleString()} · RE-SCAN</Text></Pressable>)}</View>}
   <IndependentCrawlerRadar html={X_SOCIAL_CRAWLER_HTML} records={xPosts} status={xStatus} busy={xBusy}/>
   {xPosts.map(post=><Pressable key={post.id} style={{paddingVertical:11,borderBottomWidth:1,borderBottomColor:"#2e2054"}} onPress={()=>post.url&&Linking.openURL(post.url)}><Text style={s.muted}>{post.text}</Text><Text style={s.mutedSmall}>{post.createdAt||""} · ♥ {post.metrics?.likes||0} · ↻ {post.metrics?.reposts||0}</Text></Pressable>)}
   <Text style={s.mutedSmall}>If the official X API is not configured, results remain unavailable; no fake posts are generated.</Text>
  </View>
 </>}
 {activeTab==="trends"&&<View style={s.hero}>
  <Text style={s.h2}>PUBLIC TREND INTELLIGENCE</Text>
  <Text style={s.muted}>HUNTX scans a limited set of permitted public RSS feeds for repeated crypto and meme narratives. This is article-based research, not full social coverage or proof of virality.</Text>
  <Pressable disabled={trendBusy} onPress={()=>refreshTrends(true)} style={[s.button,trendBusy&&{opacity:.55}]}><Text style={s.btnText}>{trendBusy?"SCANNING PUBLIC FEEDS…":"REFRESH TREND SCAN"}</Text></Pressable>
  <Text style={s.scanStatus}>{trendStatus}</Text>
  {!!trendReport&&<View style={s.statusPanel}>
   <Text style={s.statusEyebrow}>SOURCE HEALTH</Text>
   <Text style={s.statusTitle}>{(trendReport.sources||[]).join(" · ")||"NO FEEDS AVAILABLE"}</Text>
   {Object.entries(trendReport.sourceErrors||{}).map(([source,error])=><Text key={source} style={{color:"#ffb36b",fontSize:10,marginTop:4}}>{source}: {error}</Text>)}
  </View>}
  {(trendReport?.trends||[]).map((trend,i)=><View key={trend.name+"-"+i} style={{paddingVertical:12,borderBottomWidth:1,borderBottomColor:"#2e2054"}}>
   <View style={s.row}><View style={{flex:1}}><Text style={s.feature}>{trend.name}</Text><Text style={s.mutedSmall}>{trend.mentionCount} article mentions · {trend.sourceCount} sources · {String(trend.confidence||"low").toUpperCase()} CONFIDENCE</Text></View><Text style={s.status}>#{i+1}</Text></View>
   {(trend.evidence||[]).slice(0,3).map((item,j)=><Pressable key={item.url||j} onPress={()=>item.url&&Linking.openURL(item.url)} style={{paddingTop:7}}><Text style={{color:"#7dd3fc",fontSize:11,fontWeight:"700"}}>{item.title}</Text><Text style={s.mutedSmall}>{item.source} · {item.publishedAt||"Publication time unavailable"}</Text></Pressable>)}
  </View>)}
  {!!trendReport&&!(trendReport.trends||[]).length&&<Text style={s.mutedSmall}>No repeated narrative candidates were supported by the current feed results. No sample trends are inserted.</Text>}
  <Text style={s.section}>RECENT SOURCE ARTICLES</Text>
  {(trendReport?.articles||[]).slice(0,15).map((item,i)=><Pressable key={item.url||i} onPress={()=>item.url&&Linking.openURL(item.url)} style={{paddingVertical:9,borderBottomWidth:1,borderBottomColor:"#171030"}}><Text style={s.feature}>{item.title}</Text><Text style={s.mutedSmall}>{item.source} · {item.publishedAt||"Publication time unavailable"}</Text></Pressable>)}
  <Text style={s.mutedSmall}>{trendReport?.coverageNotice||"Trend candidates require repeated article evidence. A missing feed is reported as unavailable."}</Text>
 </View>}
 {activeTab==="trendlab"&&<View style={s.hero}>
  <Text style={s.h2}>TREND-TO-MEMECOIN SEARCHER</Text>
  <Text style={s.muted}>Search anything that could become an internet trend: animals, characters, memes, phrases, events, games, objects or cultural moments. This is a separate crawler from the RSS Trend Radar and the original Spider Crawler.</Text>
  <View style={s.searchRow}>
   <TextInput value={trendSubjectQuery} onChangeText={setTrendSubjectQuery} placeholder="Example: capybara, viral frog, new meme…" placeholderTextColor="#7a70a8" style={[s.input,{flex:1,minWidth:0,marginBottom:0}]}/>
   <Pressable disabled={trendSubjectBusy} style={[s.scanButton,trendSubjectBusy&&{opacity:.55}]} onPress={()=>searchTrendSubject(true)}><Text style={s.btnText}>{trendSubjectBusy?"…":"SEARCH"}</Text></Pressable>
  </View>
  <Text style={s.scanStatus}>{trendSubjectStatus}</Text>
  <TrendMemecoinRadar query={trendSubjectQuery} status={trendSubjectStatus} report={trendSubjectReport} busy={trendSubjectBusy}/>
  {!!trendSubjectReport&&<View style={[s.statusPanel,{marginTop:12}]}>
   <Text style={s.statusEyebrow}>SUBJECT DISCOVERY · {trendSubjectReport.dataState||"UNKNOWN"}</Text>
   <Text style={s.statusTitle}>{trendSubjectReport.query||trendSubjectQuery}</Text>
   <Text style={s.mutedSmall}>{trendSubjectReport.momentum||"Momentum not verified"} · {trendSubjectReport.recentDatedResultCount||0} dated results in the last 24 hours · {trendSubjectReport.resultCount||0} total evidence records</Text>
   <Text style={s.mutedSmall}>Sources: {(trendSubjectReport.sources||[]).join(" · ")||"None returned"}</Text>
   {Object.entries(trendSubjectReport.sourceErrors||{}).map(([source,error])=><Text key={source} style={{color:"#ffb36b",fontSize:10,marginTop:4}}>{source}: {error}</Text>)}
  </View>}
  {!!trendSubjectReport?.background?.summary&&<View style={[s.statusPanel,{marginTop:10}]}>
   <Text style={s.statusEyebrow}>SUBJECT STORY · {trendSubjectReport.storyStatus}</Text>
   <Text style={s.feature}>{trendSubjectReport.background.title||trendSubjectReport.query}</Text>
   <Text style={s.muted}>{trendSubjectReport.background.summary.replace(/<[^>]*>/g," ")}</Text>
   {!!trendSubjectReport.background.url&&<Pressable onPress={()=>Linking.openURL(trendSubjectReport.background.url)}><Text style={{color:"#7dd3fc",fontSize:11,fontWeight:"800",marginTop:8}}>OPEN BACKGROUND SOURCE ↗</Text></Pressable>}
   <Text style={s.mutedSmall}>{trendSubjectReport.background.notice}</Text>
  </View>}
  {!!trendSubjectReport?.coinConcepts?.length&&<View style={{marginTop:14}}>
   <Text style={s.section}>MEMECOIN CONCEPT STUDIO · CREATIVE IDEAS</Text>
   {trendSubjectReport.coinConcepts.map((idea,i)=><View key={idea.ticker+"-"+i} style={[s.statusPanel,{marginTop:8}]}>
    <View style={s.row}><View style={{flex:1}}><Text style={s.feature}>{idea.name}</Text><Text style={{color:"#7dd3fc",fontSize:11,fontWeight:"900"}}>{"$"+idea.ticker}</Text></View><Text style={s.status}>IDEA {i+1}</Text></View>
    <Text style={s.mutedSmall}>{idea.concept}</Text>
   </View>)}
  </View>}
  {!!trendSubjectReport?.scannedAt&&<Text style={s.mutedSmall}>Last scan: {new Date(trendSubjectReport.scannedAt).toLocaleString()}</Text>}
  {!!trendSubjectHistory.length&&<View style={{marginTop:14}}><Text style={s.section}>YOUR RECENT SUBJECT SEARCHES</Text>
   {trendSubjectHistory.slice(0,8).map((item,i)=><Pressable key={item.query+"-"+i} onPress={()=>searchTrendSubject(true,item.query)} style={{paddingVertical:8,borderBottomWidth:1,borderBottomColor:"#171030"}}>
    <View style={s.row}><View style={{flex:1}}><Text style={s.feature}>{item.query}</Text><Text style={s.mutedSmall}>{item.dataState} · {item.resultCount} evidence records · {item.scannedAt?new Date(item.scannedAt).toLocaleString():"time unavailable"}</Text></View><Text style={{color:"#7dd3fc",fontSize:10,fontWeight:"900"}}>RE-SCAN</Text></View>
   </Pressable>)}
  </View>}
  <Text style={s.section}>CRAWL EVIDENCE</Text>
  {(trendSubjectReport?.evidence||[]).map((item,i)=><Pressable key={item.url||i} onPress={()=>item.url&&Linking.openURL(item.url)} style={{paddingVertical:10,borderBottomWidth:1,borderBottomColor:"#2e2054"}}>
   <Text style={s.feature}>{item.title}</Text>
   {!!item.summary&&<Text numberOfLines={3} style={s.mutedSmall}>{item.summary.replace(/<[^>]*>/g," ")}</Text>}
   <Text style={s.mutedSmall}>{item.source} · {item.kind||"PUBLIC SOURCE"} · {item.publishedAt||"Publication time unavailable"}</Text>
  </Pressable>)}
  {!!trendSubjectReport&&!(trendSubjectReport.evidence||[]).length&&<Text style={s.mutedSmall}>No matching public evidence was returned. HUNTX will not invent a story or suggest a coin concept without evidence.</Text>}
  <Text style={s.mutedSmall}>{trendSubjectReport?.coverageNotice||"Public-source coverage is limited. Search counts are not proof of virality, community demand or launch potential."}</Text>
 </View>}
 {activeTab==="global"&&<>
  <View style={s.hero}>
   <Text style={s.h2}>GLOBAL SEARCH</Text><Text style={s.muted}>One search across live token markets, limited keyless public web sources, official X results when authorised, and public Solana / Ethereum / BNB wallet snapshots. Paste a public wallet address to inspect it directly.</Text>
   <View style={s.searchRow}><TextInput value={globalQuery} onChangeText={setGlobalQuery} placeholder="Search tokens, wallets, posts…" placeholderTextColor="#7a70a8" style={[s.input,{flex:1,minWidth:0,marginBottom:0}]}/><Pressable style={[s.scanButton,globalBusy&&{opacity:.55}]} disabled={globalBusy} onPress={searchGlobal}><Text style={s.btnText}>{globalBusy?"…":"SEARCH"}</Text></Pressable></View>
   <Text style={s.scanStatus}>{globalStatus||"GLOBAL CRAWLER · READY"}</Text>
   {!!globalHistory.length&&<View style={{marginBottom:8}}><Text style={s.section}>RECENT GLOBAL SEARCHES</Text>{globalHistory.slice(0,5).map((item,i)=><Pressable key={item.query+"-"+i} onPress={()=>searchGlobal(item.query)} style={{paddingVertical:7,borderBottomWidth:1,borderBottomColor:"#171030"}}><Text style={s.feature}>{item.query}</Text><Text style={s.mutedSmall}>{item.count} matches · {new Date(item.scannedAt).toLocaleString()} · RE-SCAN</Text></Pressable>)}</View>}
   <IndependentCrawlerRadar html={GLOBAL_SEARCH_CRAWLER_HTML} records={globalResults} status={globalStatus} busy={globalBusy}/>
   {globalResults.map((item,i)=><Pressable key={String(item.id||item.address||item.tokenAddress||item.url||i)} onPress={()=>item.url&&Linking.openURL(item.url)} style={s.row}><View style={{flex:1}}><Text style={s.feature}>{item.title||item.type||item.symbol||item.name||"SEARCH RESULT"}</Text><Text numberOfLines={3} style={s.mutedSmall}>{item.text||item.summary||item.address||item.tokenAddress||item.name||item.source}</Text><Text style={s.mutedSmall}>{item.publishedAt||item.createdAt||item.scannedAt||"Source timestamp unavailable"}</Text></View><Text style={s.status}>{item.source||""}</Text></Pressable>)}
   {!globalResults.length&&!globalBusy&&<Text style={s.mutedSmall}>Search to trace matching public records. No sample results are shown.</Text>}
  </View>
 </>}
{activeTab==="signals"&&<View style={s.hero}>
  {trialPanel}
  <Text style={s.h2}>Trading Signals</Text><Text style={s.muted}>Live technical setups from public DEX market data and real GeckoTerminal candles. The engine checks SMA 9/21 crossovers on completed public candles. Choose a timeframe; live scans refresh every five minutes while this screen is open. It does not predict returns.</Text>
  <View style={s.statusPanel}><Text style={s.statusEyebrow}>SIGNAL ENGINE</Text><Text style={s.statusTitle}>{paid?"LIVE SCAN AVAILABLE":"PREMIUM LOCKED"}</Text><Text style={s.mutedSmall}>{paid?"Only confirmed technical crossovers are listed. No setup is also a valid result.":"Signals unlock after verified premium subscription. The 48-hour trial covers research features only."}</Text></View>
  <View style={{flexDirection:"row",flexWrap:"wrap",gap:7,marginVertical:10}}>{["15m","1h","4h","1d"].map(tf=><Pressable key={tf} onPress={()=>setSignalTimeframe(tf)} style={{paddingVertical:8,paddingHorizontal:13,borderRadius:9,borderWidth:1,borderColor:signalTimeframe===tf?"#d9ccff":"#2e2054",backgroundColor:signalTimeframe===tf?"#2e2054":"#0e0a1c"}}><Text style={{color:signalTimeframe===tf?"#f6f3ff":"#7dd3fc",fontSize:11,fontWeight:"900"}}>{tf.toUpperCase()}</Text></Pressable>)}</View>
  <Pressable disabled={!paid||signalBusy} onPress={refreshLiveSignals} style={[s.button,(!paid||signalBusy)&&{opacity:.5}]}><Text style={s.btnText}>{signalBusy?"SCANNING…":"SCAN LIVE TECHNICAL SETUPS"}</Text></Pressable>
  <Text style={s.scanStatus}>{signalStatus}</Text>
  {liveSignals.map(item=><View key={item.id} style={{paddingVertical:11,borderBottomWidth:1,borderBottomColor:"#171030"}}><View style={s.row}><TokenLogo uri={item.logo} style={{width:34,height:34,borderRadius:17,marginRight:9}} fallback={null}/><View style={{flex:1}}><Text style={s.feature}>{item.symbol} · {item.setup==="LONG_SETUP"?"LONG SETUP":"EXIT SETUP"}</Text><Text style={s.mutedSmall}>{item.chainId} · {item.timeframe} · {item.strategy}</Text><Text style={s.mutedSmall}>Liquidity ${Number(item.liquidityUsd||0).toLocaleString()} · 24h volume ${Number(item.volume24h||0).toLocaleString()}</Text><Text style={s.mutedSmall}>Entry {item.entryPrice!=null?"$"+Number(item.entryPrice).toPrecision(7):"—"} · Stop {item.stopLossPrice!=null?"$"+Number(item.stopLossPrice).toPrecision(7):"—"} · Target {item.takeProfitPrice!=null?"$"+Number(item.takeProfitPrice).toPrecision(7):"—"}</Text><Text style={s.mutedSmall}>Evidence {item.confidenceScore??"—"}/100 · {item.confidenceLabel||"UNRATED"} · {item.dataState||"UNKNOWN"}</Text>{!!item.invalidation&&<Text style={s.mutedSmall}>Invalidation: {item.invalidation}</Text>}{item.riskFlags?.map(flag=><Text key={flag} style={{color:"#ffb36b",fontSize:9}}>⚠ {flag}</Text>)}</View></View>{String(item.chainId).toLowerCase()==="solana"&&item.tokenAddress?<Pressable onPress={()=>{setTradeTokenMint(item.tokenAddress);setActiveTab("auto");setTradeOrderStatus("Signal token loaded. Choose your amount, then approve the swap in Phantom.");}} style={{alignSelf:"flex-start",marginTop:8,paddingVertical:8,paddingHorizontal:12,borderRadius:8,backgroundColor:"#171030",borderWidth:1,borderColor:"#968dbd"}}><Text style={{color:"#7dd3fc",fontSize:10,fontWeight:"900"}}>LOAD TOKEN IN AUTO TRADER ›</Text></Pressable>:<Text style={s.mutedSmall}>Wallet swaps currently support Solana tokens only.</Text>}</View>)}
  {paid&&!signalBusy&&!liveSignals.length&&<Text style={s.mutedSmall}>No confirmed crossover setups returned by the latest scan. No sample signals are inserted.</Text>}
  <Text style={s.section}>SIGNAL HISTORY</Text><Text style={s.scanStatus}>{signalHistoryStatus}</Text>
  {signalHistory.map(item=><View key={String(item.signal_id||item.id)} style={s.row}><TokenLogo uri={item.logo} style={{width:32,height:32,borderRadius:16,marginRight:9}} fallback={null}/><View style={{flex:1}}><Text style={s.feature}>{item.symbol||"Unknown"} · {item.setup==="LONG_SETUP"?"LONG":"EXIT"}</Text><Text style={s.mutedSmall}>{item.chain_id} · {item.timeframe} · {item.strategy||"SMA 9/21"}</Text><Text style={s.mutedSmall}>Reference {item.reference_price?"$"+Number(item.reference_price).toPrecision(7):"—"} · Current {item.current_price?"$"+Number(item.current_price).toPrecision(7):"—"}</Text><Text style={s.mutedSmall}>Entry {item.entry_price!=null?"$"+Number(item.entry_price).toPrecision(7):"—"} · Stop {item.stop_loss_price!=null?"$"+Number(item.stop_loss_price).toPrecision(7):"—"} · Target {item.take_profit_price!=null?"$"+Number(item.take_profit_price).toPrecision(7):"—"}</Text><Text style={s.mutedSmall}>Evidence {item.confidence_score??"—"}/100 · {item.confidence_label||"UNRATED"} · {item.data_state||"UNKNOWN"}</Text>{!!item.invalidation&&<Text style={s.mutedSmall}>Invalidation: {item.invalidation}</Text>}{(item.risk_flags||[]).map((flag,i)=><Text key={"history-risk-"+i} style={{color:"#ffb36b",fontSize:9}}>⚠ {flag}</Text>)}<Text style={s.mutedSmall}>{item.detected_at||item.created_at||"Time unavailable"} · {item.return_percent==null?"No live return yet":(Number(item.return_percent)>=0?"+":"")+Number(item.return_percent).toFixed(2)+"% since signal"}</Text></View><Text style={[s.status,{color:item.return_percent==null?"#7dd3fc":Number(item.return_percent)>=0?"#00e6a0":"#ff6680"}]}>{item.outcome_status||"TRACKING"}</Text></View>)}
  {!signalHistory.length&&<Text style={s.mutedSmall}>{paid?"No saved signals yet. Each successful scan adds its actual detections. A signal is not an executed trade.":"The full signal feed and its history are premium features."}</Text>}
  <Text style={s.mutedSmall}>Signals are technical observations, not financial advice or guaranteed outcomes. Public DEX data can be delayed or manipulated. EXIT SETUP is not a short-sale instruction. Signals are not automatically traded. Every swap still requires approval in the connected wallet.</Text>
 </View>}
{activeTab==="auto"&&<View style={s.hero}>
  <Text style={s.h2}>Automatic Trading</Text><Text style={s.muted}>You control your own risk settings. Choose the maximum amount per trade, how many positions can be open at once, and your daily loss stop.</Text>
  <SubTabs tabs={[["trade","TRADE"],["risk","RISK & STOP"],["positions","POSITIONS"],["automation","AUTOMATION"]]} value={autoTab} onChange={setAutoTab}/>
  {autoTab==="trade"&&<>
  <Text style={s.section}>MANUAL TRADING WALLET · PHANTOM</Text>
  <View style={s.statusPanel}>
   <Text style={s.statusEyebrow}>SELF-CUSTODY WALLET</Text>
   <Text style={s.statusTitle}>{isLoggedIn&&walletAddress?"WALLET CONNECTED":"WALLET NOT CONNECTED"}</Text>
   <Text style={s.mutedSmall}>{isLoggedIn&&walletAddress?walletAddress:phantomSdkReady?"Connect your Phantom wallet to approve Solana swaps.":"Wallet provider is integrated, but the Phantom SDK key has not been configured."}</Text>
   {!isLoggedIn?<Pressable style={[s.button,{marginTop:12}]} disabled={!phantomSdkReady} onPress={()=>showLoginOptions()}><Text style={s.btnText}>{phantomSdkReady?"CONNECT PHANTOM WALLET":"PHANTOM SETUP REQUIRED"}</Text></Pressable>:<Pressable style={[s.button,{marginTop:12,backgroundColor:"#171030"}]} onPress={async()=>{try{await logout();setWalletAddress("");setTradeOrderStatus("Wallet disconnected.")}catch(e){setTradeOrderStatus(String(e.message||"Could not disconnect wallet."))}}}><Text style={[s.btnText,{color:"#7dd3fc"}]}>DISCONNECT WALLET</Text></Pressable>}
  </View>
  <Text style={s.section}>WALLET-APPROVED SOLANA SWAP</Text>
  <Text style={s.mutedSmall}>Paste a Solana token mint. HUNTX requests a Jupiter route, checks your server risk limits for buys, and asks Phantom to sign. Sell orders remain available to reduce risk. Unsupported pump.fun bonding-curve tokens may not have a Jupiter route yet.</Text>
  <TextInput value={tradeTokenMint} onChangeText={setTradeTokenMint} autoCapitalize="none" autoCorrect={false} placeholder="Solana token mint address" placeholderTextColor="#7a70a8" style={s.input}/>
  <TextInput value={tradeAmountUsd} onChangeText={setTradeAmountUsd} keyboardType="decimal-pad" placeholder="BUY amount in USD" placeholderTextColor="#7a70a8" style={s.input}/>
  <Pressable disabled={tradeOrderBusy||!isLoggedIn||!paid||!phantomSdkReady} onPress={()=>executeWalletOrder("BUY")} style={[s.button,{marginTop:6,opacity:(tradeOrderBusy||!isLoggedIn||!paid||!phantomSdkReady)?0.45:1}]}><Text style={s.btnText}>{tradeOrderBusy?"PROCESSING…":"BUY WITH PHANTOM · SOL"}</Text></Pressable>
  <TextInput value={tradeTokenAmount} onChangeText={setTradeTokenAmount} keyboardType="decimal-pad" placeholder="SELL token quantity" placeholderTextColor="#7a70a8" style={s.input}/>
  <Pressable disabled={tradeOrderBusy||!isLoggedIn||!paid||!phantomSdkReady} onPress={()=>executeWalletOrder("SELL")} style={[s.button,{marginTop:6,backgroundColor:"#171030",opacity:(tradeOrderBusy||!isLoggedIn||!paid||!phantomSdkReady)?0.45:1}]}><Text style={[s.btnText,{color:"#7dd3fc"}]}>{tradeOrderBusy?"PROCESSING…":"SELL WITH PHANTOM · SOL"}</Text></Pressable>
  <Text style={s.scanStatus}>{tradeOrderStatus}</Text>
  <Text style={s.mutedSmall}>Each swap requires your wallet's approval. HUNTX never asks for or stores a recovery phrase. These wallet-approved trades work while the app is active; unattended background trading is not enabled.</Text>
  </>}
  {autoTab==="risk"&&<>
  <Text style={s.section}>YOUR RISK SETTINGS</Text>
  <View style={{padding:13,backgroundColor:"#0e0a1c",borderWidth:1,borderColor:"#2e2054",borderRadius:13,marginBottom:12}}>
   <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center"}}><Text style={s.feature}>MAXIMUM PER TRADE</Text><Text style={{color:"#7dd3fc",fontSize:18,fontWeight:"900"}}>{riskDraft.maxTradeUsd.trim()!==""&&Number.isFinite(Number(riskDraft.maxTradeUsd))&&Number(riskDraft.maxTradeUsd)>0?"$"+Number(riskDraft.maxTradeUsd).toFixed(2):maxTradeUsd==null?"NOT SET":"$"+maxTradeUsd.toFixed(2)}</Text></View>
   <Text style={s.mutedSmall}>Choose your own maximum USD amount for each trade. HUNTX enforces the limit you set.</Text>
   <TextInput value={riskDraft.maxTradeUsd} onChangeText={v=>{setRiskDraft(d=>({...d,maxTradeUsd:v}));setRiskSettingsSaved(false);}} keyboardType="decimal-pad" placeholder="Enter your maximum in USD" placeholderTextColor="#7a70a8" style={[s.input,{marginTop:10,marginBottom:0}]}/>
   <Text style={s.mutedSmall}>Enter the positive USD amount you want as your maximum per trade. Your available wallet balance and other risk checks still apply.</Text>
  </View>
  <View style={{padding:13,backgroundColor:"#0e0a1c",borderWidth:1,borderColor:"#2e2054",borderRadius:13,marginBottom:12}}>
   <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center"}}><Text style={s.feature}>MAXIMUM OPEN POSITIONS</Text><Text style={{color:"#7dd3fc",fontSize:18,fontWeight:"900"}}>{riskDraft.maxOpenPositions.trim()!==""&&Number.isSafeInteger(Number(riskDraft.maxOpenPositions))&&Number(riskDraft.maxOpenPositions)>0?Number(riskDraft.maxOpenPositions):maxOpenPositions??"NOT SET"}</Text></View>
   <Text style={s.mutedSmall}>Choose the number of simultaneous positions. No preset maximum is imposed by this setting.</Text>
   <TextInput value={riskDraft.maxOpenPositions} onChangeText={v=>{setRiskDraft(d=>({...d,maxOpenPositions:v}));setRiskSettingsSaved(false);}} keyboardType="number-pad" placeholder="Maximum open positions" placeholderTextColor="#7a70a8" style={[s.input,{marginTop:10,marginBottom:0}]}/>
  </View>
  <View style={{padding:13,backgroundColor:"#0e0a1c",borderWidth:1,borderColor:"#2e2054",borderRadius:13,marginBottom:12}}>
   <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center"}}><Text style={s.feature}>DAILY LOSS LIMIT</Text><Text style={{color:"#ff9aab",fontSize:18,fontWeight:"900"}}>{riskDraft.dailyLossLimitUsd.trim()!==""&&Number.isFinite(Number(riskDraft.dailyLossLimitUsd))&&Number(riskDraft.dailyLossLimitUsd)>0?"$"+Number(riskDraft.dailyLossLimitUsd):dailyLossLimitUsd==null?"NOT SET":"$"+dailyLossLimitUsd}</Text></View>
   <Text style={s.mutedSmall}>Choose the daily realised-loss amount at which HUNTX should stop opening trades. No preset dollar ceiling is imposed by this setting.</Text>
   <TextInput value={riskDraft.dailyLossLimitUsd} onChangeText={v=>{setRiskDraft(d=>({...d,dailyLossLimitUsd:v}));setRiskSettingsSaved(false);}} keyboardType="decimal-pad" placeholder="Daily loss limit in USD" placeholderTextColor="#7a70a8" style={[s.input,{marginTop:10,marginBottom:0}]}/>
  </View>
  <View style={{padding:13,backgroundColor:"#0e0a1c",borderWidth:1,borderColor:"#2e2054",borderRadius:13,marginBottom:12}}>
   <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center"}}><Text style={s.feature}>DAILY PROFIT TARGET</Text><Text style={{color:"#65efb1",fontSize:18,fontWeight:"900"}}>{riskDraft.dailyProfitTargetUsd.trim()!==""&&Number.isFinite(Number(riskDraft.dailyProfitTargetUsd))&&Number(riskDraft.dailyProfitTargetUsd)>0?"$"+Number(riskDraft.dailyProfitTargetUsd):dailyProfitTargetUsd==null?"NOT SET":"$"+dailyProfitTargetUsd}</Text></View>
   <Text style={s.mutedSmall}>Choose your own daily realised-profit target. When reached, HUNTX should stop opening new trades for the day.</Text>
   <TextInput value={riskDraft.dailyProfitTargetUsd} onChangeText={v=>{setRiskDraft(d=>({...d,dailyProfitTargetUsd:v}));setRiskSettingsSaved(false);}} keyboardType="decimal-pad" placeholder="Daily profit target in USD" placeholderTextColor="#7a70a8" style={[s.input,{marginTop:10,marginBottom:0}]}/>
  </View>
  <Pressable style={[s.button,{marginTop:4}]} onPress={saveRiskDraft}><Text style={s.btnText}>SAVE MY RISK LIMITS</Text></Pressable>
  <Text style={s.scanStatus}>{riskSettingsSaved?"RISK PREFERENCES SAVED · "+riskSettingsScope:"Edit your limits, then save them to your account."}</Text>
  <Text style={s.mutedSmall}>The server stores these limits and checks every BUY before preparing a Jupiter order. SELL orders remain available to reduce risk.</Text>
  <TradingControls authToken={authToken} paid={paid} biometricEnabled={biometricEnabled} onConfirmIdentity={onConfirmIdentity}/>
  <AlertLevels authToken={authToken} paid={paid}/>
  </>}
  {autoTab==="positions"&&<>
  <Text style={s.section}>OPEN POSITIONS & TRADE HISTORY</Text><Text style={s.scanStatus}>{tradeHistoryStatus}</Text>
  <View style={{flexDirection:"row",justifyContent:"space-between",alignItems:"center",marginBottom:8}}><Text style={s.feature}>ALL TRADE RECORDS</Text><Pressable onPress={()=>loadTradeHistory()}><Text style={{color:"#7dd3fc",fontSize:10,fontWeight:"900"}}>REFRESH</Text></Pressable></View>
  {tradeHistory.map((t,i)=><Pressable key={String(t.id||t.external_id||i)} onPress={()=>{setSelectedTrade(t);setTradeTimeframe("15m")}} style={s.tokenRow}><TokenLogo uri={t.logo} style={{width:36,height:36,borderRadius:18}} fallback={<View style={s.tokenLogo}><Text style={s.check}>◈</Text></View>}/><View style={{flex:1}}><Text style={s.feature}>{t.symbol||t.name||"Unknown coin"}</Text><Text style={s.mutedSmall}>{String(t.side||"BUY").toUpperCase()} · {String(t.status||"UNKNOWN").toUpperCase()} · {t.opened_at||t.created_at||"Time unavailable"}</Text><Text style={s.mutedSmall}>Entry {t.entry_price!=null?"$"+Number(t.entry_price).toPrecision(8):"—"} · {t.current_price!=null?"Live $"+Number(t.current_price).toPrecision(8):"Exit "+(t.exit_price!=null?"$"+Number(t.exit_price).toPrecision(8):"OPEN")}</Text></View><View style={{alignItems:"flex-end"}}><Text style={{color:Number(t.status==="OPEN"?t.unrealized_pnl_usd:t.pnl_usd||0)>=0?"#00e6a0":"#ff6680",fontWeight:"900"}}>{t.status==="OPEN"?(t.unrealized_pnl_usd==null?"—":(Number(t.unrealized_pnl_usd)>=0?"+":"")+"$"+Number(t.unrealized_pnl_usd).toFixed(2)):(t.pnl_usd==null?"—":(Number(t.pnl_usd)>=0?"+":"")+"$"+Number(t.pnl_usd).toFixed(2))}</Text><Text style={s.mutedSmall}>{t.status==="OPEN"?(t.market_data_status==="LIVE"?(Number(t.unrealized_pnl_percent)>=0?"+":"")+Number(t.unrealized_pnl_percent).toFixed(2)+"% P/L":"LIVE PRICE N/A"):"REALIZED P/L"}</Text><Text style={s.mutedSmall}>CHART ›</Text></View></Pressable>)}
  {!tradeHistory.length&&<Text style={s.mutedSmall}>No confirmed executions recorded yet. Each real executed position will appear here with its actual entry. No demo trades are shown.</Text>}
  {selectedTrade&&<View style={{marginTop:14,padding:12,borderRadius:13,borderWidth:1,borderColor:"#7a70a8",backgroundColor:"#05030b"}}><View style={{flexDirection:"row",alignItems:"center"}}><View style={{flex:1}}><Text style={s.h2}>{selectedTrade.symbol||selectedTrade.name||"TRADE CHART"}</Text><Text style={s.mutedSmall}>{selectedTrade.chain_id||selectedTrade.chainId} · {String(selectedTrade.status||"").toUpperCase()}</Text></View><Pressable onPress={()=>setSelectedTrade(null)}><Text style={{color:"#7dd3fc",fontWeight:"900"}}>CLOSE ✕</Text></Pressable></View><Text style={s.mutedSmall}>Recorded entry: {selectedTrade.entry_price!=null?"$"+Number(selectedTrade.entry_price).toPrecision(9):"Not recorded"} · Quantity: {selectedTrade.quantity??"—"}</Text><View style={{flexDirection:"row",flexWrap:"wrap",gap:5,marginTop:10}}>{["1m","5m","15m","30m","1h","4h","12h","1d"].map(f=><Pressable key={f} onPress={()=>setTradeTimeframe(f)} style={{paddingVertical:7,paddingHorizontal:10,borderRadius:7,borderWidth:1,borderColor:tradeTimeframe===f?"#9d5cff":"#2e2054",backgroundColor:tradeTimeframe===f?"#2e2054":"#0e0a1c"}}><Text style={{color:"#7dd3fc",fontSize:10,fontWeight:"900"}}>{f}</Text></Pressable>)}</View><Text style={s.scanStatus}>{tradeChartStatus}</Text><CandleChart candles={tradeCandles} count={65} entryPrice={selectedTrade.entry_price} emptyText={tradeChartStatus||"Waiting for candles…"}/><Text style={s.mutedSmall}>Gold line marks the recorded execution entry. Exit {selectedTrade.exit_price!=null?"$"+Number(selectedTrade.exit_price).toPrecision(9):"still open"} · P/L {selectedTrade.pnl_usd!=null?"$"+Number(selectedTrade.pnl_usd).toFixed(2):"not realised"}.</Text></View>}
  {selectedTrade&&selectedTrade.status==="OPEN"&&selectedTrade.side==="BUY"&&<AlertLevels key={selectedTrade.id} authToken={authToken} paid={paid} trade={selectedTrade}/>}
  </>}
  {autoTab==="automation"&&<>
  <AutoTradingPanel api={API} authToken={authToken} paid={paid} onConfirmIdentity={biometricEnabled?onConfirmIdentity:undefined}/>
  <View style={[s.statusPanel,s.spiderWalletCard]}><View style={{flexDirection:"row",alignItems:"center",gap:12}}><View style={{width:46,height:46,borderRadius:24,backgroundColor:"#2e2054",alignItems:"center",justifyContent:"center",borderWidth:1,borderColor:"#d9ccff"}}><Image source={require("./assets/huntx-icon.png")} style={{width:34,height:34}} resizeMode="contain"/></View><View style={{flex:1}}><Text style={s.statusEyebrow}>SEPARATE SELF-CUSTODY WALLET</Text><Text style={[s.statusTitle,{color:"#d9ccff",fontSize:16,marginBottom:2}]}>SPIDER WALLET</Text><Text style={s.mutedSmall}>{spiderWalletAddress?spiderWalletAddress:"Create or restore your separate self-custody wallet."}</Text></View></View><Text style={s.mutedSmall}>Private key stays in this device’s secure storage. Current capability: user-initiated, locally signed swaps only. Automatic orders never use this wallet.</Text><Pressable style={[s.button,{marginTop:12,backgroundColor:"#7a70a8"}]} onPress={()=>{setWalletMode("spider");setActiveTab("wallet");}}><Text style={s.btnText}>OPEN SPIDER WALLET</Text></Pressable></View>
  <Text style={s.section}>AUTOMATION SAFETY</Text>
  {["Phantom and Spider Wallet trades always need your approval","Server checks your risk limits before each BUY order","SELL remains available to reduce exposure","Automatic orders use only the separate delegated wallet"].map(x=><View style={s.row} key={x}><Text style={s.check}>◈</Text><Text style={s.feature}>{x}</Text></View>)}
  <Text style={s.mutedSmall}>BUY risk checks run on the server before an order is prepared. Trade history is written only after Solana finalizes the signed transaction. The status above shows whether automatic trading is running.</Text>
  </>}
 </View>}
{activeTab==="command"&&<View style={s.hero}>
  <Text style={s.h2}>HUNTX COMMAND CENTER</Text>
  <Text style={s.muted}>A private intelligence console connected to HUNTX market and wallet services. Voice and text requests read data; they never execute trades.</Text>
  <CommandOrb identity={assistantIdentity} avatar={assistantAvatar} listening={assistantListening} busy={assistantBusy} speaking={assistantSpeaking}/>
  <Text style={s.section}>CHOOSE YOUR INTELLIGENCE</Text>
  <View style={{flexDirection:"row",flexWrap:"wrap",gap:7}}>
   {[["HUNTX_NEURAL","HUNTX NEURAL"],["JARVIS","ATLAS"],["OVERLORD","VEXOR"]].map(([key,label])=><Pressable key={key} onPress={()=>setAssistantPersona(key)} style={{flexGrow:1,padding:10,borderRadius:10,borderWidth:1,borderColor:assistantIdentity===key?"#9d5cff":"#2e2054",backgroundColor:assistantIdentity===key?"#2e2054":"#0e0a1c"}}><Text style={{color:"#f6f3ff",fontSize:9,fontWeight:"900",textAlign:"center"}}>{label}</Text></Pressable>)}
  </View>
  <View style={{flexDirection:"row",alignItems:"center",justifyContent:"space-between",marginTop:14}}>
   <Text style={s.statusEyebrow}>AVATAR INTERFACE</Text><View style={{flexDirection:"row",gap:6}}>
    {["orb","face"].map(v=><Pressable key={v} onPress={()=>{setAssistantAvatar(v);AsyncStorage.setItem("huntx_assistant_preferences_v1",JSON.stringify({identity:assistantIdentity,language:assistantLanguage,avatar:v,voiceOutput:assistantVoiceOutput})).catch(()=>{});}} style={{paddingVertical:7,paddingHorizontal:12,borderRadius:8,borderWidth:1,borderColor:assistantAvatar===v?"#38bdf8":"#2e2054",backgroundColor:assistantAvatar===v?"#171030":"#0e0a1c"}}><Text style={{color:"#f6f3ff",fontSize:9,fontWeight:"900"}}>{v.toUpperCase()}</Text></Pressable>)}
   </View>
  </View>
  <View style={{flexDirection:"row",alignItems:"center",justifyContent:"space-between",marginTop:14}}>
   <Text style={s.statusEyebrow}>VOICE COMMAND LANGUAGE</Text><View style={{flexDirection:"row",gap:6}}>
    {[["en","EN"],["fr","FR"],["ar","AR"]].map(([v,label])=><Pressable key={v} onPress={()=>setAssistantLang(v)} style={{paddingVertical:7,paddingHorizontal:12,borderRadius:8,borderWidth:1,borderColor:assistantLanguage===v?"#9d5cff":"#2e2054",backgroundColor:assistantLanguage===v?"#2e2054":"#0e0a1c"}}><Text style={{color:"#f6f3ff",fontSize:9,fontWeight:"900"}}>{label}</Text></Pressable>)}
   </View>
  </View>
  <Pressable onPress={()=>setAssistantVoiceOutput(v=>{const next=!v;AsyncStorage.setItem("huntx_assistant_preferences_v1",JSON.stringify({identity:assistantIdentity,language:assistantLanguage,avatar:assistantAvatar,voiceOutput:next})).catch(()=>{});return next;})} style={{alignSelf:"flex-start",marginTop:12,paddingVertical:7,paddingHorizontal:10,borderRadius:8,borderWidth:1,borderColor:"#2e2054"}}><Text style={{color:"#7dd3fc",fontSize:9,fontWeight:"900"}}>{assistantVoiceOutput?"VOICE REPLIES · ON":"VOICE REPLIES · OFF"}</Text></Pressable>
  <Text style={s.scanStatus}>{assistantStatus}</Text>
  <View style={{flexDirection:"row",flexWrap:"wrap",gap:6,marginBottom:8}}>
   <Pressable disabled={assistantBusy} onPress={newChatSession} style={{padding:8,borderRadius:8,borderWidth:1,borderColor:"#9d5cff"}}><Text style={s.feature}>+ NEW CHAT</Text></Pressable>
   {chatSessions.slice(0,6).map(c=><Pressable key={c.id} disabled={assistantBusy} onPress={()=>openChatSession(c.id)} style={{padding:8,borderRadius:8,borderWidth:1,borderColor:chatSessionId===c.id?"#38bdf8":"#2e2054",maxWidth:150}}><Text numberOfLines={1} style={s.mutedSmall}>{c.title}</Text></Pressable>)}
   {!!chatSessionId&&<Pressable disabled={assistantBusy} onPress={deleteChatSession} style={{padding:8}}><Text style={{color:"#fb7185",fontSize:10,fontWeight:"900"}}>DELETE CHAT</Text></Pressable>}
  </View>
  <ScrollView nestedScrollEnabled style={{maxHeight:310,borderWidth:1,borderColor:"#2e2054",borderRadius:12,padding:9,backgroundColor:"#05030b"}} contentContainerStyle={{gap:10}}>
   {!assistantMessages.length&&<Text style={s.mutedSmall}>No messages yet. Type a command or tap VOICE.</Text>}
   {assistantMessages.map((m,i)=><View key={i} style={{alignSelf:m.role==="user"?"flex-end":"stretch",maxWidth:"94%",padding:11,borderRadius:12,backgroundColor:m.role==="user"?"#2e2054":"#0e0a1c",borderWidth:1,borderColor:m.role==="user"?"#968dbd":"#2e2054"}}>
    <Text style={{color:m.role==="user"?"#f6f3ff":"#7dd3fc",fontSize:12,lineHeight:18}}>{m.text||"…"}</Text>
    {m.role==="assistant"&&!!m.mode&&<Text style={{color:m.mode==="AI"?"#968dbd":"#fbbf24",fontSize:10,fontWeight:"900",marginTop:6}}>{m.mode==="AI"?"AI REPLY":m.mode==="INCOMPLETE"?"INCOMPLETE AI REPLY":m.mode==="ERROR"?"ERROR MESSAGE · NOT AI":"BUILT-IN REPLY · NOT AI"}</Text>}
   </View>)}
  </ScrollView>
  <TextInput value={assistantInput} onChangeText={setAssistantInput} placeholder="Ask for a market briefing, new launches, token risk or wallet analysis…" placeholderTextColor="#7a70a8" multiline style={[s.input,{minHeight:82,textAlignVertical:"top",marginTop:12}]}/>
  <View style={{flexDirection:"row",gap:8}}>
   <Pressable disabled={assistantBusy} onPress={assistantListening?stopAssistantVoice:startAssistantVoice} style={{flex:1,padding:13,borderRadius:10,alignItems:"center",backgroundColor:assistantListening?"#6d263e":"#171030",borderWidth:1,borderColor:assistantListening?"#fb7185":"#38bdf8"}}><Text style={{color:"#f6f3ff",fontWeight:"900",fontSize:10}}>{assistantListening?"STOP MIC":"🎙 VOICE"}</Text></Pressable>
   <Pressable disabled={assistantBusy||!assistantInput.trim()} onPress={()=>sendAssistantMessage()} style={{flex:2,padding:13,borderRadius:10,alignItems:"center",backgroundColor:assistantBusy?"#2e2054":"#9d5cff"}}><Text style={{color:"#05030b",fontWeight:"900",fontSize:10}}>{assistantBusy?"PROCESSING…":"SEND COMMAND"}</Text></Pressable>
  </View>
  {!!retryText&&<Pressable disabled={assistantBusy} onPress={()=>sendAssistantMessage(retryText)} style={[s.button,{marginTop:8}]}><Text style={s.btnText}>RETRY LAST MESSAGE</Text></Pressable>}
  <Text style={s.mutedSmall}>AI replies come from OpenAI through the HUNTX server and can be wrong. Your messages, and the HUNTX data needed to answer them, are sent to OpenAI. The assistant reads data only and cannot trade. Voice input and spoken replies use your phone's speech services.</Text>
 </View>}
{activeTab==="account"&&<> 
 <View style={s.hero}>
  <Text style={s.h2}>HUNTX ACCOUNT</Text>
  <Text style={s.muted}>{authUser?"Signed in as "+(authUser.email||"HUNTX member"):"Sign in or create an account to start your research trial and sync your access."}</Text>
  {trialPanel}
  <View style={[s.statusPanel,{marginTop:12}]}>
   <Text style={s.statusEyebrow}>LIVE DATA PROVIDER HEALTH</Text>
   <Text style={s.statusTitle}>{providerHealthBusy?"CHECKING…":providerHealth?"CHECK COMPLETE":"NOT CHECKED"}</Text>
   <Text style={s.mutedSmall}>This optional check contacts only public DexScreener and GeckoTerminal endpoints. It does not test paid credentials or prove that every token, chart or API route is working.</Text>
   {providerHealth?.market_data&&Object.entries(providerHealth.market_data).map(([name,item])=><View key={name} style={{flexDirection:"row",justifyContent:"space-between",paddingVertical:7,borderBottomWidth:1,borderBottomColor:"#2e2054"}}><Text style={s.feature}>{name.toUpperCase()}</Text><Text style={{color:item.state==="reachable"?"#65efb1":item.state==="unreachable"?"#fb7185":"#a99fc8",fontSize:10,fontWeight:"900"}}>{String(item.state||"UNKNOWN").toUpperCase()}{item.http_status?" · HTTP "+item.http_status:""}</Text></View>)}
   <Pressable disabled={providerHealthBusy} style={[s.button,{marginTop:10,opacity:providerHealthBusy?0.6:1}]} onPress={checkProviderHealth}><Text style={s.btnText}>{providerHealthBusy?"CHECKING…":"CHECK LIVE PROVIDERS"}</Text></Pressable>
   <Text style={s.scanStatus}>{providerHealthStatus}</Text>
   <Text style={s.mutedSmall}>X search and AI chat are shown as credential configuration only; their account access, quota and billing are not verified here.</Text>
  </View>
  <View style={s.statusPanel}><Text style={s.statusEyebrow}>ACCOUNT ACCESS</Text><Text style={s.statusTitle}>{authStatus}</Text><Text style={s.mutedSmall}>{paid?"All standard and premium features are enabled.":trial?"Your 48-hour trial includes discovery, research, portfolio tools and two daily high-priority signal recommendations at 10:00 AM and 7:00 PM in your local time zone. Full signal feed and trading remain premium.":"Sign in to check your account entitlement."}</Text></View>
  <Pressable style={s.button} onPress={()=>{setAuthUrl("https://huntx-ai-visual-preview.onrender.com/auth.html");setAuthOpen(true)}}><Text style={s.btnText}>{authUser?"MANAGE ACCOUNT / SIGN OUT":"SIGN IN / CREATE ACCOUNT"}</Text></Pressable>
  <SubscriptionControls authToken={authToken} paid={paid}/>
  {!!authToken&&<DeleteAccount token={authToken} onDeleted={onAccountDeleted}/>}
  <View style={[s.statusPanel,{marginTop:12}]}><Text style={s.statusEyebrow}>DEVICE NOTIFICATIONS</Text><Text style={s.statusTitle}>{notificationsEnabled?"ALERTS ENABLED":"ALERTS DISABLED"}</Text><Text style={s.mutedSmall}>Enable local reminders for the 10:00 AM and 7:00 PM trial signal windows. Reminders can arrive while the app is closed; open HUNTX to fetch the live recommendation. Actual signal delivery while closed needs remote push setup.</Text><Pressable style={[s.button,{marginTop:10}]} onPress={enableNotifications}><Text style={s.btnText}>{notificationsEnabled?"REFRESH NOTIFICATION PERMISSION":"ENABLE HUNTX ALERTS"}</Text></Pressable><Text style={s.scanStatus}>{notificationStatus}</Text><Text style={s.mutedSmall}>{remotePushStatus}</Text></View>
  <View style={[s.statusPanel,{marginTop:12}]}><Text style={s.statusEyebrow}>BIOMETRIC APP LOCK</Text><Text style={s.statusTitle}>{biometricEnabled?"DEVICE BIOMETRIC LOCK ON":"OPTIONAL DEVICE LOCK"}</Text><Text style={s.mutedSmall}>Use your phone's built-in Face ID, fingerprint, or secure device authentication to unlock HUNTX. The app never accesses or stores face images or fingerprint data.</Text><Pressable style={[s.button,{marginTop:10}]} onPress={async()=>{try{if(biometricEnabled)await onDisableBiometric();else await onEnableBiometric();}catch(error){setAuthStatus(String(error.message||"Biometric setup unavailable."));}}}><Text style={s.btnText}>{biometricEnabled?"DISABLE BIOMETRIC LOCK":"ENABLE FACE ID / FINGERPRINT"}</Text></Pressable><Text style={s.scanStatus}>{biometricEnabled?"Protected by the device operating system.":"Requires biometrics enrolled in device settings and a rebuilt app."}</Text></View>
 </View>
 <Text style={s.section}>STANDARD ACCESS {trial&&!paid?"· "+daysLeft+" DAYS LEFT":""}</Text>
 {standard.map((x,i)=><View style={s.row} key={x}><Text style={s.check}>◈</Text><Text style={s.feature}>{x}</Text><Text style={s.status}>{allowed?"AVAILABLE":authToken?"LOCKED":"SIGN IN"}</Text></View>)}
 {!allowed&&!!authToken&&<View style={s.lock}><Text style={s.h2}>Trial ended</Text><Text style={s.muted}>Subscribe to restore standard access and unlock premium trading tools.</Text></View>}
 <Text style={s.section}>TRADING PREMIUM</Text>
 {premium.map(x=><View style={s.row} key={x}><Text style={s.check}>✦</Text><Text style={s.feature}>{x}</Text><Text style={s.status}>{x==="Automatic Trading"?"NOT AVAILABLE YET":paid?"ACTIVE":"PAID"}</Text></View>)}
 <Text style={s.mutedSmall}>Premium access is granted only after the backend verifies the exact USDT transfer on TRON (TRC-20).</Text>
 <Text style={s.foot}>The 48-hour trial is tracked by the HUNTX backend after verified email sign-in. Subscription billing uses one-time USDT invoices on TRON (TRC-20), verified against the official token contract and finalized transaction receipt. Wallet-approved Solana swaps are a separate feature and require Phantom SDK setup plus real-device verification. Automatic trading remains disabled until its delegated-wallet security and execution checks are complete.</Text>

</>}

 </ScrollView></View>
 <Modal visible={authOpen} animationType="slide" onRequestClose={()=>setAuthOpen(false)}>
  <SafeAreaView style={{flex:1,backgroundColor:"#05030b"}}>
   <View style={{height:48,flexDirection:"row",alignItems:"center",justifyContent:"space-between",paddingHorizontal:14,borderBottomWidth:1,borderBottomColor:"#2e2054"}}>
    <Text style={{color:"#f6f3ff",fontWeight:"900",letterSpacing:1}}>HUNTX ACCOUNT</Text>
    <Pressable onPress={()=>setAuthOpen(false)}><Text style={{color:"#7dd3fc",fontWeight:"900",padding:8}}>CLOSE</Text></Pressable>
   </View>
   <WebView key={reauth?"reauth":"session"} incognito={reauth} source={{uri:authUrl}} javaScriptEnabled domStorageEnabled sharedCookiesEnabled={!reauth} thirdPartyCookiesEnabled originWhitelist={["*"]} onMessage={handleAuthMessage} />
  </SafeAreaView>
 </Modal>
 <NavBar active={activeTab} onSelect={key=>{setActiveTab(key);if(key!=="market")setSelectedToken(null)}}/></SafeAreaView>
}

class StartupErrorBoundary extends React.Component {
  constructor(props){super(props);this.state={error:null};}
  static getDerivedStateFromError(error){return {error};}
  componentDidCatch(error,info){console.error("HUNTX startup render error:",error,info?.componentStack);}
  render(){
    if(this.state.error){
      return <SafeAreaView style={s.root}>
        <View style={{flex:1,justifyContent:"center",padding:24}}>
          <BrandLogo/>
          <Text style={[s.h2,{marginTop:24}]}>Startup error caught</Text>
          <Text style={[s.muted,{marginTop:10}]}>The app opened, but a screen failed to load. This diagnostic screen keeps the app open so the error can be identified.</Text>
          <Text selectable style={{color:"#ffb5b5",marginTop:18,fontSize:12}}>{String(this.state.error?.message||this.state.error)}</Text>
        </View>
      </SafeAreaView>;
    }
    return this.props.children;
  }
}
const phantomConfig={redirectURI:ExpoLinking.createURL(""),sdkKey:process.env.EXPO_PUBLIC_PHANTOM_SDK_KEY||"huntx-ai-sdk-key-not-configured",autoShowLoginIfNeeded:false};
function BiometricGate({children}){
 const [ready,setReady]=useState(false),[enabled,setEnabled]=useState(false),[locked,setLocked]=useState(false),[busy,setBusy]=useState(false),[message,setMessage]=useState("");
 const busyRef=useRef(false),lockedRef=useRef(false);
 function setLock(value){lockedRef.current=value;setLocked(value);}
 async function authenticate(){
   if(busyRef.current)return false;
   busyRef.current=true;setBusy(true);
   try{
     const result=await LocalAuthentication.authenticateAsync({promptMessage:"Unlock HUNTX AI",cancelLabel:"Cancel",biometricsSecurityLevel:"strong"});
     if(result.success){setLock(false);setMessage("");return true;}
     setMessage(result.error==="user_cancel"?"Unlock cancelled.":"Authentication was not completed. Try again.");
     return false;
   }catch(error){setMessage(String(error.message||"Biometric authentication unavailable."));return false;}
   finally{busyRef.current=false;setBusy(false);}
 }
 async function enable(){
   const hardware=await LocalAuthentication.hasHardwareAsync();
   const enrolled=await LocalAuthentication.isEnrolledAsync();
   if(!hardware||!enrolled)throw new Error("Set up Face ID or a fingerprint in your device settings first.");
   if(!await authenticate())throw new Error("Biometric verification was not completed.");
   await SecureStore.setItemAsync("huntx_biometric_lock_v1","true");
   setEnabled(true);setLock(false);
 }
 async function disable(){
   if(!await authenticate())throw new Error("Verify your identity before disabling the app lock.");
   await SecureStore.deleteItemAsync("huntx_biometric_lock_v1");
   setEnabled(false);setLock(false);
 }
 // Fallback when biometrics fail: drops the session and local account data, then requires email and password.
 function resetWithEmail(){
   Alert.alert("Sign in with email instead?","This signs you out, removes account data saved on this phone and turns the app lock off.",[
     {text:"Cancel",style:"cancel"},
     {text:"Sign out",style:"destructive",onPress:async()=>{
       try{
         await unregisterPush(await SecureStore.getItemAsync("huntx_auth_token"));
         await SecureStore.deleteItemAsync("huntx_auth_token");
         await AsyncStorage.clear();
         await cancelTrialSignalReminders();
         await AsyncStorage.setItem("huntx_reauth_required","true");
         await SecureStore.deleteItemAsync("huntx_biometric_lock_v1");
         setEnabled(false);setLock(false);
       }catch(error){setMessage("Could not sign out safely. The app stays locked.");}
     }}
   ]);
 }
 useEffect(()=>{
   let live=true;
   SecureStore.getItemAsync("huntx_biometric_lock_v1").then(async value=>{
     if(!live)return;
     const on=value==="true";setEnabled(on);setLock(on);setReady(true);
     if(on)await authenticate();
   }).catch(()=>{if(live){setMessage("Could not read secure biometric settings.");setReady(true);}});
   return()=>{live=false;};
 },[]);
 useEffect(()=>{
   const sub=AppState.addEventListener("change",state=>{
     if(!enabled||busyRef.current)return;
     if(state!=="active")setLock(true);
     else if(lockedRef.current)authenticate();
   });
   return()=>sub.remove();
 },[enabled]);
 if(!ready)return <SafeAreaView style={s.root}><View style={{flex:1,justifyContent:"center",alignItems:"center"}}><BrandLogo/><Text style={s.scanStatus}>SECURE DEVICE CHECK…</Text></View></SafeAreaView>;
 if(locked)return <SafeAreaView style={s.root}><View style={{flex:1,justifyContent:"center",alignItems:"center",padding:24}}><BrandLogo/><Text style={[s.h2,{marginTop:28}]}>HUNTX is locked</Text><Text style={[s.muted,{textAlign:"center",marginTop:8}]}>Authenticate with your device to continue. Your biometric data stays with the operating system.</Text><Pressable disabled={busy} style={s.button} onPress={authenticate}><Text style={s.btnText}>{busy?"VERIFYING…":"UNLOCK HUNTX"}</Text></Pressable><Pressable disabled={busy} onPress={resetWithEmail}><Text style={{color:"#7dd3fc",fontWeight:"900",padding:16}}>SIGN IN WITH EMAIL INSTEAD</Text></Pressable><Text style={s.scanStatus}>{message}</Text></View></SafeAreaView>;
 return typeof children==="function"?children({enabled,enable,disable,authenticate}):children;
}
export default function App() {
 return (
  <StartupErrorBoundary>
   <StatusBar style="light" backgroundColor="#05030b" translucent={false}/>
   <BiometricGate>
    {({ enabled, enable, disable, authenticate }) => (
     <PhantomProvider config={phantomConfig}>
      <AppContent biometricEnabled={enabled} onEnableBiometric={enable} onDisableBiometric={disable} onConfirmIdentity={authenticate}/>
     </PhantomProvider>
    )}
   </BiometricGate>
  </StartupErrorBoundary>
 );
}

const s=StyleSheet.create({
 ambient:{position:"absolute",top:0,left:0,right:0,height:420},
 moreIcon:{width:44,height:44,borderRadius:15,marginRight:14,alignItems:"center",justifyContent:"center",backgroundColor:"rgba(124,58,237,0.35)",borderWidth:1,borderColor:"rgba(167,139,250,0.35)"},
 subTabs:{flexDirection:"row",gap:4,padding:4,marginTop:8,marginBottom:14,borderRadius:18,backgroundColor:"rgba(34,22,74,0.55)",borderWidth:1,borderColor:"rgba(167,139,250,0.24)"},
 subTab:{flex:1,minWidth:0,minHeight:40,paddingHorizontal:4,borderRadius:14,alignItems:"center",justifyContent:"center"},
 subTabActive:{backgroundColor:"#5b21b6",borderWidth:1,borderColor:"#9d5cff"},
 subTabText:{color:"#968dbd",fontSize:10,fontWeight:"900",letterSpacing:.5,textAlign:"center"},
 subTabTextActive:{color:"#f6f3ff"},
 pageKicker:{color:"#7dd3fc",fontSize:9,fontWeight:"900",letterSpacing:2,marginTop:8,marginBottom:10},
 navTextActive:{color:"#7dd3fc"},
 statusEyebrow:{color:"#968dbd",fontSize:9,fontWeight:"900",letterSpacing:1.5},
 statusTitle:{color:"#7dd3fc",fontSize:18,fontWeight:"900",marginTop:7,marginBottom:7},
 brandRow:{flexDirection:"row",alignItems:"center",gap:12,marginBottom:4},
 appMark:{width:38,height:38,borderRadius:12},
 logo:{fontSize:24,fontWeight:"900",color:"#f6f3ff",letterSpacing:2},
 sub:{color:"#968dbd",fontSize:10,letterSpacing:2,marginBottom:4},
 scan:{position:"absolute",bottom:9,left:0,right:0,textAlign:"center",color:"#7dd3fc",fontSize:9,letterSpacing:1.3},
 row:{flexDirection:"row",alignItems:"center",paddingVertical:14,borderBottomColor:"#2e2054",borderBottomWidth:1},
 check:{color:"#7dd3fc",fontSize:18,width:28},
 searchRow:{width:"100%",minWidth:0,flexDirection:"row",alignItems:"center",gap:8,marginTop:12},
 walletStats:{width:"100%",minWidth:0,flexDirection:"row",gap:6,marginTop:14},
 walletStatValue:{color:"#f6f3ff",fontSize:18,fontWeight:"900"},
 tokenLogo:{width:38,height:38,borderRadius:19,backgroundColor:"#171030",alignItems:"center",justifyContent:"center"},
 mutedSmall:{color:"#968dbd",fontSize:12,lineHeight:17,marginTop:3},
 feature:{color:"#f6f3ff",fontWeight:"600",flex:1},
 status:{color:"#968dbd",fontSize:9,fontWeight:"800"},
 foot:{color:"#7a70a8",fontSize:11,lineHeight:17,marginTop:20},
 aiHeaderGlyph:{color:"#7dd3fc",fontSize:17,fontWeight:"900"},
 aiHeaderLabel:{color:"#d9ccff",fontSize:8,fontWeight:"900",letterSpacing:1},
 bottomNavContent:{alignItems:"center",paddingHorizontal:8,gap:5},
 navAuto:{backgroundColor:"#2e2054",borderWidth:1,borderColor:"#7dd3fc"},
 navAutoGlyph:{color:"#7dd3fc",fontSize:21},
 pageHeader:{width:"100%",flexDirection:"row",alignItems:"center",justifyContent:"space-between",gap:12,paddingHorizontal:2,paddingTop:5,paddingBottom:17,marginBottom:4,borderBottomWidth:1,borderBottomColor:"#171030"},
 screenTitle:{color:"#f6f3ff",fontSize:25,fontWeight:"900",letterSpacing:-.7,marginTop:2},
 screenSubtitle:{color:"#968dbd",fontSize:11,lineHeight:16,marginTop:5,maxWidth:285},
 liveBadge:{flexDirection:"row",alignItems:"center",gap:6,paddingHorizontal:10,paddingVertical:8,borderRadius:20,backgroundColor:"#0e0a1c",borderWidth:1,borderColor:"#2e2054"},
 liveDot:{width:6,height:6,borderRadius:4,backgroundColor:"#64e6d2"},
 liveBadgeText:{color:"#7dd3fc",fontSize:8,fontWeight:"900",letterSpacing:1},
 moreRow:{flexDirection:"row",alignItems:"center",padding:16,marginBottom:10,borderRadius:22,backgroundColor:"rgba(34,22,74,0.55)",borderWidth:1,borderColor:"rgba(167,139,250,0.24)"},
 moreTitle:{color:"#f6f3ff",fontSize:16,fontWeight:"700"},
 moreArrow:{color:"#7dd3fc",fontSize:22},
 root:{flex:1,width:"100%",backgroundColor:"#05030b",overflow:"hidden"},
 bottomNav:{flexDirection:"row",gap:4,paddingHorizontal:8,paddingTop:8,paddingBottom:Platform.OS==="ios"?20:10,backgroundColor:"#05030b",borderTopWidth:1,borderTopColor:"#2e2054"},
 navItem:{flex:1,height:52,alignItems:"center",justifyContent:"center",gap:3,borderRadius:16},
 navItemActive:{backgroundColor:"#2e2054"},
 navGlyph:{color:"#7a70a8",fontSize:19,fontWeight:"700"},
 navLabel:{color:"#7a70a8",fontSize:11,fontWeight:"600"},
 statusPanel:{padding:16,marginTop:16,borderRadius:22,borderWidth:1,borderColor:"rgba(167,139,250,0.24)",backgroundColor:"rgba(34,22,74,0.55)"},
 pad:{padding:16,paddingBottom:36,width:"100%",alignSelf:"stretch"},
 brandHeader:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",gap:10,marginBottom:8},
 aiHeaderButton:{minWidth:72,paddingHorizontal:13,paddingVertical:11,borderRadius:18,backgroundColor:"rgba(34,22,74,0.55)",borderWidth:1,borderColor:"rgba(167,139,250,0.24)",alignItems:"center",justifyContent:"center"},
 hero:{width:"100%",minWidth:0,alignSelf:"stretch",backgroundColor:"rgba(34,22,74,0.55)",borderColor:"rgba(167,139,250,0.24)",borderWidth:1,borderRadius:22,padding:16,marginBottom:14,overflow:"hidden"},
 h1:{fontSize:29,fontWeight:"900",color:"#f6f3ff",marginBottom:10,letterSpacing:-.7},
 h2:{color:"#f6f3ff",fontSize:20,fontWeight:"900",marginBottom:7,letterSpacing:-.25},
 muted:{color:"#968dbd",lineHeight:22,fontSize:13},
 section:{color:"#d9ccff",fontWeight:"900",letterSpacing:1.6,marginTop:22,marginBottom:12,fontSize:10},
 input:{color:"#f6f3ff",backgroundColor:"rgba(5,3,11,0.72)",borderColor:"rgba(167,139,250,0.24)",borderWidth:1,borderRadius:15,padding:13,marginTop:12,marginBottom:10,fontSize:14},
 button:{backgroundColor:"#7c3aed",padding:15,borderRadius:15,alignItems:"center",marginTop:16,borderWidth:1,borderColor:"#b794ff",shadowColor:"#9d5cff",shadowOpacity:0.5,shadowRadius:12,elevation:6},
 btnText:{color:"#ffffff",fontWeight:"900",letterSpacing:.6,fontSize:11},
 scanButton:{backgroundColor:"#7c3aed",paddingHorizontal:18,paddingVertical:15,borderRadius:14,borderWidth:1,borderColor:"#d9ccff",shadowColor:"#9d5cff",shadowOpacity:.3,shadowRadius:9,elevation:3},
 tokenRow:{flexDirection:"row",alignItems:"center",gap:11,paddingVertical:12,borderBottomColor:"#171030",borderBottomWidth:1},
 walletStat:{flex:1,backgroundColor:"rgba(34,22,74,0.55)",borderColor:"rgba(167,139,250,0.24)",borderWidth:1,borderRadius:14,padding:12},
 scanStatus:{color:"#7dd3fc",fontSize:10,letterSpacing:1,marginTop:12,marginBottom:8},
 lock:{padding:16,backgroundColor:"#0e0a1c",borderRadius:16,marginTop:12,borderWidth:1,borderColor:"#2e2054"},
 quickTile:{flexGrow:1,flexBasis:"45%",flexDirection:"row",alignItems:"center",gap:9,paddingVertical:13,paddingHorizontal:12,borderRadius:13,backgroundColor:"#171030",borderWidth:1,borderColor:"#968dbd"},
 quickGlyph:{color:"#7dd3fc",fontSize:17,fontWeight:"900"},
 quickLabel:{color:"#f6f3ff",fontSize:10,fontWeight:"900",letterSpacing:.8},
 spiderWalletCard:{borderColor:"#d9ccff",borderWidth:1.5,backgroundColor:"#171030",shadowColor:"#9d5cff",shadowOpacity:.5,shadowRadius:14,elevation:6},
 homeWelcome:{width:"100%",padding:17,marginBottom:17,borderRadius:24,backgroundColor:"#0e0a1c",borderWidth:1,borderColor:"#7a70a8",overflow:"hidden"},
 homeHeroEyebrow:{color:"#7dd3fc",fontSize:8,fontWeight:"900",letterSpacing:1.3},
 homeHeroTitle:{color:"#f6f3ff",fontSize:25,fontWeight:"900",letterSpacing:-.7,marginTop:7},
 homeHeroCopy:{color:"#968dbd",fontSize:11,lineHeight:16,marginTop:5},
 homeMetricRow:{flexDirection:"row",gap:8,marginTop:13},
 homeMetric:{flex:1,padding:10,borderRadius:13,backgroundColor:"#05030b",borderWidth:1,borderColor:"#2e2054"},
 homeMetricValue:{color:"#d9ccff",fontSize:17,fontWeight:"900"},
 homeMetricLabel:{color:"#968dbd",fontSize:7,fontWeight:"900",letterSpacing:.8,marginTop:4},

});
