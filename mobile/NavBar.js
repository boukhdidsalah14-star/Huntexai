import React,{useEffect,useRef,useState} from "react";
import {View,Pressable,Animated,Easing,AccessibilityInfo,StyleSheet,Platform} from "react-native";
import {LinearGradient} from "expo-linear-gradient";
import {MaterialCommunityIcons as Icon} from "@expo/vector-icons";
import {Text} from "./Typography";
import {C,G} from "./theme";

const ITEMS=[["home","Home","home-variant-outline"],["market","Market","chart-line"],["spider","Spider","spider"],["auto","Trade","swap-horizontal-bold"],["more","More","dots-grid"]];
const MAIN=["home","market","spider","auto"];

// The Spider button: a turning halo, two radar pulses and a breathing spider. It does not touch the crawler.
function SpiderButton({active,onPress}){
 const spin=useRef(new Animated.Value(0)).current,pulse=useRef(new Animated.Value(0)).current,breathe=useRef(new Animated.Value(0)).current,press=useRef(new Animated.Value(1)).current;
 const [still,setStill]=useState(false);
 useEffect(()=>{AccessibilityInfo.isReduceMotionEnabled().then(setStill).catch(()=>{});const sub=AccessibilityInfo.addEventListener("reduceMotionChanged",setStill);return()=>sub.remove()},[]);
 useEffect(()=>{
  if(still)return;
  const run=(value,duration,easing)=>Animated.loop(Animated.timing(value,{toValue:1,duration,easing,useNativeDriver:true}));
  const loops=[run(spin,active?2600:6000,Easing.linear),run(pulse,2200,Easing.out(Easing.quad)),run(breathe,2800,Easing.linear)];
  loops.forEach(l=>l.start());
  return()=>{loops.forEach(l=>l.stop());spin.setValue(0);pulse.setValue(0);breathe.setValue(0)};
 },[still,active]);
 const rotate=spin.interpolate({inputRange:[0,1],outputRange:["0deg","360deg"]});
 const ring=offset=>{const v=Animated.modulo(Animated.add(pulse,offset),1);return {opacity:still?0:v.interpolate({inputRange:[0,1],outputRange:[.7,0]}),transform:[{scale:v.interpolate({inputRange:[0,1],outputRange:[1,1.65]})}]}};
 const scale=breathe.interpolate({inputRange:[0,.5,1],outputRange:[1,1.12,1]});
 const bounce=to=>Animated.spring(press,{toValue:to,friction:4,useNativeDriver:true}).start();
 return <Pressable testID="nav-spider" accessibilityRole="tab" accessibilityLabel="Spider" accessibilityState={{selected:active}} onPress={onPress} onPressIn={()=>bounce(.9)} onPressOut={()=>bounce(1)} style={n.spiderSlot}>
  <Animated.View style={[n.orbit,{transform:[{scale:press}]}]}>
   <Animated.View pointerEvents="none" style={[n.pulse,ring(0)]}/>
   <Animated.View pointerEvents="none" style={[n.pulse,{borderColor:C.cyan},ring(.5)]}/>
   <Animated.View pointerEvents="none" style={[n.halo,{transform:[{rotate}]}]}><LinearGradient colors={["#38bdf8","#9d5cff","#160a35","#c026d3","#38bdf8"]} start={{x:0,y:0}} end={{x:1,y:1}} style={n.fill}/></Animated.View>
   <View style={n.core}><LinearGradient pointerEvents="none" colors={active?["#7c3aed","#1d4ed8"]:["#2a1262","#0a0618"]} style={n.fill}/><Animated.View style={{transform:[{scale}]}}><Icon name="spider" size={34} color="#fff"/></Animated.View></View>
  </Animated.View>
  <Text style={[n.label,active&&{color:C.blue}]}>Spider</Text>
 </Pressable>;
}

export default function NavBar({active,onSelect}){
 return <View style={n.bar}>{ITEMS.map(([key,label,icon])=>{
  if(key==="spider")return <SpiderButton key={key} active={active==="spider"} onPress={()=>onSelect(key)}/>;
  const on=active===key||(key==="more"&&!MAIN.includes(active));
  return <Pressable key={key} testID={"nav-"+key} accessibilityRole="tab" accessibilityState={{selected:on}} onPress={()=>onSelect(key)} style={n.item}>
   <View style={[n.iconPill,on&&n.iconPillOn]}>{on&&<LinearGradient pointerEvents="none" colors={G.button} start={{x:0,y:0}} end={{x:1,y:1}} style={n.fill}/>}<Icon name={icon} size={21} color={on?"#fff":C.dim}/></View>
   <Text style={[n.label,on&&{color:C.text}]}>{label}</Text>
  </Pressable>})}
 </View>;
}
const n=StyleSheet.create({fill:{position:"absolute",top:0,left:0,right:0,bottom:0},
 bar:{flexDirection:"row",alignItems:"flex-end",marginHorizontal:10,marginBottom:Platform.OS==="ios"?6:10,paddingHorizontal:6,paddingTop:8,paddingBottom:8,borderRadius:28,backgroundColor:"rgba(16,10,36,0.97)",borderWidth:1,borderColor:G.edge},
 item:{flex:1,alignItems:"center",gap:4,minHeight:50,justifyContent:"flex-end"},
 iconPill:{width:46,height:30,borderRadius:15,alignItems:"center",justifyContent:"center",overflow:"hidden"},
 iconPillOn:{shadowColor:"#9d5cff",shadowOpacity:.8,shadowRadius:10,shadowOffset:{width:0,height:0},elevation:5},
 label:{color:C.dim,fontSize:10,fontWeight:"600"},
 spiderSlot:{flex:1.15,alignItems:"center",gap:4},
 orbit:{width:66,height:66,marginTop:-28,alignItems:"center",justifyContent:"center"},
 pulse:{position:"absolute",width:64,height:64,borderRadius:32,borderWidth:2,borderColor:C.purple},
 halo:{position:"absolute",width:66,height:66,borderRadius:33,overflow:"hidden"},
 core:{width:58,height:58,borderRadius:29,overflow:"hidden",alignItems:"center",justifyContent:"center",backgroundColor:"#140b33"}
});
