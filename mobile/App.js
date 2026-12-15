import React,{useState,useEffect,useRef} from "react";
import {SafeAreaView,ScrollView,View,Text,Pressable,TextInput,Linking,StyleSheet,Animated,Easing} from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
const standard=["AI Spider Search Engine","Meme Coin Discovery","Wallet Analysis","Token Research","Market Intelligence","Portfolio Tools"];
const premium=["Trading Signals","Automatic Trading","Advanced Trading","Premium Analytics"];
const nodes=[{x:12,y:22},{x:44,y:8},{x:78,y:20},{x:25,y:62},{x:62,y:54},{x:88,y:75},{x:48,y:88}];
function SpiderRadar(){
 const p=useRef(new Animated.Value(0)).current;
 useEffect(()=>{const loop=Animated.loop(Animated.sequence([Animated.timing(p,{toValue:1,duration:4600,easing:Easing.linear,useNativeDriver:false}),Animated.timing(p,{toValue:0,duration:1,useNativeDriver:false})]));loop.start();return()=>loop.stop()},[p]);
 const x=p.interpolate({inputRange:[0,.17,.34,.51,.68,.85,1],outputRange:["12%","44%","78%","25%","62%","88%","48%"]});
 const y=p.interpolate({inputRange:[0,.17,.34,.51,.68,.85,1],outputRange:["22%","8%","20%","62%","54%","75%","88%"]});
 return <View style={s.radar}>
 {[[0,1],[1,2],[0,3],[3,4],[4,2],[4,5],[4,6],[3,6],[2,5]].map((e,i)=>{const a=nodes[e[0]],b=nodes[e[1]];return <View key={i} style={[s.edge,{left:a.x+"%",top:a.y+"%",width:Math.hypot(b.x-a.x,b.y-a.y)+"%",transform:[{rotate:Math.atan2(b.y-a.y,b.x-a.x)+"rad"}]}]}/>})}
 {nodes.map((n,i)=><View key={i} style={[s.node,{left:n.x+"%",top:n.y+"%"}]}/>)}
 <Animated.View style={[s.spider,{left:x,top:y}]}><Text style={{fontSize:23}}>🕷️</Text></Animated.View>
 <Text style={s.scan}>LIVE RADAR · SEARCH PATH ANIMATED</Text>
 </View>
}
function AppContent(){
 const [xQuery,setXQuery]=useState('$SOL meme coin');
 const [paid,setPaid]=useState(false),[trial,setTrial]=useState(true),[daysLeft,setDaysLeft]=useState(10);
 useEffect(()=>{let alive=true;(async()=>{try{let raw=await AsyncStorage.getItem("huntx_trial_started_at");let start=raw?Number(raw):Date.now();if(!raw)await AsyncStorage.setItem("huntx_trial_started_at",String(start));const remaining=Math.max(0,10-Math.floor((Date.now()-start)/86400000));if(alive){setDaysLeft(remaining);setTrial(remaining>0)}}catch(e){if(alive){setDaysLeft(10);setTrial(true)}}})();return()=>{alive=false}},[]);
 const allowed=paid||trial;
 return <SafeAreaView style={s.root}><ScrollView contentContainerStyle={s.pad}>
 <Text style={s.logo}>HUNTX <Text style={{color:"#50e8ff"}}>AI</Text></Text><Text style={s.sub}>SOLANA INTELLIGENCE · MOBILE</Text>
 <View style={s.hero}><Text style={s.h1}>Your on-chain radar.</Text><Text style={s.muted}>A spider-like AI search visual traverses the network while you discover and investigate assets.</Text><SpiderRadar/></View>
 <View style={s.hero}><Text style={s.h2}>X / Twitter Meme-Coin Scout</Text><Text style={s.muted}>Search live public X posts for a ticker, token name, or launch phrase. Results open on X for review; automatic post ingestion and sentiment scoring require a secured X API connection.</Text><TextInput value={xQuery} onChangeText={setXQuery} placeholder="$BONK launch, Solana meme coin" placeholderTextColor="#68839a" style={s.input}/><Pressable style={s.button} onPress={()=>{const q=encodeURIComponent(xQuery.trim()+" (meme coin OR token)");if(xQuery.trim())Linking.openURL("https://x.com/search?q="+q+"&src=typed_query&f=live")}}><Text style={s.btnText}>Search public posts on X</Text></Pressable></View>\n <Text style={s.section}>STANDARD ACCESS {trial&&!paid?"· "+daysLeft+" DAYS LEFT":""}</Text>
 {standard.map((x,i)=><View style={s.row} key={x}><Text style={s.check}>◈</Text><Text style={s.feature}>{x}</Text><Text style={s.status}>{allowed?"AVAILABLE":"LOCKED"}</Text></View>)}
 {!allowed&&<View style={s.lock}><Text style={s.h2}>Trial ended</Text><Text style={s.muted}>Subscribe to restore standard access and unlock premium trading tools.</Text></View>}
 <Text style={s.section}>TRADING PREMIUM</Text>
 {premium.map(x=><View style={s.row} key={x}><Text style={s.check}>✦</Text><Text style={s.feature}>{x}</Text><Text style={s.status}>{paid?"ACTIVE":"PAID"}</Text></View>)}
 <Pressable style={s.button} onPress={()=>setPaid(!paid)}><Text style={s.btnText}>{paid?"Preview free tier":"Preview paid entitlement"}</Text></Pressable>
 
 <Text style={s.foot}>Trial start is stored locally for this prototype; production enforcement must use authenticated server entitlements. Paid preview toggle is for demonstration only. Billing, verified signal generation and secure live execution are not integrated. No live orders are sent.</Text>
 </ScrollView></SafeAreaView>
}

class StartupErrorBoundary extends React.Component {
  constructor(props){super(props);this.state={error:null};}
  static getDerivedStateFromError(error){return {error};}
  componentDidCatch(error,info){console.error("HUNTX startup render error:",error,info?.componentStack);}
  render(){
    if(this.state.error){
      return <SafeAreaView style={s.root}>
        <View style={{flex:1,justifyContent:"center",padding:24}}>
          <Text style={s.logo}>HUNTX <Text style={{color:"#50e8ff"}}>AI</Text></Text>
          <Text style={[s.h2,{marginTop:24}]}>Startup error caught</Text>
          <Text style={[s.muted,{marginTop:10}]}>The app opened, but a screen failed to load. This diagnostic screen keeps the app open so the error can be identified.</Text>
          <Text selectable style={{color:"#ffb5b5",marginTop:18,fontSize:12}}>{String(this.state.error?.message||this.state.error)}</Text>
        </View>
      </SafeAreaView>;
    }
    return this.props.children;
  }
}
export default function App(){
  return <StartupErrorBoundary><AppContent/></StartupErrorBoundary>;
}

const s=StyleSheet.create({root:{flex:1,backgroundColor:"#050914"},pad:{padding:20,paddingBottom:40},logo:{fontSize:31,fontWeight:"900",color:"#f4fbff",letterSpacing:2},sub:{color:"#7891a9",fontSize:10,letterSpacing:2,marginBottom:20},hero:{backgroundColor:"#0b1627",borderColor:"#18364c",borderWidth:1,borderRadius:20,padding:18,marginBottom:22},h1:{fontSize:25,fontWeight:"800",color:"#fff",marginBottom:8},muted:{color:"#9bb0c4",lineHeight:20},radar:{height:225,backgroundColor:"#06101d",borderRadius:14,marginTop:18,overflow:"hidden",position:"relative"},edge:{position:"absolute",height:1,backgroundColor:"#17485b"},node:{position:"absolute",width:7,height:7,borderRadius:5,backgroundColor:"#37d9f2",marginLeft:-3,marginTop:-3,shadowColor:"#37d9f2",shadowOpacity:.8,shadowRadius:7},spider:{position:"absolute",marginLeft:-13,marginTop:-13},scan:{position:"absolute",bottom:9,left:0,right:0,textAlign:"center",color:"#4ee7f6",fontSize:9,letterSpacing:1.3},section:{color:"#53e6f3",fontWeight:"800",letterSpacing:1.5,marginTop:18,marginBottom:10},row:{flexDirection:"row",alignItems:"center",paddingVertical:14,borderBottomColor:"#152333",borderBottomWidth:1},check:{color:"#5ae6f4",fontSize:18,width:28},input:{color:"#e8f1fa",borderColor:"#234156",borderWidth:1,borderRadius:10,padding:12,marginTop:12,marginBottom:10},feature:{color:"#e8f1fa",fontWeight:"600",flex:1},status:{color:"#6c91a9",fontSize:9,fontWeight:"800"},lock:{padding:16,backgroundColor:"#21141a",borderRadius:14,marginTop:12},h2:{color:"#fff",fontSize:19,fontWeight:"bold",marginBottom:5},button:{backgroundColor:"#31d9ee",padding:16,borderRadius:12,alignItems:"center",marginTop:24},secondary:{backgroundColor:"#152337",padding:14,borderRadius:12,alignItems:"center",marginTop:10},btnText:{color:"#06101b",fontWeight:"900"},secondaryText:{color:"#d2e5f1",fontWeight:"700"},foot:{color:"#637b91",fontSize:11,lineHeight:17,marginTop:20}})
