// Icons from the Material Community font, which is built into the app (see the expo-font plugin in app.json),
// so nothing has to load at runtime.
import React from "react";
import {Platform,Text} from "react-native";
import glyphs from "@expo/vector-icons/build/vendor/react-native-vector-icons/glyphmaps/MaterialCommunityIcons.json";

const family=Platform.OS==="ios"?"Material Design Icons":"MaterialCommunityIcons";
export default function Icon({name,size=20,color}){
 return <Text allowFontScaling={false} accessible={false} style={{fontFamily:family,fontSize:size,lineHeight:Math.round(size*1.15),color}}>{String.fromCodePoint(glyphs[name]||glyphs["help-circle-outline"])}</Text>;
}
