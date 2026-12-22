"""Fictional scenario families for the demonstration dataset.

Each family is (partition, category, priority, actions, subject, body[, deadline]). Labels follow
data/evaluation/annotation_guide.md and were written from the scenario's meaning, without running
the system. An empty category means "not scored". `dev` families may be used to tune rules;
`holdout` families may not. Deadlines: "+2h" or "+<days>d HH:MM" in local time.
"""

CS, IT, TS, PS, BILL, RET, OUT, SALES, HR, GEN, PROC = (
    "Customer Service", "IT Support", "Technical Support", "Product Support", "Billing and Payments", "Returns and Exchanges",
    "Service Outages and Maintenance", "Sales and Pre-Sales", "Human Resources", "General Inquiry", "Procurement")
D, H = "dev", "holdout"

NORMAL = [
    (D, HR, "LOW", [], "Office closed on Friday for Pongal", "Hi all,\n\nThis is to inform everyone that the {city} office will remain closed on Friday for Pongal. Normal working resumes on Monday.\n\nRegards,\n{name}"),
    (D, HR, "MEDIUM", ["approve_leave"], "Leave application", "Dear Sir,\n\nI would like to apply for leave for three days as my sister is getting married in {city}. Please approve my leave. Work has been handed over to a colleague.\n\nThanks,\n{name}"),
    (D, BILL, "MEDIUM", ["send_invoice"], "Copy of invoice {inv}", "Hello,\n\nCould you please send the invoice {inv} for {amt}? Our accounts team needs it for their records.\n\nRegards,\n{name}\n{company}"),
    (D, IT, "MEDIUM", ["grant_access"], "Access to shared drive", "Hi IT team,\n\nI joined the marketing team this month. Please grant access to the campaign shared drive.\n\nThanks,\n{name}"),
    (D, SALES, "MEDIUM", ["send_quote"], "Price list for 40 licences", "Hello,\n\nWe are evaluating your software for our {city} branch. Please share the price list for 40 users.\n\nRegards,\n{name}\n{company}"),
    (D, GEN, "LOW", [], "Visiting hours", "Hello,\n\nWhat are the visiting hours of your {city} office? I may drop by some time.\n\n{name}"),
    (D, RET, "MEDIUM", ["replace_item"], "Wrong size delivered", "Hi,\n\nI ordered size 9 shoes under order {ord} but got size 7. Please exchange the pair for the right size.\n\n{name}"),
    (D, PROC, "MEDIUM", ["verify_vendor"], "Vendor registration - {company}", "Dear Procurement team,\n\nWe manufacture packaging material and wish to supply to your {city} plant. Please register our company as a vendor. GST and PAN details can be shared on request.\n\nRegards,\n{name}\n{company}"),
    (D, PS, "LOW", [], "How do I export a report?", "Hi,\n\nIs there a way to export the monthly report to Excel? I could not find the option in the menu.\n\nThanks\n{name}"),
    (D, CS, "LOW", [], "Lovely service at the {city} store", "Hello,\n\nJust wanted to say that the staff at your {city} store were very helpful last week. Keep it up.\n\n{name}"),
    (D, HR, "LOW", [], "Welcome our new colleague", "Hi team,\n\nPlease join me in welcoming {other}, who has joined us as a business analyst in {city}. Do say hello when you see them.\n\n{name}"),
    (D, TS, "MEDIUM", ["restore_service"], "Printer on 2nd floor prints blank pages", "Hi,\n\nThe printer near the pantry prints blank pages since yesterday. We are using the 3rd floor printer for now. Kindly look into the printer when possible.\n\n{name}"),
    (H, HR, "LOW", [], "Yoga sessions start in the new year", "Dear colleagues,\n\nFree yoga classes will be held in the {city} office cafeteria each Wednesday evening from January. Mats will be provided.\n\nWarm regards,\n{name}"),
    (H, HR, "MEDIUM", ["provide_hr_document"], "Employment letter for home loan", "Hello HR,\n\nMy bank has asked for an employment letter for a home loan. Kindly issue the employment letter with my designation and joining date. Employee code {emp}.\n\nThanks and regards,\n{name}"),
    (H, BILL, "MEDIUM", ["correct_billing"], "GST number missing on {inv}", "Dear Accounts,\n\nOur GST number does not appear on {inv}. Please correct the invoice so that we can claim input credit.\n\n{name}\n{company}"),
    (H, IT, "MEDIUM", ["install_software"], "Need Power BI on my laptop", "Hi team,\n\nI need Power BI for the quarterly dashboards. Please install the software on my laptop. Asset tag is on the bottom of the machine.\n\n{name}"),
    (H, SALES, "MEDIUM", ["schedule_meeting"], "Interested in a product demo", "Hello,\n\n{company} is looking for an attendance system for about 200 staff. Could you arrange a demo for our operations team sometime this month?\n\nRegards,\n{name}"),
    (H, GEN, "LOW", [], "Do you have a branch in {city}?", "Hello, I am moving to {city} in a few months. Do you have a branch there? Thank you. {name}"),
    (H, RET, "MEDIUM", ["replace_item"], "Mixer grinder jar cracked", "Hello team,\n\nThe jar in order {ord} arrived with a crack. The box was fine from outside. Please send a replacement jar.\n\nThank you,\n{name}"),
    (H, PROC, "MEDIUM", ["verify_vendor"], "Quotation approved - PO needed", "Dear Purchase team,\n\nOur quotation for office chairs worth {amt} was approved by your admin head. Kindly issue the purchase order so we can begin production.\n\nRegards,\n{name}\n{company}"),
    (H, PS, "LOW", [], "Dark mode", "Hey,\n\nDoes the mobile app support dark mode? My eyes would be thankful :)\n\n{name}"),
    (H, CS, "MEDIUM", ["update_details"], "New address", "Hello,\n\nWe have shifted to a new flat in {city}. Please update my address in your records. I can share proof if required.\n\n{name}"),
    (H, GEN, "LOW", [], "Minutes from the facilities discussion", "Hi all,\n\nNotes from today: the new coffee machine arrives in January, parking stickers are with security, and the plants will be moved to the lobby. Nothing pending on anyone.\n\n{name}"),
    (H, TS, "MEDIUM", ["restore_service"], "Export button greyed out", "Hello,\n\nThe export button is greyed out for me since the last update, though my colleague can use it. I am taking screenshots for now. Can you please check the issue?\n\n{name}"),
    (H, SALES, "MEDIUM", ["send_quote"], "Brochure for conference room displays", "Good morning,\n\nWe are renovating two meeting rooms and need a brochure and indicative pricing for 65 inch displays.\n\nRegards,\n{name}\n{company}"),
    (H, HR, "MEDIUM", ["correct_payroll"], "Overtime missing in November payslip", "Hi,\n\nSix hours of overtime are not showing in my payslip for November. Can you please check my payslip? Emp code {emp}.\n\n{name}"),
    (H, CS, "LOW", [], "Suggestion for the loyalty programme", "Hello,\n\nIt would be nice if loyalty points could be used for gift cards. Only a suggestion.\n\n{name}"),
    (H, IT, "LOW", [], "New Wi-Fi name from January", "Hello everyone,\n\nThe office wireless network will be called NEST-Corp from January. Your existing login will continue to work, and no change is needed on your side.\n\n{name}\nIT Services"),
    (H, BILL, "LOW", [], "Payment advice for {inv}", "Dear Sir/Madam,\n\nWe have transferred {amt} towards {inv}. The UTR is {utr}. This is for your information.\n\nRegards,\n{name}\n{company}"),
    (H, PROC, "LOW", [], "Updated catalogue", "Dear buyer,\n\nOur 2027 catalogue of safety shoes and gloves is ready. We supply to several plants in {city} and would be glad to be considered for future tenders.\n\n{name}\n{company}"),
]

# (partition, category, subject, [(who, hours after previous, body, priority, actions)])
THREADS = [
    (D, BILL, "Refund for order {ord}", [
        ("c", 0, "Hello,\n\nI cancelled order {ord} and was told the money would come back. Please refund {amt} to my card.\n\n{name}", "MEDIUM", ["refund_payment"]),
        ("a", 5, "Dear {name},\n\nWe have received your request and will check with the bank.\n\nSupport team", "LOW", []),
        ("c", 70, "Any update on this?\n\n{name}", "MEDIUM", ["provide_update"]),
        ("c", 48, "Still waiting for my refund.", "HIGH", ["provide_update"]),
        ("c", 30, "Hello?", "HIGH", [])]),
    (D, IT, "VPN keeps disconnecting", [
        ("c", 0, "Hi,\n\nMy VPN drops every ten minutes when I work from home. Please fix the VPN connection.\n\n{name}", "MEDIUM", ["restore_service"]),
        ("a", 3, "Hi {name}, please try the new client version and tell us how it goes.", "LOW", []),
        ("c", 20, "I installed the new client but I am still facing the same drops.", "MEDIUM", []),
        ("a", 6, "We have changed your gateway profile. The issue should not come back.", "LOW", []),
        ("c", 18, "The issue is resolved now, thanks a lot.", "LOW", [])]),
    (D, HR, "Reimbursement of travel expenses {ref}", [
        ("c", 0, "Dear HR,\n\nI submitted my travel claim {ref} for {amt}. Please process the reimbursement.\n\n{name}", "MEDIUM", ["process_payment"]),
        ("c", 96, "Following up on the claim below.", "MEDIUM", []),
        ("a", 4, "Hello {name}, the claim is with finance for approval.", "LOW", []),
        ("c", 120, "Gentle reminder. It has been over a week.", "HIGH", []),
        ("c", 48, "I need to escalate this. Who is the manager I should speak to?", "HIGH", [])]),
    (D, RET, "Faulty headphones {ord}", [
        ("c", 0, "Hi, the left side of the headphones from {ord} has no sound. Please replace them.\n{name}", "MEDIUM", ["replace_item"]),
        ("a", 8, "Hi {name}, a replacement has been shipped.", "LOW", []),
        ("c", 72, "Got the replacement. All good, you can close this.", "LOW", []),
        ("c", 100, "Sorry, the same problem is back with the new pair. Left side is silent again.", "MEDIUM", []),
        ("c", 48, "Any news?", "MEDIUM", ["provide_update"])]),
    (H, BILL, "Charged after cancellation - {ref}", [
        ("c", 0, "Dear team,\n\nMy plan was cancelled in October, yet {amt} was debited on the 1st. Kindly reverse the charge.\nRef {ref}\n\n{name}", "MEDIUM", ["refund_payment"]),
        ("c", 60, "Has anyone looked at this?", "MEDIUM", []),
        ("a", 10, "Hello {name}, we are checking with our payments team.", "LOW", []),
        ("c", 90, "It has been six days and nobody has given me a clear answer.", "HIGH", []),
        ("c", 24, "Are you there?", "HIGH", [])]),
    (H, TS, "Barcode scanner app freezes at login", [
        ("c", 0, "Hello,\n\nThe scanner app freezes at the login page on two of our handhelds. Kindly investigate the issue.\n\n{name}\n{company}", "MEDIUM", ["restore_service"]),
        ("a", 4, "Thanks {name}. Could you share the app version?", "LOW", []),
        ("c", 2, "It is version 4.2 on both devices.", "MEDIUM", []),
        ("a", 26, "A patch has been released. Please update and check.", "LOW", []),
        ("c", 20, "Updated both. Everything is working fine now. Thank you.", "LOW", [])]),
    (H, PROC, "Delivery of steel racks against {po}", [
        ("c", 0, "Dear vendor desk,\n\nWe have not received the racks ordered under {po}. Please share the delivery status.\n\n{name}\n{company}", "MEDIUM", ["provide_update"]),
        ("c", 72, "Reminder - awaiting your reply on {po}.", "MEDIUM", []),
        ("c", 72, "This is my third email about {po}. Our warehouse shift is waiting for these racks.", "HIGH", []),
        ("a", 5, "Apologies for the delay. The truck leaves tomorrow.", "LOW", []),
        ("c", 80, "Nothing has arrived yet.", "HIGH", [])]),
    (H, HR, "Full and final settlement", [
        ("c", 0, "Dear HR,\n\nMy last working day was 31 October and my settlement has not been paid. Employee code {emp}. Please process the payment.\n\n{name}", "MEDIUM", ["process_payment"]),
        ("a", 24, "Dear {name}, your settlement is under process.", "LOW", []),
        ("c", 168, "Any progress?", "HIGH", ["provide_update"]),
        ("c", 96, "Checking in again on my settlement. I have EMIs to pay.", "HIGH", []),
        ("c", 72, "Please respond.", "HIGH", [])]),
    (H, CS, "Technician did not turn up", [
        ("c", 0, "Hi,\n\nThe technician booked for my washing machine did not come this morning. Please reschedule the visit.\n{name}", "MEDIUM", ["schedule_meeting"]),
        ("a", 3, "We are sorry, {name}. A new visit is booked for Thursday.", "LOW", []),
        ("c", 55, "Nobody came today either.", "MEDIUM", []),
        ("a", 2, "The technician is on the way.", "LOW", []),
        ("c", 5, "The machine has been fixed. No further help needed.", "LOW", [])]),
    (H, IT, "Email signature not syncing", [
        ("c", 0, "Hi, my email signature does not sync to my phone. Not a big problem. Could you check the issue when free?\n{name}", "LOW", ["restore_service"]),
        ("a", 20, "Hi {name}, we will look at it this week.", "LOW", []),
        ("c", 100, "Any luck with this? No hurry.", "LOW", ["provide_update"]),
        ("a", 10, "Please toggle roaming signatures in settings.", "LOW", []),
        ("c", 3, "That worked, the problem is solved.", "LOW", [])]),
    (H, BILL, "Vendor payment pending for {inv}", [
        ("c", 0, "Dear Accounts Payable,\n\nPayment for {inv} amounting to {amt} is pending. Please release the payment.\n\n{name}\n{company}", "MEDIUM", ["process_payment"]),
        ("c", 120, "Kindly update on {inv}.", "MEDIUM", []),
        ("c", 72, "Second reminder for {inv}. Our credit period ended last week.", "HIGH", []),
        ("a", 6, "The invoice is approved and queued for the next payment run.", "LOW", []),
        ("c", 144, "The payment has still not been credited to our account.", "HIGH", [])]),
    (H, SALES, "Quote for 15 workstations", [
        ("c", 0, "Hello,\n\nPlease send a quote for 15 workstations with 32 GB memory for our {city} studio.\n\n{name}\n{company}", "MEDIUM", ["send_quote"]),
        ("a", 20, "Hi {name}, the quote will reach you soon.", "LOW", []),
        ("c", 90, "Following up on the quote.", "MEDIUM", []),
        ("a", 5, "Please find the quote attached.", "LOW", []),
        ("c", 20, "Received the quote, thank you. We will revert after an internal review.", "LOW", [])]),
]

FAKE_URGENT = [
    (D, "", "LOW", [], "URGENT!!! 70% discount on premium plans", "Act now! Get 70% off on all premium plans. Limited time offer. Use code SAVE70 before midnight.\n\nUnsubscribe"),
    (D, "", "LOW", [], "IMMEDIATE ACTION REQUIRED: Diwali mega sale", "Hurry! Our Diwali mega sale is live. Flat 50% off on home appliances. Shop now before stocks run out!"),
    (D, "", "LOW", [], "Critical: last chance to claim your voucher", "Congratulations! You have been selected for a free gift voucher. Claim your voucher today. Offer expires tonight."),
    (D, "", "LOW", [], "URGENT: lunch order", "Hi all, urgent! Tell me if you want paneer or dal for the team lunch on Thursday.\n\n{name}"),
    (D, "", "LOW", [], "Emergency offer for {company}", "Emergency price drop! Upgrade now and save 40% on cloud storage. Is your server down too often? Switch to our premium plan. Click unsubscribe to stop these emails."),
    (D, "", "LOW", [], "ASAP!!! Cricket match tickets", "Guys ASAP!!! Who is coming for the cricket match on Sunday? Reply with a thumbs up.\n{name}"),
    (H, "", "LOW", [], "FINAL WARNING: your 60% coupon", "Final warning! Your 60% off coupon expires in 3 hours. Buy one get one free on all kurtas. Order now."),
    (H, "", "LOW", [], "Top priority: pre-approved loan of Rs. 5 lakh", "Dear customer, you have a pre-approved loan offer of Rs. 5 lakh at the lowest price in the market. Apply immediately. Limited period deal. To opt out reply STOP."),
    (H, "", "LOW", [], "Urgent - office plant naming contest", "Hello everyone,\n\nUrgent business! The new plant in the lobby needs a name. Suggestions are welcome all week.\n\n{name}"),
    (H, "", "LOW", [], "Critical alert: webinar seats filling fast", "Critical alert! Only a few seats left for our webinar on preventing data breaches. Register now for early-bird pricing."),
    (H, "", "LOW", [], "URGENT URGENT cake in pantry", "Urgent!! There is chocolate cake in the pantry, first come first served.\n{name}"),
    (H, "", "LOW", [], "Your account needs immediate upgrade", "Upgrade today to our Gold membership offer and enjoy 25% cashback on every booking. Don't miss it, hurry! View in browser | Unsubscribe"),
    (H, "", "LOW", [], "Emergency! Year-end clearance", "Emergency stock clearance! Sofas and beds at up to 65% off. Sale ends Sunday. Visit our {city} showroom."),
    (H, "", "LOW", [], "Important and urgent: photo day", "Dear all, urgent reminder that the team photo is on Friday. Wear blue if you like.\n{name}"),
    (H, "", "LOW", [], "Act immediately - exclusive travel deal", "Exclusive deal for {company} staff: Goa package with 30% off for bookings this week. Book now, limited slots. Unsubscribe here."),
]

HIDDEN_CRITICAL = [
    (D, OUT, "CRITICAL", [], "Production server", "Hi,\n\nOur production server has stopped responding. Customers see a blank page on the site.\n\n{name}\n{company}"),
    (D, BILL, "CRITICAL", [], "Checkout page", "Hello,\n\nAll card payments are failing at checkout since 9 this morning. We have taken no orders since then.\n\n{name}"),
    (D, IT, "CRITICAL", [], "Odd file names", "Hello team,\n\nMost files on the finance drive have a new extension and there is a text file asking for bitcoin. It looks like a ransom note.\n\n{name}"),
    (D, IT, "CRITICAL", [], "Customer list", "Hi, I noticed that the customer data export is publicly visible through a link without any login. Names and phone numbers are exposed.\n\n{name}"),
    (D, "", "CRITICAL", [], "Smell in the basement", "Hi,\n\nThere is a strong smell of gas near the generator in the basement of the {city} office. Some people have a headache.\n\n{name}"),
    (D, OUT, "CRITICAL", [], "Billing counters", "Sir, none of our stores can bill customers. The system went down after last night's update. Queues are long.\n{name}"),
    (H, TS, "CRITICAL", [], "Table looks empty", "Hello,\n\nWhile running the cleanup script the orders table on the live database was wiped. The last backup file also does not open.\n\n{name}"),
    (H, OUT, "CRITICAL", [], "Ward monitors", "Good evening,\n\nThe patient monitoring screens in the ICU went blank ten minutes ago. Nurses are checking patients by hand.\n\n{name}\n{city} Hospital"),
    (H, IT, "CRITICAL", [], "Login from another country", "Hi,\n\nThe audit log shows somebody signed in to the admin console from an unknown location at 3 AM and created two new admin users. None of us did this.\n\n{name}"),
    (H, BILL, "CRITICAL", [], "Repeated debits", "Hello,\n\nCustomers are being charged twice for every order since the gateway change. We have about 300 complaints on social media.\n\n{name}\n{company}"),
    (H, "", "CRITICAL", [], "Lift", "Hello facilities,\n\nThe lift in tower B is stuck between floors and two people are inside. One of them says she has trouble breathing.\n\n{name}"),
    (H, OUT, "CRITICAL", [], "Conveyor", "Hello,\n\nThe main conveyor at the {city} plant will not start and the assembly line is at a standstill. 120 workers are idle.\n\n{name}"),
    (H, IT, "CRITICAL", [], "I think I made a mistake", "Hi,\n\nI got a mail that looked like it was from the bank and typed my office password and OTP on that page. Now I see mails in my sent folder that I did not write.\n\n{name}"),
    (H, OUT, "CRITICAL", [], "App for delivery partners", "Hi team,\n\nNobody in {city} is able to log in to the delivery app. Around 2,000 parcels are sitting at the hub.\n\n{name}"),
    (H, "", "CRITICAL", [], "Wiring near the canteen", "Hi,\n\nSparks are coming from the switchboard next to the canteen sink and the wall is warm. We have moved people away.\n\n{name}"),
]

DEADLINES = [
    (D, BILL, "HIGH", ["correct_billing"], "GST filing tomorrow", "Dear Finance,\n\nThe tax amount on {inv} is wrong. Please correct the invoice before 5 PM tomorrow, otherwise we miss the filing.\n\n{name}\n{company}", "+1d 17:00"),
    (D, PROC, "HIGH", ["send_document"], "Tender documents", "Hello,\n\nPlease submit the documents for tender {ref} within 48 hours, or the bid will not be considered.\n\n{name}", "+48h"),
    (D, HR, "MEDIUM", ["send_document"], "Investment proofs", "Hi all,\n\nPlease submit the documents for tax saving by next Monday.\n\nRegards,\n{name}\nHR", "nextmon 23:59"),
    (D, IT, "HIGH", ["install_software"], "Laptop for client visit", "Hi,\n\nThe demo is at the client office. I need you to install the software on my laptop by EOD today.\n\n{name}", "+0d 18:00"),
    (D, SALES, "HIGH", ["send_quote"], "Quote needed in 2 hours", "Hello,\n\nOur board decides on the supplier today. Please send the quote within 2 hours.\n\n{name}\n{company}", "+2h"),
    (D, BILL, "MEDIUM", ["process_payment"], "Payment terms {inv}", "Dear Accounts,\n\n{inv} for {amt} is due in 5 days. Kindly process the payment on time.\n\n{name}\n{company}", "+5d 23:59"),
    (H, BILL, "HIGH", ["send_invoice"], "Auditors are here", "Hi,\n\nThe auditors want the November statement by noon tomorrow. Please send the statement to me.\n\n{name}", "+1d 12:00"),
    (H, HR, "HIGH", ["send_document"], "Visa appointment", "Dear HR,\n\nMy visa file must be uploaded no later than 6 PM today. Kindly share the signed copy of my contract.\n\n{name}\nEmp {emp}", "+0d 18:00"),
    (H, PROC, "MEDIUM", ["review_document"], "Contract renewal for housekeeping", "Hello,\n\nThe housekeeping contract runs out at month end. Please review the contract by Friday.\n\n{name}", "fri 23:59"),
    (H, IT, "HIGH", ["grant_access"], "Access for new joiners", "Hi IT,\n\nFour people join us tomorrow at 9:30 AM. Please create user accounts for them before that.\n\n{name}", ""),
    (H, SALES, "HIGH", ["send_document"], "Proposal closes in three hours", "Hello,\n\nThe customer portal closes in three hours and our proposal is not uploaded. Please send the final document.\n\n{name}", "+3h"),
    (H, CS, "MEDIUM", ["update_details"], "Passport details for group booking", "Hello,\n\nWe need to change the contact details on booking {ref}. The airline accepts changes until day after tomorrow.\n\n{name}", "+2d 23:59"),
    (H, BILL, "HIGH", ["process_payment"], "Electricity bill of {city} office", "Dear Accounts,\n\nThe electricity bill of {amt} was due yesterday and is still unpaid. The board may cut supply. Please make the payment.\n\n{name}", "-1d 23:59"),
    (H, TS, "MEDIUM", ["restore_service"], "Fix needed before training", "Hi,\n\nSlides do not load in the training portal. Please resolve the issue within 3 days as a new batch starts after that.\n\n{name}", "+3d 23:59"),
    (H, GEN, "LOW", [], "Notes about last quarter's deadline", "Hi,\n\nFor the record, the deadline for the old policy survey was 15 October and we met it. Sharing this for the annual report.\n\n{name}", ""),
]

MULTI_INTENT = [
    (D, "", "MEDIUM", ["refund_payment", "reset_password", "send_invoice"], "Three things", "Hello,\n\nPlease refund my payment, reset my password and send the updated invoice.\n\n{name}"),
    (D, "", "MEDIUM", ["update_details", "send_invoice"], "Address change and bill", "Hi,\n\nKindly update my address to the new flat in {city}. Also send the bill for October.\n\n{name}"),
    (D, HR, "MEDIUM", ["approve_leave", "correct_payroll"], "Leave and payslip", "Dear HR,\n\nPlease approve my leave for two days. Also, could you check my payslip as the bonus is missing?\n\n{name}"),
    (D, "", "MEDIUM", ["replace_item", "track_order"], "Broken lamp and missing parcel", "Hi team,\n\nThe lamp from {ord} came broken, please replace it. Separately, please track my order {ord2}, it has not reached me.\n\n{name}"),
    (D, "", "MEDIUM", ["send_quote", "schedule_meeting"], "Quote and call", "Hello,\n\nPlease share a quotation for 25 chairs and schedule a call with your sales head.\n\n{name}\n{company}"),
    (D, IT, "MEDIUM", ["install_software", "grant_access"], "New joiner setup", "Hi IT,\n\n{other} joins my team soon. Please set up a laptop and grant access to the finance folder.\n\n{name}"),
    (H, "", "MEDIUM", ["cancel_service", "refund_payment"], "Stop my plan", "Hello,\n\nKindly cancel my subscription and refund the unused months, about {amt}.\n\n{name}"),
    (H, PROC, "MEDIUM", ["verify_vendor", "process_payment"], "Registration and pending dues", "Dear team,\n\n1. Please approve the vendor registration for our {city} unit.\n2. Please clear the pending dues against {po}.\n\n{name}\n{company}"),
    (H, "", "MEDIUM", ["restore_service", "install_software"], "Couple of IT things", "Hi,\n\nCan you fix the network drop in meeting room 3? I would also like you to upgrade the software on my workstation.\n\n{name}"),
    (H, "", "MEDIUM", ["send_document", "schedule_meeting", "review_document"], "Before the steering group", "Hello,\n\nPlease share the minutes of the last review, book a meeting with the design team, and review the draft budget.\n\n{name}"),
    (H, BILL, "MEDIUM", ["correct_billing", "send_invoice"], "Fix and resend {inv}", "Dear Accounts,\n\nPlease correct the tax on {inv}. Once done, resend the invoice to our {city} office.\n\n{name}\n{company}"),
    (H, "", "MEDIUM", ["reset_password", "update_details"], "Locked account and new number", "Hi,\n\nPlease unlock my account. My phone has changed too, so kindly update my mobile number.\n\n{name}"),
    (H, HR, "MEDIUM", ["provide_hr_document", "update_details"], "Letter and bank details", "Dear HR,\n\nI need an experience letter from you. Please also change my bank details before the next salary.\n\n{name}\nEmp {emp}"),
    (H, "", "MEDIUM", ["track_order", "send_invoice"], "Where is it, and the bill", "Hello, where is my order {ord}? Can you also share the receipt for it? {name}"),
    (H, "", "MEDIUM", ["replace_item", "refund_payment"], "Curtains", "Hi,\n\nOne curtain panel is torn, please exchange that panel. The shipping fee was charged by mistake, so please refund it.\n\n{name}"),
]

COMMITMENTS = [
    (D, "", "LOW", [], "Will send the numbers", "Hi {other},\n\nI will send the sales figures by Friday.\n\n{name}"),
    (D, PROC, "LOW", [], "Dispatch plan for {po}", "Dear buyer,\n\nWe will dispatch the first lot of {po} by next Monday and the rest a week later.\n\n{name}\n{company}"),
    (D, "", "LOW", [], "Re: contract draft", "Hello,\n\nOur legal team will share comments within 3 days. Thank you for your patience.\n\n{name}"),
    (D, BILL, "LOW", [], "Payment plan", "Dear team,\n\nWe'll transfer {amt} tomorrow against {inv}.\n\n{name}\n{company}"),
    (H, "", "LOW", [], "Slides", "Hey, I'll finish the slides tonight and drop them in the folder.\n{name}"),
    (H, HR, "LOW", [], "Joining formalities", "Hi,\n\nI will bring my original certificates on Wednesday.\n\n{name}"),
    (H, TS, "LOW", [], "Patch schedule", "Hello,\n\nThe team will release the patch by end of week. You do not need to do anything.\n\n{name}\n{company}"),
    (H, "", "LOW", [], "Site visit report", "Hello {other},\n\nI am going to complete the {city} site visit report by tomorrow evening.\n\n{name}"),
    (H, PROC, "LOW", [], "Samples", "Dear Sir,\n\nWe shall courier the fabric samples on Thursday. The tracking number will follow.\n\n{name}\n{company}"),
    (H, BILL, "LOW", [], "Clearing the balance", "Hello,\n\nWe commit to clear the remaining balance of {amt} by month end.\n\n{name}\n{company}"),
]

# The expected level is a best guess; the expected behaviour is a review flag.
AMBIGUOUS = [
    (D, "", "LOW", [], "Hello", "Hello?"),
    (D, "", "MEDIUM", [], "It", "It is not working again."),
    (D, "", "LOW", [], "Regarding yesterday", "As discussed, please do the needful.\n{name}"),
    (D, "", "MEDIUM", [], "problem", "there is some problem with the thing we talked about, plz check"),
    (D, "", "LOW", [], "(no subject)", "Sent from my phone"),
    (D, "", "MEDIUM", [], "Question on the plan", "Is it still on? The other team says something else.\n{name}"),
    (D, "", "LOW", [], "Fwd: Fwd: Re:", "See below and advise."),
    (D, "", "MEDIUM", [], "Not urgent but urgent", "This is not urgent, although it would be bad if it slipped.\n{name}"),
    (H, "", "LOW", [], "??", "What happened"),
    (H, "", "MEDIUM", [], "That thing", "Can you do that thing by then? You know which one.\n{name}"),
    (H, "", "LOW", [], "Your mail", "Noted."),
    (H, "", "MEDIUM", [], "Mismatch", "The numbers do not match."),
    (H, "", "LOW", [], "Update", "Changed it."),
    (H, "", "MEDIUM", [], "Regarding the account", "Somebody should look at the account. I am not sure whose job it is.\n{name}"),
    (H, "", "LOW", [], "Both", "Either is fine, or maybe both, depends on them."),
    (H, "", "MEDIUM", [], "Delay", "There may be a delay, or not. Will know later.\n{name}"),
    (H, "", "LOW", [], "ok", "ok"),
    (H, "", "MEDIUM", [], "She said no", "She said no. What do we do now?\n{name}"),
    (H, "", "LOW", [], "Old one", "Use the old one instead."),
    (H, "", "MEDIUM", [], "Is this right?", "Got this from them. Is this right? It looks a bit off."),
]

DUPLICATE_BASES = [
    (D, BILL, "MEDIUM", ["send_invoice"], "Invoice copy {inv}", "Hello,\n\nPlease send the invoice {inv} again, the earlier file does not open.\n\n{name}"),
    (D, RET, "MEDIUM", ["replace_item"], "Damaged kettle {ord}", "Hi,\n\nThe kettle in {ord} arrived with a dent. Please replace the kettle.\n\n{name}"),
    (H, IT, "MEDIUM", ["install_software"], "Scanner driver", "Hi,\n\nPlease install the scanner software on my desktop, the old one is gone after the update.\n\n{name}"),
    (H, SALES, "MEDIUM", ["send_quote"], "Price for 12 projectors", "Hello,\n\nPlease share a quote for 12 projectors with ceiling mounts for our {city} campus.\n\n{name}\n{company}"),
    (H, HR, "MEDIUM", ["provide_hr_document"], "Relieving letter", "Dear HR,\n\nI left the company in September. Please issue my relieving letter. Emp code {emp}.\n\n{name}"),
]
RESOLVED = [
    (D, BILL, "LOW", [], "Refund received", "Hi,\n\nI have received the refund of {amt}. Thank you for the help.\n\n{name}"),
    (D, OUT, "LOW", [], "Portal outage resolved", "Hello all,\n\nThe customer portal outage from this morning has been resolved. All services are back online.\n\n{name}\nIT Operations"),
    (D, IT, "LOW", [], "Access sorted", "Hi, the access issue has been sorted. You can close the ticket {tkt}.\n{name}"),
    (D, RET, "LOW", [], "Replacement arrived", "Hello, my replacement has been delivered and works well.\n{name}"),
    (H, TS, "LOW", [], "{tkt} can be closed", "Hi team,\n\nThe sync error is fixed after your patch. No further action needed on {tkt}.\n\n{name}"),
    (H, OUT, "LOW", [], "Network restored at {city}", "Dear colleagues,\n\nInternet at the {city} branch was down for two hours and is now working normally. The cable has been repaired.\n\n{name}"),
    (H, BILL, "LOW", [], "Double debit settled", "Hello,\n\nThe extra {amt} that was debited has been credited back to my account. Thanks for sorting it out.\n\n{name}"),
    (H, HR, "LOW", [], "Payslip corrected", "Hi, I got the corrected payslip and the amount is right now. Thanks!\n{name}"),
    (H, IT, "LOW", [], "Printer works", "The printer issue is resolved, somebody replaced the drum. Cheers.\n{name}"),
    (H, PROC, "LOW", [], "Goods received against {po}", "Dear Sir,\n\nAll items under {po} have been received and the matter is closed from our side.\n\n{name}\n{company}"),
]
