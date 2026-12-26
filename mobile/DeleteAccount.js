import React,{useState} from "react";
import {Alert} from "react-native";
import {api,C} from "./theme";
import {Card,Title,Hint,Field,Button} from "./ui";

export default function DeleteAccount({token,onDeleted}){
 const [open,setOpen]=useState(false),[text,setText]=useState(""),[busy,setBusy]=useState(false),[error,setError]=useState("");
 async function run(acceptUnprotected){
  setBusy(true);setError("");
  try{
   const r=await api("/me/account/delete",token,{method:"POST",body:{confirm:"DELETE",accept_unprotected_positions:acceptUnprotected}});
   await onDeleted(r.sign_in_removed?"Your account, sign-in and HUNTX data were deleted.":"Your HUNTX data was deleted. Your email sign-in record still exists; contact HUNTX support to remove it.");
  }catch(e){
   const message=String(e.message||"Could not delete the account.");
   if(!acceptUnprotected&&message.includes("lose stop-loss"))Alert.alert("Open positions",message,[{text:"Cancel",style:"cancel"},{text:"Delete anyway",style:"destructive",onPress:()=>run(true)}]);
   else setError(message);
  }finally{setBusy(false)}
 }
 return <Card style={{marginTop:12,borderColor:"#4a1f35"}}>
  <Title>Delete account</Title>
  <Hint>Permanently removes your history, settings, chats and watchlist. Premium time is lost and the free trial does not restart. Payment and fee records are kept without your user ID. Funds in your wallets are not touched.</Hint>
  {!open?<Button ghost label="Delete my account" onPress={()=>setOpen(true)}/>:<>
   <Field label="Type DELETE to confirm" value={text} onChangeText={setText} autoCapitalize="characters"/>
   <Button label={busy?"Deleting…":"Delete permanently"} disabled={busy||text.trim()!=="DELETE"} onPress={()=>run(false)}/>
   <Button ghost label="Cancel" disabled={busy} onPress={()=>{setOpen(false);setText("");setError("")}}/>
  </>}
  {!!error&&<Hint style={{color:C.red}}>{error}</Hint>}
 </Card>;
}
