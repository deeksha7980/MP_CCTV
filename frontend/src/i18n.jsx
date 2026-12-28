import { createContext, useContext, useState } from 'react'

// Every text a farmer sees: key: [English, Kannada]
const TEXT = {
  app_sub: ['Watching over your cows', 'ನಿಮ್ಮ ಹಸುಗಳ ಮೇಲೆ ನಿಗಾ'],
  nav_home: ['Home', 'ಮುಖಪುಟ'],
  nav_live: ['Live Camera', 'ಕ್ಯಾಮೆರಾ'],
  nav_activity: ['Cow Activity', 'ಚಟುವಟಿಕೆ'],
  nav_alerts: ['Alerts', 'ಎಚ್ಚರಿಕೆ'],
  nav_reports: ['Reports', 'ವರದಿ'],
  nav_settings: ['Settings', 'ಸೆಟ್ಟಿಂಗ್ಸ್'],
  hint: ['This is an automatic hint, not a medical diagnosis.', 'ಇದು ಸ್ವಯಂಚಾಲಿತ ಸೂಚನೆ ಮಾತ್ರ, ವೈದ್ಯಕೀಯ ತಪಾಸಣೆ ಅಲ್ಲ.'],
  no_server: ['CowCareAI is not running. Please start it again on the farm computer.', 'CowCareAI ಚಾಲನೆಯಲ್ಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಫಾರ್ಮ್ ಕಂಪ್ಯೂಟರ್‌ನಲ್ಲಿ ಮತ್ತೆ ಪ್ರಾರಂಭಿಸಿ.'],
  loading: ['Please wait…', 'ದಯವಿಟ್ಟು ನಿರೀಕ್ಷಿಸಿ…'],
  see_all: ['See all', 'ಎಲ್ಲವನ್ನೂ ನೋಡಿ'],

  // status
  level_green: ['No unusual activity detected', 'ಯಾವುದೇ ಅಸಾಮಾನ್ಯ ಚಟುವಟಿಕೆ ಕಂಡುಬಂದಿಲ್ಲ'],
  level_orange: ['Attention may be needed', 'ಗಮನ ಬೇಕಾಗಬಹುದು'],
  level_red: ['Potential concern detected', 'ಸಂಭವನೀಯ ತೊಂದರೆ ಕಂಡುಬಂದಿದೆ'],
  level_grey: ['Monitoring is not available', 'ಮೇಲ್ವಿಚಾರಣೆ ಲಭ್ಯವಿಲ್ಲ'],
  why_ok: ['The camera is watching your cows.', 'ಕ್ಯಾಮೆರಾ ನಿಮ್ಮ ಹಸುಗಳನ್ನು ನೋಡುತ್ತಿದೆ.'],
  why_ok_empty: ['The camera is working. No cows are in the picture right now.', 'ಕ್ಯಾಮೆರಾ ಕೆಲಸ ಮಾಡುತ್ತಿದೆ. ಈಗ ಚಿತ್ರದಲ್ಲಿ ಹಸುಗಳಿಲ್ಲ.'],
  why_stress_call: ['A high-pitched cow call was heard that may mean a cow is stressed.', 'ಹಸು ಒತ್ತಡದಲ್ಲಿರಬಹುದು ಎಂದು ಸೂಚಿಸುವ ಜೋರಾದ, ತೀಕ್ಷ್ಣ ಕೂಗು ಕೇಳಿಸಿದೆ.'],
  why_stressed_sound: ['A cow call sounded stressed in the last few minutes.', 'ಕಳೆದ ಕೆಲವು ನಿಮಿಷಗಳಲ್ಲಿ ಹಸುವಿನ ಕೂಗು ಒತ್ತಡದಂತೆ ಕೇಳಿಸಿದೆ.'],
  why_camera_off: ['Live monitoring is switched off.', 'ಲೈವ್ ಮೇಲ್ವಿಚಾರಣೆ ಆಫ್ ಆಗಿದೆ.'],
  why_camera_offline: ['The camera is disconnected. We keep trying to connect again.', 'ಕ್ಯಾಮೆರಾ ಸಂಪರ್ಕ ಕಡಿತಗೊಂಡಿದೆ. ಮತ್ತೆ ಸಂಪರ್ಕಿಸಲು ಪ್ರಯತ್ನಿಸುತ್ತಿದ್ದೇವೆ.'],
  why_camera_connecting: ['Connecting to the camera…', 'ಕ್ಯಾಮೆರಾಗೆ ಸಂಪರ್ಕಿಸಲಾಗುತ್ತಿದೆ…'],
  why_camera_not_set_up: ['No camera has been set up yet. You can still upload recordings.', 'ಇನ್ನೂ ಕ್ಯಾಮೆರಾ ಜೋಡಿಸಿಲ್ಲ. ನೀವು ರೆಕಾರ್ಡಿಂಗ್‌ಗಳನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡಬಹುದು.'],
  why_monitoring_interrupted: ['Monitoring Interrupted. The camera works, but the cows cannot be checked right now.', 'ಮೇಲ್ವಿಚಾರಣೆ ಸ್ಥಗಿತಗೊಂಡಿದೆ. ಕ್ಯಾಮೆರಾ ಕೆಲಸ ಮಾಡುತ್ತಿದೆ, ಆದರೆ ಈಗ ಹಸುಗಳನ್ನು ಪರಿಶೀಲಿಸಲು ಆಗುತ್ತಿಲ್ಲ.'],
  why_starting: ['Getting ready to watch your cows…', 'ನಿಮ್ಮ ಹಸುಗಳನ್ನು ನೋಡಲು ಸಿದ್ಧವಾಗುತ್ತಿದೆ…'],
  cam_online: ['Camera is Online', 'ಕ್ಯಾಮೆರಾ ಆನ್‌ಲೈನ್‌ನಲ್ಲಿದೆ'],
  cam_offline: ['Camera Disconnected', 'ಕ್ಯಾಮೆರಾ ಸಂಪರ್ಕ ಕಡಿತ'],
  cam_connecting: ['Connecting to Camera', 'ಕ್ಯಾಮೆರಾಗೆ ಸಂಪರ್ಕಿಸಲಾಗುತ್ತಿದೆ'],
  cam_off: ['Monitoring is Off', 'ಮೇಲ್ವಿಚಾರಣೆ ಆಫ್'],
  cam_not_set_up: ['No Camera', 'ಕ್ಯಾಮೆರಾ ಇಲ್ಲ'],
  monitoring: ['Monitoring Your Cows', 'ನಿಮ್ಮ ಹಸುಗಳನ್ನು ಗಮನಿಸಲಾಗುತ್ತಿದೆ'],
  cable_help: ['Check that the camera has power and that its cable is plugged in.', 'ಕ್ಯಾಮೆರಾಗೆ ವಿದ್ಯುತ್ ಇದೆಯೇ ಮತ್ತು ಕೇಬಲ್ ಜೋಡಿಸಲಾಗಿದೆಯೇ ಎಂದು ನೋಡಿ.'],

  // home
  opt_live: ['Live Monitoring', 'ಲೈವ್ ಮೇಲ್ವಿಚಾರಣೆ'],
  opt_live_sub: ['Watch your cows on the camera now', 'ಈಗ ಕ್ಯಾಮೆರಾದಲ್ಲಿ ನಿಮ್ಮ ಹಸುಗಳನ್ನು ನೋಡಿ'],
  opt_upload: ['Upload Recordings', 'ರೆಕಾರ್ಡಿಂಗ್ ಅಪ್‌ಲೋಡ್'],
  opt_upload_sub: ['Check a video or sound you already have', 'ನಿಮ್ಮಲ್ಲಿರುವ ವಿಡಿಯೋ ಅಥವಾ ಧ್ವನಿಯನ್ನು ಪರಿಶೀಲಿಸಿ'],
  now: ['Your cows right now', 'ಈಗ ನಿಮ್ಮ ಹಸುಗಳು'],
  total: ['Total Cows', 'ಒಟ್ಟು ಹಸುಗಳು'],
  standing: ['Standing', 'ನಿಂತಿವೆ'],
  resting: ['Resting', 'ವಿಶ್ರಾಂತಿ'],
  eating: ['Eating', 'ತಿನ್ನುತ್ತಿವೆ'],
  drinking: ['Drinking', 'ನೀರು ಕುಡಿಯುತ್ತಿವೆ'],
  ruminating: ['Ruminating', 'ಮೆಲುಕು ಹಾಕುತ್ತಿವೆ'],
  no_live_data: ['No live numbers, because the camera is not being watched right now.', 'ಈಗ ಕ್ಯಾಮೆರಾವನ್ನು ಗಮನಿಸುತ್ತಿಲ್ಲ, ಆದ್ದರಿಂದ ಸಂಖ್ಯೆಗಳು ಲಭ್ಯವಿಲ್ಲ.'],
  in_picture: ['Only cows the camera can see are counted.', 'ಕ್ಯಾಮೆರಾಗೆ ಕಾಣುವ ಹಸುಗಳನ್ನು ಮಾತ್ರ ಎಣಿಸಲಾಗುತ್ತದೆ.'],
  recent_alerts: ['Recent alerts', 'ಇತ್ತೀಚಿನ ಎಚ್ಚರಿಕೆಗಳು'],
  no_alerts: ['No alerts. All quiet.', 'ಎಚ್ಚರಿಕೆಗಳಿಲ್ಲ. ಎಲ್ಲವೂ ಶಾಂತವಾಗಿದೆ.'],
  no_recent: ['No alerts in the last 7 days.', 'ಕಳೆದ 7 ದಿನಗಳಲ್ಲಿ ಎಚ್ಚರಿಕೆಗಳಿಲ್ಲ.'],

  // sound
  stress_status: ['Cow Stress Status', 'ಹಸುವಿನ ಒತ್ತಡದ ಸ್ಥಿತಿ'],
  snd_calm: ['Cow calls sound calm', 'ಹಸುಗಳ ಕೂಗು ಶಾಂತವಾಗಿದೆ'],
  snd_stressed: ['A cow may be stressed', 'ಹಸು ಒತ್ತಡದಲ್ಲಿರಬಹುದು'],
  snd_no_call: ['No clear cow call heard', 'ಸ್ಪಷ್ಟವಾದ ಹಸುವಿನ ಕೂಗು ಕೇಳಿಸಿಲ್ಲ'],
  snd_quiet: ['It is quiet', 'ನಿಶ್ಶಬ್ದವಾಗಿದೆ'],
  snd_failed: ['The sound could not be checked', 'ಧ್ವನಿಯನ್ನು ಪರಿಶೀಲಿಸಲು ಆಗಲಿಲ್ಲ'],
  snd_not_provided: ['Not available – no sound was given', 'ಲಭ್ಯವಿಲ್ಲ – ಧ್ವನಿ ನೀಡಿಲ್ಲ'],
  snd_waiting: ['Listening… no result yet', 'ಆಲಿಸಲಾಗುತ್ತಿದೆ… ಇನ್ನೂ ಫಲಿತಾಂಶವಿಲ್ಲ'],
  snd_unavailable: ['Not available right now', 'ಈಗ ಲಭ್ಯವಿಲ್ಲ'],
  call_high: ['High-Pitched Cow Call Detected', 'ತೀಕ್ಷ್ಣ ಧ್ವನಿಯ ಹಸುವಿನ ಕೂಗು ಪತ್ತೆ'],
  call_low: ['Low-pitched cow call (common everyday call)', 'ಕಡಿಮೆ ಧ್ವನಿಯ ಹಸುವಿನ ಕೂಗು (ಸಾಮಾನ್ಯ ಕೂಗು)'],
  heard_at: ['Heard at', 'ಕೇಳಿಸಿದ ಸಮಯ'],

  // live page
  start: ['Start Monitoring', 'ಮೇಲ್ವಿಚಾರಣೆ ಪ್ರಾರಂಭಿಸಿ'],
  stop: ['Stop Monitoring', 'ಮೇಲ್ವಿಚಾರಣೆ ನಿಲ್ಲಿಸಿ'],
  stopping: ['Please wait…', 'ದಯವಿಟ್ಟು ನಿರೀಕ್ಷಿಸಿ…'],
  live_help: ['Each cow gets a box, a number and what it is doing.', 'ಪ್ರತಿ ಹಸುವಿಗೆ ಒಂದು ಚೌಕಟ್ಟು, ಸಂಖ್ಯೆ ಮತ್ತು ಅದು ಏನು ಮಾಡುತ್ತಿದೆ ಎಂದು ತೋರಿಸಲಾಗುತ್ತದೆ.'],
  full_screen: ['Full Screen', 'ಪೂರ್ಣ ಪರದೆ'],

  // activity
  each_cow: ['Each cow right now', 'ಈಗ ಪ್ರತಿ ಹಸು'],
  cow: ['Cow', 'ಹಸು'],
  doing_unknown: ['Checking…', 'ಪರಿಶೀಲಿಸಲಾಗುತ್ತಿದೆ…'],
  cow_numbers: ['Cow numbers are temporary. A cow can get a new number when it leaves the picture and comes back.', 'ಹಸುವಿನ ಸಂಖ್ಯೆ ತಾತ್ಕಾಲಿಕ. ಚಿತ್ರದಿಂದ ಹೊರಗೆ ಹೋಗಿ ಮರಳಿದಾಗ ಹೊಸ ಸಂಖ್ಯೆ ಬರಬಹುದು.'],
  no_cows_now: ['No cows in the picture right now.', 'ಈಗ ಚಿತ್ರದಲ್ಲಿ ಹಸುಗಳಿಲ್ಲ.'],
  today: ['Today', 'ಇಂದು'],
  how_time: ['How the cows spent their time', 'ಹಸುಗಳು ಸಮಯ ಕಳೆದ ರೀತಿ'],
  no_day_data: ['No cows were seen by the camera on this day.', 'ಈ ದಿನ ಕ್ಯಾಮೆರಾದಲ್ಲಿ ಹಸುಗಳು ಕಂಡಿಲ್ಲ.'],
  not_watched: ['The camera was not being watched on this day.', 'ಈ ದಿನ ಕ್ಯಾಮೆರಾವನ್ನು ಗಮನಿಸಿಲ್ಲ.'],
  watched_for: ['Watched for', 'ಗಮನಿಸಿದ ಸಮಯ'],
  hours: ['h', 'ಗಂ'],
  minutes: ['min', 'ನಿ'],
  average_cows: ['Usual number of cows', 'ಸಾಮಾನ್ಯವಾಗಿ ಕಂಡ ಹಸುಗಳು'],
  most_cows: ['Most cows seen', 'ಅತಿ ಹೆಚ್ಚು ಕಂಡ ಹಸುಗಳು'],
  concerns: ['Potential concerns', 'ಸಂಭವನೀಯ ತೊಂದರೆಗಳು'],
  outages: ['Times camera disconnected', 'ಕ್ಯಾಮೆರಾ ಕಡಿತವಾದ ಸಲ'],

  // alerts
  alerts_sub: ['What was noticed, and what you can do', 'ಏನು ಕಂಡುಬಂದಿದೆ ಮತ್ತು ನೀವು ಏನು ಮಾಡಬಹುದು'],
  al_stress_call: ['Potential concern: high-pitched, stressed cow call', 'ಸಂಭವನೀಯ ತೊಂದರೆ: ತೀಕ್ಷ್ಣವಾದ, ಒತ್ತಡದ ಹಸುವಿನ ಕೂಗು'],
  al_camera_offline: ['The camera was disconnected', 'ಕ್ಯಾಮೆರಾ ಸಂಪರ್ಕ ಕಡಿತಗೊಂಡಿತ್ತು'],
  what_heard: ['What was detected', 'ಏನು ಪತ್ತೆಯಾಗಿದೆ'],
  what_do: ['What you can do', 'ನೀವು ಏನು ಮಾಡಬಹುದು'],
  do_stress_call: ['Go and look at your cows. Check for injury, and check water, feed and heat. Call your vet if a cow looks unwell.', 'ಹೋಗಿ ನಿಮ್ಮ ಹಸುಗಳನ್ನು ನೋಡಿ. ಗಾಯ, ನೀರು, ಮೇವು ಮತ್ತು ಸೆಖೆಯನ್ನು ಪರಿಶೀಲಿಸಿ. ಹಸು ಅಸ್ವಸ್ಥವಾಗಿ ಕಂಡರೆ ಪಶುವೈದ್ಯರನ್ನು ಕರೆಯಿರಿ.'],
  det_camera_offline: ['There was no camera picture, so your cows were not watched for a while.', 'ಕ್ಯಾಮೆರಾ ಚಿತ್ರ ಇರಲಿಲ್ಲ, ಆದ್ದರಿಂದ ಸ್ವಲ್ಪ ಸಮಯ ಹಸುಗಳನ್ನು ಗಮನಿಸಿಲ್ಲ.'],
  from_camera: ['From the camera', 'ಕ್ಯಾಮೆರಾದಿಂದ'],
  from_upload: ['From an uploaded recording', 'ಅಪ್‌ಲೋಡ್ ಮಾಡಿದ ರೆಕಾರ್ಡಿಂಗ್‌ನಿಂದ'],
  from_deleted: ['The recording was deleted', 'ರೆಕಾರ್ಡಿಂಗ್ ಅಳಿಸಲಾಗಿದೆ'],
  checked: ['I Have Checked', 'ನಾನು ಪರಿಶೀಲಿಸಿದ್ದೇನೆ'],
  checked_done: ['Checked', 'ಪರಿಶೀಲಿಸಲಾಗಿದೆ'],
  see_recording: ['See Recording', 'ರೆಕಾರ್ಡಿಂಗ್ ನೋಡಿ'],
  see_alert: ['See What Happened', 'ಏನಾಯಿತು ನೋಡಿ'],
  phone_sent: ['A phone message was sent at that time', 'ಆ ಸಮಯದಲ್ಲಿ ಫೋನ್‌ಗೆ ಸಂದೇಶ ಕಳುಹಿಸಲಾಗಿತ್ತು'],
  phone_not_sent: ['No phone message was sent', 'ಫೋನ್‌ಗೆ ಸಂದೇಶ ಕಳುಹಿಸಿಲ್ಲ'],

  // upload
  upload_sub: ['Add a video, a sound recording, or both. You do not need everything.', 'ವಿಡಿಯೋ, ಧ್ವನಿ ರೆಕಾರ್ಡಿಂಗ್ ಅಥವಾ ಎರಡನ್ನೂ ಸೇರಿಸಿ. ಎಲ್ಲವೂ ಬೇಕಿಲ್ಲ.'],
  up_video: ['Choose Video', 'ವಿಡಿಯೋ ಆಯ್ಕೆಮಾಡಿ'],
  up_audio: ['Choose Sound', 'ಧ್ವನಿ ಆಯ್ಕೆಮಾಡಿ'],
  up_left: ['Choose Left Sound', 'ಎಡ ಧ್ವನಿ ಆಯ್ಕೆಮಾಡಿ'],
  up_right: ['Choose Right Sound', 'ಬಲ ಧ್ವನಿ ಆಯ್ಕೆಮಾಡಿ'],
  up_two: ['I have two sound recordings (left and right)', 'ನನ್ನ ಬಳಿ ಎರಡು ಧ್ವನಿ ರೆಕಾರ್ಡಿಂಗ್‌ಗಳಿವೆ (ಎಡ ಮತ್ತು ಬಲ)'],
  optional: ['Optional', 'ಐಚ್ಛಿಕ'],
  remove: ['Remove', 'ತೆಗೆದುಹಾಕಿ'],
  no_preview: ['This file cannot be played here, but it can still be checked.', 'ಈ ಫೈಲ್ ಇಲ್ಲಿ ಪ್ಲೇ ಆಗುವುದಿಲ್ಲ, ಆದರೆ ಪರಿಶೀಲಿಸಬಹುದು.'],
  start_analysis: ['Start Analysis', 'ಪರಿಶೀಲನೆ ಪ್ರಾರಂಭಿಸಿ'],
  choose_one: ['Choose at least one file first.', 'ಮೊದಲು ಕನಿಷ್ಠ ಒಂದು ಫೈಲ್ ಆಯ್ಕೆಮಾಡಿ.'],
  only_video: ['No sound added: you will get cow count and activity, but no stress result from calls.', 'ಧ್ವನಿ ಸೇರಿಸಿಲ್ಲ: ಹಸುಗಳ ಸಂಖ್ಯೆ ಮತ್ತು ಚಟುವಟಿಕೆ ಸಿಗುತ್ತದೆ, ಕೂಗಿನ ಒತ್ತಡದ ಫಲಿತಾಂಶ ಸಿಗುವುದಿಲ್ಲ.'],
  only_audio: ['No video added: you will get a result for the cow calls, but no cow count.', 'ವಿಡಿಯೋ ಸೇರಿಸಿಲ್ಲ: ಹಸುವಿನ ಕೂಗಿನ ಫಲಿತಾಂಶ ಸಿಗುತ್ತದೆ, ಹಸುಗಳ ಸಂಖ್ಯೆ ಸಿಗುವುದಿಲ್ಲ.'],
  uploading: ['Sending your files…', 'ನಿಮ್ಮ ಫೈಲ್‌ಗಳನ್ನು ಕಳುಹಿಸಲಾಗುತ್ತಿದೆ…'],
  err_type: ['This kind of file cannot be used. Please choose one of these:', 'ಈ ರೀತಿಯ ಫೈಲ್ ಬಳಸಲು ಆಗುವುದಿಲ್ಲ. ಇವುಗಳಲ್ಲಿ ಒಂದನ್ನು ಆಯ್ಕೆಮಾಡಿ:'],
  err_size: ['This file is too big. The limit in MB is:', 'ಈ ಫೈಲ್ ತುಂಬಾ ದೊಡ್ಡದಾಗಿದೆ. MB ಮಿತಿ:'],
  err_empty: ['This file is empty. Please choose another one.', 'ಈ ಫೈಲ್ ಖಾಲಿಯಾಗಿದೆ. ದಯವಿಟ್ಟು ಬೇರೆ ಆಯ್ಕೆಮಾಡಿ.'],
  err_upload: ['The upload did not work. Please try again.', 'ಅಪ್‌ಲೋಡ್ ಆಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.'],

  // result
  result: ['Result', 'ಫಲಿತಾಂಶ'],
  waiting_turn: ['Waiting for its turn…', 'ಸರದಿಗಾಗಿ ಕಾಯುತ್ತಿದೆ…'],
  checking: ['Checking your recording…', 'ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ಪರಿಶೀಲಿಸಲಾಗುತ್ತಿದೆ…'],
  checking_help: ['A video can take several times its own length. You can leave this page; the result will be saved under Reports.', 'ವಿಡಿಯೋ ಪರಿಶೀಲನೆಗೆ ಅದರ ಅವಧಿಗಿಂತ ಹಲವು ಪಟ್ಟು ಸಮಯ ಬೇಕಾಗಬಹುದು. ನೀವು ಈ ಪುಟದಿಂದ ಹೋಗಬಹುದು; ಫಲಿತಾಂಶ ವರದಿಯಲ್ಲಿ ಉಳಿಯುತ್ತದೆ.'],
  failed: ['This recording could not be checked', 'ಈ ರೆಕಾರ್ಡಿಂಗ್ ಪರಿಶೀಲಿಸಲು ಆಗಲಿಲ್ಲ'],
  failed_help: ['The file may be damaged. Please try another recording.', 'ಫೈಲ್ ಹಾಳಾಗಿರಬಹುದು. ದಯವಿಟ್ಟು ಬೇರೆ ರೆಕಾರ್ಡಿಂಗ್ ಪ್ರಯತ್ನಿಸಿ.'],
  res_grey: ['Nothing certain was found', 'ಖಚಿತವಾಗಿ ಏನೂ ಕಂಡುಬಂದಿಲ್ಲ'],
  res_why_green: ['Nothing in this recording needs your attention.', 'ಈ ರೆಕಾರ್ಡಿಂಗ್‌ನಲ್ಲಿ ಗಮನ ಕೊಡಬೇಕಾದದ್ದು ಏನೂ ಇಲ್ಲ.'],
  res_why_orange: ['A cow call in this recording sounds stressed.', 'ಈ ರೆಕಾರ್ಡಿಂಗ್‌ನಲ್ಲಿ ಹಸುವಿನ ಕೂಗು ಒತ್ತಡದಂತೆ ಕೇಳಿಸುತ್ತದೆ.'],
  res_why_grey: ['We could not see or hear a cow clearly enough.', 'ಹಸುವನ್ನು ಸ್ಪಷ್ಟವಾಗಿ ನೋಡಲು ಅಥವಾ ಕೇಳಲು ಆಗಲಿಲ್ಲ.'],
  the_video: ['Your video', 'ನಿಮ್ಮ ವಿಡಿಯೋ'],
  the_clip: ['Camera recording', 'ಕ್ಯಾಮೆರಾ ರೆಕಾರ್ಡಿಂಗ್'],
  cows_seen: ['Most cows seen at the same time', 'ಒಂದೇ ಸಮಯದಲ್ಲಿ ಕಂಡ ಹೆಚ್ಚಿನ ಹಸುಗಳು'],
  unconfirmed: ['We are not sure there is a cow in this video. Something else may have been marked by mistake.', 'ಈ ವಿಡಿಯೋದಲ್ಲಿ ಹಸು ಇದೆಯೇ ಎಂದು ಖಚಿತವಿಲ್ಲ. ಬೇರೆ ವಸ್ತುವನ್ನು ತಪ್ಪಾಗಿ ಗುರುತಿಸಿರಬಹುದು.'],
  video_none: ['Not available – no video was given', 'ಲಭ್ಯವಿಲ್ಲ – ವಿಡಿಯೋ ನೀಡಿಲ್ಲ'],
  video_failed: ['The video could not be checked', 'ವಿಡಿಯೋ ಪರಿಶೀಲಿಸಲು ಆಗಲಿಲ್ಲ'],
  no_cows_video: ['No cows were seen in this video', 'ಈ ವಿಡಿಯೋದಲ್ಲಿ ಹಸುಗಳು ಕಂಡಿಲ್ಲ'],
  left: ['Left', 'ಎಡ'],
  right: ['Right', 'ಬಲ'],
  dl_video: ['Download Video', 'ವಿಡಿಯೋ ಡೌನ್‌ಲೋಡ್'],
  dl_report: ['Download Report', 'ವರದಿ ಡೌನ್‌ಲೋಡ್'],
  tech_details: ['Technical details', 'ತಾಂತ್ರಿಕ ವಿವರಗಳು'],
  again: ['Upload Another', 'ಇನ್ನೊಂದನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡಿ'],

  // reports
  reports_sub: ['See any day, or open an earlier recording', 'ಯಾವುದೇ ದಿನ ನೋಡಿ, ಅಥವಾ ಹಿಂದಿನ ರೆಕಾರ್ಡಿಂಗ್ ತೆರೆಯಿರಿ'],
  day_report: ['Daily report', 'ದಿನದ ವರದಿ'],
  day_before: ['Day Before', 'ಹಿಂದಿನ ದಿನ'],
  day_after: ['Next Day', 'ಮುಂದಿನ ದಿನ'],
  my_uploads: ['My uploaded recordings', 'ನಾನು ಅಪ್‌ಲೋಡ್ ಮಾಡಿದ ರೆಕಾರ್ಡಿಂಗ್‌ಗಳು'],
  no_uploads: ['You have not uploaded any recordings yet.', 'ನೀವು ಇನ್ನೂ ಯಾವುದೇ ರೆಕಾರ್ಡಿಂಗ್ ಅಪ್‌ಲೋಡ್ ಮಾಡಿಲ್ಲ.'],
  st_completed: ['Ready', 'ಸಿದ್ಧ'],
  st_running: ['Checking…', 'ಪರಿಶೀಲಿಸಲಾಗುತ್ತಿದೆ…'],
  st_queued: ['Waiting', 'ಕಾಯುತ್ತಿದೆ'],
  st_failed: ['Did not work', 'ಆಗಲಿಲ್ಲ'],
  more: ['Show More', 'ಇನ್ನಷ್ಟು ತೋರಿಸಿ'],

  // settings
  language: ['Language', 'ಭಾಷೆ'],
  camera: ['Camera', 'ಕ್ಯಾಮೆರಾ'],
  phone: ['Messages to your phone', 'ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಸಂದೇಶಗಳು'],
  phone_on: ['Alerts are sent to your phone with Telegram.', 'ಎಚ್ಚರಿಕೆಗಳನ್ನು ಟೆಲಿಗ್ರಾಮ್ ಮೂಲಕ ನಿಮ್ಮ ಫೋನ್‌ಗೆ ಕಳುಹಿಸಲಾಗುತ್ತದೆ.'],
  phone_off: ['Phone messages are not set up. Alerts are only shown here.', 'ಫೋನ್ ಸಂದೇಶಗಳನ್ನು ಹೊಂದಿಸಿಲ್ಲ. ಎಚ್ಚರಿಕೆಗಳು ಇಲ್ಲಿ ಮಾತ್ರ ಕಾಣುತ್ತವೆ.'],
  phone_test: ['Send a Test Message', 'ಪರೀಕ್ಷಾ ಸಂದೇಶ ಕಳುಹಿಸಿ'],
  phone_ok: ['Sent. Please look at your phone.', 'ಕಳುಹಿಸಲಾಗಿದೆ. ನಿಮ್ಮ ಫೋನ್ ನೋಡಿ.'],
  phone_fail: ['The message could not be sent. Check the internet connection.', 'ಸಂದೇಶ ಕಳುಹಿಸಲು ಆಗಲಿಲ್ಲ. ಇಂಟರ್ನೆಟ್ ಸಂಪರ್ಕ ನೋಡಿ.'],
  advanced: ['Advanced settings', 'ಸುಧಾರಿತ ಸೆಟ್ಟಿಂಗ್ಸ್'],
  advanced_sub: ['Technical information for the person who installed the system.', 'ವ್ಯವಸ್ಥೆಯನ್ನು ಸ್ಥಾಪಿಸಿದವರಿಗಾಗಿ ತಾಂತ್ರಿಕ ಮಾಹಿತಿ (ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ).'],
  open: ['Open', 'ತೆರೆಯಿರಿ'],
}

const Lang = createContext()
const saved = () => { try { return localStorage.getItem('lang') } catch { return null } }

export function LangProvider({ children }) {
  const [lang, set] = useState(saved() === 'kn' ? 'kn' : 'en')
  const setLang = (l) => { set(l); try { localStorage.setItem('lang', l) } catch { /* private window */ } }
  document.documentElement.lang = lang
  const t = (key) => TEXT[key]?.[lang === 'kn' ? 1 : 0] ?? key
  const locale = lang === 'kn' ? 'kn-IN' : 'en-IN'
  const when = (iso) => new Date(iso).toLocaleString(locale, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
  const dayName = (iso) => new Date(`${iso}T12:00`).toLocaleDateString(locale, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
  return <Lang.Provider value={{ t, lang, setLang, when, dayName }}>{children}</Lang.Provider>
}
export const useLang = () => useContext(Lang)
