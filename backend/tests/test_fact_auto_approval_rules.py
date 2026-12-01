"""Rules should never auto-approve a source URL alone."""
from dataclasses import dataclass
from datetime import datetime, timezone

from app.services.auto_approve_facts import _claims, _host, evidence_decision


@dataclass
class Fact:
    current_status: str = "candidate"
    fact_key: str = "discipline_area"


@dataclass
class Version:
    status: str = "candidate"
    value_json: dict = None


def source_example(text="Computer Science and Engineering"):
    @dataclass
    class Evidence:
        supports_or_conflicts: str = "supports"
        evidence_excerpt: str = text

    @dataclass
    class Document:
        canonical_url: str = "https://university.example.edu/course/12"
        fetch_status: str = "fetched"
        http_status: int = 200
        retrieved_at: datetime = datetime.now(timezone.utc)

    @dataclass
    class Source:
        enabled: bool = True
        source_type: str = "official_university"
        allowed_use_policy: str = "public_dataset"
        authority_tier: int = 1
        base_url: str = "https://university.example.edu"

    return (Evidence(), Document(), Source())


def test_authoritative_exact_excerpt():
    assert evidence_decision(Fact(), Version(value_json={"name": "Computer Science and Engineering"}),
                             [source_example()])[0] is True


def test_not_automatically_approving_financial_claim():
    assert not evidence_decision(Fact(fact_key="tuition"),
                                 Version(value_json={"amount": "1234"}), [source_example()])[0]


def test_no_excerpt_no_approval():
    assert not evidence_decision(Fact(), Version(value_json={"name": "Computer Science and Engineering"}),
                                 [source_example("")])[0]


def test_conflict_blocks_approval():
    items = [source_example(), source_example()]
    items[1][0].supports_or_conflicts = "conflicts"
    assert not evidence_decision(Fact(), Version(value_json={"name": "Computer Science and Engineering"}), items)[0]


def test_bad_host_does_not_approve():
    evidence, doc, source = source_example()
    doc.canonical_url = "https://thirdparty.example.com/other"
    assert not evidence_decision(Fact(), Version(value_json={"name": "Computer Science and Engineering"}),
                                 [(evidence, doc, source)])[0]


def test_single_word_not_enough():
    assert not evidence_decision(Fact(), Version(value_json={"name": "Science"}), [source_example()])[0]
