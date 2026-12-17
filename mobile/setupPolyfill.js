import "react-native-get-random-values";
import {Buffer} from "buffer";
Buffer.prototype.subarray=function subarray(start,end){
 const view=Uint8Array.prototype.subarray.call(this,start,end);
 Object.setPrototypeOf(view,Buffer.prototype);
 return view;
};
global.Buffer=global.Buffer||Buffer;
