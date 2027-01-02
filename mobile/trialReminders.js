// Trial signals are delivered when fresh evidence qualifies, not at fixed clock times.
// The app checks while active and the server scheduler can push qualifying signals all day.
const PREFIX="huntx-trial-";
function trialReminderTimes(){return [];}
module.exports={trialReminderTimes,TRIAL_REMINDER_PREFIX:PREFIX};
