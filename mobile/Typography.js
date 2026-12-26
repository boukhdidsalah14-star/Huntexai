// Space Grotesk (SIL OFL) for every label and input. The files are built into the app (expo-font plugin in
// app.json), so they are ready at start. Scripts the family does not cover (for example Arabic) use the system font.
import React,{forwardRef} from "react";
import {Text as RNText,TextInput as RNTextInput,StyleSheet,Platform} from "react-native";

function family(weight){
 const w=weight==="bold"?700:Number(weight)||400;
 const name=w>=700?"Bold":w>=600?"SemiBold":w>=500?"Medium":"Regular";
 // Android knows a built-in font by its file name, iOS by the name inside the file.
 if(Platform.OS==="ios")return "SpaceGrotesk-"+name;
 return "SpaceGrotesk_"+({Bold:700,SemiBold:600,Medium:500,Regular:400}[name])+name;
}
function typed(style){
 const flat=StyleSheet.flatten(style)||{};
 if(flat.fontFamily)return style;
 // The weight lives in the family name; keeping fontWeight as well breaks custom fonts on Android.
 const {fontWeight,...rest}=flat;
 return {...rest,fontFamily:family(fontWeight)};
}
export const Text=forwardRef(({style,...props},ref)=><RNText ref={ref} {...props} style={typed(style)}/>);
export const TextInput=forwardRef(({style,...props},ref)=><RNTextInput ref={ref} {...props} style={typed(style)}/>);
