// The reminder times are real dates, so run this under more than one TZ in CI if the logic changes.
const assert=require("assert");
const fs=require("fs"),path=require("path");
const {trialReminderTimes}=require("../trialReminders");
const now=new Date(2026,11,24,12,0);
assert.deepStrictEqual(trialReminderTimes(now,now.getTime()+2*86400000),[]);
assert.deepStrictEqual(trialReminderTimes(now,now.getTime()),[]);
assert.deepStrictEqual(trialReminderTimes(now,NaN),[]);
// expo-notifications fires immediately when a trigger has no `type`.
const app=fs.readFileSync(path.join(__dirname,"..","App.js"),"utf8");
assert(!/trigger:\{(?!type:)/.test(app),"every notification trigger object needs an explicit type");
assert(app.includes("48-hour trial"),"mobile trial copy must match the 48-hour backend entitlement");
assert(!/10-day trial/i.test(app),"stale 10-day trial copy must not be shown");
const backend=fs.readFileSync(path.join(__dirname,"..","..","backend","app","main.py"),"utf8");
assert(/TRIAL_DAYS\s*=\s*2\b/.test(backend),"backend trial entitlement must remain 48 hours");
assert(!app.includes("10:00 AM and 7:00 PM"),"trial copy must not promise fixed signal times");
console.log("Rolling trial signal delivery and 48-hour entitlement checks OK");
