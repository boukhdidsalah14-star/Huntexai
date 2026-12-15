import React,{useState} from "react";
import {SafeAreaView,ScrollView,View,Text,Pressable,StyleSheet} from "react-native";
const standard=["AI Spider Search Engine","Meme Coin Discovery","Wallet Analysis","Token Research","Market Intelligence","Portfolio Tools"];
const premium=["Trading Signals","Automatic Trading","Advanced Trading","Premium Analytics"];
export default function App(){
 const [paid,setPaid]=useState(false),[trial,setTrial]=useState(true);
 const allowed=paid||trial;
 return <SafeAreaView style={s.root}><ScrollView contentContainerStyle={s.pad}>
 <Text style={s.logo}>HUNTX <Text style={{color:"#50e8ff"}}>AI</Text></Text>
 <Text style={s.sub}>SOLANA INTELLIGENCE • PRO</Text>
 <View style={s.hero}><Text style={s.h1}>Your on-chain radar.</Text><Text style={s.muted}>Spider-powered discovery and research, in one mobile workspace.</Text>
 <View style={s.spider}><Text style={{fontSize:42}}>🕷️</Text><Text style={s.cyan}>SCANNING SOLANA NETWORK</Text></View></View>
 <Text style={s.section}>STANDARD FEATURES {trial&&!paid?"· 10-DAY TRIAL":""}</Text>
 {standard.map((x)=><View style={s.row} key={x}><Text style={s.check}>◈</Text><Text style={s.feature}>{x}</Text><Text style={s.status}>{allowed?"AVAILABLE":"LOCKED"}</Text></View>)}
 {!allowed&&<View style={s.lock}><Text style={s.h2}>Trial ended</Text><Text style={s.muted}>Subscribe to restore standard access and unlock the premium trading suite.</Text></View>}
 <Text style={s.section}>TRADING PREMIUM</Text>
 {premium.map(x=><View style={s.row} key={x}><Text style={s.check}>✦</Text><Text style={s.feature}>{x}</Text><Text style={s.status}>{paid?"ACTIVE":"PAID"}</Text></View>)}
 <Pressable style={s.button} onPress={()=>setPaid(!paid)}><Text style={s.btnText}>{paid?"Preview free tier":"Preview paid entitlement"}</Text></Pressable>
 <Pressable style={s.secondary} onPress={()=>setTrial(!trial)}><Text style={s.btnText}>Toggle trial state (demo)</Text></Pressable>
 <Text style={s.foot}>Demo entitlement controls only. Billing, authentication, verified signals and live execution require secure production integrations.</Text>
 </ScrollView></SafeAreaView>
}
const s=StyleSheet.create({root:{flex:1,backgroundColor:"#050914"},pad:{padding:20,paddingBottom:40},logo:{fontSize:31,fontWeight:"900",color:"#f4fbff",letterSpacing:2},sub:{color:"#7891a9",fontSize:10,letterSpacing:2,marginBottom:20},hero:{backgroundColor:"#0b1627",borderColor:"#18364c",borderWidth:1,borderRadius:20,padding:18,marginBottom:22},h1:{fontSize:25,fontWeight:"800",color:"#fff",marginBottom:8},muted:{color:"#9bb0c4",lineHeight:20},spider:{alignItems:"center",padding:18,marginTop:8,backgroundColor:"#07111e",borderRadius:14},cyan:{color:"#4ee7f6",fontSize:10,letterSpacing:2,marginTop:8},section:{color:"#53e6f3",fontWeight:"800",letterSpacing:1.5,marginTop:18,marginBottom:10},row:{flexDirection:"row",alignItems:"center",paddingVertical:14,borderBottomColor:"#152333",borderBottomWidth:1},check:{color:"#5ae6f4",fontSize:18,width:28},feature:{color:"#e8f1fa",fontWeight:"600",flex:1},status:{color:"#6c91a9",fontSize:9,fontWeight:"800"},lock:{padding:16,backgroundColor:"#21141a",borderRadius:14,marginTop:12},h2:{color:"#fff",fontSize:19,fontWeight:"bold",marginBottom:5},button:{backgroundColor:"#31d9ee",padding:16,borderRadius:12,alignItems:"center",marginTop:24},secondary:{backgroundColor:"#152337",padding:14,borderRadius:12,alignItems:"center",marginTop:10},btnText:{color:"#06101b",fontWeight:"900"},foot:{color:"#637b91",fontSize:11,lineHeight:17,marginTop:20}})
