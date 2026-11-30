---
title: "Investor Note: Numbers, Focus, Team and Structure"
subtitle: "Response to investor questions, 30 November 2026"
author: "[Company Name] · Version 1.0 · Confidential, for discussion"
---

This note answers five questions: (1) the growth numbers and scalability, (2) which segment we focus on, (3) the team we need, (4) a US entity to access large VCs, and (5) alternatives to the US. The full strategy is in the separate Strategy Memo.

# 1. The numbers: market and growth

## 1.1 The market is real and growing fast

| Signal | Figure |
|---|---|
| Mercor (expert data for AI labs) | Over $2B gross annualised revenue in June 2026, double its pace at the start of the year; $1M at end of 2023 |
| Surge AI | About $1.2B revenue in 2024 (Sacra estimate), mainly from ~12 frontier labs |
| Handshake AI | From launch (Jan 2025) to ~$1B gross annualised revenue in about 15 months |
| Lab spend on RL environments | Anthropic leaders discussed spending over $1B on RL environments in a year |
| RL environment contracts | Often six to seven figures per quarter |
| Price per RL task | Mostly $200–$2,000; up to $20,000 for rare, very complex tasks |
| Exclusivity | Labs pay a premium (reported at 4–5x) to keep environments from competitors |

**What this means for us:** labs spend billions on training data and environments, but almost all of it goes to coding, general expert work and finance. Manufacturing is a small, under-served slice. We do not need a large share of the overall market to build a large company.

**Important caveat:** these companies report *gross* revenue, before paying their experts. For Mercor, contractor pay is reported at 60–70% of gross revenue. Our model (licensing records we own the rights to, and reusing each task set across several labs) is designed for higher margins than a labour model.

## 1.2 Illustrative 3-year model

All inputs are assumptions. The Phase 0 pilot is designed to measure the two numbers that matter most: **cost per task** and **price per task**.

| Assumption | Conservative | Base | Aggressive |
|---|---|---|---|
| Graded tasks produced (Y1 / Y2 / Y3) | 500 / 3,000 / 10,000 | 1,000 / 6,000 / 20,000 | 2,000 / 12,000 / 40,000 |
| Price per task per lab licence (Y1 → Y3) | $500 → $700 | $800 → $1,000 | $1,000 → $1,300 |
| Average labs licensing each task (Y1 → Y3) | 1.0 → 2.0 | 1.2 → 2.5 | 1.5 → 3.0 |
| Cost to acquire, anonymise, build and verify a task (Y1 → Y3) | $400 → $300 | $350 → $250 | $300 → $200 |
| Partner revenue share | 10% of licence revenue | 10% | 10% |
| Software for manufacturers (Y3) | $0.5M | $2M | $5M |
| Operating costs: team, tools, overheads (Y1 / Y2 / Y3) | $0.8M / $3M / $8M | $1.2M / $5M / $15M | $2M / $10M / $30M |

| Result (US$ millions) | Conservative | Base | Aggressive |
|---|---|---|---|
| **Revenue Y1** | 0.25 | 0.96 | 3.0 |
| **Revenue Y2** | 2.7 | 11.1 | 36.5 |
| **Revenue Y3** | 14.5 | 52.0 | 161.0 |
| Gross margin Y3 | 70% | 81% | 85% |
| EBITDA Y1 | –0.78 | –0.69 | 0.10 |
| EBITDA Y2 | –1.62 | 3.22 | 19.9 |
| EBITDA Y3 | 2.10 | 27.0 | 107.4 |

**Sensitivity (Base case, Year 3).** The two assumptions that matter most are how many labs license each task and the price per licence:

| Labs per task | Price $500 | Price $1,000 |
|---|---|---|
| 1.0 (each task sold once) | Revenue $12M; EBITDA –$9M | Revenue $22M; EBITDA $0M |
| 1.5 | Revenue $17M; EBITDA –$4.5M | Revenue $32M; EBITDA $9M |
| 2.5 (Base) | Revenue $27M; EBITDA $4.5M | Revenue $52M; EBITDA $27M |

If a lab insists on exclusivity, each task is sold only once. In that case the price must carry the exclusivity premium (reported at 4–5x), not the standard price. Pricing exclusivity correctly is what protects the model.

For comparison, Mercor went from about $1M of annualised revenue at the end of 2023 to about $35M at the end of 2024 and about $760M at the end of 2025. Our Base case is well below that path. Our Aggressive case assumes we win several labs early and turn records into tasks at scale.

## 1.3 What drives scalability

| Driver | Why it scales |
|---|---|
| **Reuse** | Each task set can be licensed to several labs. A labour model usually sells each piece of work once |
| **Falling cost per task** | AI-assisted anonymisation and task drafting, with humans verifying, lower the cost of each new task over time |
| **Partner flywheel** | Partners get revenue share and free tools, so they keep sending new records every quarter |
| **More verticals and countries** | The same pipeline extends from automotive to pharma, electronics and EV batteries, then to supplier hubs outside India |
| **Second revenue line** | Partner tools (CAPA copilot, OOS assistant) become paid software for non-partners |

## 1.4 Funding need

The Conservative case burns about **$2.4M** before breaking even in Year 3. A **seed round of $2.5–3M** would cover 18–24 months: building the simulated plant, the first 1,000 tasks, 10–15 partner agreements and the first paid lab contracts. A Series A would follow on proof of lab revenue and task reuse.

# 2. Segment focus: where we carve our path

**Recommendation: lead with automotive and component quality engineering, then add pharma.**

| Criterion | Automotive & components | Pharma | EV batteries / electronics |
|----------|-----------|-----------|-----------|
| Records exist and are structured | Strong (IATF 16949: 8D, PFMEA, PPAP, control plans) | Strong (Schedule M: deviations, OOS, CAPA, change control) | Good (AIS-156 tests, IPC defects) |
| Answers can be graded | Strong (standards define "correct") | Strong (GMP rules) | Good |
| Partners available in India | Very strong (dense MSME clusters) | Strong (Hyderabad, Ahmedabad, Baddi) | Growing |
| Data sensitivity | Medium (exclude OEM drawings) | Higher (patient and regulator data excluded) | Medium |
| Competition from other data firms | Low | Low | Low |
| Founder depth | Strong (mechanical engineer, Six Sigma Black Belt, manufacturing AI) | Strong (pharma sector experience) | Medium |
| **Role** | **Wedge (now)** | **Second segment (months 6–12)** | **Third (year 2)** |

**Why one wedge first:** labs buy depth, not breadth. One complete, high-quality automotive quality environment (8D, PFMEA, PPAP, audits) is easier to sell, and to prove, than shallow coverage of many industries. It also makes our name: *"the manufacturing quality environment company."*

# 3. Team

## 3.1 Core team (first 12 months)

| Role | Background we look for | When |
|---------|--------------------|------|
| **Founder / CEO** | Manufacturing + enterprise AI; quality engineering; GenAI architecture (Mahendra) | Now |
| **Head of Lab Partnerships (US-based)** | Former lab post-training / data-procurement team member, or senior sales lead at a data vendor; relationships with lab training teams | Months 0–3 |
| **Head of Manufacturing Partnerships (India)** | 15+ years in automotive quality or supplier development (e.g. Tier-1 Quality Head, ex-industry association, IATF lead auditor) | Months 0–3 |
| **RL Environment Lead** | ML engineer with RL / agent-evaluation experience; strong IIT/NIT/IISc or equivalent background, ideally with a published or open-source track record | Months 0–3 |
| **2–3 Environment Engineers** | Python, simulation, Docker, grading/verifier design | Months 3–9 |
| **Domain Lead – Automotive** | Six Sigma Black Belt / quality manager; designs tasks and rubrics | Months 0–6 |
| **Domain Lead – Pharma** | Former QA head of a GMP site; deviations, OOS, change control | Months 6–12 |
| **Data Governance & Legal** | Data-protection and licensing specialist (part-time or retained counsel at first) | Months 0–6 |
| **Expert network** | 50–200 paid, part-time retired quality heads, QA managers and engineers who build, solve and grade tasks | Ramp from month 3 |

## 3.2 Advisors

- An advisor from a frontier lab's post-training or evaluation team
- A senior automotive quality leader (e.g. former OEM supplier-quality head)
- A senior pharma QA / regulatory leader
- A startup legal and tax advisor for the cross-border structure

## 3.3 Cost advantage

Most of the team and the expert network sit in India, while customers pay in US dollars. That keeps the cost per task low, and it is a key reason the margins in section 1.2 are achievable.

# 4. US entity for access to large VCs

## 4.1 Recommended structure: Delaware C-Corp parent over an Indian operating company

| Layer | Entity | Role |
|---|---|---|
| Parent | **[Company] Inc. (Delaware C-Corp)** | Raises US venture capital; signs contracts with US AI labs; holds IP and lab licences |
| Subsidiary | **[Company] India Pvt Ltd** | Partner relationships, anonymisation, task building, expert network, engineering |
| Optional | [Company] Pte Ltd (Singapore) | Only if Asian funds lead a round or for APAC operations |

**Why Delaware:** US venture capital and accelerators (including Y Combinator) are most familiar with Delaware C-Corps, and our customers (the US labs) prefer to contract with a US entity.

## 4.2 What to watch out for

| Issue | What it means |
|---|---|
| **India's overseas investment rules (2022)** | Resident Indian founders investing in a foreign parent must comply with India's Overseas Investment Rules and FEMA. Round-tripping (Indian money going out and back into India) needs careful structuring |
| **Where the company is really managed** | If the founders stay resident in India and run everything from India, Indian tax authorities may treat the US parent as managed from India and tax it there |
| **Timing** | Flip only when there is a concrete reason (a US lead investor or US customers that require it). Flipping too early adds cost and compliance |
| **Reversing is expensive** | Moving back later (a "reverse flip") can trigger large tax bills, and US anti-inversion rules make it costly to move a US parent abroad. Choose once, carefully |

**Recommendation:** incorporate the Indian company now to sign partners and start the pilot. Form the Delaware parent (or flip) when the first US lead investor or lab contract requires it, with a cross-border tax and legal adviser. *This is not legal or tax advice. Both need professional review before any step.*

# 5. Alternatives to the US / Bay Area

| Option | Pros | Cons | Fits when |
|--------|--------------|------------|----------|
| **Delaware C-Corp (US)** | Standard for US VCs and YC; easiest for US lab contracts | US tax (21% federal); India ODI/FEMA compliance; hard to reverse | US investors lead; US labs are the main customers (our case) |
| **Singapore Pte Ltd** | Default choice for Indian founders raising Asian VC; 17% headline corporate tax with startup exemptions; many US-linked funds and YC also invest in Singapore companies | Some US VCs still ask for a US parent; adds a jurisdiction | Asian or Singapore-based funds lead; APAC expansion |
| **Hong Kong** | Access to Hong Kong-based funds | Less common for Indian founders; fewer precedents | Only if a Hong Kong fund leads and requires it |
| **UAE (free zone)** | 0% tax for qualifying free-zone income (9% otherwise); Gulf investor access | Less familiar to US VCs | Gulf investors lead |
| **India only (no flip)** | Simplest; strong Indian VC market; many startups are reverse-flipping back to India (e.g. Razorpay, PhonePe, Zepto, Pine Labs) | Some US funds will not invest directly in an Indian company | Indian or Gulf investors lead early rounds |

**Bottom line:** a US parent is the best fit, because our customers are US labs. Singapore is the strongest alternative if Asian funds (including US funds' Singapore and Hong Kong offices) lead. **Let the lead investor's requirement decide**, and avoid moving twice.

# 6. Next steps (next 30 days)

1. Agree segment focus (automotive and component quality first) and the seed budget range
2. Shortlist and approach candidates for Head of Lab Partnerships and Head of Manufacturing Partnerships
3. Take cross-border legal and tax advice on Delaware vs Singapore vs India-only
4. Start Phase 0: simulated plant build and the first 3 partner pilots
5. Prepare the seed deck using this note and the Strategy Memo

# Sources

- Mercor $2B gross run rate, June 2026 (Dealroom) – https://dealroom.co/news/137121-mercor-doubles-to-2b-gross-revenue-run-rate-as-ai-labs-buy-expert-data/
- Mercor revenue history (Sacra) – https://sacra.com/c/mercor/
- Mercor gross revenue vs contractor pay (Enterprise DNA) – https://enterprisedna.co/resources/ai-map/company/mercor
- Surge AI 2024 revenue (Sacra) – https://sacra.com/research/surge-ai
- Handshake AI growth – https://cryptobriefing.com/handshake-ai-1-billion-gross-revenue/
- Anthropic RL environment spend; RL environment economics (Epoch AI) – https://epoch.ai/gradient-updates/state-of-rl-envs
- Contract sizes and per-task prices (CXO Digital Pulse, citing Epoch AI) – https://www.cxodigitalpulse.com/?p=42733
- Exclusivity premium (FourWeekMBA, citing Epoch AI) – https://fourweekmba.com/rl-environment-pricing-the-cost-architecture/
- Delaware flip and India overseas investment rules – https://cwv.yourstory.com/2025/02/flip-structures-under-new-overseas-direct-investment-framework
- Place of effective management risk – https://blog.ipleaders.in/?p=69035
- Reverse flips (Razorpay) – https://www.commenda.io/blog/reverse-flip-holding-company-india
- Zepto and Pine Labs reverse flips – https://law.asia/indian-startups-reverse-flipping/
- Singapore vs Delaware for Indian founders (Osome) – https://osome.com/sg/blog/singapore-vs-delaware-for-indian-founders.amp/
- Singapore as default for Asian VC (Treelife) – https://treelife.in/tag/delaware-c-corp-india/
- Incorporation choices incl. UAE (eChai Ventures) – https://echai.ventures/startingup/seed-fundraising/where-and-how-should-i-incorporate-to-raise-and-does-the-delaware-flip-still-make-sense-for-indian-founders
- US parent vs Singapore parent (Stripe Atlas) – https://docs.stripe.com/atlas/singapore-founder-guide
