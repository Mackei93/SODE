"""Typed data contracts shared by every SODE agent and module.

These dataclasses are the *interface* between agents. Keeping them in one
place means an agent never has to know how another agent is implemented --
only the shape of what it receives and what it must return.

Design notes
------------
* Pure standard library (``dataclasses`` + ``enum``) so the scaffold runs
  with zero installs. Swap for pydantic later if you want runtime validation.
* Every evidence-bearing object carries a ``provenance`` list. "No source,
  no claim" is a hard rule (see ``gates.SourceVerificationGate``).
* Measured bibliometric values and speculative projections live in *separate*
  types (:class:`BibliometricIndicator` vs :class:`ImpactProjection`) and are
  never merged. See spec section 6.4.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any, Optional


# --------------------------------------------------------------------------- #
# Enumerations
# --------------------------------------------------------------------------- #
class Strategy(str, Enum):
    """Which discovery direction produced a candidate (spec section 3)."""

    BOTTOM_UP = "bottom_up"      # observation -> problem
    TOP_DOWN = "top_down"        # problem -> observation


class EvidenceTier(str, Enum):
    """How strong the *kind* of a source is, independent of its content."""

    PEER_REVIEWED = "peer_reviewed"
    PREPRINT = "preprint"
    DATASET = "dataset"
    REVIEW_META = "review_meta"      # systematic review / meta-analysis
    GREY = "grey"                    # theses, reports, conference abstracts
    UNVERIFIED = "unverified"


class GateName(str, Enum):
    """The mandatory integrity gates (spec section 2)."""

    SOURCE_VERIFICATION = "source_verification"
    NO_FABRICATION = "no_fabrication"
    REPRODUCIBILITY = "reproducibility"
    MEASURED_VS_SPECULATIVE = "measured_vs_speculative"
    BUDGET = "budget"
    HUMAN_APPROVAL = "human_approval"
    TEMPORAL_FIREWALL = "temporal_firewall"
    ETHICS_LICENCE = "ethics_licence"


class DiscoveryStatus(str, Enum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"


# --------------------------------------------------------------------------- #
# Provenance -- attached to everything that makes a factual claim
# --------------------------------------------------------------------------- #
@dataclass
class Provenance:
    """Where a piece of information came from, and proof we actually fetched it.

    ``response_hash`` lets a reviewer confirm the retrieved bytes have not
    changed. ``synthetic`` marks demo/test fixtures so they can never be
    mistaken for real evidence.
    """

    actor: str                       # which agent/connector produced this
    source: str                      # DOI / PMID / accession / URL
    query: Optional[str] = None
    retrieved_at: Optional[datetime] = None
    response_hash: Optional[str] = None
    notes: str = ""
    synthetic: bool = False

    def is_resolvable(self) -> bool:
        """A minimal check: a real source identifier is present and not a stub."""
        if self.synthetic:
            return True  # fixtures are allowed only in demo mode (see gates)
        s = (self.source or "").strip().lower()
        return bool(s) and not s.startswith(("demo://", "todo", "example://"))


# --------------------------------------------------------------------------- #
# Evidence objects
# --------------------------------------------------------------------------- #
@dataclass
class Work:
    """A single literature record returned by a connector (EuropePMC/PubMed).

    This is the raw unit the Orphan Detector reasons over. ``cited_by_count``
    is the measured citation count from the source (never fabricated)."""

    source_db: str                   # "europepmc" | "pubmed"
    id: str                          # source-native id
    title: str
    pmid: Optional[str] = None
    doi: Optional[str] = None
    year: Optional[int] = None
    pub_date: Optional[date] = None
    cited_by_count: Optional[int] = None
    venue: Optional[str] = None
    is_open_access: Optional[bool] = None
    record_source: Optional[str] = None   # e.g. EPMC "MED" (peer-reviewed), "PPR" (preprint), "ETH" (thesis)
    pub_types: list[str] = field(default_factory=list)   # EPMC pubTypeList
    has_abstract: Optional[bool] = None    # None = unknown; original research usually True
    retracted: Optional[bool] = None       # True if the source marks it retracted
    provenance: list["Provenance"] = field(default_factory=list)

    def best_id(self) -> str:
        if self.pmid:
            return f"PMID:{self.pmid}"
        if self.doi:
            return f"doi:{self.doi}"
        return f"{self.source_db}:{self.id}"


@dataclass
class Claim:
    """A single factual statement extracted from a document."""

    text: str
    normalized: str = ""
    variables: dict[str, Any] = field(default_factory=dict)
    evidence_tier: EvidenceTier = EvidenceTier.UNVERIFIED
    provenance: list[Provenance] = field(default_factory=list)


@dataclass
class Orphan:
    """An overlooked / under-cited / structurally isolated finding."""

    claim: Claim
    isolation_metrics: dict[str, float] = field(default_factory=dict)
    reason: str = ""


@dataclass
class Contradiction:
    claim_a: Claim
    claim_b: Claim
    kind: str = ""                   # e.g. "direct", "conditional"
    conditions: str = ""


@dataclass
class CrossDomainLink:
    claim_a: Claim
    claim_b: Claim
    domain_a: str = ""
    domain_b: str = ""
    shared_mechanism: str = ""       # the concrete bridge, not a keyword match
    strength: float = 0.0


@dataclass
class MechanismStep:
    statement: str
    support: list[Provenance] = field(default_factory=list)
    is_assumption: bool = False


@dataclass
class DatasetMatch:
    """A real, resolvable public dataset that could test a hypothesis."""

    repository: str                  # GEO, PRIDE, GTEx, ...
    accession: str
    n: Optional[int] = None
    variables_present: list[str] = field(default_factory=list)
    access_terms: str = ""
    suitability: str = ""
    resolvable: bool = False
    provenance: list[Provenance] = field(default_factory=list)


@dataclass
class AnalysisPlan:
    """Pre-registered BEFORE outcomes are seen (prevents p-hacking)."""

    plan: str
    controls: list[str] = field(default_factory=list)   # confounding, MT, leakage, selection
    preregistered_at: Optional[datetime] = None


@dataclass
class Validation:
    hypothesis_id: str
    plan: AnalysisPlan
    cohorts: list[str] = field(default_factory=list)
    effect_size: Optional[float] = None
    ci: Optional[tuple[float, float]] = None
    diagnostics: dict[str, Any] = field(default_factory=dict)
    code_ref: str = ""
    env_lock_ref: str = ""
    seeds: list[int] = field(default_factory=list)
    manifest_ref: str = ""
    reproduced: bool = False
    provenance: list[Provenance] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Bibliometrics -- MEASURED and SPECULATIVE kept apart (spec 6.4)
# --------------------------------------------------------------------------- #
@dataclass
class BibliometricIndicator:
    """A MEASURED quantity. May be reported as fact."""

    name: str                        # e.g. "citation_velocity", "rcr"
    value: float
    source: str                      # which API produced it
    retrieved_at: Optional[datetime] = None


@dataclass
class ImpactProjection:
    """A SPECULATIVE projection. Always a labeled range, never a point
    "predicted citation count". See spec 6.4 -- we do not fabricate these."""

    scenario: str
    reach_range: tuple[float, float]
    audience_range: tuple[float, float]
    method: str
    confidence: float                # 0..1
    speculative: bool = True         # immutable flag; UI must show it


# --------------------------------------------------------------------------- #
# Audit objects
# --------------------------------------------------------------------------- #
@dataclass
class NoveltyAudit:
    verdict: str                     # "novel" | "incremental" | "known"
    novelty_score: float = 0.0       # 0..1
    closest_prior_art: list[str] = field(default_factory=list)
    differentiation: str = ""


@dataclass
class CitationAudit:
    refs_checked: int = 0
    broken: list[str] = field(default_factory=list)
    retracted: list[str] = field(default_factory=list)
    misrepresented: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not (self.broken or self.retracted or self.misrepresented)


@dataclass
class CritiqueItem:
    issue: str
    category: str                    # confounding / selection / leakage / ...
    severity: int                    # 1..5
    addressed: bool = False


@dataclass
class Critique:
    items: list[CritiqueItem] = field(default_factory=list)

    @property
    def max_severity(self) -> int:
        return max((i.severity for i in self.items if not i.addressed), default=0)


# --------------------------------------------------------------------------- #
# The hypothesis and its final scored form
# --------------------------------------------------------------------------- #
@dataclass
class Hypothesis:
    """A falsifiable, independently testable statement (spec agent 8)."""

    id: str
    statement: str
    strategy: Strategy
    variables: dict[str, Any] = field(default_factory=dict)
    predicted_effect: str = ""
    domains: list[str] = field(default_factory=list)

    # evidence assembled by the pipeline
    supporting_claims: list[Claim] = field(default_factory=list)
    mechanism: list[MechanismStep] = field(default_factory=list)
    datasets: list[DatasetMatch] = field(default_factory=list)
    validation: Optional[Validation] = None
    bibliometrics: list[BibliometricIndicator] = field(default_factory=list)
    impact_projection: Optional[ImpactProjection] = None
    novelty: Optional[NoveltyAudit] = None
    citation_audit: Optional[CitationAudit] = None
    critique: Optional[Critique] = None
    provenance: list[Provenance] = field(default_factory=list)

    def all_provenance(self) -> list[Provenance]:
        prov = list(self.provenance)
        for c in self.supporting_claims:
            prov.extend(c.provenance)
        for d in self.datasets:
            prov.extend(d.provenance)
        if self.validation:
            prov.extend(self.validation.provenance)
        return prov


@dataclass
class SubScores:
    """The six weighted criteria, each normalized to 0..1 (spec 7.2)."""

    scientific_novelty: float = 0.0
    citation_reach_potential: float = 0.0
    evidence_strength: float = 0.0
    computational_testability: float = 0.0
    biological_significance: float = 0.0
    cost_efficiency: float = 0.0

    def as_dict(self) -> dict[str, float]:
        return {
            "scientific_novelty": self.scientific_novelty,
            "citation_reach_potential": self.citation_reach_potential,
            "evidence_strength": self.evidence_strength,
            "computational_testability": self.computational_testability,
            "biological_significance": self.biological_significance,
            "cost_efficiency": self.cost_efficiency,
        }


@dataclass
class Score:
    subscores: SubScores
    total: float
    gates_passed: bool
    capped_reason: Optional[str] = None
    gate_failures: list[str] = field(default_factory=list)


@dataclass
class Discovery:
    hypothesis: Hypothesis
    score: Optional[Score] = None
    rank: Optional[int] = None
    status: DiscoveryStatus = DiscoveryStatus.PROPOSED


# --------------------------------------------------------------------------- #
# Agent I/O
# --------------------------------------------------------------------------- #
@dataclass
class AgentContext:
    """Everything an agent is allowed to see when it runs."""

    cycle_id: str
    domains: list[str]
    strategy: Optional[Strategy] = None
    cutoff_date: Optional[date] = None   # temporal firewall for backtesting
    demo: bool = False                   # inject synthetic fixtures
    params: dict[str, Any] = field(default_factory=dict)
    # shared blackboard the agents read from / write to during a cycle
    blackboard: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResult:
    role: str
    ok: bool = True
    produced: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    provenance: list[Provenance] = field(default_factory=list)
    # budget accounting
    tokens: int = 0
    api_calls: int = 0
    compute_seconds: float = 0.0


@dataclass
class CycleResult:
    cycle_id: str
    discoveries: list[Discovery] = field(default_factory=list)
    dropped: list[tuple[str, str]] = field(default_factory=list)  # (hyp_id, reason)
    agent_results: list[AgentResult] = field(default_factory=list)
    zero_reason: str = ""

    @property
    def is_zero(self) -> bool:
        return len(self.discoveries) == 0
