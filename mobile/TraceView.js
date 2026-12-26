// Connection tracing: transfers between wallets for a wallet, token mint or transaction signature.
import React,{useState} from "react";
import {View,Pressable,StyleSheet} from "react-native";
import {Text,TextInput} from "./Typography";

const short=v=>v==="SOL"?"SOL":String(v).slice(0,4)+"…"+String(v).slice(-4);

export default function TraceView({api,authToken,start}){
 const [query,setQuery]=useState(""),[data,setData]=useState(null),[status,setStatus]=useState(""),[busy,setBusy]=useState(false);
 async function trace(value){
  const target=String(value||query||start||"").trim();
  if(!target){setStatus("Enter a wallet, token mint or transaction signature.");return}
  if(!authToken){setStatus("Sign in to trace connections.");return}
  setQuery(target);setBusy(true);setData(null);setStatus("Reading recent transactions…");
  try{
   const response=await fetch(api+"/trace/"+encodeURIComponent(target),{headers:{Authorization:"Bearer "+authToken,Accept:"application/json"}});
   const json=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(typeof json.detail==="string"?json.detail:"Trace failed ("+response.status+")");
   setData(json);
   setStatus(json.type.toUpperCase()+" · "+json.transactionsChecked+" transactions read"+(json.unreadable?" · "+json.unreadable+" unreadable":""));
  }catch(error){setStatus(String(error.message));}
  finally{setBusy(false);}
 }
 const address=value=><Text style={t.address} onPress={()=>trace(value)}>{short(value)}</Text>;
 return <View>
  <Text style={t.title}>CONNECTION TRACER</Text>
  <Text style={t.muted}>See who sent what to whom. Tap an address to follow it.</Text>
  <TextInput value={query} onChangeText={setQuery} autoCapitalize="none" autoCorrect={false} placeholder="Wallet, token or signature" placeholderTextColor="#7a70a8" style={t.input}/>
  <Pressable disabled={busy} onPress={()=>trace()} style={[t.button,busy&&t.disabled]}><Text style={t.buttonText}>{busy?"TRACING…":"TRACE CONNECTIONS"}</Text></Pressable>
  <Text style={t.status}>{status}</Text>
  {(data?.links||[]).map(link=><View key={link.from+link.to+link.asset} style={t.row}>
   <Text style={t.line}>{address(link.from)} → {address(link.to)}</Text>
   <Text style={t.muted}>{Number(link.amount).toLocaleString()} {short(link.asset)} · {link.count} transfer(s)</Text>
  </View>)}
  {data&&!data.links.length&&<Text style={t.muted}>No transfers found in the transactions read.</Text>}
  {!!data&&<Text style={t.muted}>{data.notice}</Text>}
 </View>;
}

const t=StyleSheet.create({
 title:{color:"#d9ccff",fontWeight:"900",letterSpacing:1.6,fontSize:11},
 muted:{color:"#968dbd",fontSize:11,lineHeight:17,marginTop:4},
 input:{color:"#f6f3ff",backgroundColor:"#0c0a12",borderColor:"#2c2739",borderWidth:1,borderRadius:14,padding:13,marginTop:10,fontSize:13},
 button:{backgroundColor:"#9d5cff",padding:14,borderRadius:14,alignItems:"center",marginTop:10},
 buttonText:{color:"#17141f",fontWeight:"900",fontSize:11},
 disabled:{opacity:.5},
 status:{color:"#7dd3fc",fontSize:11,marginTop:8},
 row:{paddingVertical:10,borderBottomWidth:1,borderBottomColor:"#2c2739"},
 line:{color:"#f6f3ff",fontSize:12},
 address:{color:"#7dd3fc",fontWeight:"700"}
});
