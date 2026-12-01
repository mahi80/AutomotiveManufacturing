---
title: "Assay: Verified Industrial Know-How, Licensed for AI"
subtitle: "Investor Brief: business, positioning, growth model, team and structure"
author: "Assay (working name) · Version 2.0 · November 2026 · Confidential, for investors"
---

# 1. Summary

**Assay is a neolab for industrial operations.** It turns the real work records of manufacturers and regulated operators into expert-verified datasets, simulated work environments and evaluations that frontier AI labs use to train and test their models. Examples of these records are quality investigations, corrective actions, audits, deviations and change controls. Assay then sells AI software built on the same knowledge back to the manufacturers who supply the records.

| | |
|---|---|
| **Two customer sides** | AI labs buy environments, datasets and evaluations. Manufacturers supply rights-cleared records and buy AI copilots |
| **One asset** | A growing, rights-cleared, expert-graded corpus of industrial and regulated work, tied to published standards (IATF 16949, AIAG core tools, ISO 9001, GMP, ICH) |
| **Starting point** | Automotive and component quality engineering. Second: pharma and GMP quality |
| **Base case** | About $20M total revenue in Year 3 and $74M in Year 5, of which $58M is recurring |
| **Raising** | Seed round of $2.5–3M for the first 18–24 months |

**Why "neolab", not "data vendor":** investors are backing research-first companies that own a domain corpus and run training and verification inside a high-stakes domain. Labs are also consolidating suppliers and bringing capability in-house: in September 2026 Google DeepMind took on Mechanize's co-founder and team in a talent and technology-licence deal. A pure task-seller is exposed to that. A company that owns rights-cleared records, sets the grading standard and sells software to manufacturers is not.

## 1.1 What we are building, in plain words

**Assay is the working name of the company we are building** (see section 14 on clearing the name). In one line: *Assay turns factories' past quality work into practice exercises for AI, sells that training to AI labs, and sells the resulting AI assistants back to the factories.*

**The problem.** AI models like ChatGPT and Claude are good at writing and coding, but bad at real industrial work. Examples are investigating why a batch of bolts cracked, writing an 8D report, approving a PPAP or closing a pharma deviation. The know-how for this isn't on the internet. It sits in factories' files and in experienced engineers' heads.

**What Assay does, in four steps**

| Step | What happens |
|--------|-------------------------|
| **1. Collect** | Factories (auto parts suppliers, pharma plants) license us their old, closed quality records: 8Ds, CAPAs, audits, deviations. We anonymise them on their site |
| **2. Convert** | We turn each record into a practice exercise: the problem, the evidence, and the correct answer. Retired quality experts check every answer. We also build a "virtual factory" where AI can practise step by step |
| **3. Sell to AI labs** | OpenAI, Anthropic, Google and others pay to train and test their models on these exercises. The same exercise set can be sold to several labs |
| **4. Sell back to factories** | We build AI assistants (a CAPA copilot, an audit-readiness tool) and sell them to manufacturers by subscription |

**A worked example: a fastener maker in Ludhiana**

| Stage | What happens |
|--------|-------------------------|
| **The partner** | A bolt manufacturer in Ludhiana agrees to join the partner network |
| **What they give** | 200 closed investigations into cracked bolts, each with the defect description, test data (hardness, tensile, coating), process logs (heading, heat treatment, plating) and the final root cause and fix |
| **What we do** | Anonymise the records on site, so no company, customer or part names leave the plant. Turn each case into an exercise: *"Here is the defect, the test data and the process log. Find the root cause and the corrective action."* A retired quality head confirms the correct answer and writes the grading rubric |
| **What the AI lab gets** | 200 realistic, graded fastener-failure exercises (for example, a hydrogen-embrittlement case traced to the plating process) to train and test its models |
| **What the bolt maker gets** | A share of the revenue each time the exercises are licensed, plus a free AI assistant that drafts the first version of its next crack investigation from similar past cases |
| **What Assay gets** | Licence revenue from several labs for the same exercises, and a new copilot customer |

**Why this can work**

- AI labs are spending billions on this kind of training data, but almost none of it is about manufacturing.
- Industry standards like IATF 16949 and GMP define what a "correct" answer is, so the exercises can be graded reliably.
- India has dense clusters of suppliers with years of records, and experts are affordable.

**Why it can be a big company, not just a data supplier.** Assay owns the rights-cleared records, which are hard for anyone else to copy. And it has two kinds of customers, AI labs and manufacturers, so it does not depend only on six AI labs.

# 2. The market

| Signal | Figure |
|---|---|
| Mercor (expert data for AI labs) | Over $2B gross annualised revenue in June 2026, double its pace at the start of the year; $1M at end of 2023 |
| Surge AI | About $1.2B revenue in 2024 (Sacra estimate), mainly from ~12 frontier labs |
| Handshake AI | From launch (Jan 2025) to ~$1B gross annualised revenue in about 15 months |
| Lab spend on RL environments | Anthropic leaders discussed spending over $1B on RL environments in a year |
| RL environment contracts | Often six to seven figures per quarter |
| Price per RL task | Mostly $200–$2,000; up to $20,000 for rare, very complex tasks |
| Exclusivity | Labs pay a premium (reported at 4–5x) to keep environments from competitors |
| Market direction | The RL environment market is expected to narrow, with labs choosing embedded partners over on-demand vendors, and depth beating breadth |

**Caveat:** data vendors report *gross* revenue, before paying their experts. For Mercor, contractor pay is reported at 60–70% of gross revenue. Assay's model (licensing records it holds rights to, reusing each task set across several labs, and selling software) is designed for higher margins than a labour model.

# 3. Where demand is high and Assay can lead

| Area | Fit | Role |
|---|---|---|
| **Quality, supplier and back-office operations in manufacturing**: 8D/CAPA, PFMEA, PPAP, supplier audits, engineering change | Records exist at every IATF 16949 supplier; standards make answers gradable; founder depth | **Core – now** |
| **Pharma and GMP quality**: deviations, OOS investigations, CAPA, change control | Strong standards (revised Schedule M, ICH Q9/Q10); hard to copy; more data-sensitivity risk | **Second – months 6–12** |
| **Compliance and audit operations**: ISO, supplier and customer audits, then insurance and other regulated audits | Natural extension of the same corpus and grading | **Later** |
| **Avoid**: generic healthcare, law, coding | Mercor is already pitching domain environments in coding, healthcare and law; well served | Not a focus |
| **Not our edge**: biology, cybersecurity | High demand, but outside founder and partner strengths | Not a focus |

# 4. Products and services

| Product | What it is | Commercial terms |
|---|---|---|
| **Assay Environments** | Interactive simulations (a virtual plant, quality office, laboratory or audit) with state, tools, tasks and an automatic verifier. First: automotive quality (8D, PFMEA, PPAP, control plans, supplier audits); then pharma quality (deviations, OOS, CAPA, change control) | Non-exclusive licence per lab with yearly refresh; custom builds; exclusive environments at a premium |
| **Assay Datasets** | Graded tasks with expert-verified answers and rubrics, built from anonymised real records; every task built, solved and graded by professionals | Per-task licence; annual refresh subscription |
| **Assay Evals and Benchmark** | Private evaluation sets for lab evaluation teams, kept fresh and hidden; a public manufacturing benchmark | Annual evaluation subscriptions; per-run fees |
| **Assay Partner Network** | The supply side: manufacturers contribute anonymised records under a rights framework covering OEM confidentiality, batch sign-off and removal of personal data | Revenue share; free tools and compliance support; OEM-consent templates |
| **Assay Copilots** | Subscription AI software for manufacturers: CAPA/8D copilot, audit-readiness assistant, deviation/OOS assistant for GMP sites, supplier-quality assistant for OEMs and Tier-1s. Designed to **work inside existing quality-management systems**, not replace them | Per-site or per-seat subscription; enterprise agreements for OEMs and Tier-1s |
| **Assay Verify** *(later)* | Certification and grading that shows an AI system has been tested against standards-based industrial tasks | Recurring certification fees |

# 5. Customers

| Customer | Buys | Why |
|---|---|---|
| Frontier AI labs (initial targets: OpenAI, Anthropic, Google DeepMind, Meta, xAI, Mistral AI) | Environments, datasets, evals, retainers | Models need verified practice in real industrial work |
| Neolabs and industrial AI-agent companies | Environments, evals | Need domain data they cannot build themselves |
| Manufacturers: Tier-1/2/3 suppliers, pharma sites | Copilots; join the partner network | Better quality systems, compliance support and a new revenue stream from their records |
| OEMs and large buyers | Supplier-quality copilots, Verify | Manage supplier quality at scale |

# 6. Competitive position

## 6.1 Who else is in the market

| Group | Examples | What they do | Overlap with Assay |
|---|---|---|---|
| Expert-labour data vendors | Mercor, Surge AI, Scale AI, Handshake AI | Pay contractors by the hour to create data and environments for labs | Same lab buyers; broad, not industrial |
| Enterprise-data environment builders | Mercor (now hiring engineers to turn large enterprises' data into RL environments); Idler (seed-funded to build training data from proprietary production work) | Source real work data from companies | **Closest competitors** – same thesis, not yet focused on manufacturing quality |
| Specialist environment builders | Halluminate (finance first), coding and computer-use specialists | Deep environments in one domain | Different domains |
| Quality-management software vendors adding AI | Honeywell TrackWise AI, MasterControl, Veeva, Siemens and others | AI features inside quality-management systems | **Competition for the copilot business** |

## 6.2 How Assay differs

| | Labour vendors (Scale, Mercor, Surge) | Quality-software vendors | Assay |
|---|---|---|---|
| Source of know-how | Tasks invented by contractors | Customers' own data, inside one company | Rights-cleared records from many manufacturers, graded by professionals |
| What is sold | Expert hours | Software seats | Environments, datasets and evals to labs, plus copilots to manufacturers |
| Ownership | Usually the commissioning lab | The customer | Assay holds licences and can license to several labs |
| Grading | Varies by project | Not applicable | Tied to published standards (IATF 16949, AIAG, GMP, ICH) |
| Cross-company learning | No | No (single-tenant data) | Yes: patterns across many suppliers and sites |

## 6.3 Moats

1. **Rights-cleared real records** from live manufacturing and regulated operations, with OEM-consent frameworks. These cannot be recreated by hiring freelancers.
2. **Standards-grounded grading** that labs can trust, and that becomes the industry benchmark.
3. **Reuse and refresh:** each asset can be licensed to several labs and refreshed from partners every quarter.
4. **Two-sided network:** partners get revenue share, tools and compliance help, so they keep supplying; copilots get better with every partner.
5. **Founder depth:** 16+ years across manufacturing, pharma, healthcare and BFSI; mechanical engineer; Six Sigma Black Belt; enterprise AI architect.

# 7. How Assay becomes a large company: five engines

| Engine | What it means | Why it matters |
|---|---|---|
| **1. Lab retainers and exclusives** | Move from per-task licences to multi-quarter contracts and exclusive builds at a premium | Predictable, larger contracts; fits labs' move to fewer, deeper partners |
| **2. Enterprise copilots** | Subscription software for manufacturers, fed by the same corpus | The recurring leg that earns a software multiple and reduces dependence on six lab buyers |
| **3. Rights-cleared data network** | Every partner adds records; every record improves environments and copilots. Extend from MSMEs to Tier-1s and OEMs through consortia | The moat |
| **4. The standard** | Public benchmark, private evals and eventually Assay Verify | Makes Assay the authority on AI performance in industrial work |
| **5. Expansion** | Pharma, then electronics/EMS, EV batteries, medical devices, aerospace and rail; then adjacent regulated operations. Supplier hubs in Southeast Asia, Mexico and Eastern Europe | Many directions to grow on one platform |

# 8. Go-to-market plan and milestones

| Stage | Timing | Goals | What proves it |
|---|---|---|---|
| **Prove** | 0–3 months | Simulated plant and 200 graded automotive quality tasks; 3 pilot partners; OEM-consent data-rights template agreed | One paid lab pilot |
| **Wedge (seed)** | 3–12 months | 2 lab contracts (aim for multi-quarter retainers, not per-task); 10–15 partners; public manufacturing benchmark | About $1M revenue |
| **Scale (Series A)** | 12–30 months | 4+ labs; task sets reused across labs; first copilot customers; pharma live | About $3–13M recurring revenue (Base case, Years 2–3) |
| **Platform (Series B)** | 30–48 months | Pharma and other regulated verticals; supplier hubs in the US, EU and Mexico; copilots a growing share of revenue | About $30M recurring revenue (Base, Year 4) |
| **Category leader** | Years 5–7 | Multiple regions; benchmark as industry standard; Assay Verify launched | $58M+ recurring revenue (Base, Year 5) and compounding |

Partner outreach order:

| Wave | Verticals |
|---|---|
| 1 – now | Automotive Tier-2/3, fasteners, castings, heat-treat and finishing job shops |
| 2 – next | Pharma (formulations, API, CDMOs), electronics/EMS, EV battery packs, food & beverage |
| 3 – later | Aerospace Tier-2/3, medical devices, rail, heavy engineering, solar, textiles, chemicals |
| Limit | Defence and semiconductors (sensitive data; expert re-enactment only) |

# 9. Growth model and numbers

## 9.1 How the model works

| Revenue line | Type | How it is calculated |
|---|---|---|
| Lab one-off licences | One-off | Tasks sold outside retainers × price per licence × labs licensing each task |
| Lab retainers | Recurring (multi-quarter contracts, renewable) | Number of retainers × average annual value |
| Evals and benchmark | Recurring | Private evaluation subscriptions |
| Copilots | Recurring (subscription) | Paying sites × annual value per site, plus OEM / Tier-1 enterprise deals |

All inputs are assumptions. The Phase 0 pilot is designed to measure the numbers that matter most: **cost per task, price per task, whether labs sign retainers, and whether manufacturers pay for copilots.** The model is in `docs/growth_model.py` and can be re-run with different inputs.

## 9.2 Key assumptions (Base case)

| Driver | Year 1 | Year 2 | Year 3 | Year 4 | Year 5 |
|---|---|---|---|---|---|
| One-off tasks sold | 1,000 | 2,000 | 4,000 | 6,000 | 8,000 |
| Price per task per lab licence | $800 | $900 | $1,000 | $1,000 | $1,000 |
| Labs licensing each task | 1.2 | 1.5 | 1.8 | 2.0 | 2.0 |
| Lab retainers | 0 | 2 | 4 | 5 | 6 |
| Average retainer value per year | – | $1.2M | $2.5M | $4.0M | $6.0M |
| Copilot paying sites (at $15K per site per year) | 0 | 20 | 120 | 400 | 1,000 |
| OEM / Tier-1 enterprise deals (at $0.5M) | 0 | 0 | 1 | 3 | 6 |
| Operating costs | $1.2M | $4M | $10M | $18M | $28M |

Retainer values are in line with reported contract sizes of six to seven figures per quarter. Copilot pricing is to be set by pilots.

## 9.3 Results (US$ millions)

| Scenario | Measure | Y1 | Y2 | Y3 | Y4 | Y5 |
|--------------|-----------|-----|-----|-----|-----|-----|
| **Conservative** | Total revenue | 0.2 | 2.4 | 7.2 | 16.1 | 29.6 |
| | Recurring revenue | 0.0 | 1.2 | 4.0 | 10.7 | 22.0 |
| | Software share | 0% | 5% | 8% | 14% | 20% |
| | EBITDA | –0.7 | –1.2 | –0.6 | 2.2 | 7.8 |
| **Base** | Total revenue | 1.0 | 5.6 | 20.5 | 41.5 | 74.0 |
| | Recurring revenue | 0.0 | 2.9 | 13.3 | 29.5 | 58.0 |
| | Software share | 0% | 5% | 11% | 18% | 24% |
| | EBITDA | –0.7 | –0.6 | 3.6 | 10.7 | 24.7 |
| **Aggressive** | Total revenue | 4.0 | 16.8 | 53.2 | 103.1 | 167.6 |
| | Recurring revenue | 1.0 | 8.0 | 29.2 | 62.8 | 110.0 |
| | Software share | 0% | 9% | 14% | 22% | 32% |
| | EBITDA | 0.4 | 4.1 | 21.6 | 44.9 | 75.7 |

Gross margin rises from about 55% in Year 1 to about 71% in Year 5 in the Base case (lab work 55–70%, copilots about 75%). For comparison, Mercor went from about $1M of annualised revenue at the end of 2023 to about $35M at the end of 2024 and about $760M at the end of 2025. The Base case is well below that path.

## 9.4 What the numbers say

- **Lab revenue carries the first three years.** Retainers matter most: in the Base case they are about half of Year 3 revenue.
- **Software is the gap.** Even in the Aggressive case, copilots reach only about a third of revenue by Year 5. A software share of 40% or more needs faster copilot adoption than modelled, which is why the copilot pilots in the first 12 months are critical.
- **Scale thresholds (rules of thumb, not sourced data):** a $1B valuation is often associated with roughly $60–100M of recurring revenue, a strong software share and high net revenue retention. Multibillion-dollar valuations typically need roughly $250–400M of fast-growing, mostly recurring revenue. The Base case approaches the first threshold in Year 5; the Aggressive case passes it in Year 4.

## 9.5 Funding need

The Conservative case has a peak cumulative burn of about **$2.5M** before turning profitable in Year 4. A **seed round of $2.5–3M** covers 18–24 months: the simulated plant, the first 1,000 tasks, 10–15 partner agreements, the first lab contracts and the first copilot pilots. A Series A follows proof of lab retainers, task reuse and copilot demand.

# 10. What must be true

| Condition | How we test it early |
|---|---|
| **Data rights hold.** Suppliers can license records with OEM consent | OEM-consent template agreed and used with the first 3 partners |
| **Labs pay for retainers and exclusivity**, not only individual tasks, and keep buying as models master earlier tasks | First lab pilot converts to a multi-quarter contract |
| **Manufacturers pay for copilots**, so revenue is not capped by lab spending | Paid copilot pilots at partner sites in the first 12 months |
| **Unit economics hold.** Cost per verified task falls while price per licence holds | Measured from the first 200 tasks |
| **The moat survives in-housing and consolidation.** Records, standards depth and partner trust stay hard to copy | Exclusive or first-mover agreements with supplier clusters |

# 11. Risks and how we handle them

| Risk | Response |
|---|---|
| Few large lab buyers | Retainers, evals, benchmark and copilots diversify revenue |
| Labs build or acquire capability in-house | Own rights-cleared records; build a software business that does not depend on labs |
| Enterprise-data competitors (e.g. Mercor's enterprise environments, Idler) | Stay deep in manufacturing quality and regulated operations; sign partner clusters first |
| Quality-software vendors add AI copilots | Integrate with existing quality systems; differentiate on cross-supplier knowledge and standards-graded models |
| Tasks lose value as models improve | Quarterly refresh; harder multi-step environments |
| Rights and confidentiality | OEM-consent template; batch sign-off; on-site anonymisation; no personal or patient data |
| Regulatory change (DPDP Act, GMP updates) | Retained counsel; compliance built into the pipeline |
| Name conflict | Trademark and domain search before adopting "Assay" (see section 14) |

# 12. Team

## 12.1 Core team (first 12 months)

| Role | Background we look for | When |
|---------|--------------------|------|
| **Founder / CEO** | Manufacturing + enterprise AI; quality engineering; GenAI architecture (Mahendra) | Now |
| **Head of Lab Partnerships (US-based)** | Former lab post-training / data-procurement team member, or senior sales lead at a data vendor; relationships with lab training teams | Months 0–3 |
| **Head of Manufacturing Partnerships (India)** | 15+ years in automotive quality or supplier development (e.g. Tier-1 Quality Head, ex-industry association, IATF lead auditor) | Months 0–3 |
| **RL Environment Lead** | ML engineer with RL / agent-evaluation experience; strong IIT/NIT/IISc or equivalent background, ideally with a published or open-source track record | Months 0–3 |
| **2–3 Environment Engineers** | Python, simulation, Docker, grading/verifier design | Months 3–9 |
| **Domain Lead – Automotive** | Six Sigma Black Belt / quality manager; designs tasks and rubrics | Months 0–6 |
| **Copilot Product Lead** | Enterprise SaaS product manager with quality-management or manufacturing software background | Months 6–12 |
| **Domain Lead – Pharma** | Former QA head of a GMP site; deviations, OOS, change control | Months 6–12 |
| **Data Governance & Legal** | Data-protection and licensing specialist (part-time or retained counsel at first) | Months 0–6 |
| **Expert network** | 50–200 paid, part-time retired quality heads, QA managers and engineers who build, solve and grade tasks | Ramp from month 3 |

## 12.2 Advisors

- An advisor from a frontier lab's post-training or evaluation team
- A senior automotive quality leader (e.g. former OEM supplier-quality head)
- A senior pharma QA / regulatory leader
- An enterprise software go-to-market leader for the copilot business
- A startup legal and tax advisor for the cross-border structure

## 12.3 Cost advantage

Most of the team and the expert network sit in India, while customers pay in US dollars. That keeps the cost per task low and supports the margins in section 9.3.

# 13. Company structure and where to raise

## 13.1 Recommended structure: Delaware C-Corp parent over an Indian operating company

| Layer | Entity | Role |
|---|---|---|
| Parent | **Assay Inc. (Delaware C-Corp)** *(name subject to clearance)* | Raises US venture capital; signs contracts with US AI labs; holds IP and lab licences |
| Subsidiary | **Assay India Pvt Ltd** | Partner relationships, anonymisation, task building, expert network, engineering, copilot delivery in India |
| Optional | Assay Pte Ltd (Singapore) | Only if Asian funds lead a round or for APAC operations |

**Why Delaware:** US venture capital and accelerators (including Y Combinator) are most familiar with Delaware C-Corps, and the main lab customers prefer to contract with a US entity.

| Issue | What it means |
|---|---|
| **India's overseas investment rules (2022)** | Resident Indian founders investing in a foreign parent must comply with India's Overseas Investment Rules and FEMA. Round-tripping (Indian money going out and back into India) needs careful structuring |
| **Where the company is really managed** | If the founders stay resident in India and run everything from India, Indian tax authorities may treat the US parent as managed from India and tax it there |
| **Timing** | Flip only when there is a concrete reason (a US lead investor or US customers that require it). Flipping too early adds cost and compliance |
| **Reversing is expensive** | Moving back later (a "reverse flip") can trigger large tax bills, and US anti-inversion rules make it costly to move a US parent abroad. Choose once, carefully |

**Recommendation:** incorporate the Indian company now to sign partners and start the pilot. Form the Delaware parent (or flip) when the first US lead investor or lab contract requires it, with a cross-border tax and legal adviser. *This is not legal or tax advice. Both need professional review before any step.*

## 13.2 Alternatives to the US / Bay Area

| Option | Pros | Cons | Fits when |
|--------|--------------|------------|----------|
| **Delaware C-Corp (US)** | Standard for US VCs and YC; easiest for US lab contracts | US tax (21% federal); India ODI/FEMA compliance; hard to reverse | US investors lead; US labs are the main customers (our case) |
| **Singapore Pte Ltd** | Default choice for Indian founders raising Asian VC; 17% headline corporate tax with startup exemptions; many US-linked funds and YC also invest in Singapore companies | Some US VCs still ask for a US parent; adds a jurisdiction | Asian or Singapore-based funds lead; APAC expansion |
| **Hong Kong** | Access to Hong Kong-based funds | Less common for Indian founders; fewer precedents | Only if a Hong Kong fund leads and requires it |
| **UAE (free zone)** | 0% tax for qualifying free-zone income (9% otherwise); Gulf investor access | Less familiar to US VCs | Gulf investors lead |
| **India only (no flip)** | Simplest; strong Indian VC market; many startups are reverse-flipping back to India (e.g. Razorpay, PhonePe, Zepto, Pine Labs) | Some US funds will not invest directly in an Indian company | Indian or Gulf investors lead early rounds |

**Bottom line:** a US parent is the best fit, because the main customers are US labs. Singapore is the strongest alternative if Asian funds (including US funds' Singapore and Hong Kong offices) lead. **Let the lead investor's requirement decide**, and avoid moving twice.

# 14. About the name

**Assay** means the testing of a material's quality and purity. It states what the company does: measure and verify whether AI can do real industrial work to the standard a professional would accept.

**It is a working name, not yet cleared.** Other businesses already use it in life sciences and AI, including an AI research platform for scientists called Assay and a life-sciences data company called Assay Labs. That matters once Assay moves into pharma. A full trademark and domain search is needed before adoption. **Alternatives (also unchecked):** Datum (a fixed reference point for measurement), Tolerance (the allowable variation in engineering), Gauge (to measure).

# 15. Next steps (next 30 days)

1. Run the trademark and domain search and confirm the company name
2. Agree segment focus (automotive and component quality first) and the seed budget range
3. Draft the OEM-consent data-rights template with counsel
4. Shortlist and approach candidates for Head of Lab Partnerships and Head of Manufacturing Partnerships
5. Take cross-border legal and tax advice on Delaware vs Singapore vs India-only
6. Start Phase 0: simulated plant build, first 3 partner pilots, and one copilot pilot design
7. Prepare the seed deck using this brief

*This document is a planning draft. Market figures are drawn from public reports and estimates. Financial figures are illustrative assumptions. Legal, tax and regulatory points need professional review before any step.*

# Sources

- Mercor $2B gross run rate, June 2026 (Dealroom) – https://dealroom.co/news/137121-mercor-doubles-to-2b-gross-revenue-run-rate-as-ai-labs-buy-expert-data/
- Mercor revenue history (Sacra) – https://sacra.com/c/mercor/
- Mercor gross revenue vs contractor pay (Enterprise DNA) – https://enterprisedna.co/resources/ai-map/company/mercor
- Mercor enterprise-data RL environments role – https://jobs.generalcatalyst.com/companies/mercor/jobs/87436225-research-engineer-environments
- Mercor domain environments in coding, healthcare and law (TechCrunch) – https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/?rand=324
- Surge AI 2024 revenue (Sacra) – https://sacra.com/research/surge-ai
- Handshake AI growth – https://cryptobriefing.com/handshake-ai-1-billion-gross-revenue/
- Anthropic RL environment spend; RL environment economics (Epoch AI) – https://epoch.ai/gradient-updates/state-of-rl-envs
- Contract sizes and per-task prices (CXO Digital Pulse, citing Epoch AI) – https://www.cxodigitalpulse.com/?p=42733
- Exclusivity premium (FourWeekMBA, citing Epoch AI) – https://fourweekmba.com/rl-environment-pricing-the-cost-architecture/
- RL environment market narrowing; embedded partners; depth over breadth (Wing VC) – https://docs.wing.vc/content/who-will-win-the-rl-environment-market--and-why
- Neolab thesis: domain corpus plus RL and verification (NEA) – https://www.nea.com/blog/the-ai-neolab-wild-west
- Environments for enterprises (Gradient) – https://gradient.com/blog/posts/environment-for-lm-agents/
- Google DeepMind and Mechanize talent and licence deal (Dealroom) – https://dealroom.co/news/143496-google-eyes-1-5b-for-mechanize-a-startup-that-raised-9-1m-seed-103-days/
- Idler: proprietary production data for post-training – https://runtimewire.com/article/idler-launches-ai-data-lab-9m-paradigm-seed
- Halluminate: finance-first RL environments – https://digg.com/ai/a5j63ew0
- TrackWise AI (Honeywell) – https://www.honeywell.com/us/en/process-automation-technology/solutions/trackwise/trackwise-ai
- AI in quality-management systems, vendor list (ABI Research) – https://www.abiresearch.com/market-research/product/7788342-ai-in-quality-management-systems-qmss
- eQMS comparison incl. MasterControl and Veeva (IntuitionLabs) – https://intuitionlabs.ai/pdfs/gxp-compliance-software-eqms-comparison-2026-1b076a1e31d6d9e8.pdf
- Existing "Assay" names – https://www.startuphub.ai/startups/assaytech and https://startup-seeker.com/company/assaylabs~ai
- Delaware flip and India overseas investment rules – https://cwv.yourstory.com/2025/02/flip-structures-under-new-overseas-direct-investment-framework
- Place of effective management risk – https://blog.ipleaders.in/?p=69035
- Reverse flips (Razorpay) – https://www.commenda.io/blog/reverse-flip-holding-company-india
- Zepto and Pine Labs reverse flips – https://law.asia/indian-startups-reverse-flipping/
- Singapore vs Delaware for Indian founders (Osome) – https://osome.com/sg/blog/singapore-vs-delaware-for-indian-founders.amp/
- Singapore as default for Asian VC (Treelife) – https://treelife.in/tag/delaware-c-corp-india/
- Incorporation choices incl. UAE (eChai Ventures) – https://echai.ventures/startingup/seed-fundraising/where-and-how-should-i-incorporate-to-raise-and-does-the-delaware-flip-still-make-sense-for-indian-founders
- US parent vs Singapore parent (Stripe Atlas) – https://docs.stripe.com/atlas/singapore-founder-guide
- Sector standards and record types: see the `research/` folder in this repository
