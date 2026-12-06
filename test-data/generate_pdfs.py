"""Generate the sample knowledge-base PDFs for two demo organizations.

Run from backend/:  uv run python ../test-data/generate_pdfs.py
Writes test-data/pdfs/<organization>/<file>.pdf (committed as sample data).
Each page holds one topic, so answers can cite exact pages.
"""
from pathlib import Path

import pymupdf

OUT = Path(__file__).parent / "pdfs"

DOCUMENTS: dict[str, dict[str, list[tuple[str, str]]]] = {
    "northbridge_university": {
        "Scholarship_Rules.pdf": [
            ("Northbridge University — Scholarship Rules 2026",
             "This document describes the scholarships offered by Northbridge University: the Merit Scholarship, "
             "the Need-Based Grant and the Sports Scholarship. Each section lists eligibility rules, award amounts "
             "and deadlines. Questions can be sent to the Scholarship Office at scholarships@northbridge.example."),
            ("Section 1 — Merit Scholarship",
             "The Merit Scholarship rewards academic excellence. It is worth 3,000 per academic year.\n\n"
             "Eligibility. A student is eligible for the Merit Scholarship only if ALL of the following conditions are met:\n"
             "1. The student is enrolled full-time.\n"
             "2. The student is in at least the second year of study (year 2 or higher). First-year students are not eligible.\n"
             "3. The student has a cumulative GPA of 3.5 or higher.\n"
             "4. The student does not already hold another university scholarship. Students who receive the Sports "
             "Scholarship or any other university scholarship are not eligible for the Merit Scholarship.\n\n"
             "The application deadline for the Merit Scholarship is 15 March."),
            ("Section 2 — Need-Based Grant",
             "The Need-Based Grant supports students with limited financial means. It is worth up to 2,500 per year.\n\n"
             "Eligibility. A student is eligible for the Need-Based Grant if ALL of the following are true:\n"
             "1. The annual family income is below 40,000.\n"
             "2. The student has a cumulative GPA of 2.5 or higher.\n\n"
             "Unlike the Merit Scholarship, the Need-Based Grant may be combined with other scholarships, including "
             "the Sports Scholarship. Applicants must submit proof of family income (tax return or salary statements). "
             "The deadline is 30 April."),
            ("Section 3 — Sports Scholarship",
             "The Sports Scholarship is awarded to members of official university sports teams. It is worth 2,000 per year.\n\n"
             "Eligibility. The student must be a member of an official university team and maintain a cumulative GPA "
             "of 2.8 or higher. The scholarship is renewed each year if the student remains on the team. "
             "Holders of the Sports Scholarship cannot also receive the Merit Scholarship."),
            ("Section 4 — How to Apply and Keeping a Scholarship",
             "How to apply:\n1. Log in to the Student Portal and open 'Scholarships'.\n"
             "2. Choose the scholarship and complete the online form.\n"
             "3. Upload the required documents (transcript; proof of income for the Need-Based Grant).\n"
             "4. Submit before the deadline. Decisions are emailed within 6 weeks.\n\n"
             "Keeping a scholarship. If a Merit Scholarship holder's GPA falls below 3.0, the student is placed on "
             "scholarship probation for one semester. If the GPA is still below 3.0 after probation, the scholarship "
             "is revoked. Scholarships may also be revoked for academic misconduct."),
        ],
        "Academic_Policies.pdf": [
            ("Academic Policies — Examinations",
             "Students must register for final exams through the Student Portal at least 14 days before the exam "
             "period. A student who misses an exam without a valid reason receives a failing grade for that exam. "
             "Students with a documented illness may request a make-up exam within 5 working days."),
            ("Late Submissions and Academic Misconduct",
             "Late assignments lose 10% of the grade per day late, for up to 3 days. Assignments more than 3 days "
             "late receive a grade of zero unless an extension was approved in advance.\n\n"
             "Academic misconduct, including plagiarism and unauthorised use of AI tools in exams, leads to a "
             "disciplinary hearing and may result in course failure or suspension."),
            ("Grade Appeals and Course Withdrawal",
             "To appeal a grade, submit form AC-3 to the department office within 10 working days of the grade "
             "being published. The department responds within 15 working days.\n\n"
             "Students may withdraw from a course until the end of week 6 of the semester without it appearing "
             "on their transcript."),
        ],
        "Student_Services_Guide.pdf": [
            ("Student Services — Library and ID Cards",
             "The main library is open Monday to Friday from 8:00 to 22:00 and on weekends from 10:00 to 18:00. "
             "A lost student ID card can be replaced at the Student Service Desk for a fee of 15. Bring a photo ID."),
            ("Housing and Contacts",
             "First-year students are guaranteed a place in university housing if they apply before 1 June. "
             "Housing questions: housing@northbridge.example. Admissions office phone: +1 555 0100. "
             "IT support: it-help@northbridge.example."),
        ],
    },
    "acme_corporation": {
        "Leave_Policy.pdf": [
            ("Acme Corporation — Leave Policy",
             "Annual leave. Full-time employees receive 24 days of paid annual leave per calendar year. Part-time "
             "employees receive leave in proportion to their contracted hours. Up to 5 unused days may be carried "
             "over to the next year; remaining unused days expire on 31 December."),
            ("Sick Leave",
             "Employees are entitled to 10 days of paid sick leave per year. A medical certificate is required for "
             "any absence longer than 2 consecutive days. Without a required medical certificate, the days beyond "
             "the second day are unpaid."),
            ("Parental Leave",
             "Employees may take 16 weeks of paid parental leave. To be eligible, ALL of the following must be true:\n"
             "1. The employee has at least 12 months of continuous employment with Acme.\n"
             "2. The employee works at least 20 hours per week.\n"
             "Requests must be submitted to HR at least 8 weeks before the planned start date."),
        ],
        "Remote_Work_Policy.pdf": [
            ("Remote Work Policy — Eligibility",
             "Employees may work remotely up to 3 days per week. An employee is eligible for remote work only if "
             "ALL of the following conditions are met:\n"
             "1. The employee has completed the 6-month probation period.\n"
             "2. The employee has no active performance warning.\n"
             "3. The employee's manager has approved the remote work arrangement."),
            ("Remote Work Policy — How to Request",
             "To request remote work, complete form HR-17 in the HR portal, attach your manager's approval, and "
             "submit it to HR. HR confirms within 5 working days. Acme provides a laptop and a monitor; other "
             "equipment is the employee's responsibility. Working from another country requires separate approval "
             "from HR and is limited to 20 days per year."),
        ],
        "Expense_Policy.pdf": [
            ("Expense Policy",
             "Business expenses are reimbursed if submitted within 30 days with receipts. Receipts are required for "
             "every expense above 25. The daily meal allowance during business travel is 40. Expenses above 500 "
             "require approval from a director before they are incurred."),
            ("How to Submit an Expense Claim",
             "1. Open 'Expenses' in the HR portal.\n2. Add each expense with its receipt photo.\n"
             "3. Submit the claim to your manager for approval.\n"
             "4. Approved claims are paid with the next monthly salary."),
        ],
    },
}


def build(path: Path, pages: list[tuple[str, str]]) -> None:
    doc = pymupdf.open()
    for title, body in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(60, 60, 540, 100), title, fontsize=15, fontname="helv")
        page.insert_textbox(pymupdf.Rect(60, 110, 540, 790), body, fontsize=11, fontname="helv")
    doc.save(path)
    doc.close()


if __name__ == "__main__":
    for org, files in DOCUMENTS.items():
        (OUT / org).mkdir(parents=True, exist_ok=True)
        for name, pages in files.items():
            build(OUT / org / name, pages)
            print(f"{org}/{name}: {len(pages)} pages")
