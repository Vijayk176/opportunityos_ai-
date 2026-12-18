"""Unit tests for the explainable eligibility engine (no database needed)."""
from decimal import Decimal as D

from app.services.eligibility import DegreeLevel, Rule, StudentFacts, evaluate

BACHELOR = DegreeLevel("bachelor", "Bachelor's", 3)
MASTER = DegreeLevel("master", "Master's", 4)
PHD = DegreeLevel("phd", "PhD", 5)

AYESHA = StudentFacts(
    degree_level_code="bachelor", degree_level_name="Bachelor's", degree_rank=3,
    field_slug="computer-science", field_name="Computer Science",
    cgpa=D("3.40"), cgpa_scale=D("4.00"),
    nationality_code="PK", nationality_name="Pakistan", residence_code="PK", residence_name="Pakistan",
)
CGPA_3 = Rule("min_cgpa", "gte", "Minimum CGPA 3.00/4.00", value_numeric=D("3.00"), value_scale=D("4.00"))
SOUTH_ASIA = Rule("nationality", "in", "Citizens of PK, BD, NP, LK", country_codes=("PK", "BD", "NP", "LK"),
                  country_names=("Pakistan", "Bangladesh", "Nepal", "Sri Lanka"))
NOT_JAPAN = Rule("residency", "not_in", "Not for residents of Japan", country_codes=("JP",), country_names=("Japan",))


def _status(result, key_part: str) -> str:
    return next(c.status for c in result.checks if key_part in c.key)


def test_all_requirements_met_is_eligible() -> None:
    r = evaluate(AYESHA, [CGPA_3, SOUTH_ASIA, NOT_JAPAN], [MASTER], ["computer-science"], ["Computer Science"])
    assert r.verdict == "eligible"
    assert r.counts == {"satisfied": 5, "failed": 0, "unknown": 0}


def test_one_failed_mandatory_rule_makes_not_eligible() -> None:
    low = StudentFacts(**{**AYESHA.__dict__, "cgpa": D("2.80")})
    r = evaluate(low, [CGPA_3], [], [], [])
    assert r.verdict == "not_eligible"
    assert "2.80/4.00 is below the minimum 3.00/4.00" in r.checks[0].explanation


def test_missing_profile_data_is_unknown_not_failed() -> None:
    r = evaluate(StudentFacts(), [CGPA_3, SOUTH_ASIA], [MASTER], [], [])
    assert r.verdict == "possibly_eligible"
    assert {c.status for c in r.checks} == {"unknown"}
    assert {"CGPA", "nationality", "degree level"} <= set(r.missing_profile_fields)


def test_unknown_never_hides_a_failure() -> None:
    no_cgpa = StudentFacts(**{**AYESHA.__dict__, "cgpa": None, "nationality_code": "IN", "nationality_name": "India"})
    r = evaluate(no_cgpa, [CGPA_3, SOUTH_ASIA], [], [], [])
    assert r.verdict == "not_eligible"  # nationality fails, even though CGPA is unknown
    assert _status(r, "min_cgpa") == "unknown" and _status(r, "nationality") == "failed"


def test_not_in_rule() -> None:
    in_japan = StudentFacts(**{**AYESHA.__dict__, "residence_code": "JP", "residence_name": "Japan"})
    assert evaluate(in_japan, [NOT_JAPAN], [], [], []).verdict == "not_eligible"
    assert evaluate(AYESHA, [NOT_JAPAN], [], [], []).verdict == "eligible"


def test_cgpa_on_different_scale_compared_as_percentage() -> None:
    five_scale = StudentFacts(**{**AYESHA.__dict__, "cgpa": D("4.00"), "cgpa_scale": D("5.00")})  # 80%
    r = evaluate(five_scale, [CGPA_3], [], [], [])  # needs 75%
    assert r.verdict == "eligible"
    assert "80.0%" in r.checks[0].explanation and "75.0%" in r.checks[0].explanation


def test_degree_own_level_or_next_level_only() -> None:
    assert _status(evaluate(AYESHA, [], [BACHELOR], [], []), "degree") == "satisfied"
    assert _status(evaluate(AYESHA, [], [MASTER], [], []), "degree") == "satisfied"  # next step
    assert _status(evaluate(AYESHA, [], [PHD], [], []), "degree") == "failed"       # two steps up


def test_field_mismatch_is_optional_and_does_not_block() -> None:
    r = evaluate(AYESHA, [], [], ["economics"], ["Economics"])
    assert _status(r, "field") == "failed"
    assert r.verdict == "eligible"


def test_manual_rules_stay_unknown() -> None:
    lang = Rule("language", "text", "IELTS 6.5 or equivalent")
    optional = Rule("work_experience", "text", "Work experience preferred", is_mandatory=False)
    r = evaluate(AYESHA, [lang, optional], [], [], [])
    assert r.verdict == "possibly_eligible"
    assert all(c.status == "unknown" for c in r.checks)


def test_expired_is_mentioned() -> None:
    assert "closed" in evaluate(AYESHA, [], [], [], [], is_expired=True).summary
