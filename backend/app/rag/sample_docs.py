"""Fictional 'official' PDFs for three SAMPLE opportunities, generated with PyMuPDF.

They exist only so the assistant can be demonstrated without real documents. Every page carries a
SAMPLE banner and the content matches the fictional seed listings (app/seed/data.py). Nothing here
describes a real scholarship or organisation.
"""
import pymupdf

BANNER = "SAMPLE DOCUMENT - FICTIONAL, FOR DEMONSTRATION ONLY. NOT A REAL OPPORTUNITY."

SAMPLE_DOCUMENTS: list[dict] = [
    {
        "slug": "sample-masters-scholarship-ai-germany",
        "filename": "sample-masters-ai-scholarship-guidelines.pdf",
        "title": "Sample Master's Scholarship in AI - Applicant Guidelines",
        "pages": [
            [
                "1. About the scholarship",
                "The Sample Global Education Foundation offers a fully funded scholarship for a two-year master's "
                "degree in artificial intelligence, machine learning or data science at a partner university in "
                "Berlin, Germany. The programme is taught in English.",
                "2. What the scholarship covers",
                "The scholarship covers full tuition fees for four semesters. Scholars receive a monthly living "
                "stipend of 1,200 euros, paid at the start of each month. Health insurance is provided for the full "
                "duration of the programme. One return economy flight between the home country and Germany is "
                "reimbursed after arrival.",
            ],
            [
                "3. Eligibility requirements",
                "Applicants must hold a bachelor's degree in computer science, software engineering, mathematics or "
                "a closely related field. Applicants must have a minimum CGPA of 3.0 on a 4.0 scale, or an "
                "equivalent result on another grading scale. Final-year bachelor's students may apply if they "
                "graduate before the programme starts.",
                "English proficiency is required: IELTS Academic 6.5 overall with no band below 6.0, or TOEFL iBT "
                "90, or an equivalent test. Applicants whose previous degree was taught entirely in English may "
                "submit an English medium of instruction letter instead of a test score.",
                "There is no age limit and applicants of all nationalities are welcome.",
            ],
            [
                "4. Required documents",
                "Applicants must upload the following documents as PDF files: a CV of at most two pages, a "
                "motivation letter of at most 1,000 words, bachelor's transcripts and degree certificate, proof of "
                "English proficiency, and two academic recommendation letters. Recommendation letters must be sent "
                "directly by the referees through the application portal.",
                "5. Selection process and timeline",
                "Applications close on the deadline shown on the listing, at 23:59 Berlin time. Shortlisted "
                "applicants are invited to an online interview of about 30 minutes. Final results are announced by "
                "email within eight weeks of the deadline. The programme starts in October.",
                "6. Contact",
                "Questions about this sample scholarship can be sent to scholarships@example.org.",
            ],
        ],
    },
    {
        "slug": "sample-south-asia-phd-fellowship",
        "filename": "sample-south-asia-doctoral-scholarship-call.pdf",
        "title": "Sample South Asia Doctoral Research Scholarship - Call for Applications",
        "pages": [
            [
                "1. Purpose",
                "The Sample South Asia Doctoral Research Scholarship supports PhD research in computing, public "
                "health or economics at a partner university in London, United Kingdom.",
                "2. Funding",
                "The scholarship pays full tuition fees, a yearly stipend of 19,000 pounds and a research allowance "
                "of 2,000 pounds per year for conference travel and equipment. Funding lasts up to four years, "
                "subject to satisfactory annual progress reviews.",
            ],
            [
                "3. Who can apply",
                "The scholarship is open only to citizens of Pakistan, Bangladesh, Nepal and Sri Lanka. Dual "
                "nationals are eligible if one of their nationalities is from this list. Applicants must hold a "
                "master's degree with a minimum CGPA of 3.2 on a 4.0 scale.",
                "Applicants must submit a research proposal of 2,000 to 3,000 words and identify a possible "
                "supervisor at the partner university. Previous publications are welcome but not required.",
                "4. How to apply",
                "Submit the online form, the research proposal, master's transcripts, a CV and two references "
                "before the deadline shown on the listing, at 17:00 London time. Late applications are not "
                "considered.",
            ],
        ],
    },
    {
        "slug": "sample-software-engineering-internship-singapore",
        "filename": "sample-software-internship-information-pack.pdf",
        "title": "Sample Software Engineering Summer Internship - Information Pack",
        "pages": [
            [
                "1. The internship",
                "Sample Tech Labs offers a paid 12-week summer internship in Singapore. Interns join a product team "
                "and build backend services and data pipelines with Python, PostgreSQL, REST APIs and cloud tools.",
                "2. Pay and support",
                "Interns receive a monthly stipend of 2,500 Singapore dollars. Housing support of up to 800 "
                "Singapore dollars per month is available for interns relocating from outside Singapore. Each "
                "intern is paired with a mentor and has a weekly one-to-one meeting.",
                "3. Who should apply",
                "The internship is open to bachelor's and master's students in computer science or software "
                "engineering. Students in their third or final year are preferred. Interns must be available for "
                "all 12 weeks, starting in June.",
                "4. Selection",
                "Selection has two steps: a 60-minute online coding assessment, followed by a technical interview. "
                "No cover letter is required.",
            ],
        ],
    },
]


def build_pdf(doc_spec: dict) -> bytes:
    """Render a simple A4 PDF: banner + title on page 1, numbered headings and paragraphs."""
    pdf = pymupdf.open()
    for page_no, paragraphs in enumerate(doc_spec["pages"], start=1):
        page = pdf.new_page(width=595, height=842)  # A4 in points
        page.insert_textbox(pymupdf.Rect(50, 30, 545, 60), BANNER, fontsize=8, fontname="helv",
                            color=(0.6, 0.1, 0.1))
        y = 70
        if page_no == 1:
            page.insert_textbox(pymupdf.Rect(50, y, 545, y + 50), doc_spec["title"], fontsize=15, fontname="hebo")
            y += 50
        for para in paragraphs:
            is_heading = para[:2].rstrip(".").isdigit() and len(para) < 60
            size = 12 if is_heading else 10.5
            rect = pymupdf.Rect(50, y, 545, 800)
            spare = page.insert_textbox(rect, para, fontsize=size, fontname="hebo" if is_heading else "helv")
            if spare < 0:
                raise ValueError(f"Text does not fit on page {page_no}")
            y = 800 - spare + (6 if is_heading else 12)
        page.insert_textbox(pymupdf.Rect(50, 810, 545, 830), f"Page {page_no} of {len(doc_spec['pages'])}",
                            fontsize=8, fontname="helv", align=1)
    pdf.set_metadata({"title": doc_spec["title"], "creationDate": "D:20261217000000",
                      "modDate": "D:20261217000000", "producer": "OpportunityOS sample generator"})
    data = pdf.tobytes(garbage=3, deflate=True)
    pdf.close()
    return data
