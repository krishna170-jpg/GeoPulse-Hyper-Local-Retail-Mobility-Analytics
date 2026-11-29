# 3. Communicating the plan

## Who hears what, and how often

| Audience | What they get | Channel | When |
|---|---|---|---|
| Client / sponsor | Plan, definitions to confirm, final report | Email plus a 30-minute call | Kickoff, midpoint, delivery |
| Mentor | Short progress update, blockers, decisions needed | Email or chat | Every Friday |
| Team | Task board, daily status, rejected-row review | Stand-up and shared board | Daily (10 minutes) |
| Store managers | Their store's page of the report, peak hours | Email with the HTML report | Weekly after the Monday refresh |

## Kickoff message (ready to send)

**Subject:** GeoPulse retail analytics: plan, timeline and three decisions we need from you

Hello [Client name],

Thank you for the brief. Here is how we will deliver it.

**What we understood.** You want to know where customers go, when they come, which stores turn visits into revenue, which products carry the business, and who the customers are, so you can staff, stock and choose sites with evidence.

**What you will receive.**
1. A **dashboard** (GeoPulse) to explore locations, peak hours, competitors and area comparisons.
2. A **weekly report** that answers the questions above and ends with recommendations.
3. A **product analysis**: which categories earn, which stores sell them well, and to whom.

**How we will work (11 working days).** Define (1 day), collect data from four sources (1), clean and standardise (2), validate (1), build SQL views and reports (3), analyse and write the report (2), then review with you and switch on the weekly refresh (1). The report then rebuilds automatically each Monday.

**How we protect quality.** Dates, gender labels and units are standardised. Every row we reject is saved with the reason. Sixteen automatic checks must pass before any report is produced.

**Please confirm by [date]:**
1. The first decision this must support (new store, staffing, stock or marketing).
2. Our definition of a visit: at least 3 slow GPS pings within 500 m of the store.
3. Who owns each data source and any limits on how we use it.

**One honest limit.** GPS devices are a sample of visitors and presence near a store is an estimate of a visit, so we compare stores with each other and do not claim exact customer counts.

Please reply to doleykrishna170@gmail.com or suggest a time for a 30-minute call.

Regards,
[Your name], on behalf of the GeoPulse team

## Weekly status update (template)

**GeoPulse update, week ending [date]**
- **Done:** [two or three outcomes, with numbers, e.g. "cleaned 100,400 GPS rows; 98.6% kept"]
- **Next:** [what happens before the next update]
- **Needs a decision:** [question, who decides, by when]
- **Risks:** [anything that could slip, and what we are doing about it]
- **Data quality:** [SQL checks passed: x of 16; rows rejected this week: n]

## Decision log (keep in the repository)

| Date | Decision | Who decided | Why |
|---|---|---|---|
| [date] | A "visit" means 3 or more slow pings inside 500 m | [client] | Separates people who stop from people who drive past |
| [date] | Dates such as 05/10/2026 are read day-first | [team] | Data is Indian |
| [date] | Rows that fail validation are rejected and saved, not fixed by guessing | [team] | Keeps results traceable |

## Escalation
If a data source is late or a definition is disputed for more than one working day, the team lead tells the mentor and the client the same day, with the options and the impact on the timeline.
