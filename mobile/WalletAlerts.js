import React,{useEffect,useState} from "react";
import {View,Pressable,StyleSheet} from "react-native";
import {Text} from "./Typography";

export default function WalletAlerts({api,authToken,address}){
 const [list,setList]=useState([]),[status,setStatus]=useState("");
 async function call(path,method="GET",body){
  try{
   const response=await fetch(api+path,{method,headers:{Authorization:"Bearer "+authToken,Accept:"application/json","Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});
   const data=await response.json();
   if(!response.ok)throw new Error(typeof data.detail==="string"?data.detail:"Request failed");
   setList(data.addresses||[]);setStatus("");
  }catch(error){setStatus(String(error.message));}
 }
 useEffect(()=>{setList([]);if(authToken)call("/me/wallet-alerts");},[authToken]);
 if(!authToken)return null;
 const target=(address||"").trim();
 return <View style={styles.box}>
  <Text style={styles.heading}>WALLET ACTIVITY ALERTS</Text>
  <Text style={styles.hint}>Get a notification when a followed Solana wallet makes a new transaction.</Text>
  <Pressable disabled={!target} style={[styles.button,!target&&{opacity:0.5}]} onPress={()=>call("/me/wallet-alerts","POST",{address:target})}>
   <Text style={styles.buttonText}>FOLLOW THE ADDRESS ABOVE</Text>
  </Pressable>
  {list.map(item=><View key={item} style={styles.row}>
   <Text style={styles.address}>{item.slice(0,6)+"…"+item.slice(-6)}</Text>
   <Pressable onPress={()=>call("/me/wallet-alerts/"+encodeURIComponent(item),"DELETE")}><Text style={styles.remove}>Remove</Text></Pressable>
  </View>)}
  {!!status&&<Text style={styles.status}>{status}</Text>}
 </View>;
}

const styles=StyleSheet.create({
 box:{marginTop:12,padding:12,borderRadius:13,borderWidth:1,borderColor:"#2c2739",backgroundColor:"#17141f"},
 heading:{color:"#7dd3fc",fontSize:11,fontWeight:"900"},
 hint:{color:"#968dbd",fontSize:11,marginVertical:6},
 button:{padding:11,borderRadius:9,backgroundColor:"#9d5cff",alignItems:"center"},
 buttonText:{color:"#17141f",fontSize:11,fontWeight:"900"},
 row:{flexDirection:"row",justifyContent:"space-between",paddingVertical:8},
 address:{color:"#e9e4ff",fontSize:12},
 remove:{color:"#ff7b91",fontSize:12},
 status:{color:"#ffd18a",fontSize:11,marginTop:6}
});
