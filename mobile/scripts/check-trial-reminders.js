// The reminder times are real dates, so run this under more than one TZ in CI if the logic changes.
const assert=require("assert");
const fs=require("fs"),path=require("path");
const {trialReminderTimes}=require("../trialReminders");
const now=new Date(2026,11,24,12,0);
const list=trialReminderTimes(now,now.getTime()+2*86400000);
assert.deepStrictEqual(list.map(x=>[x.date.getDate(),x.date.getHours(),x.date.getMinutes()]),[[24,19,0],[25,10,0],[25,19,0],[26,10,0]]);
assert.strictEqual(new Set(list.map(x=>x.identifier)).size,list.length);
assert.deepStrictEqual(trialReminderTimes(now,now.getTime()),[]);
assert.deepStrictEqual(trialReminderTimes(now,NaN),[]);
assert.strictEqual(trialReminderTimes(now,now.getTime()+10*86400000).length,20);
// expo-notifications fires immediately when a trigger has no `type`.
const app=fs.readFileSync(path.join(__dirname,"..","App.js"),"utf8");
assert(!/trigger:\{(?!type:)/.test(app),"every notification trigger object needs an explicit type");
assert(app.includes("48-hour trial"),"mobile trial copy must match the 48-hour backend entitlement");
assert(!/10-day trial/i.test(app),"stale 10-day trial copy must not be shown");
const backend=fs.readFileSync(path.join(__dirname,"..","..","backend","app","main.py"),"utf8");
assert(/TRIAL_DAYS\s*=\s*2\b/.test(backend),"backend trial entitlement must remain 48 hours");
console.log("Trial reminders and 48-hour entitlement copy OK");
