import React from "react";
import {View,Pressable,StyleSheet} from "react-native";
import {Text,TextInput} from "./Typography";
import {LinearGradient} from "expo-linear-gradient";
import {C,G} from "./theme";

export const Card=({children,style})=><View style={[u.card,style]}><LinearGradient pointerEvents="none" colors={G.glass} start={{x:0,y:0}} end={{x:1,y:1}} style={u.fill}/>{children}</View>;
export const Title=({children,note})=><View style={u.titleRow}><Text style={u.title}>{children}</Text>{!!note&&<Text style={u.note}>{note}</Text>}</View>;
export const Hint=({children,style})=><Text style={[u.hint,style]}>{children}</Text>;
export const Stat=({label,value,color})=><View style={u.stat}><Text numberOfLines={1} adjustsFontSizeToFit style={[u.statValue,color&&{color}]}>{value}</Text><Text style={u.statLabel}>{label}</Text></View>;
export const Stats=({children})=><View style={u.stats}>{children}</View>;
export const Field=({label,...props})=><View style={{marginTop:10}}><Text style={u.label}>{label}</Text><TextInput placeholderTextColor={C.dim} autoCapitalize="none" autoCorrect={false} {...props} style={u.input}/></View>;
export const Button=({label,onPress,disabled,ghost})=><Pressable accessibilityRole="button" disabled={disabled} onPress={onPress} style={({pressed})=>[u.button,ghost?u.ghost:u.glow,pressed&&{transform:[{scale:.98}]},disabled&&{opacity:.45}]}>{!ghost&&<LinearGradient pointerEvents="none" colors={G.button} start={{x:0,y:0}} end={{x:1,y:1}} style={u.fill}/>}<Text style={[u.buttonText,ghost&&{color:C.blue}]}>{label}</Text></Pressable>;
export const Row=({title,sub,right,rightColor,onPress})=><Pressable disabled={!onPress} onPress={onPress} style={u.row}><View style={{flex:1,minWidth:0}}><Text numberOfLines={1} style={u.rowTitle}>{title}</Text>{!!sub&&<Text style={u.hint}>{sub}</Text>}</View>{!!right&&<Text style={[u.rowRight,rightColor&&{color:rightColor}]}>{right}</Text>}</Pressable>;

const u=StyleSheet.create({
 card:{backgroundColor:C.surface,borderColor:G.edge,borderWidth:1,borderRadius:22,padding:16,marginBottom:14,overflow:"hidden"},
 fill:{position:"absolute",top:0,left:0,right:0,bottom:0},
 glow:{shadowColor:"#9d5cff",shadowOpacity:.55,shadowRadius:14,shadowOffset:{width:0,height:4},elevation:7},
 titleRow:{flexDirection:"row",justifyContent:"space-between",alignItems:"center",marginBottom:8,gap:8},
 title:{color:C.text,fontSize:17,fontWeight:"700"},
 note:{color:C.cyan,fontSize:11,fontWeight:"600"},
 hint:{color:C.muted,fontSize:12,lineHeight:18,marginTop:2},
 stats:{flexDirection:"row",gap:8,marginTop:10},
 stat:{flex:1,minWidth:0,backgroundColor:C.raised,borderRadius:14,padding:12},
 statValue:{color:C.text,fontSize:18,fontWeight:"700"},
 statLabel:{color:C.dim,fontSize:10,marginTop:3},
 label:{color:C.muted,fontSize:11,marginBottom:5},
 input:{color:C.text,backgroundColor:C.bg,borderColor:C.line,borderWidth:1,borderRadius:13,padding:12,fontSize:14},
 button:{backgroundColor:"#7c3aed",borderRadius:15,paddingVertical:14,alignItems:"center",marginTop:12,overflow:"hidden"},
 ghost:{backgroundColor:"transparent",borderWidth:1,borderColor:G.edge},
 buttonText:{color:C.ink,fontWeight:"700",fontSize:13},
 row:{flexDirection:"row",alignItems:"center",gap:10,paddingVertical:11,borderBottomWidth:1,borderBottomColor:C.line},
 rowTitle:{color:C.text,fontSize:14,fontWeight:"600"},
 rowRight:{color:C.blue,fontSize:13,fontWeight:"700"}
});
