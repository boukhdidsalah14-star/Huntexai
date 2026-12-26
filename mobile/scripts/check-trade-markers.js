const assert=require("assert");
const {tradeMarkers,candleIndex}=require("../tradeMarkers");

const history=[
 {token_address:"a",chain_id:"solana",side:"BUY",opened_at:"1970-01-01T00:01:40+00:00",entry_price:1},
 {token_address:"a",chain_id:"solana",side:"SELL",closed_at:"1970-01-01T00:03:20+00:00",exit_price:2},
 {token_address:"b",chain_id:"solana",side:"BUY",opened_at:"1970-01-01T00:01:40+00:00",entry_price:9}
];
assert.deepStrictEqual(tradeMarkers(history[0],history),[{time:100,price:1,type:"ENTRY"},{time:200,price:2,type:"EXIT"}]);
assert.deepStrictEqual(tradeMarkers(null,history),[]);
const rows=[{time:60},{time:120},{time:180}];
assert.strictEqual(candleIndex(rows,100),0);
assert.strictEqual(candleIndex(rows,200),2);
assert.strictEqual(candleIndex(rows,59),-1);
assert.strictEqual(candleIndex(rows,240),-1);
console.log("Trade markers OK");
