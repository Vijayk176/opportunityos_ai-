"""Explainable eligibility engine (pure Python: no database, no AI).

For every requirement of an opportunity it answers one of three things, and says WHY:

    satisfied  - your profile meets it
    failed     - your profile does not meet it
    unknown    - we cannot tell (your profile is missing the information, or the rule needs a human check)

Unknown is never treated as satisfied or as failed. AI similarity is never used here: a student who is
"very similar" to an opportunity is still not eligible if a hard rule fails.
"""
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

Status = Literal["satisfied", "failed", "unknown"]
Verdict = Literal["eligible", "possibly_eligible", "not_eligible"]


@dataclass(frozen=True)
class StudentFacts:
    degree_level_code: str | None = None
    degree_level_name: str | None = None
    degree_rank: int | None = None
    field_slug: str | None = None
    field_name: str | None = None
    cgpa: Decimal | None = None
    cgpa_scale: Decimal = Decimal("4.00")
    nationality_code: str | None = None
    nationality_name: str | None = None
    residence_code: str | None = None
    residence_name: str | None = None


@dataclass(frozen=True)
class DegreeLevel:
    code: str
    name: str
    rank: int


@dataclass(frozen=True)
class Rule:
    rule_type: str
    operator: str
    description: str
    is_mandatory: bool = True
    value_numeric: Decimal | None = None
    value_scale: Decimal | None = None
    value_text: str | None = None
    country_codes: tuple[str, ...] = ()
    country_names: tuple[str, ...] = ()
    source_url: str | None = None


@dataclass(frozen=True)
class Check:
    key: str
    label: str
    status: Status
    is_mandatory: bool
    requirement: str
    explanation: str
    source_url: str | None = None


@dataclass
class EligibilityResult:
    verdict: Verdict
    summary: str
    checks: list[Check] = field(default_factory=list)
    missing_profile_fields: list[str] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        return {s: sum(1 for c in self.checks if c.status == s) for s in ("satisfied", "failed", "unknown")}


def _pct(value: Decimal, scale: Decimal) -> Decimal:
    return (value / scale * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _list(names: tuple[str, ...]) -> str:
    return ", ".join(names) if names else "the listed countries"


def check_degree(student: StudentFacts, levels: list[DegreeLevel]) -> Check | None:
    """Opportunity degree levels = who the opportunity is FOR. A student may apply for their own level
    or for the next level up (e.g. a final-year bachelor's student applying for a master's program)."""
    if not levels:
        return None
    wanted = ", ".join(level.name for level in levels)
    requirement = f"For {wanted} level"
    if student.degree_rank is None:
        return Check("degree_level", "Degree level", "unknown", True, requirement,
                     "Add your current degree level to your profile.", None)
    for level in levels:
        if level.rank == student.degree_rank:
            return Check("degree_level", "Degree level", "satisfied", True, requirement,
                         f"You are at {student.degree_level_name} level.")
    for level in levels:
        if level.rank == student.degree_rank + 1:
            return Check("degree_level", "Degree level", "satisfied", True, requirement,
                         f"This is for {level.name} study, the next step after your {student.degree_level_name}. "
                         "Check that you will have finished your current degree before it starts.")
    return Check("degree_level", "Degree level", "failed", True, requirement,
                 f"Your level is {student.degree_level_name}; this opportunity is for {wanted}.")


def check_field(student: StudentFacts, field_slugs: list[str], field_names: list[str]) -> Check | None:
    """Fields are a PREFERENCE signal (providers usually accept 'related fields'), so this check is optional."""
    if not field_slugs:
        return None
    requirement = f"Preferred fields: {', '.join(field_names)}"
    if student.field_slug is None:
        return Check("field", "Field of study", "unknown", False, requirement,
                     "Add your field of study to your profile.")
    if student.field_slug in field_slugs:
        return Check("field", "Field of study", "satisfied", False, requirement,
                     f"Your field ({student.field_name}) is one of the preferred fields.")
    return Check("field", "Field of study", "failed", False, requirement,
                 f"Your field ({student.field_name}) is not listed. Related fields are often accepted: "
                 "check the official source.")


def _country_rule(rule: Rule, code: str | None, name: str | None, what: str, profile_hint: str) -> tuple[Status, str]:
    if code is None:
        return "unknown", f"Add your {profile_hint} to your profile."
    inside = code in rule.country_codes
    if rule.operator == "in":
        return ("satisfied", f"Your {what} ({name}) is on the list.") if inside else \
               ("failed", f"Only {what}s of {_list(rule.country_names)} qualify; yours is {name}.")
    if rule.operator == "not_in":
        return ("failed", f"{what.capitalize()}s of {_list(rule.country_names)} are excluded, including yours ({name}).") \
            if inside else ("satisfied", f"Your {what} ({name}) is not excluded.")
    return "unknown", "This rule could not be checked automatically."


def check_rule(student: StudentFacts, rule: Rule, index: int) -> Check:
    key = f"rule_{index}_{rule.rule_type}"
    label = {
        "min_cgpa": "Minimum CGPA", "nationality": "Nationality", "residency": "Country of residence",
        "max_age": "Age limit", "language": "Language", "work_experience": "Work experience", "other": "Other requirement",
    }.get(rule.rule_type, rule.rule_type)

    def make(status: Status, explanation: str) -> Check:
        return Check(key, label, status, rule.is_mandatory, rule.description, explanation, rule.source_url)

    if rule.rule_type == "min_cgpa" and rule.value_numeric is not None and rule.value_scale:
        if student.cgpa is None:
            return make("unknown", "Add your CGPA to your profile.")
        needed = _pct(rule.value_numeric, rule.value_scale)
        have = _pct(student.cgpa, student.cgpa_scale)
        same_scale = student.cgpa_scale == rule.value_scale
        mine = f"{student.cgpa}/{student.cgpa_scale}" + ("" if same_scale else f" ({have}%)")
        theirs = f"{rule.value_numeric}/{rule.value_scale}" + ("" if same_scale else f" ({needed}%)")
        ok = student.cgpa >= rule.value_numeric if same_scale else have >= needed
        if not same_scale:
            note = " Different grading scales were compared as percentages; the provider may convert differently."
        else:
            note = ""
        return make("satisfied" if ok else "failed",
                    f"Your CGPA {mine} {'meets' if ok else 'is below'} the minimum {theirs}.{note}")

    if rule.rule_type == "nationality":
        status, why = _country_rule(rule, student.nationality_code, student.nationality_name, "nationality", "nationality")
        return make(status, why)

    if rule.rule_type == "residency":
        status, why = _country_rule(rule, student.residence_code, student.residence_name,
                                    "country of residence", "country of residence")
        return make(status, why)

    # max_age, language, work_experience, other: the profile has no reliable data for these yet.
    return make("unknown", "Check this yourself on the official source: it cannot be verified from your profile.")


def evaluate(
    student: StudentFacts,
    rules: list[Rule],
    degree_levels: list[DegreeLevel],
    field_slugs: list[str],
    field_names: list[str],
    is_expired: bool = False,
) -> EligibilityResult:
    checks: list[Check] = []
    degree = check_degree(student, degree_levels)
    if degree:
        checks.append(degree)
    checks.extend(check_rule(student, rule, i) for i, rule in enumerate(rules, start=1))
    fld = check_field(student, field_slugs, field_names)
    if fld:
        checks.append(fld)

    mandatory = [c for c in checks if c.is_mandatory]
    failed = [c for c in mandatory if c.status == "failed"]
    unknown = [c for c in mandatory if c.status == "unknown"]

    if failed:
        verdict: Verdict = "not_eligible"
        summary = f"Not eligible: {len(failed)} required condition{'s' if len(failed) > 1 else ''} not met."
    elif unknown:
        verdict = "possibly_eligible"
        summary = (f"Possibly eligible: nothing fails, but {len(unknown)} required condition"
                   f"{'s' if len(unknown) > 1 else ''} could not be checked.")
    else:
        verdict = "eligible"
        summary = "Meets every requirement recorded for this listing. Always confirm on the official source."
    if is_expired:
        summary += " This opportunity has already closed."

    missing = []
    if student.degree_rank is None:
        missing.append("degree level")
    if student.field_slug is None:
        missing.append("field of study")
    if student.cgpa is None:
        missing.append("CGPA")
    if student.nationality_code is None:
        missing.append("nationality")
    if student.residence_code is None:
        missing.append("country of residence")
    return EligibilityResult(verdict=verdict, summary=summary, checks=checks, missing_profile_fields=missing)
