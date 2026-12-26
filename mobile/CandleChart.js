import {Text} from "./Typography";
import React,{useState} from "react";
import {View,Pressable} from "react-native";
import {candleIndex} from "./tradeMarkers";

const UP="#38f5a8",DOWN="#ff5c8a",PLOT=180,VOLUME=34;
const price=v=>"$"+Number(v).toPrecision(5);

// Candles drawn from the provider's OHLCV rows only. Tap one to read its values.
export default function CandleChart({candles,entryPrice,emptyText,count=48,markers=[]}){
 const [picked,setPicked]=useState(null);
 const rows=(candles||[]).slice(-count);
 const frame={marginTop:8,borderRadius:14,backgroundColor:"#0c0a12",borderWidth:1,borderColor:"#7a70a8",padding:8,overflow:"hidden"};
 if(!rows.length)return <View style={[frame,{height:120,alignItems:"center",justifyContent:"center"}]}><Text style={{color:"#7dd3fc",fontSize:11,fontWeight:"800",textAlign:"center"}}>{emptyText}</Text></View>;
 const entry=Number(entryPrice)>0?Number(entryPrice):null;
 const placed=markers.map(m=>({...m,index:candleIndex(rows,m.time)})).filter(m=>m.index>=0);
 const extra=[...(entry?[entry]:[]),...placed.map(m=>m.price)];
 const high=Math.max(...rows.map(c=>Number(c.high)),...extra);
 const low=Math.min(...rows.map(c=>Number(c.low)),...extra);
 const span=high-low||Math.max(Math.abs(high)*.01,1e-12);
 const y=v=>6+(1-(Number(v)-low)/span)*(PLOT-12);
 const maxVolume=Math.max(...rows.map(c=>Number(c.volume)||0),1);
 const shown=rows.find(c=>c.time===picked)||rows[rows.length-1];
 return <View style={frame}>
  <Text style={{color:"#d9ccff",fontSize:10,fontWeight:"700",marginBottom:6}}>O {price(shown.open)}  H {price(shown.high)}  L {price(shown.low)}  C {price(shown.close)}</Text>
  <View style={{flexDirection:"row"}}>
   <View style={{flex:1,minWidth:0}}>
    <View style={{height:PLOT}}>
     {[0,.5,1].map(f=><View key={f} style={{position:"absolute",left:0,right:0,top:6+f*(PLOT-12),height:1,backgroundColor:"#221e2e"}}/>)}
     <View style={{flexDirection:"row",height:PLOT}}>
      {rows.map((c,i)=>{const color=Number(c.close)>=Number(c.open)?UP:DOWN,top=Math.min(y(c.open),y(c.close));return <Pressable key={String(c.time||i)} onPress={()=>setPicked(c.time)} style={{flex:1,height:PLOT,backgroundColor:picked===c.time?"#2c2739":"transparent"}}>
       <View style={{position:"absolute",left:"45%",width:1,top:y(c.high),height:Math.max(1,y(c.low)-y(c.high)),backgroundColor:color}}/>
       <View style={{position:"absolute",left:"15%",width:"70%",top,height:Math.max(2,Math.abs(y(c.open)-y(c.close))),backgroundColor:color,borderRadius:1}}/>
      </Pressable>;})}
     </View>
     {placed.map((m,i)=><View key={i} pointerEvents="none" style={{position:"absolute",left:((m.index+.5)/rows.length*100)+"%",marginLeft:-8,top:y(m.price)-8,width:16,height:16,borderRadius:8,alignItems:"center",justifyContent:"center",backgroundColor:m.type==="ENTRY"?"#7dd3fc":"#ffcc66"}}><Text style={{color:"#0c0a12",fontSize:9,fontWeight:"900"}}>{m.type==="ENTRY"?"B":"S"}</Text></View>)}
     {entry&&<View pointerEvents="none" style={{position:"absolute",left:0,right:0,top:y(entry),height:1,backgroundColor:"#ffcc66"}}/>}
     {entry&&<View pointerEvents="none" style={{position:"absolute",left:0,top:y(entry)-8,paddingHorizontal:5,paddingVertical:2,borderRadius:4,backgroundColor:"#ffcc66"}}><Text style={{color:"#1a1206",fontSize:8,fontWeight:"900"}}>▲ ENTRY</Text></View>}
    </View>
    <View style={{flexDirection:"row",alignItems:"flex-end",height:VOLUME,marginTop:4}}>
     {rows.map((c,i)=><View key={String(c.time||i)} style={{flex:1,height:Math.max(1,(Number(c.volume)||0)/maxVolume*VOLUME),marginHorizontal:.5,opacity:.45,backgroundColor:Number(c.close)>=Number(c.open)?UP:DOWN}}/>)}
    </View>
   </View>
   <View style={{width:56,height:PLOT,justifyContent:"space-between",paddingLeft:5}}>
    {[high,low+span/2,low].map((v,i)=><Text key={i} numberOfLines={1} style={{color:"#968dbd",fontSize:8}}>{price(v)}</Text>)}
   </View>
  </View>
  {!!markers.length&&<Text style={{color:"#968dbd",fontSize:10,marginTop:6}}>B = buy, S = sell{placed.length<markers.length?" · "+(markers.length-placed.length)+" outside this chart; try a longer timeframe":""}</Text>}
 </View>;
}
