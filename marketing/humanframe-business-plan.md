# HumanFrame Robotics business plan

**Team decision proposal • 17 November 2026 • Planning horizon: next 12 months**

## The decision we should make

HumanFrame Robotics should start by testing a **modular robotic neck and motion-control kit for robotics developers, HRI laboratories and small robot companies**. We should earn early revenue through paid integration projects and small hardware batches, then standardize the parts customers repeatedly buy. Dementia care should be a parallel customer-discovery effort with a small, protected budget. A complete care robot becomes a commercial product only if supervised trials show a useful advantage over simpler alternatives and a buyer will pay for it.

Our first business question is: **Will a team pay us to remove the time, uncertainty and maintenance involved in building expressive head motion?** Our care question is different: **Can a robot make a specific daily activity easier or more worthwhile for residents and staff?** A successful neck product does not prove a dementia-care business, and a moving head is not necessarily required to solve a care problem.

This plan assumes an early-stage, US-focused company with a small founding team. Prices, budgets, sales volumes and performance thresholds below are proposed tests, not existing revenue, commitments or validated specifications. Team capacity, location and available cash should be entered before spending is approved. The immediate objective is three paid design partners and evidence for a repeatable product, rather than a broad consumer launch.

## 1 Company direction and positioning

**Mission:** Help robotics teams build useful, understandable interactions between people and machines.

**Initial public description:** “HumanFrame Robotics is developing modular neck systems and motion software for teams building interactive robots. We are recruiting design partners to test integration, reliability and expressive movement.”

Use **HumanFrame Robotics** consistently as the company brand. Use **HumanFrame Neck Development Kit** as a descriptive working product name. Keep FRED as the care-research demonstrator. If the team retains Alp for a future complete robot, explain that relationship on one product roadmap; do not present three unrelated businesses.

The existing repository contains an early CM5/Pico robot platform with conversation, displays, reminders and two servo-control channels. The hardware review still has unresolved power, calibration, camera and mechanical-fit checks. We can demonstrate what works, but cannot yet market a production-ready neck or validated care system. The earlier broad Alp consumer-platform direction should remain a future option; it should not determine current spending without customer evidence.

Allocate approximately 70% of team effort to the neck product and paid integrations, 20% to sales and partnerships, and 10% to care discovery. These are prioritization limits, not separate departments. Do not simultaneously launch a consumer robot, medical product, custom engineering agency and component catalog.

## 2 Customers and the problems worth solving

| Customer | Problem to validate | User and buyer | Evidence needed |
|---|---|---|---|
| University HRI labs | Custom heads take too long to build, calibrate and reproduce across experiments | User: researcher; buyer: PI or lab manager with procurement | Recent build history, documented integration hours, available project budget |
| Small social-robot or service-robot companies | Head movement and cable routing delay their own product development | User: mechanical or controls engineer; buyer: engineering lead | A real integration deadline, required volume and willingness to outsource |
| Robotics educators and advanced builders | Existing assemblies are difficult to set up or repair | User: instructor or builder; buyer: department or individual | Repeated use, support needs and price sensitivity |
| Memory-care or adult-day providers | Staff may struggle to deliver repeatable, engaging activities within available time | User: resident and activity staff; buyer: administrator or program director | Observed workflow, a named budget holder and a measurable improvement |

Start with labs and small companies that are **already building an interactive head**, have a project within six months, and can share their load and interface requirements. A person who likes robots but has no planned purchase is a community contact, not a sales opportunity.

For care, interview frontline staff, administrators, family caregivers, occupational therapists and people living with dementia where participation is appropriate and supported. Their priorities may differ. Residents need dignity, choice and comfortable experiences; staff need workable routines; administrators need a defensible purchase and manageable maintenance.

## 3 The initial product and its differentiation

The proposed development kit combines the assembled neck, matched controller, documented power requirements, mounting drawings, calibration procedure, example behaviors and a Python interface. Add ROS 2 support when design partners require it. Include a small, versioned set of motions such as looking toward a target, nodding and returning to neutral. Basic motion should work locally without a subscription or cloud connection.

Begin with the existing two-axis concept unless interviews establish that a third axis is essential. Freeze one supported payload and mounting envelope rather than promising compatibility with every robot head. A useful specification must describe payload mass **and center-of-mass offset**, travel, speed, repeatability, noise under defined conditions, duty cycle, cable bend limits, power, mounting and service procedure.

The competitive promise to test is **faster integration with predictable, documented motion**. “Human-like,” “AI-powered” and “affordable” are too broad to establish an advantage. Quiet movement, accessible cable routing, repairability and consistent calibration may be valuable, but customers must tell us which matters enough to buy.

Proposed engineering acceptance work:

- Give three external engineers the same installation task. Target first controlled motion in under 60 minutes using only supplied instructions, then compare total integration time against their existing approach.
- Bench-test at the declared payload and duty cycle. Start with a 10,000-cycle screening test; choose meaningful lifetime tests from customer usage and failure analysis. Screening is not a lifetime rating.
- Measure noise at a specified distance and background level; publish measured results rather than an unsupported “silent” claim.
- Test startup, power loss, communications loss, reconnect, mechanical stops, cable strain and recovery. Document whether loss of power causes the head to drop.
- Log failures and replacement time. Set shipping limits only after appropriate engineering review; hobby PWM control without measured feedback is not evidence of safety-rated motion.

The current hardware compatibility findings must be closed before external powered trials. Include pinch-point protection, a physical disconnect and a clear operating envelope. The current disabled-servo setting remains appropriate until calibration is complete.

## 4 Competition and the choice buyers already have

| Alternative | Why a customer might choose it | What HumanFrame must demonstrate |
|---|---|---|
| DIY servos, brackets and printed mechanisms | Low component cost and complete customization | Enough engineering time saved to justify buying a finished assembly |
| Interbotix turret and pan-tilt kits | Existing modular mechanisms and developer ecosystem | A specific advantage for expressive heads, mounting, acoustics or serviceability [1] |
| Reachy Mini | A complete expressive developer robot; listed at $399 Lite and $499 Wireless | A reason to buy a standalone neck at a higher price, such as integration into the customer's existing body or a different load envelope [2] |
| Tablet, speaker and existing staff-led activities | Familiar workflows with little moving hardware | A measurable care benefit attributable to the robot, after including setup and supervision time |
| Joy for All companion pets | An established, simpler engagement product for older adults | A distinct customer job that justifies added complexity and cost [3] |

Prices are vendor snapshots checked 17 November 2026 and may change. These alternatives are not identical products. They nevertheless constrain buyers' willingness to pay. We should benchmark at least one relevant purchased kit and the customer's current build before claiming superiority.

Our defensibility would come from reliable assemblies, integration drawings, test data, control software, repair processes and repeat customers. Two servos and a printed bracket alone are readily copied. Publish interface documentation and useful examples; decide CAD licensing deliberately. Check third-party licenses and ownership of employee, contractor and university contributions before commercialization.

## 5 Revenue model and pricing experiments

Use **hardware sales plus scoped integration services** first. Keep services tightly related to the same neck platform so each engagement improves the standard product. Do not fund the company through open-ended customization at an untracked hourly loss.

| Offer | Proposed price test in USD | Scope and commercial rule |
|---|---:|---|
| Standard development kit | $900–$1,500; model below uses $1,250 | Hardware, controller, calibration, documentation and defined onboarding; exclude unspecified head, displays and cloud services |
| Design-partner engagement | $2,000–$5,000; model uses $2,500 | Six to eight weeks, loaner or separately quoted hardware, defined mounting/interface deliverable, capped support and acceptance criteria |
| OEM integration | Quote after qualification | Paid engineering milestones, agreed volume bands, lead time, change control and supply obligations |
| Optional support | Test only after repeated demand | Defined response hours, training or maintenance; no mandatory fee for basic motion |
| Future care-site service | No committed launch price | Only after workflow validation; test a paid site pilot and later compare purchase versus lease including training and maintenance |

These prices are hypotheses, particularly because a complete Reachy Mini can cost less than our proposed neck kit. If customers cannot identify a valuable difference, reduce scope or costs, choose another segment, or stop the standalone product.

For each paid pilot, state the deliverables, support cap, loaner return conditions, customer responsibilities, data permissions and outcome review date. Separate prototype evaluation terms from production warranties. Agree any cancellation and refund terms before taking money. A letter of interest helps discovery; a funded purchase order or collected pilot payment is stronger demand evidence.

Do not assume recurring software revenue, insurance reimbursement or the sale of resident data. Subscription revenue needs an ongoing service customers actually use and choose to renew.

## 6 Unit economics and a realistic first-year model

Illustrative cost model for one $1,250 kit:

| Variable cost | Planning allowance |
|---|---:|
| Mechanical parts, actuators and controller | $350 |
| Assembly, calibration and test labor | $100 |
| Packaging and inbound freight | $35 |
| Warranty and return reserve | $65 |
| Payment, fulfillment and included support | $100 |
| **Total variable cost** | **$650** |
| **Contribution before fixed costs and acquisition** | **$600 or 48%** |

These are allowances, not supplier quotes. Track labor at a real replacement cost even if founders do it. Obtain quotes at 10, 50 and 100 units. Recalculate for actual yields, import costs, support time and shipping policy. Outbound freight and taxes must be explicitly included or separately charged in the customer offer.

At a 45% target contribution margin and a $1,250 realized price, maximum variable cost is $687.50. If the actual cost is $850, contribution falls to $400 or 32%. At a discounted $1,000 price and $650 cost, it is $350 or 35%. Avoid promising volume discounts before cost reductions exist.

| First-year illustration | Low | Base | Higher demand |
|---|---:|---:|---:|
| Kit units at $1,250 | 15 | 50 | 100 |
| Paid integrations at $2,500 | 4 | 10 | 15 |
| Revenue | $28,750 | $87,500 | $162,500 |
| Variable costs | $16,150 | $48,500 | $89,000 |
| Contribution before fixed costs | $12,600 | $39,000 | $73,500 |

Integration variable cost is assumed at $1,600 per engagement, including labor and loaner allocation. Kit purchases are separate transactions; the model does not count a loaner as a sale. These scenarios are arithmetic, not forecasts. At $60,000 annual fixed costs, the base case loses $21,000 before taxes and financing; founder salaries above that allowance increase the loss. Without service contribution, $60,000 of fixed costs requires 100 kits at $600 contribution just to cover those costs.

The first-year business may establish demand without supporting the full team. Maintain a rolling 13-week cash forecast including payroll, supplier deposits, inventory, receivables and refund reserves. Net-30 or net-60 institutional invoices are not cash on delivery. Do not build a large batch based on verbal interest.

## 7 Prove demand before scaling

Over the first six weeks, target **30 problem interviews**: 12 robotics teams or HRI labs, 6 educators/builders, and 12 care stakeholders across frontline staff, buyers and caregivers. At least half should be outside friends and existing collaborators. These are qualitative discovery targets, not statistically representative samples.

Ask about the last actual project or care activity before showing a demo:

1. What were you trying to accomplish, and how do you do it today?
2. What failed or took the most time? Can you show an example?
3. What did the workaround cost in money and staff or engineering hours?
4. What constraints would make a new product unusable?
5. Who approves a purchase, from which budget, and on what schedule?
6. After showing a concrete offer: what would you need to test before buying, and can we agree that next step?

Record current workaround, frequency, cost, buyer, requirements, objection and dated next action in a shared CRM. Ask for an introduction to a budget owner when appropriate. Avoid treating “cool robot,” survey enthusiasm or social-media likes as demand.

Choose the lead segment after the first 15 interviews. Score each segment from 1–5 on demonstrated pain, budget access, urgency, repeatable requirements and ability to serve it with our resources. Keep contrary evidence visible. Conduct five neck demonstrations with qualified prospects and propose paid engagements to those with a near-term project.

**Day-90 decision rule:** proceed with a small standard batch if at least three independent organizations fund design partnerships, at least two converge on substantially the same specification, and the quoted cost model can reach the target margin. Institutional procurement may take longer; allow one time-bounded extension only when a named buyer, approved budget and purchasing milestone are documented. If demand is mainly unique custom work, price it as services. If nobody pays after qualified offers, revisit the problem before adding features.

## 8 Dementia care as a measured second path

Start with **staff-led engagement sessions**, such as familiar music, photographs or simple conversation prompts selected by staff. The first hypothesis is that an embodied interface may improve participation or reduce preparation work. We have not established that it does either.

Begin with workflow observation and staff-only demonstrations. Select one provider with a named activity lead and administrator. Before involving residents, agree a protocol with qualified care and research partners, appropriate consent and assent procedures, data handling, supervision and stop criteria. Have the partner determine whether ethics review is required. Treat refusal or distress as a reason to stop, not a failed engagement target.

A proposed feasibility pilot runs six to eight weeks at one or two sites. Compare the robot with the same activity delivered by staff using a tablet or speaker. Use comparable sessions and, where practical, counterbalance order. Count preparation, cleaning, setup, supervision and troubleshooting time. Include refusals and abandoned sessions, not just completed ones.

Track session completion, voluntary participation, staff time, failures, observed discomfort and staff requests to use it again. Agree the primary success criterion with the site before testing. A reasonable commercial gate is that both sites independently choose to continue, at least one identifies a funded next purchase, and the added engagement or time benefit survives comparison with the simpler option. A small pilot cannot establish treatment efficacy.

Exclude medication decisions, unsupervised monitoring, emergency-response promises and claims to treat dementia from the initial offer. Intended use and claims affect regulatory assessment; the FDA's general-wellness guidance is not a blanket exemption for a dementia-related robot. Obtain an assessment for the actual product and claims before commercial care deployment. [4]

Minimize stored resident data, disable routine recording by default, obtain permission for any recording and define deletion and access rules. Map cloud providers and data flows with each site; determine applicable privacy obligations rather than assuming every product is covered by the same rules. Marketing should describe observed capabilities without promising clinical outcomes.

## 9 Industry relationships and getting our name known

Build visibility around useful engineering evidence and customer learning. A concise demonstration, a clear specification and a dependable follow-up are more valuable initially than broad paid advertising.

| Channel | Why it fits | First action and measure |
|---|---|---|
| MassRobotics | Robotics commercialization community and introductions [5] | Request a relevant community introduction or attend an accessible event; seek three qualified builder conversations |
| ACM/IEEE HRI community | Researchers working directly on human-robot interaction [6] | Identify labs publishing relevant head-motion work; request interviews and investigate suitable demo opportunities |
| LeadingAge CAST | Aging-service providers and technology adoption community [7] | Learn provider procurement requirements and seek two workflow interviews |
| NIA ADRC directory | Route to academic dementia expertise, not a sales lead guarantee [8] | Identify a geographically suitable center and request advice on co-design or evaluation partners |
| Local universities and robotics meetups | Lower-cost access to testers and technical collaborators | Offer a useful technical demo and a clearly scoped design-partner invitation |
| LinkedIn and public technical documentation | Persistent record of actual progress | Publish two useful posts weekly and track qualified conversations, demo requests and pilots |

HRI 2027 is listed for March 8–12 in Santa Clara. Check current participation rules and deadlines before booking; do not assume an available demo slot. [6] Select local networking based on the team's actual location. Buy event travel only when several relevant meetings are arranged; delay a paid booth until there is a repeatable offer.

Four-week content sequence: show a labeled prototype and the problem it targets; explain a measured engineering tradeoff; demonstrate a repeatable integration task; share a customer lesson with permission and invite design partners. Do not publish resident images, customer logos or confidential findings without authorization.

**Builder outreach draft:** “Hi [name], we’re developing a modular robotic neck at HumanFrame Robotics. We’re interviewing teams that have recently built interactive heads to understand integration time, motion quality and maintenance problems. Your work on [specific project] seems relevant. Would you be open to a 20-minute conversation about your current setup? We can share a short prototype demo afterward if useful.”

**Care outreach draft:** “Hi [name], HumanFrame Robotics is exploring whether interactive robots can support staff-led activities in memory care. Before proposing a product, we want to understand which activities are hardest to prepare and sustain, and what tools already work. Would someone on your activities or care team be willing to discuss the workflow for 20 minutes? We are not offering a validated treatment or requesting resident participation at this stage.”

Use personal, researched outreach: target eight new contacts and four thoughtful follow-ups each week. Stop when someone declines. Ask for a specific next step and keep notes. These messages are drafts for the team; no outreach has been sent.

## 10 Execution schedule and ownership

| Period | Work and proposed owner | Exit evidence |
|---|---|---|
| Weeks 1–2 | Business lead: prospect list and interviews. Engineering lead: hardware risks and baseline measurements | 10 interviews booked, honest demo, current cost sheet and named owners |
| Weeks 3–4 | Business and engineering: select primary segment, demonstrate, quote scoped pilots | 15 interviews completed, five qualified demos, three concrete pilot proposals |
| Weeks 5–8 | Engineering: revise common kit and test. Business: close pilots. Care lead: workflow discovery | 30 interviews completed, test records, paid commitments or documented procurement path |
| Weeks 9–13 | Whole team: deliver early engagements and decide next batch | Day-90 demand gate, support-hour evidence, margin model and go/change/stop decision |
| Months 4–6 | Product and operations: standardize one kit, establish repeatable assembly and repairs | Only committed demand drives a small batch; customer acceptance and failure data recorded |
| Months 7–12 | Business: repeat sales and OEM opportunities. Care lead: supervised feasibility only if ready | Reorders, contribution margin and reliability determine expansion; care has a separate decision |

Assign people, not just departments. One person can hold multiple roles. Business owns discovery, pipeline and cash; engineering owns performance and release decisions; operations owns assembly, quality and supplier records; the care lead coordinates qualified external advisers. Meet weekly for 30 minutes on evidence, cash, failures and next commitments.

## 11 Funding and operating discipline

Proposed first-90-day discretionary cash ceiling, excluding salaries and existing overhead:

| Use | Allowance |
|---|---:|
| Prototype revisions and spares | $4,000 |
| Test equipment and competitive benchmark hardware | $2,000 |
| Discovery incentives and local travel | $1,000 |
| Specialist engineering, contract and privacy review | $2,000 |
| Pilot delivery, shipping and replacement stock | $2,000 |
| Website, documentation and demo materials | $500 |
| Contingency | $3,500 |
| **Total** | **$15,000** |

This is a proposed spending cap, not a claim that $15,000 is available or sufficient for certification. If funds are tighter, prioritize interviews, one bench demonstrator and paid engineering work before producing kits. Release spending in stages: discovery first, shared requirements second, externally used units after the engineering gate.

Calculate required cash as this discretionary budget plus three months of actual payroll and overhead, working-capital needs and a cash buffer. Do not count unpaid founder labor as evidence of a profitable business. Track the 90-day costs within the annual expense plan rather than adding them twice.

Bootstrap discovery where feasible and use customer-funded milestones for integration. Investigate eligible grants or accelerator programs only against live calls; none is assumed in the forecast. Seek equity funding when repeatable demand and a credible larger market justify scaling. A small component business may be viable without venture capital; venture-scale outcomes would require a larger repeatable platform or OEM opportunity.

## 12 Team scorecard and decisions this week

Measure qualified interviews, repeated problems, funded pilots, conversion to kit orders, integration hours, test failures, support hours per unit, contribution margin, cash runway and customer reorders. For the care track, separately track workflow evidence, site ownership, comparison results and paid continuation. Followers and views are useful only when they lead to relevant relationships.

The team should make five decisions now:

1. Adopt the neck kit as a 90-day commercial hypothesis and keep the complete care robot as a separately gated option.
2. Assign owners and weekly hours, enter available cash, and approve a spending limit the company can actually afford.
3. Select the first 20 robotics prospects and 10 care contacts; begin problem interviews before designing extra features.
4. Close the current prototype power and mechanical issues, then prepare one honest 60–90-second demonstration and a one-page offer.
5. Schedule a day-30 segment review and a day-90 investment decision using the criteria above.

Our strongest near-term outcome is a small group of customers who can explain exactly why they need HumanFrame, pay for the same core product, and help us improve it. That evidence should determine whether we expand into components, a full interactive robot, or a focused care application.

## Sources and evidence boundaries

External sources below were checked on 17 November 2026. They establish existing alternatives, communities and guidance; none proves demand for HumanFrame. Financial figures and decision thresholds in this plan are explicitly proposed assumptions.

1. [Interbotix robotic turret kits](https://www.interbotix.com/kits-robot-turrets) — existing component alternatives.
2. [Pollen Robotics Reachy Mini](https://pollen-robotics.com/reachy-mini/) — positioning and listed $399/$499 prices.
3. [Joy for All](https://joyforall.com/) — existing companion-pet category; vendor benefit claims are not adopted as evidence of HumanFrame outcomes.
4. [FDA General Wellness Policy for Low Risk Devices](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/general-wellness-policy-low-risk-devices) — January 2026 guidance; actual intended use requires separate assessment.
5. [MassRobotics](https://www.massrobotics.org/) — commercialization ecosystem and community.
6. [HRI 2027](https://humanrobotinteraction.org/2027/) and [videos and demos](https://humanrobotinteraction.org/2027/videos-demos/) — relevant research community and event.
7. [LeadingAge CAST](https://leadingage.org/topic/technology-cast/) — aging-services technology adoption community.
8. [NIA research-center directory](https://www.nia.nih.gov/health/clinical-trials-and-studies/find-alzheimers-disease-research-center) — possible academic expertise and local connections.

Internal basis: the current robot code and hardware guides; the November 17 purchased-parts audit; and the November 12 Alp market assessment and HumanFrame research brief. Earlier market estimates are not treated as sales evidence. Build a reachable account list before estimating a market: qualified accounts × annual purchase probability × units per order × realized price, with services counted separately. For example, 100 qualified accounts × 20% × 2 kits × $1,250 = $50,000 annual hardware revenue; those inputs are illustrative, not a measured market size.
