import AsyncStorage from "@react-native-async-storage/async-storage";

// Only categories that something in HUNTX actually sends.
export const CATEGORIES=[
 ["signals","Trading signals and trial reminders"],
 ["trade_execution","Trades confirmed"],
 ["trade_failures","Trades that did not complete"],
 ["stop_loss","Stop-loss level reached"],
 ["take_profit","Take-profit level reached"],
 ["portfolio_pnl","Profit and loss updates"],
 ["rug_warnings","Rug Shield liquidity warnings"],
 ["wallet_activity","Followed wallet activity"],
 ["system","Account and system notices"]
];
const KEY="huntx_notification_prefs_v1";

// A category is on unless the user switched it off, the same rule the server applies.
export async function loadPrefs(){
 let saved={};
 try{saved=JSON.parse((await AsyncStorage.getItem(KEY))||"{}")||{};}catch(error){}
 return Object.fromEntries(CATEGORIES.map(([name])=>[name,saved[name]!==false]));
}
export async function savePrefs(prefs){await AsyncStorage.setItem(KEY,JSON.stringify(prefs));}
