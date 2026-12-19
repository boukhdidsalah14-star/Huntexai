import React from "react";
import {View,Image,Text} from "react-native";
import {s} from "../styles";

export default function BrandLogo(){return <View style={s.brandRow}><Image source={require("../../assets/huntx-icon.png")} style={s.appMark} resizeMode="contain"/><Text style={s.logo}>HUNTX <Text style={{color:"#b8d8ff"}}>AI</Text></Text></View>;}
