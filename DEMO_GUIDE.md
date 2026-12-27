# FirstGear Driving School — 5-Minute Hackathon Demo Workflow

Follow these exact scenes from the **Odoo Problem Statement PDF** to wow the judges:

### Scene 1: "A nervous beginner calls" (`staff@firstgear.in` / `Desk#Shift47!Km`)
1. Open **Enquiries & Trials** — show walk-in, call, and WhatsApp leads with trial lesson tags.
2. Click **Convert & Enroll** on a lead → watch it create the Learner, Enrollment, GST Invoice, and Licence Record with **zero re-entry**.
3. Open **Learners & Docs** → **Full History** → show reusable private documents & sign the digital enrollment form with the touch canvas pad.

### Scene 2: "The 7 AM rush" (`aarav@firstgear.in` / `Wheel#Lane63!Tr` or `admin@firstgear.in`)
1. Open **Lesson Schedule** → click **Book Lesson**.
2. Toggle **Request a woman instructor** → click **Check Free Instructors & Vehicles** → only conflict-free women instructors (Priya, Anjali, Kavita) and free vehicles appear.
3. Point out the 45m/30m/60m duration logic, 6 AM–8 PM guard, `<3h` cancellation deduction warning, and **Send 24h Reminders**.

### Scene 3: "Clutch, brake and the hill start" (`rohit.inst@firstgear.in` / `Clutch#Road58!Zp` & `rajesh.parent@firstgear.in` / `Guard#View74!Hn`)
1. As Instructor, open **Progress Tracking** (Aarav) — show **Steering 4/5** vs **Reverse Parking 2/5 & Hill Start 2/5**. Any replacement instructor immediately sees this handover note.
2. Switch to **Parent (Rajesh)** — read-only dashboard shows Aarav's progress, mock tests & balance due (protected by backend `consent_granted` check!). Optionally sign in as **Parent (No Consent)** (`sunita.parent@firstgear.in` / `Guard#View74!Hn`) to prove access is blocked until consent is granted.
3. Switch to **Learner (Aarav)** → **Theory & Mock Tests** → start **Road Signs Rapid Fire** to show live SVG Indian road signs, countdown timer, and instant explanation review.

### Scene 4: "From learner's licence to test day" (`admin@firstgear.in` / `Apex#Route92!Qx`)
1. Open **Licence & RTO** — highlight the amber **Expiry Alert** (Pooja Kulkarni: 18 days left!).
2. Click **Book RTO Test** on Sneha (LL issued 12 days ago) with a date next week → backend **blocks** it citing the mandatory 30-day rule!
3. Highlight the **Practice Car** column (`CAR-07`) automatically assigned for test day.

### Scene 5: "Car 7 won't start!" (`admin@firstgear.in`)
1. Open **Fleet & Breakdowns** — show **18 vehicles**, expiry chips, and `CAR-07` flagged with 3 breakdowns.
2. Click **Breakdown** on `CAR-07` → enter *"Won't start at 6:15 AM"* → affected upcoming lessons appear immediately with **1-click Reassign** dropdowns (notifying learner & instructor automatically!).
3. Open **Traffic Fines** tab → show the ₹1,000 red-light e-challan **automatically traced to Rohit Patil**.

### Scene 6: "The owner, at the end of the month" (`admin@firstgear.in`)
1. Open **Fees, GST & Payouts** → click **View / Print** on an invoice → show **School Fee**, **Configurable GST**, and **Govt RTO Fee (separate, no GST)**.
2. Click **Calculate Instructor Payouts** → exact hours taught × hourly rate.
3. Open **Dashboard** → show KPIs, 7-day revenue trend, payment donut, revenue by course, first-attempt pass rate, enquiry conversion rate → click **Export CSV**.
