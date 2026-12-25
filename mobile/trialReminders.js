// Trial signal reminders: 10:00 and 19:00 in the phone's local time, only while the trial is running.
const TRIAL_SLOTS=[{hour:10,key:"10:00"},{hour:19,key:"19:00"}];
const PREFIX="huntx-trial-";

// One dated entry per remaining slot. The identifier is stable, so scheduling again replaces, never duplicates.
function trialReminderTimes(now,endsAt){
  const out=[];
  if(!Number.isFinite(endsAt)||endsAt<=now.getTime())return out;
  for(let offset=0;offset<=31;offset++){
    for(const slot of TRIAL_SLOTS){
      const date=new Date(now.getFullYear(),now.getMonth(),now.getDate()+offset,slot.hour,0,0,0);
      if(date.getTime()<=now.getTime()||date.getTime()>=endsAt)continue;
      const day=date.getFullYear()+"-"+String(date.getMonth()+1).padStart(2,"0")+"-"+String(date.getDate()).padStart(2,"0");
      out.push({identifier:PREFIX+day+"-"+slot.key,slot:slot.key,date});
    }
  }
  return out;
}

module.exports={trialReminderTimes,TRIAL_REMINDER_PREFIX:PREFIX};
