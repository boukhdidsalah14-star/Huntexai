// Space Grotesk (SIL OFL) for every label and input. Falls back to the system font until loaded,
// and for scripts the family does not cover (for example Arabic).
import React,{forwardRef} from "react";
import {Text as RNText,TextInput as RNTextInput,StyleSheet} from "react-native";
import {useFonts,SpaceGrotesk_400Regular,SpaceGrotesk_500Medium,SpaceGrotesk_600SemiBold,SpaceGrotesk_700Bold} from "@expo-google-fonts/space-grotesk";
import {MaterialCommunityIcons} from "@expo/vector-icons";

let ready=false;
export function useAppFonts(){
 const [loaded,error]=useFonts({...MaterialCommunityIcons.font,SpaceGrotesk_400Regular,SpaceGrotesk_500Medium,SpaceGrotesk_600SemiBold,SpaceGrotesk_700Bold});
 ready=loaded;
 return loaded||!!error;
}
function family(weight){
 const w=weight==="bold"?700:Number(weight)||400;
 return w>=700?"SpaceGrotesk_700Bold":w>=600?"SpaceGrotesk_600SemiBold":w>=500?"SpaceGrotesk_500Medium":"SpaceGrotesk_400Regular";
}
function typed(style){
 if(!ready)return style;
 const flat=StyleSheet.flatten(style)||{};
 if(flat.fontFamily)return style;
 // The weight lives in the family name; keeping fontWeight as well breaks custom fonts on Android.
 const {fontWeight,...rest}=flat;
 return {...rest,fontFamily:family(fontWeight)};
}
export const Text=forwardRef(({style,...props},ref)=><RNText ref={ref} {...props} style={typed(style)}/>);
export const TextInput=forwardRef(({style,...props},ref)=><RNTextInput ref={ref} {...props} style={typed(style)}/>);
