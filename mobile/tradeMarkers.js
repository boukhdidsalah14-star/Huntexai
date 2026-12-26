// Recorded executions of one token, as chart markers. Times are Unix seconds, like the candles.
function tradeMarkers(selected,history){
 const token=selected&&(selected.token_address||selected.tokenAddress);
 if(!token)return [];
 const out=[];
 for(const trade of history||[]){
  if((trade.token_address||trade.tokenAddress)!==token||trade.chain_id!==selected.chain_id)continue;
  const sell=String(trade.side).toUpperCase()==="SELL";
  const time=Date.parse(sell?trade.closed_at||trade.opened_at:trade.opened_at)/1000;
  const price=Number(sell?trade.exit_price:trade.entry_price);
  if(Number.isFinite(time)&&price>0)out.push({time,price,type:sell?"EXIT":"ENTRY"});
 }
 return out;
}

// Index of the candle that was open at that time, or -1 if the chart does not cover it.
function candleIndex(rows,time){
 if(!rows.length)return -1;
 const last=rows.length-1;
 const step=rows.length>1?Number(rows[last].time)-Number(rows[last-1].time):0;
 if(time<Number(rows[0].time)||time>=Number(rows[last].time)+Math.max(step,1))return -1;
 let i=last;
 while(i>0&&Number(rows[i].time)>time)i--;
 return i;
}

module.exports={tradeMarkers,candleIndex};
