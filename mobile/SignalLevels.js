import React from "react";
import {View,StyleSheet} from "react-native";
import {Text} from "./Typography";
import {C} from "./theme";

const price=v=>"$"+Number(v).toPrecision(5);
const Line=({label,value,color})=><View style={l.row}><Text style={l.label}>{label}</Text><Text style={[l.value,color&&{color}]}>{value}</Text></View>;

// Levels are computed by the server from real candles; nothing is derived here.
export default function SignalLevels({signal}){
 const levels=signal?.levels;
 if(!signal?.reason&&!levels)return null;
 return <View style={l.box}>
  {!!signal.reason&&<Text style={l.note}>{signal.reason}</Text>}
  {!!levels&&<>
   <Line label="Entry range" value={price(levels.entryLow)+" – "+price(levels.entryHigh)}/>
   <Line label="Stop-loss" value={price(levels.stopLoss)+" (−"+levels.riskPercent+"%)"} color={C.red}/>
   {(levels.takeProfits||[]).map((target,i)=><Line key={i} label={"Take-profit "+(i+1)} value={price(target.price)+" · "+target.riskReward+"R"} color={C.green}/>)}
   <Text style={l.note}>{levels.basis}</Text>
  </>}
 </View>;
}
const l=StyleSheet.create({
 box:{marginTop:8,padding:12,borderRadius:14,backgroundColor:C.raised},
 row:{flexDirection:"row",justifyContent:"space-between",gap:10,paddingVertical:3},
 label:{color:C.muted,fontSize:12},
 value:{color:C.text,fontSize:12,fontWeight:"700",flexShrink:1,textAlign:"right"},
 note:{color:C.dim,fontSize:11,marginVertical:3}
});
