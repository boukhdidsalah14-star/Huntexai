import React,{useEffect,useState} from "react";
import {View,Switch,StyleSheet} from "react-native";
import {Text} from "./Typography";
import {CATEGORIES,loadPrefs,savePrefs} from "./notificationPrefs";

export default function NotificationSettings({onChange}){
 const [prefs,setPrefs]=useState(null),[status,setStatus]=useState("");
 useEffect(()=>{loadPrefs().then(setPrefs);},[]);
 async function toggle(name,value){
  const next={...prefs,[name]:value};
  setPrefs(next);
  try{await savePrefs(next);await onChange(name,value);setStatus("");}
  catch(error){setStatus("Could not save this setting.");}
 }
 if(!prefs)return null;
 return <View style={styles.box}>
  <Text style={styles.heading}>NOTIFICATION TYPES</Text>
  {CATEGORIES.map(([name,label])=><View key={name} style={styles.row}>
   <Text style={styles.label}>{label}</Text>
   <Switch value={prefs[name]} onValueChange={value=>toggle(name,value)} trackColor={{false:"#2c2739",true:"#9d5cff"}} thumbColor="#e9e4ff"/>
  </View>)}
  {!!status&&<Text style={styles.status}>{status}</Text>}
 </View>;
}

const styles=StyleSheet.create({
 box:{marginTop:12,padding:12,borderRadius:13,borderWidth:1,borderColor:"#2c2739",backgroundColor:"#17141f"},
 heading:{color:"#7dd3fc",fontSize:11,fontWeight:"900",marginBottom:4},
 row:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",gap:10,paddingVertical:4},
 label:{color:"#e9e4ff",fontSize:12,flex:1},
 status:{color:"#ffd18a",fontSize:11,marginTop:6}
});
