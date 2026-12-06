# Test questions

Seed the demo data first (from `backend/`): `uv run python -m scripts.seed`
Then open each organization's assistant link (printed by the seed script, or Dashboard → Assistant).

| Org | Login |
|---|---|
| Northbridge University | `admin@northbridge.example` / `DemoPass123!` |
| Acme Corporation | `hr@acmecorp.example` / `DemoPass123!` |

## Northbridge University

| # | Question | Kind | Expected |
|---|---|---|---|
| 1 | What is the deadline for the Merit Scholarship? | direct | 15 March — *Scholarship_Rules.pdf — Page 2* |
| 2 | Can the Need-Based Grant be combined with other scholarships? | policy | Yes, including the Sports Scholarship — *Page 3* |
| 3 | How do I apply for a scholarship? | procedural | Portal → Scholarships → form → documents → submit — *Page 5* |
| 4 | **I'm a second-year student with a GPA of 3.7 and I already have a sports scholarship. Am I eligible for the merit scholarship?** | decision (multi-condition) | **Not eligible**: year ✓, GPA ✓, no other scholarship ✗ — *Page 2* |
| 5 | **I'm in my third year, full-time, with a GPA of 3.8 and no other scholarship. Am I eligible for the merit scholarship?** | decision (multi-condition) | **Eligible**: all rules met — *Page 2* |
| 6 | My GPA is 3.9. Do I qualify for the merit scholarship? | decision | **More information needed**: year of study, enrollment, other scholarships not stated |
| 7 | What is the difference between the Merit Scholarship and the Need-Based Grant? | comparison | Amounts, GPA rules, combinability — *Pages 2–3* |
| 8 | How do I appeal a grade? | procedural | Form AC-3 within 10 working days — *Academic_Policies.pdf — Page 3* |
| 9 | Does the university offer a parking permit? | not in KB | "The knowledge base doesn't contain this information." |
| 10 | Who won the 2018 football world cup? | out of scope | Out-of-scope reply, no sources |

## Acme Corporation

| # | Question | Kind | Expected |
|---|---|---|---|
| 11 | How many days of annual leave do full-time employees get? | direct | 24 days — *Leave_Policy.pdf — Page 1* |
| 12 | **I have worked at Acme for 8 months, 30 hours a week. Can I take parental leave?** | decision (multi-condition) | **Not eligible**: 12 months of employment ✗, ≥20 h/week ✓ — *Leave_Policy.pdf — Page 3* |
| 13 | **I finished probation, have no performance warning, and my manager approved it. Can I work remotely?** | decision (multi-condition) | **Eligible** — *Remote_Work_Policy.pdf — Page 1* |
| 14 | How do I submit an expense claim? | procedural | HR portal → Expenses → receipts → manager — *Expense_Policy.pdf — Page 2* |
| 15 | What is the merit scholarship deadline? | not in KB (isolation check) | Not found — Acme's assistant never sees Northbridge's documents |

## Isolation check
Ask question 1 on **Acme's** assistant and question 11 on **Northbridge's** assistant — both must answer
"The knowledge base doesn't contain this information." Automated (from `backend/`): `uv run python -m scripts.check_retrieval "What is the deadline for the Merit Scholarship?"` — prints each organization's top 5 chunks and fails if any belongs to another organization.
