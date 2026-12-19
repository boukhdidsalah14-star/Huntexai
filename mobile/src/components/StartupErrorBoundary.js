import React from "react";
import {SafeAreaView,View,Text} from "react-native";
import {s} from "../styles";
import BrandLogo from "./BrandLogo";

export default class StartupErrorBoundary extends React.Component {
  constructor(props){super(props);this.state={error:null};}
  static getDerivedStateFromError(error){return {error};}
  componentDidCatch(error,info){console.error("HUNTX startup render error:",error,info?.componentStack);}
  render(){
    if(this.state.error){
      return <SafeAreaView style={s.root}>
        <View style={{flex:1,justifyContent:"center",padding:24}}>
          <BrandLogo/>
          <Text style={[s.h2,{marginTop:24}]}>Startup error caught</Text>
          <Text style={[s.muted,{marginTop:10}]}>The app opened, but a screen failed to load. This diagnostic screen keeps the app open so the error can be identified.</Text>
          <Text selectable style={{color:"#ffb5b5",marginTop:18,fontSize:12}}>{String(this.state.error?.message||this.state.error)}</Text>
        </View>
      </SafeAreaView>;
    }
    return this.props.children;
  }
}
