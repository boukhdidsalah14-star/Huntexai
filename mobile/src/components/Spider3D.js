import React,{useEffect,useRef} from "react";
import {View,Animated,Easing} from "react-native";
import {spider} from "../styles";

export default function Spider3D(){
  const gait=useRef(new Animated.Value(0)).current;
  useEffect(()=>{
    const walk=Animated.loop(Animated.sequence([
      Animated.timing(gait,{toValue:1,duration:360,easing:Easing.linear,useNativeDriver:true}),
      Animated.timing(gait,{toValue:0,duration:360,easing:Easing.linear,useNativeDriver:true})
    ]));
    walk.start();
    return()=>walk.stop();
  },[gait]);

  const legAngles=[-154,-116,-66,-26,26,66,116,154];
  return <Animated.View style={spider.container}>
    {legAngles.map((angle,i)=>{
      const reverse=i%2===0;
      const swing=gait.interpolate({inputRange:[0,.5,1],outputRange:reverse?["-13deg","13deg","-13deg"]:["13deg","-13deg","13deg"]});
      const knee=gait.interpolate({inputRange:[0,.5,1],outputRange:reverse?["24deg","43deg","24deg"]:["43deg","24deg","43deg"]});
      return <Animated.View key={i} style={[spider.legAssembly,{transform:[{rotate:angle+"deg"},{rotate:swing}]}]}>
        <View style={spider.upperLeg}/>
        <View style={spider.kneeJoint}/>
        <Animated.View style={[spider.lowerLeg,{transform:[{rotate:knee}]}]}/>
        <View style={spider.foot}/>
      </Animated.View>;
    })}
    <Animated.View style={[spider.body,{transform:[{translateY:gait.interpolate({inputRange:[0,.5,1],outputRange:[0,-2,0]})},{rotate:gait.interpolate({inputRange:[0,.5,1],outputRange:["-3deg","3deg","-3deg"]})}]}]}>
      <View style={spider.abdomenOuter}><View style={spider.abdomenInner}/><View style={spider.hourglassTop}/><View style={spider.hourglassBottom}/><View style={spider.abdomenGlint}/></View>
      <View style={spider.waist}/>
      <View style={spider.head}><View style={spider.headShine}/><View style={spider.eyeRow}><View style={spider.eye}/><View style={spider.eye}/></View></View>
      <View style={spider.cheliceraLeft}/><View style={spider.cheliceraRight}/>
    </Animated.View>
    <View style={spider.shadow}/>
  </Animated.View>;
}
