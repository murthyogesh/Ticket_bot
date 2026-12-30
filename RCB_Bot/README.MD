# RCB Ticket Bot - Setup & Run Guide

## Folder Structure
```
rcb_ticket_bot/
├── rcb_bot.py          ← Main bot script
├── rcb_session.json    ← Auto-created after --login (don't edit)
└── README.md           ← This file
```

## Step by Step Setup in VS Code

### STEP 1 - Install Python
Download from https://www.python.org/downloads/
Make sure to check "Add Python to PATH" during install

### STEP 2 - Open folder in VS Code
File → Open Folder → select rcb_ticket_bot folder

### STEP 3 - Open Terminal in VS Code
Terminal → New Terminal  (or press Ctrl + `)

### STEP 4 - Install dependencies
pip install playwright
playwright install chromium

### STEP 5 - Edit CONFIG in rcb_bot.py
Open rcb_bot.py and update:
  "mobile":       "9876543210"         ← your phone number
  "release_time": "2026-04-05 10:00:00" ← exact release date/time
  "card_number":  "4111111111111111"   ← your card number
  "card_expiry":  "12/26"             ← MM/YY
  "card_cvv":     "123"              ← CVV

### STEP 6 - Login (run 1-2 hours before ticket release)
python rcb_bot.py --login
→ Chrome opens
→ Bot fills your mobile number
→ OTP arrives on your phone
→ YOU type OTP in the browser
→ Session saved as rcb_session.json
→ Close browser

### STEP 7 - Book (run on ticket release day)
python rcb_bot.py --book
→ Bot waits until release time automatically
→ Chrome opens at T-45 seconds
→ Polls every 0.8s for BUY TICKETS button
→ Instantly clicks BUY TICKETS
→ Opens 5 stand tabs in parallel
→ Books first available stand
→ Clicks 2 seat squares
→ Fills card number, expiry, CVV
→ Clicks Pay
→ YOU enter bank OTP in browser
→ Done!