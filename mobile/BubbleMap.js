// Floating market bubble map: circle-packed by real 24h volume, each bubble drifting gently.
import React,{useEffect,useMemo,useRef,useState} from "react";
import {Animated,Easing,Pressable,View} from "react-native";

const GAP=5,DRIFT=4;

// Largest bubble in the middle, the rest placed on a widening spiral at the first free spot.
export function packBubbles(sizes,width){
 const placed=[];
 const order=sizes.map((size,index)=>({size,index})).sort((a,b)=>b.size-a.size);
 for(const item of order){
  const r=item.size/2;let spot=null;
  for(let step=0;step<4000&&!spot;step++){
   const angle=step*0.29,radius=step*0.32;
   const x=width/2+Math.cos(angle)*radius*1.9,y=Math.sin(angle)*radius;
   if(x-r<DRIFT||x+r>width-DRIFT)continue;
   if(placed.every(p=>Math.hypot(p.x-x,p.y-y)>=p.r+r+GAP))spot={x,y};
  }
  if(!spot)spot={x:width/2,y:placed.reduce((m,p)=>Math.max(m,p.y+p.r),0)+r+GAP};
  placed.push({...spot,r,index:item.index});
 }
 const top=Math.min(...placed.map(p=>p.y-p.r)),bottom=Math.max(...placed.map(p=>p.y+p.r));
 const out=[];
 for(const p of placed)out[p.index]={left:p.x-p.r,top:p.y-top-p.r+DRIFT,size:p.r*2};
 return {spots:out,height:placed.length?bottom-top+DRIFT*2:0};
}

function Floating({index,children,style}){
 const t=useRef(new Animated.Value(0)).current;
 useEffect(()=>{
  const duration=2200+(index*370)%1600;
  const loop=Animated.loop(Animated.sequence([
   Animated.timing(t,{toValue:1,duration,easing:Easing.inOut(Easing.sin),useNativeDriver:true}),
   Animated.timing(t,{toValue:0,duration,easing:Easing.inOut(Easing.sin),useNativeDriver:true})]));
  loop.start();return()=>loop.stop();
 },[t,index]);
 const dir=index%2?1:-1;
 return <Animated.View style={[style,{transform:[
  {translateY:t.interpolate({inputRange:[0,1],outputRange:[-DRIFT*dir,DRIFT*dir]})},
  {translateX:t.interpolate({inputRange:[0,1],outputRange:[index%3-1,1-index%3]})}]}]}>{children}</Animated.View>;
}

export default function BubbleMap({items,onPress}){
 const [width,setWidth]=useState(0);
 const key=items.map(i=>i.key+":"+i.weight).join("|")+"@"+width;
 const layout=useMemo(()=>{
  if(!width||!items.length)return null;
  const peak=Math.max(...items.map(i=>i.weight),1);
  const max=Math.min(112,width*0.33),min=Math.min(58,max);
  return packBubbles(items.map(i=>Math.round(min+(max-min)*Math.sqrt(Math.max(0,i.weight)/peak))),width);
 },[key]);
 return <View onLayout={e=>setWidth(Math.floor(e.nativeEvent.layout.width))} style={{width:"100%",minHeight:items.length?120:0,height:layout?layout.height:undefined}}>
  {layout&&items.map((item,i)=>{const spot=layout.spots[i];return <Floating key={item.key} index={i} style={{position:"absolute",left:spot.left,top:spot.top,width:spot.size,height:spot.size}}>
   <Pressable accessibilityRole="button" accessibilityLabel={item.label} onPress={()=>onPress(item)} style={{width:spot.size,height:spot.size,borderRadius:spot.size/2,borderWidth:item.selected?3:1.5,borderColor:item.selected?"#ffffff":item.tone,backgroundColor:"#17141f",alignItems:"center",justifyContent:"center",padding:4,overflow:"hidden",shadowColor:item.tone,shadowOpacity:.75,shadowRadius:12,elevation:6}}>
    <View pointerEvents="none" style={{position:"absolute",width:spot.size,height:spot.size,borderRadius:spot.size/2,backgroundColor:item.tone,opacity:.13}}/>
    <View pointerEvents="none" style={{position:"absolute",top:spot.size*.08,left:spot.size*.2,width:spot.size*.34,height:spot.size*.14,borderRadius:spot.size,backgroundColor:"#ffffff",opacity:.12}}/>
    {item.content}
   </Pressable>
  </Floating>})}
 </View>;
}
