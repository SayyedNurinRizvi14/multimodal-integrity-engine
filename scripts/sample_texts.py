"""Text content of the synthetic evaluation dataset.

All companies, people and figures are fictional. Relationships between the
files (copies, paraphrases, cross-format reuse, template text) are built in
deliberately and recorded in sample_submissions/dataset_manifest.json.
"""

# Shared case prompt (~150 words). Six submissions start with it verbatim,
# exactly as students in a real case competition paste the question in.
CASE_PROMPT = [
    "Case Prompt - Campus Case Challenge 2026, Round 1.",
    "Read the case carefully before you begin.",
    "BharatBasket is a mid-sized grocery delivery company operating in six Indian cities.",
    "Over the last four quarters its order volume has grown by 38 percent, but its operating "
    "margin has fallen from 4.1 percent to 1.2 percent.",
    "Customer complaints about late deliveries have doubled, and the company is losing riders "
    "to competitors that pay higher incentives.",
    "The board has asked the leadership team for a plan that restores profitability within "
    "eighteen months without slowing growth.",
    "Your task is to diagnose the main causes of the margin decline, propose no more than three "
    "priority initiatives, and explain how each initiative will be measured.",
    "Answers must not exceed 1,000 words.",
    "All figures in the case are fictional and provided for evaluation only.",
    "Cite any external sources you use.",
]

# ---------------------------------------------------------------- p01 (source)
P01_PAGE1 = [
    "Team Aarav - Submission.",
    "I looked at the numbers first and the story is fairly clear. BharatBasket did not lose its "
    "margin because customers stopped paying; it lost it in the last mile.",
    "Delivery cost per order went up from 41 rupees to 58 rupees in a year, while the average "
    "basket barely moved. That gap alone eats almost the whole 2.9 point margin drop.",
    "Why did the last mile get so expensive? Three things happened at once. The company opened "
    "dark stores in new suburbs before demand there was dense enough, so riders drive long empty "
    "loops. Peak-hour orders are dispatched one by one because the app promises 15 minutes, which "
    "kills batching. And riders who quit are replaced with new riders who are slower for their "
    "first month.",
]
P01_PAGE2 = [
    "Our first initiative is to pause expansion and fix density. We would merge the eleven weakest "
    "dark stores into seven, keeping every customer within a four kilometre radius, and only open "
    "a new store once a catchment crosses 900 orders a day for three straight weeks.",
    "The second initiative is smart batching during peaks. Instead of a hard 15 minute promise we "
    "would show customers a 15 to 25 minute window and let the dispatcher pair orders heading the "
    "same way, which our rough model says lifts orders per rider hour from 2.1 to 2.9.",
    "The third initiative is a rider loyalty ladder: a weekly bonus that grows after the fourth, "
    "eighth and twelfth week on the platform, paid for by the savings from lower churn.",
    "We will track three numbers every week: delivery cost per order, orders per rider hour and "
    "rider churn. If cost per order is not below 48 rupees by month nine, we would revisit the "
    "store plan.",
]

# --------------------------------------------------------- p02 (exact copy)
P02_OWN = [
    "Submission by Team Kabir.",
    "We think the margin problem is mainly an operations problem rather than a pricing problem, "
    "and our plan focuses on three changes.",
]
# p02 copies P01_PAGE2 paragraphs 1-3 verbatim (see build script).

# ---------------------------------------------------------------- p03 (source)
P03 = [
    "Electric Vehicle Charging in Tier-2 Indian Cities - Market Note.",
    "Most of the conversation about electric two-wheelers is about the vehicles, but the harder "
    "problem is where people charge them.",
    "In cities like Indore, Nagpur and Coimbatore, most riders live in apartments without a "
    "private parking spot, so home charging is simply not an option for them.",
    "Public chargers are also clustered on highways and in malls, far away from the "
    "neighbourhoods where delivery riders actually spend their day.",
    "We estimate that a battery swapping station placed next to a busy market can serve around "
    "180 swaps a day, and it breaks even in roughly fourteen months if each swap costs the "
    "rider forty rupees.",
    "Our recommendation is to partner with neighbourhood petrol pumps, because they already have "
    "the land, the power connection and the footfall.",
    "Policy support matters too. State subsidies currently favour fixed chargers, and we argue "
    "that swapping stations should get the same capital subsidy per kilowatt of capacity.",
    "If that happens, we expect swapping to become the default for commercial two-wheelers "
    "within three years.",
]

# -------------------------------------------------------- p04 (external copy)
P04 = [
    "Solar Microgrids for Rural Electrification - Term Paper.",
    "A solar microgrid is a small, local electricity network that generates power from solar "
    "panels, stores it in batteries, and distributes it to a cluster of homes and businesses "
    "that are not connected to the main grid.",
    "Microgrids are usually sized between ten and five hundred kilowatts and can operate "
    "independently or alongside the national grid.",
    "The main cost components are the solar array, the battery bank, the inverters and the "
    "local distribution wiring, and batteries typically make up the largest share of "
    "replacement costs over the life of the system.",
    "Pay-as-you-go billing through mobile money allows households to buy electricity in small "
    "amounts, which has made microgrids financially viable in many low-income regions.",
    "In my view the biggest open question is maintenance, because villages rarely have trained "
    "technicians nearby.",
]

# ------------------------------------------------------ p05 (template + own)
P05 = [
    "Answer by Team Meher.",
    "Everyone will talk about riders, so let me look at the other side of the equation: what "
    "customers pay.",
    "BharatBasket charges a flat 25 rupee delivery fee whether you order a single packet of "
    "milk or a full week of groceries. That's why small baskets are loss-making.",
    "Our first idea is a membership at 149 rupees a month with free delivery above 199 rupees, "
    "which pushes people to consolidate orders. Competitors that did this saw basket sizes rise "
    "by about a fifth.",
    "Second, private label staples. Rice, atta and oil under BharatBasket's own brand can carry "
    "an eight to ten point higher gross margin than national brands.",
    "Third, a small-cart fee for orders under 99 rupees, shown clearly before checkout so it "
    "doesn't feel like a trick.",
    "We'd measure average order value, member retention after ninety days and private label "
    "share of sales. Honestly, the membership is the risky bet; the other two are almost "
    "guaranteed wins.",
]

# --------------------------------------------------------------- d07 (source)
D07 = [
    "Rethinking the Loyalty Programme at Tulsi Mart.",
    "Tulsi Mart runs 42 supermarkets across Gujarat and its points programme has 1.3 million "
    "members, but fewer than one in five of them redeemed anything last year.",
    "The problem is that points expire after six months and the redemption catalogue is full of "
    "kitchen gadgets that nobody wants.",
    "Shoppers told us in interviews that they would rather get instant discounts at the billing "
    "counter than collect points for a pressure cooker.",
    "We propose replacing points with personalised weekly coupons based on each member's "
    "purchase history, delivered through WhatsApp.",
    "A pilot in six stores in Vadodara raised repeat visits by eleven percent in eight weeks, "
    "while the discount cost stayed below one percent of sales.",
    "The data team should also stop measuring sign-ups and start measuring the share of revenue "
    "that comes from active members.",
]

# ---------------------------------------------------------- d08 (paraphrase)
D08 = [
    "A New Approach to Customer Rewards at Tulsi Mart.",
    "The retailer operates forty-two stores in Gujarat, and although 1.3 million shoppers are "
    "enrolled in its rewards scheme, under twenty percent of them used their points in the "
    "previous year.",
    "This happens because rewards lapse after half a year and the gift catalogue mostly offers "
    "household appliances that customers do not care about.",
    "During conversations with us, customers said they prefer an immediate price cut at the "
    "checkout over saving up points for a cooker.",
    "Our suggestion is to swap the points system for tailored coupons each week, built from every "
    "member's buying history and sent over WhatsApp.",
    "When this was tested in six Vadodara outlets, return visits grew by eleven percent over two "
    "months and the cost of discounts remained under one percent of revenue.",
    "Analysts should stop tracking how many people join and instead track how much revenue active "
    "members generate.",
]

# ------------------------------------------------------ d09 (template + own)
D09 = [
    "Response from Team Ishita.",
    "We spent a weekend talking to eleven delivery riders in Pune, and the thing they kept "
    "repeating was not the pay rate, it was the waiting.",
    "Riders sit outside a dark store for twenty minutes between orders, unpaid, and then get "
    "penalised if a single delivery is late.",
    "So our first initiative is a guaranteed hourly minimum during login hours, funded by cutting "
    "the joining bonus that mostly attracts people who leave within a month.",
    "Second, we'd give every rider a fixed home zone so they learn the lanes, the buildings and "
    "the security guards. Our riders said this saves them three or four minutes a drop.",
    "Third, a simple rest area with water and charging points at each dark store. It's cheap, "
    "and it signals respect.",
    "Success for us means 90-day rider retention going from 35 percent to 55 percent, and "
    "on-time delivery above 92 percent.",
]

# ------------------------------------------------------ d10 (template + own)
D10 = [
    "Team Rohan's answer.",
    "One number in the case stood out to us: wastage. Fresh produce is a quarter of "
    "BharatBasket's orders, and in a business like this anywhere from six to nine percent of "
    "fruit and vegetables usually gets thrown away.",
    "Every kilo of spoiled tomatoes is pure margin loss, so we'd start there rather than with "
    "riders or pricing.",
    "Initiative one is demand forecasting per dark store per day, using last year's sales, "
    "weather and local festivals. Even a basic model beats the current manual ordering.",
    "Initiative two is a 6 pm markdown: produce that won't last until tomorrow goes on a "
    "visible discount shelf in the app.",
    "Initiative three is buying directly from farmer producer organisations near Nashik, which "
    "cuts one middleman and a day of transit.",
    "We'd measure wastage as a percentage of fresh sales every week. Our target is to halve it in "
    "a year, which by our maths adds about 0.8 points of margin on its own.",
]

# ---------------------------------- d11 (template + LLM-generated answer)
# Generated with a large language model in its default assistant style to act
# as the positive example for the AI-generation detector (ground truth: AI).
D11 = [
    "Executive Summary.",
    "In today's highly competitive quick-commerce landscape, BharatBasket faces a multifaceted "
    "challenge that requires a holistic and strategic response.",
    "It is important to note that the decline in operating margin is driven by a combination of "
    "rising last-mile costs, suboptimal network design, and increasing workforce attrition.",
    "To address these challenges, we propose three strategic initiatives that will enhance "
    "operational efficiency, foster customer loyalty, and ensure sustainable growth.",
    "First, BharatBasket should leverage advanced data analytics to optimize its dark store "
    "network, ensuring that each location operates at an efficient level of utilization.",
    "Furthermore, the company should implement a comprehensive rider engagement program that "
    "empowers delivery partners and fosters a sense of belonging within the organization.",
    "Moreover, by introducing a robust customer subscription model, BharatBasket can drive "
    "higher order frequency while seamlessly enhancing the overall customer experience.",
    "Each initiative will be measured through clearly defined key performance indicators, "
    "including cost per order, rider retention rate, and customer lifetime value.",
    "Additionally, it is crucial to establish a cross-functional governance structure that "
    "ensures alignment among all stakeholders.",
    "In conclusion, by embracing a data-driven and customer-centric approach, BharatBasket can "
    "navigate the evolving market dynamics and pave the way for long-term profitability.",
]

# ------------------------------------------------- d12 (independent original)
D12 = [
    "Food Waste in Our College Canteen - A Small Study.",
    "I counted plates. For two weeks in September, my friend Sana and I stood near the wash area "
    "of the main canteen at lunch and noted how much food came back.",
    "On an average day about 31 kilos of rice, dal and sabzi went into the bin. That's roughly "
    "120 full meals.",
    "Most of it wasn't bad food. Students simply took the full thali when they only wanted half, "
    "because a half plate didn't exist on the menu.",
    "We asked the canteen manager, Mr. Joshi, to try a half-thali at 35 rupees for one week. He "
    "was sceptical, but he agreed.",
    "Waste dropped to 19 kilos a day. Revenue barely changed, because more people came back for "
    "a second small helping instead of leaving.",
    "I'm not claiming our numbers are perfect - we missed two days because of exams - but the "
    "direction is clear, and it cost nothing to try.",
]

# -------------------------------------------------------- video narrations
# v13 reads two sentences of p03 word for word (cross-modal duplication).
V13 = [
    "Hi, this is our pitch for the sustainability track.",
    P03[4],
    P03[5],
    "Thank you for listening.",
]
V14 = [
    "Hello judges, we are Team Nova.",
    "We built a study planner for students who travel two hours a day on local trains.",
    "The app downloads short lessons at night on home wifi, so students can learn offline "
    "between stations.",
    "In our pilot with forty students, average daily study time went up by twenty six minutes.",
]
