"""Seed data for local development and demonstrations.

IMPORTANT: every organization and opportunity below is FICTIONAL SAMPLE DATA.
All URLs use example.org (a domain reserved for documentation, RFC 2606), and every
opportunity is stored with is_sample_data = true so the UI can label it clearly.
Real opportunities must be added by an administrator from official sources.
"""
from typing import Any

# ISO 3166-1 alpha-2 codes
COUNTRIES: list[tuple[str, str]] = [
    ("AE", "United Arab Emirates"), ("AT", "Austria"), ("AU", "Australia"), ("BD", "Bangladesh"),
    ("BE", "Belgium"), ("CA", "Canada"), ("CH", "Switzerland"), ("CN", "China"),
    ("DE", "Germany"), ("DK", "Denmark"), ("EG", "Egypt"), ("ES", "Spain"), ("FI", "Finland"),
    ("FR", "France"), ("GB", "United Kingdom"), ("HU", "Hungary"), ("ID", "Indonesia"),
    ("IE", "Ireland"), ("IN", "India"), ("IT", "Italy"), ("JP", "Japan"), ("KR", "South Korea"),
    ("LK", "Sri Lanka"), ("MY", "Malaysia"), ("NG", "Nigeria"), ("NL", "Netherlands"),
    ("NO", "Norway"), ("NP", "Nepal"), ("NZ", "New Zealand"), ("PK", "Pakistan"),
    ("QA", "Qatar"), ("SA", "Saudi Arabia"), ("SE", "Sweden"), ("SG", "Singapore"),
    ("TR", "Turkey"), ("US", "United States"),
]

# (code, display name, rank) — rank makes "bachelor or above" a simple comparison
DEGREE_LEVELS: list[tuple[str, str, int]] = [
    ("matric", "Matriculation / O-Level", 1),
    ("intermediate", "Intermediate / A-Level", 2),
    ("bachelor", "Bachelor's", 3),
    ("master", "Master's", 4),
    ("phd", "PhD", 5),
    ("postdoc", "Postdoctoral", 6),
]

# (name, slug)
ACADEMIC_FIELDS: list[tuple[str, str]] = [
    ("Computer Science", "computer-science"),
    ("Software Engineering", "software-engineering"),
    ("Artificial Intelligence", "artificial-intelligence"),
    ("Data Science", "data-science"),
    ("Electrical Engineering", "electrical-engineering"),
    ("Mechanical Engineering", "mechanical-engineering"),
    ("Business Administration", "business-administration"),
    ("Economics", "economics"),
    ("Mathematics", "mathematics"),
    ("Physics", "physics"),
    ("Biological Sciences", "biological-sciences"),
    ("Public Health", "public-health"),
    ("Social Sciences", "social-sciences"),
    ("Media and Communication", "media-and-communication"),
]

# Top-level categories: (name, slug, description)
CATEGORIES: list[tuple[str, str, str]] = [
    ("Scholarships", "scholarships", "Funding for degree study."),
    ("Internships & Jobs", "internships-jobs", "Internships, graduate roles and part-time jobs."),
    ("Fellowships", "fellowships", "Leadership, policy and professional fellowships."),
    ("Exchange Programs", "exchange-programs", "International student exchange and study-abroad programs."),
    ("Research Opportunities", "research-opportunities", "Research assistantships and summer research programs."),
    ("Competitions & Hackathons", "competitions-hackathons", "Coding contests, hackathons and challenges."),
    ("Conferences", "conferences", "Academic and industry conferences, including travel grants."),
    ("Courses & Training", "courses-training", "Online courses, bootcamps and training programs."),
]

# Subcategories: (parent slug, name, slug)
SUBCATEGORIES: list[tuple[str, str, str]] = [
    ("scholarships", "Undergraduate Scholarships", "undergraduate-scholarships"),
    ("scholarships", "Postgraduate Scholarships", "postgraduate-scholarships"),
    ("internships-jobs", "Software Internships", "software-internships"),
    ("research-opportunities", "Summer Research", "summer-research"),
]

# (name, org_type, country_code)
ORGANIZATIONS: list[tuple[str, str, str | None]] = [
    ("Sample Global Education Foundation", "foundation", "DE"),
    ("Sample Northern Technical University", "university", "SE"),
    ("Sample Tech Labs", "company", "SG"),
    ("Sample Policy Institute", "ngo", "GB"),
    ("Sample Asia Exchange Network", "international_org", "JP"),
    ("Sample AI Research Centre", "university", "CA"),
    ("Sample Developer Community", "ngo", None),
    ("Sample Open Learning Academy", "company", "US"),
]

# deadline_days: days from "now" when seeding (negative = already expired, None = rolling/unknown)
# rules: list of dicts matching opportunity_eligibility_rules columns (+ optional "countries")
OPPORTUNITIES: list[dict[str, Any]] = [
    {
        "slug": "sample-masters-scholarship-ai-germany",
        "title": "Sample Fully Funded Master's Scholarship in AI",
        "summary": "Two-year fully funded master's study in artificial intelligence for international students.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. This fictional scholarship funds a two-year master's "
            "degree in artificial intelligence, machine learning or data science. It covers tuition, "
            "a monthly living stipend, health insurance and one return flight. Applicants need a "
            "bachelor's degree in computer science or a related field, a minimum CGPA of 3.0 on a 4.0 "
            "scale and English proficiency (IELTS 6.5 or equivalent)."
        ),
        "category": "postgraduate-scholarships", "organization": "Sample Global Education Foundation",
        "country": "DE", "location": "Berlin, Germany", "funding": "fully_funded",
        "benefits": "Tuition, monthly stipend, health insurance, travel allowance.",
        "deadline_days": 45, "timezone": "Europe/Berlin",
        "degrees": ["master"], "fields": ["computer-science", "artificial-intelligence", "data-science"],
        "rules": [
            {"rule_type": "min_cgpa", "operator": "gte", "value_numeric": 3.00, "value_scale": 4.00,
             "description": "Minimum CGPA of 3.00 on a 4.00 scale in the bachelor's degree."},
            {"rule_type": "language", "operator": "text", "value_text": "IELTS 6.5 or equivalent",
             "description": "English proficiency: IELTS 6.5 overall or an equivalent test."},
        ],
    },
    {
        "slug": "sample-undergraduate-merit-scholarship-sweden",
        "title": "Sample Undergraduate Merit Scholarship",
        "summary": "Partial tuition waiver for high-achieving undergraduate students in engineering.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional 50% tuition waiver for international "
            "bachelor's students in engineering programs. Renewable each year if the student keeps a "
            "CGPA of at least 3.3."
        ),
        "category": "undergraduate-scholarships", "organization": "Sample Northern Technical University",
        "country": "SE", "location": "Stockholm, Sweden", "funding": "partially_funded",
        "benefits": "50% tuition waiver, renewable annually.",
        "deadline_days": 20, "timezone": "Europe/Stockholm",
        "degrees": ["bachelor"], "fields": ["electrical-engineering", "mechanical-engineering", "software-engineering"],
        "rules": [
            {"rule_type": "min_cgpa", "operator": "gte", "value_numeric": 3.30, "value_scale": 4.00,
             "description": "Minimum CGPA of 3.30 on a 4.00 scale."},
        ],
    },
    {
        "slug": "sample-south-asia-phd-fellowship",
        "title": "Sample South Asia Doctoral Research Scholarship",
        "summary": "Full PhD funding reserved for citizens of selected South Asian countries.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. This fictional doctoral scholarship supports PhD "
            "research in computing, public health or economics. It is open only to citizens of "
            "Pakistan, Bangladesh, Nepal and Sri Lanka who hold a master's degree."
        ),
        "category": "postgraduate-scholarships", "organization": "Sample Global Education Foundation",
        "country": "GB", "location": "London, United Kingdom", "funding": "fully_funded",
        "benefits": "Tuition, stipend and research allowance for up to four years.",
        "deadline_days": 75, "timezone": "Europe/London",
        "degrees": ["phd"], "fields": ["computer-science", "public-health", "economics"],
        "rules": [
            {"rule_type": "nationality", "operator": "in", "countries": ["PK", "BD", "NP", "LK"],
             "description": "Applicants must be citizens of Pakistan, Bangladesh, Nepal or Sri Lanka."},
            {"rule_type": "min_cgpa", "operator": "gte", "value_numeric": 3.20, "value_scale": 4.00,
             "description": "Minimum CGPA of 3.20 on a 4.00 scale in the master's degree."},
        ],
    },
    {
        "slug": "sample-software-engineering-internship-singapore",
        "title": "Sample Software Engineering Summer Internship",
        "summary": "Paid 12-week internship building backend services and data pipelines.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional paid summer internship for students in "
            "their third or final year. Interns work with Python, PostgreSQL, APIs and cloud tools on "
            "a real product team."
        ),
        "category": "software-internships", "organization": "Sample Tech Labs",
        "country": "SG", "location": "Singapore", "funding": "fully_funded",
        "benefits": "Monthly stipend, housing support and mentorship.",
        "deadline_days": 10, "timezone": "Asia/Singapore",
        "degrees": ["bachelor", "master"], "fields": ["computer-science", "software-engineering"],
        "rules": [
            {"rule_type": "work_experience", "operator": "text", "value_text": "Third or final year students",
             "is_mandatory": False,
             "description": "Preferred: students in their third or final year of study."},
        ],
    },
    {
        "slug": "sample-remote-data-analyst-internship",
        "title": "Sample Remote Data Analyst Internship",
        "summary": "Part-time remote internship analysing education data.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional unpaid remote internship for students "
            "interested in data analysis, SQL and dashboards. Flexible hours."
        ),
        "category": "internships-jobs", "organization": "Sample Open Learning Academy",
        "country": None, "location": "Remote", "remote": True, "funding": "unfunded",
        "benefits": "Certificate and recommendation letter.",
        "deadline_days": None, "rolling": True, "timezone": None,
        "degrees": ["bachelor"], "fields": ["data-science", "computer-science", "economics"],
        "rules": [],
    },
    {
        "slug": "sample-young-leaders-policy-fellowship",
        "title": "Sample Young Leaders Policy Fellowship",
        "summary": "Six-month policy fellowship on technology and society.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional fellowship for recent graduates who want "
            "to work on technology policy, digital rights and public interest technology. Applicants "
            "must be under 30 years old."
        ),
        "category": "fellowships", "organization": "Sample Policy Institute",
        "country": "GB", "location": "London, United Kingdom", "funding": "partially_funded",
        "benefits": "Monthly allowance; travel not covered.",
        "deadline_days": 30, "timezone": "Europe/London",
        "degrees": ["bachelor", "master"], "fields": ["social-sciences", "computer-science", "economics"],
        "rules": [
            {"rule_type": "max_age", "operator": "lte", "value_numeric": 29,
             "description": "Applicants must be 29 years old or younger on the deadline date."},
        ],
    },
    {
        "slug": "sample-asia-semester-exchange",
        "title": "Sample Asia Semester Exchange Program",
        "summary": "One-semester exchange at partner universities in Japan.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional semester exchange for undergraduate "
            "students. Credits transfer to the home university. Residents of Japan are not eligible."
        ),
        "category": "exchange-programs", "organization": "Sample Asia Exchange Network",
        "country": "JP", "location": "Tokyo, Japan", "funding": "partially_funded",
        "benefits": "Tuition waiver at host university; students pay living costs.",
        "deadline_days": 60, "timezone": "Asia/Tokyo",
        "degrees": ["bachelor"], "fields": [],
        "rules": [
            {"rule_type": "residency", "operator": "not_in", "countries": ["JP"],
             "description": "Applicants must not already be residents of Japan."},
            {"rule_type": "min_cgpa", "operator": "gte", "value_numeric": 2.80, "value_scale": 4.00,
             "description": "Minimum CGPA of 2.80 on a 4.00 scale."},
        ],
    },
    {
        "slug": "sample-summer-research-machine-learning",
        "title": "Sample Summer Research Program in Machine Learning",
        "summary": "Ten-week funded research placement in a machine learning lab.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional summer research program where "
            "undergraduates join a lab working on natural language processing, retrieval-augmented "
            "generation and vector search."
        ),
        "category": "summer-research", "organization": "Sample AI Research Centre",
        "country": "CA", "location": "Toronto, Canada", "funding": "fully_funded",
        "benefits": "Stipend, accommodation and travel.",
        "deadline_days": 5, "timezone": "America/Toronto",
        "degrees": ["bachelor"], "fields": ["computer-science", "artificial-intelligence", "mathematics"],
        "rules": [
            {"rule_type": "min_cgpa", "operator": "gte", "value_numeric": 3.50, "value_scale": 4.00,
             "description": "Minimum CGPA of 3.50 on a 4.00 scale."},
        ],
    },
    {
        "slug": "sample-national-hackathon",
        "title": "Sample National Student Hackathon",
        "summary": "48-hour hackathon on AI for education.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional weekend hackathon where student teams "
            "build AI tools for education. Prizes for the top three teams."
        ),
        "category": "competitions-hackathons", "organization": "Sample Developer Community",
        "country": "PK", "location": "Karachi, Pakistan", "funding": "unknown",
        "benefits": "Prizes, mentorship and networking.",
        "deadline_days": 14, "timezone": "Asia/Karachi",
        "degrees": ["intermediate", "bachelor", "master"], "fields": [],
        "rules": [],
    },
    {
        "slug": "sample-programming-contest-expired",
        "title": "Sample Online Programming Contest (Expired)",
        "summary": "Algorithmic programming contest. Registration has closed.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional online competitive programming contest. "
            "Its deadline has passed, so it demonstrates expired-opportunity handling."
        ),
        "category": "competitions-hackathons", "organization": "Sample Developer Community",
        "country": None, "location": "Online", "remote": True, "funding": "unknown",
        "benefits": "Certificates and prizes.",
        "deadline_days": -10, "timezone": "UTC",
        "degrees": ["bachelor", "master"], "fields": ["computer-science"],
        "rules": [],
    },
    {
        "slug": "sample-database-systems-conference-travel-grant",
        "title": "Sample Database Systems Conference Student Travel Grant",
        "summary": "Travel grant for students presenting at a database systems conference.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional travel grant covering registration and "
            "part of the travel cost for students presenting work on databases, query optimization "
            "or vector databases."
        ),
        "category": "conferences", "organization": "Sample AI Research Centre",
        "country": "CA", "location": "Vancouver, Canada", "funding": "partially_funded",
        "benefits": "Registration fee and travel support.",
        "deadline_days": 40, "timezone": "America/Vancouver",
        "degrees": ["bachelor", "master", "phd"], "fields": ["computer-science", "data-science"],
        "rules": [],
    },
    {
        "slug": "sample-cloud-and-devops-bootcamp",
        "title": "Sample Free Cloud and DevOps Bootcamp",
        "summary": "Eight-week online training in Docker, CI/CD and cloud fundamentals.",
        "description": (
            "SAMPLE LISTING FOR DEMONSTRATION. A fictional free online bootcamp covering Linux, "
            "Docker, Git, CI/CD pipelines and cloud deployment basics."
        ),
        "category": "courses-training", "organization": "Sample Open Learning Academy",
        "country": None, "location": "Online", "remote": True, "funding": "fully_funded",
        "benefits": "Free course and certificate of completion.",
        "deadline_days": 25, "timezone": "UTC",
        "degrees": [], "fields": [],
        "rules": [],
    },
]

DEMO_STUDENT_PROFILE: dict[str, Any] = {
    "degree_level_code": "bachelor",
    "field_slug": "computer-science",
    "institution_name": "Sample University (demo)",
    "cgpa": 3.40,
    "cgpa_scale": 4.00,
    "graduation_year": 2028,
    "nationality_code": "PK",
    "residence_country_code": "PK",
    "interests_text": (
        "Machine learning, retrieval-augmented generation, databases and backend development. "
        "Interested in funded master's programs and research internships abroad."
    ),
    "preferred_countries": ["DE", "SE", "CA", "GB"],
    "preferred_categories": ["scholarships", "research-opportunities", "internships-jobs"],
}
