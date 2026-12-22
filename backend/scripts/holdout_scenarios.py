"""Second, fresh holdout. Written after round 1 was evaluated and BEFORE any resulting change.

Never use these texts to adjust rules, prototypes or thresholds. Same tuple layout as demo_scenarios.py.
"""
from scripts.demo_scenarios import BILL, CS, GEN, H, HR, IT, OUT, PROC, PS, RET, SALES, TS

CRITICAL = [
    (H, "", "CRITICAL", [], "Forklift", "Hi,\n\nA forklift tipped over in bay 4 and the driver's leg is pinned under it. We cannot lift it.\n\n{name}"),
    (H, "", "CRITICAL", [], "Boiler room", "Hello,\n\nPressure on boiler 2 is far above the red mark and the relief valve is not opening. Everyone has come out of the building.\n\n{name}"),
    (H, "", "CRITICAL", [], "Visitor", "Hi, a visitor fainted at reception and is not waking up. We do not have a first aider on this floor.\n{name}"),
    (H, "", "CRITICAL", [], "Water in the basement", "Hello,\n\nThe basement is flooding and the water has reached the main electrical panel.\n\n{name}"),
    (H, IT, "CRITICAL", [], "Strange transfers", "Hello,\n\nThree transfers of {amt} went out of the company account last night. Nobody in finance approved them.\n\n{name}"),
    (H, IT, "CRITICAL", [], "Lost laptop", "Hi,\n\nMy laptop was stolen from the cab. It has the full patient list on it and the disk was not encrypted.\n\n{name}"),
    (H, IT, "CRITICAL", [], "Salary sheet", "Hi, somebody has posted our entire salary sheet with bank account numbers on a public forum.\n{name}"),
    (H, IT, "CRITICAL", [], "Source code", "Hello,\n\nOur private repository including the payment keys became visible to the whole internet this afternoon.\n\n{name}"),
    (H, TS, "CRITICAL", [], "Storage array", "Hi team,\n\nTwo disks in the storage array died together and none of the invoices from this year can be opened any more. There is no copy elsewhere.\n\n{name}"),
    (H, OUT, "CRITICAL", [], "Ticket gates", "Hello,\n\nThe gates at every metro station in {city} have stopped opening. Passengers are stuck on the platforms.\n\n{name}"),
    (H, OUT, "CRITICAL", [], "Calls not connecting", "Hi,\n\nThe emergency helpline rings once and then drops. This has been the case for all callers since 6 AM.\n\n{name}"),
    (H, OUT, "CRITICAL", [], "Cold store", "Hello,\n\nThe vaccine cold store is at 19 degrees and climbing. Compressors will not come on.\n\n{name}"),
    (H, OUT, "CRITICAL", [], "Trading screen", "Hello,\n\nClients see zero balance in their accounts and orders are rejected. The market is open.\n\n{name}\n{company}"),
    (H, OUT, "CRITICAL", [], "Payments page", "Hi,\n\nShoppers reach the last step and get a white screen. Not a single sale has gone through today.\n\n{name}\n{company}"),
    (H, TS, "CRITICAL", [], "Dosage values", "Hello,\n\nAfter the update the infusion pump software shows ten times the prescribed dose. One nurse noticed it in time.\n\n{name}"),
]
FAKE_AND_CALM = [
    (H, "", "LOW", [], "EMERGENCY meeting about biscuits", "Emergency! We are out of the good biscuits. Vote for a new brand on the pantry board.\n{name}"),
    (H, "", "LOW", [], "Act today: flat 40% off on office chairs", "Biggest offer of the season. Flat 40% off on ergonomic chairs, free shipping. Hurry, offer valid till Sunday. Unsubscribe"),
    (H, "", "LOW", [], "URGENT: win a trip to Goa", "You have won a lucky draw entry! Claim your free gift by filling the form. Limited period offer."),
    (H, "", "LOW", [], "Critical update to our menu", "Hi all, the canteen will serve dosa on Tuesdays from next month. Critical news for some of us!\n{name}"),
    (H, "", "LOW", [], "Protect your servers today", "Is ransomware keeping you awake? Our premium plan keeps your data safe. Sign up now for a free trial. Unsubscribe any time."),
    (H, HR, "LOW", [], "Fire drill on Thursday", "Dear all,\n\nA fire drill will take place on Thursday at 11 AM. When the alarm rings, walk to the parking area. There is no real fire.\n\n{name}"),
    (H, IT, "LOW", [], "Phishing awareness course", "Hello,\n\nThe annual course on phishing and data breaches is now online. It takes twenty minutes.\n\n{name}\nIT"),
    (H, OUT, "LOW", [], "Planned downtime", "Hello,\n\nThe HR portal will be offline on Saturday night for planned maintenance. No action is needed.\n\n{name}"),
    (H, GEN, "LOW", [], "Article on hospital outages", "Hi, I enjoyed this article on how a hospital recovered from a server failure in 2019. Sharing for weekend reading.\n{name}"),
    (H, OUT, "LOW", [], "Last night's incident closed", "Hello,\n\nThe payment gateway failure of last night was fixed at 2 AM. All transactions are going through normally.\n\n{name}"),
    (H, "", "LOW", [], "First aid volunteers", "Hi everyone, we have two new first aid volunteers on the third floor. Thank you both.\n{name}"),
    (H, "", "LOW", [], "Fire sale at the book club", "Hi, the book club is giving away old novels. It is a fire sale, everything must go!\n{name}"),
]
REQUESTS = [
    (H, HR, "MEDIUM", ["approve_leave"], "Time off in January", "Dear Sir,\n\nI wish to take leave from 11 to 15 January for my brother's wedding. Please approve my leave.\n\n{name}"),
    (H, HR, "MEDIUM", ["correct_payroll"], "PF number", "Hi,\n\nMy PF contribution is missing from the last payslip. Could you please check the payroll entry?\n\n{name}"),
    (H, HR, "LOW", [], "New holiday calendar", "Hello all,\n\nThe holiday calendar for 2027 is on the intranet. Happy planning.\n\n{name}"),
    (H, BILL, "MEDIUM", ["send_invoice"], "Bill for November", "Hello,\n\nKindly email the bill for November to our new finance manager.\n\n{name}\n{company}"),
    (H, BILL, "MEDIUM", ["refund_payment"], "Extra amount paid", "Hello,\n\nWe paid {inv} twice by mistake. Please refund the extra {amt}.\n\n{name}\n{company}"),
    (H, IT, "MEDIUM", ["reset_password"], "Cannot sign in", "Hi,\n\nI forgot my mail password after the holidays. Please reset the password for me.\n\n{name}"),
    (H, IT, "MEDIUM", ["grant_access"], "Read rights on the audit folder", "Hi, could you give me access to the audit folder? My manager has agreed.\n{name}"),
    (H, SALES, "MEDIUM", ["send_quote"], "Rates for bulk order", "Hello,\n\nWe plan to buy 300 water bottles with our logo. Please share your best quotation.\n\n{name}\n{company}"),
    (H, SALES, "MEDIUM", ["schedule_meeting"], "Walkthrough of your product", "Hello,\n\nPlease arrange a call where your team can show us the reporting module.\n\n{name}\n{company}"),
    (H, RET, "MEDIUM", ["replace_item"], "Torn backpack", "Hi,\n\nThe strap of the backpack in {ord} tore on the first day. Please replace the bag.\n\n{name}"),
    (H, PROC, "MEDIUM", ["verify_vendor"], "Empanelment as supplier", "Dear Sir,\n\nWe supply laboratory glassware across {city}. Please register our firm as a supplier.\n\n{name}\n{company}"),
    (H, PS, "LOW", [], "Two languages at once", "Hello, can the app show the menu in Hindi and English at the same time?\n{name}"),
    (H, TS, "MEDIUM", ["restore_service"], "Charts look wrong", "Hello,\n\nPie charts in the monthly report overlap each other since the new version. Please look into the issue.\n\n{name}"),
    (H, CS, "MEDIUM", ["update_details"], "Mobile number changed", "Hello, I have a new SIM. Kindly update my phone number on the membership.\n{name}"),
    (H, "", "MEDIUM", ["send_document", "schedule_meeting"], "Review prep", "Hi,\n\nPlease send the sales report for October and set up a meeting with the regional heads.\n\n{name}"),
    (H, "", "MEDIUM", ["cancel_service", "send_invoice"], "Closing our account", "Hello,\n\nPlease cancel our subscription. Also send the final invoice.\n\n{name}\n{company}"),
    (H, "", "LOW", [], "Will share the plan", "Hi {other}, I will share the project plan by Thursday.\n{name}"),
    (H, BILL, "LOW", [], "Settlement on Friday", "Dear team,\n\nWe will clear {inv} on Friday.\n\n{name}\n{company}"),
]
DATED = [
    (H, BILL, "HIGH", ["process_payment"], "Rent for {city} office", "Dear Accounts,\n\nThe landlord wants the rent by 4 PM today, otherwise he will charge a penalty. Please release the payment.\n\n{name}", "+0d 16:00"),
    (H, PROC, "HIGH", ["send_document"], "Bid bond", "Hello,\n\nThe bid closes tomorrow at 3 PM and we will be disqualified without the bond. Please send the document.\n\n{name}", "+1d 15:00"),
    (H, HR, "MEDIUM", ["send_document"], "Insurance forms", "Hi all,\n\nPlease submit the documents for the family insurance within 10 days.\n\n{name}", "+10d 23:59"),
    (H, IT, "HIGH", ["restore_service"], "Projector for the board", "Hi,\n\nThe board meets in 3 hours and the projector shows no picture. Please fix the problem before that.\n\n{name}", ""),
    (H, GEN, "LOW", [], "Old deadline", "Hello, just noting that the entries for the art contest closed on 2 November. Winners are on the notice board.\n{name}", ""),
]
UNCLEAR = [
    (H, "", "LOW", [], "Hmm", "Not sure about this one."),
    (H, "", "LOW", [], "Re: Re:", "Same as before."),
    (H, "", "LOW", [], "This", "Do we need this?"),
    (H, "", "LOW", [], "Them", "They called again."),
]
RESOLVED = [
    (H, RET, "LOW", [], "Got the new toaster", "Hi, the replacement toaster arrived and works fine now. Thanks.\n{name}"),
    (H, IT, "LOW", [], "All good with the VPN", "Hello, the VPN issue is fixed. You may close {tkt}.\n{name}"),
]
THREADS = [
    (H, RET, "Refund for returned jacket {ord}", [
        ("c", 0, "Hello, I returned the jacket from {ord} last week. Please refund {amt}.\n{name}", "MEDIUM", ["refund_payment"]),
        ("c", 75, "Any news about my money?", "MEDIUM", []),
        ("c", 60, "I have written twice already. Nobody replies.", "HIGH", []),
        ("a", 5, "Sorry for the wait. The refund is on its way.", "LOW", []),
        ("c", 48, "The refund has been credited. Thank you.", "LOW", [])]),
    (H, IT, "Docking station does not charge", [
        ("c", 0, "Hi, my docking station does not charge the laptop. Please check the problem.\n{name}", "MEDIUM", ["restore_service"]),
        ("a", 6, "Please try another cable.", "LOW", []),
        ("c", 20, "Tried two cables, no difference.", "MEDIUM", []),
        ("a", 4, "We will bring you a new dock.", "LOW", []),
        ("c", 24, "New dock works perfectly now, thanks.", "LOW", [])]),
]
