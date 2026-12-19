import React,{useState,useEffect,useRef} from "react";
import {View} from "react-native";
import {WebView} from "react-native-webview";
import CRAWLER_HTML from "../../crawlerHtml";

export default function SpiderRadar({tokens=[],records=null,mode="token",height=300,status="",busy=false}){
 // The original crawler (web/spider-crawler.html) is embedded in the app bundle via crawlerHtml.js,
 // so the installed APK never depends on a remote page or a stale WebView cache.
 const webRef=useRef(null);
 const [loaded,setLoaded]=useState(false);
 const feed=Array.isArray(records)?records:tokens;
 const payload=JSON.stringify(feed.slice(0,100)).replace(/</g,"\\u003c").replace(/\u2028|\u2029/g,"");
 const isError=/error|unavailable|failed|timed out|not configured|ended|required/i.test(status||"");
 const label=busy?"SEARCHING LIVE SOURCES…":(status||"");
 const sendFeed=()=>webRef.current?.injectJavaScript(`if(window.huntxSetStatus){window.huntxSetStatus(${JSON.stringify(label)},${isError&&!busy});}if(window.huntxSetDiscoveries){window.huntxSetDiscoveries(${payload},${JSON.stringify(mode)});}true;`);
 useEffect(()=>{if(loaded)sendFeed()},[loaded,records,tokens,mode,status,busy]);
 return <View style={{height,width:"100%",overflow:"hidden",borderRadius:14,backgroundColor:"#000",borderWidth:1,borderColor:"#33264f"}}>
  <WebView ref={webRef} source={{html:CRAWLER_HTML,baseUrl:"about:blank"}} style={{backgroundColor:"#000"}} javaScriptEnabled domStorageEnabled={false} scrollEnabled={false} bounces={false} originWhitelist={["about:*","data:*"]} onShouldStartLoadWithRequest={req=>req.url==="about:blank"||req.url.startsWith("data:")} onLoadEnd={()=>{setLoaded(true);setTimeout(sendFeed,120)}} />
 </View>;
}
