// Spider Wallet at the top of Home. It only reads public chain data; signing stays on the server's limited
// delegate (automatic swaps) or on the owner's recovery page (sending, export, revoke).
import React,{useEffect,useState} from "react";
import {View,Pressable,Image,Linking,Share,StyleSheet} from "react-native";
import {Text} from "./Typography";
import Icon from "./Icon";
import {C,api,money,pct} from "./theme";

const short=a=>a.slice(0,4)+"…"+a.slice(-4);

export default function SpiderWalletCard({token,paid,go,confirmIdentity}){
 const [wallet,setWallet]=useState(null),[data,setData]=useState(null),[status,setStatus]=useState(""),[receiving,setReceiving]=useState(false),[busy,setBusy]=useState(false);
 async function load(isLive=()=>true){
  try{
   const next=await api("/me/spider-wallet",token);
   if(!isLive())return;
   setWallet(next);setStatus("");
   if(!next.wallet_address)return;
   const chain=await api("/wallet/solana/"+next.wallet_address,token);
   if(isLive())setData(chain);
  }catch(error){if(isLive())setStatus(String(error.message));}
 }
 useEffect(()=>{let live=true;setWallet(null);setData(null);setReceiving(false);setStatus("");if(token)load(()=>live);return()=>{live=false}},[token]);
 async function create(){
  if(confirmIdentity&&!(await confirmIdentity())){setStatus("Verification not completed. Nothing was created.");return}
  setBusy(true);setStatus("Creating your Spider Wallet…");
  try{await api("/me/spider-wallet",token,{method:"POST"});await load();}
  catch(error){setStatus(String(error.message));}
  finally{setBusy(false);}
 }
 const address=wallet?.wallet_address,recovery=wallet?.recovery_url;
 const open=url=>Linking.openURL(url).catch(()=>setStatus("Could not open the page."));
 const action=(icon,label,onPress,disabled)=><Pressable accessibilityRole="button" disabled={disabled} onPress={onPress} style={[w.action,disabled&&w.off]}>
  <Icon name={icon} size={22} color={C.purple}/><Text style={w.actionText}>{label}</Text>
 </Pressable>;
 return <View style={w.wrap}>
  <View style={w.head}>
   <View style={w.avatar}><Icon name="spider" size={20} color="#fff"/></View>
   <View style={{flex:1}}><Text style={w.name}>Spider Wallet</Text><Text style={w.sub}>{address?short(address)+" · Solana":"Your automated trading wallet"}</Text></View>
   {!!address&&<Pressable accessibilityRole="button" accessibilityLabel="Refresh balance" onPress={()=>load()} style={w.refresh}><Icon name="refresh" size={20} color={C.muted}/></Pressable>}
  </View>
  <Text style={w.balance}>{data?money(data.portfolioValueUsd):"—"}</Text>
  <Text style={w.sub}>{data?Number(data.solBalance).toFixed(4)+" SOL"+(data.portfolioValueComplete?"":" · some assets have no price"):!token?"Sign in to see your wallet":address?"Reading the chain…":"No wallet yet"}</Text>
  {!!address&&<View style={w.actions}>
   {action("arrow-down","Receive",()=>setReceiving(v=>!v),!recovery)}
   {action("arrow-up","Send",()=>open(recovery),!recovery)}
   {action("swap-horizontal","Auto",()=>go("auto"))}
   {action("shield-key-outline","Recovery",()=>open(recovery),!recovery)}
  </View>}
  {!token&&<Pressable style={w.primary} onPress={()=>go("account")}><Text style={w.primaryText}>Sign in</Text></Pressable>}
  {!!token&&wallet?.can_create&&<Pressable disabled={busy} style={[w.primary,busy&&w.off]} onPress={paid?create:()=>go("account")}><Text style={w.primaryText}>{paid?"Create Spider Wallet":"Premium needed · see plans"}</Text></Pressable>}
  {!!token&&wallet&&!address&&!wallet.can_create&&<Text style={w.note}>Spider Wallet creation is not switched on for this server.</Text>}
  {!!wallet?.notice&&<Text style={w.warn}>{wallet.notice}</Text>}
  {receiving&&!!recovery&&<View style={w.panel}>
   <Text style={w.sub}>Send only Solana assets to this address.</Text>
   <Text selectable style={w.address}>{address}</Text>
   <Pressable style={w.primary} onPress={()=>Share.share({message:address})}><Text style={w.primaryText}>Share address</Text></Pressable>
  </View>}
  {!!status&&<Text style={w.note}>{status}</Text>}
  {!!data&&<>
   <Text style={w.section}>Tokens</Text>
   {(data.tokenHoldings||[]).slice(0,10).map(item=><View key={item.mint} style={w.row}>
    {item.logo?<Image source={{uri:item.logo}} style={w.logo}/>:<View style={[w.logo,w.blank]}><Text style={w.name}>{String(item.symbol||"?").slice(0,1)}</Text></View>}
    <View style={{flex:1}}><Text style={w.name}>{item.symbol||short(item.mint)}</Text><Text style={w.sub}>{Number(item.amount).toLocaleString()}</Text></View>
    <View style={{alignItems:"flex-end"}}><Text style={w.name}>{money(item.estimatedValueUsd)}</Text><Text style={[w.sub,item.change24h!=null&&{color:item.change24h<0?C.red:C.green}]}>{pct(item.change24h)}</Text></View>
   </View>)}
   {!data.tokenHoldings?.length&&<Text style={w.note}>No tokens in this wallet.</Text>}
   <Text style={w.section}>Recent activity</Text>
   {(data.recentTransactions||[]).slice(0,5).map(item=><Pressable key={item.signature} style={w.row} onPress={()=>open("https://solscan.io/tx/"+item.signature)}>
    <Icon name={item.success?"check-circle-outline":"close-circle-outline"} size={22} color={item.success?C.green:C.red}/>
    <View style={{flex:1}}><Text style={w.name}>{short(item.signature)}</Text><Text style={w.sub}>{item.blockTime?new Date(item.blockTime*1000).toLocaleString():"Time unknown"}</Text></View>
    <Icon name="open-in-new" size={16} color={C.dim}/>
   </Pressable>)}
   {!data.recentTransactions?.length&&<Text style={w.note}>No transactions yet.</Text>}
  </>}
 </View>;
}

const w=StyleSheet.create({
 wrap:{marginBottom:18},
 head:{flexDirection:"row",alignItems:"center",gap:10},
 avatar:{width:36,height:36,borderRadius:18,backgroundColor:"#7c3aed",alignItems:"center",justifyContent:"center"},
 refresh:{padding:8},
 name:{color:C.text,fontSize:14,fontWeight:"700"},
 sub:{color:C.muted,fontSize:12,marginTop:2},
 balance:{color:C.text,fontSize:42,fontWeight:"700",textAlign:"center",marginTop:18,letterSpacing:-1},
 actions:{flexDirection:"row",gap:8,marginTop:18},
 action:{flex:1,alignItems:"center",gap:6,paddingVertical:14,borderRadius:18,backgroundColor:C.surface},
 actionText:{color:C.text,fontSize:11,fontWeight:"600"},
 off:{opacity:.4},
 primary:{marginTop:14,paddingVertical:14,borderRadius:28,backgroundColor:C.purple,alignItems:"center"},
 primaryText:{color:"#140b33",fontSize:14,fontWeight:"700"},
 panel:{marginTop:12,padding:16,borderRadius:18,backgroundColor:C.surface},
 address:{color:C.text,fontSize:13,marginTop:8},
 note:{color:C.dim,fontSize:12,marginTop:10},
 warn:{color:C.amber,fontSize:12,marginTop:12},
 section:{color:C.text,fontSize:16,fontWeight:"700",marginTop:22,marginBottom:4},
 row:{flexDirection:"row",alignItems:"center",gap:12,padding:13,marginTop:8,borderRadius:18,backgroundColor:C.surface},
 logo:{width:38,height:38,borderRadius:19},
 blank:{backgroundColor:C.raised,alignItems:"center",justifyContent:"center"}
});
