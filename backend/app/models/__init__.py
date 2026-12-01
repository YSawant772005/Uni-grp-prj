"""All ORM models in dependency order so Alembic sees the full metadata."""
from app.db.base import Base
from app.models import catalogue, evidence, finance, identity, ops, recommendation, reference, verification  # noqa: F401
from app.models.archive import CatalogueArchiveRecord, CatalogueResetOperation  # noqa: F401
from app.models.directory import DirectoryInstitution, DirectoryRelease  # noqa: F401
from app.models.enums import *  # noqa: F401,F403
from app.models.verification import ProgramEvidenceCheck  # noqa: F401  (re-export shared enums)
from app.models.catalogue import (  # noqa: F401
    AdmissionRequirement,
    Campus,
    InstitutionIdentifier,
    Program,
    ProgramIdentifier,
    ProgramFee,
    ProgramIntake,
    University,
)
from app.models.evidence import (  # noqa: F401
    FactEvidence,
    FactRecord,
    FactReviewEvent,
    FactVersion,
    Source,
    SourceDocument,
    SourceDocumentRetrieval,
)
from app.models.finance import (  # noqa: F401
    CostScenario,
    CostScenarioItem,
    FundingOpportunity,
    FxRate,
    LivingCostFact,
    LoanScenario,
    OfficialRuleResource,
    ProgramOutcomeEvidence,
    RoiScenario,
    Scholarship,
    ScholarshipEligibilityRule,
    ScholarshipProgramLink,
)
from app.models.identity import (  # noqa: F401
    AuditEvent,
    InstitutionIdentityReview,
    InstitutionIdentityReviewEvent,
    InstitutionReview,
    InstitutionReviewEvent,
    ProfileCountryPreference,
    ProfilePriority,
    Role,
    StudentProfile,
    User,
    UserRole,
)
from app.models.ops import IngestionJob, IngestionJobItem  # noqa: F401
from app.models.recommendation import (  # noqa: F401
    Comparison,
    ComparisonItem,
    RecommendationItem,
    RecommendationRuleset,
    RecommendationRun,
    RequirementEvaluation,
    SavedProgram,
)
from app.models.reference import City, Country, Field  # noqa: F401

__all__ = ["Base"]
