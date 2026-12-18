"""Import every model so Base.metadata knows all tables (needed by Alembic autogenerate)."""
from app.models.ai_audit import AIRecommendation, AuditLog
from app.models.application import Application, ApplicationEvent, ApplicationTask, SavedOpportunity
from app.models.document import DocumentChunk, KnowledgeDocument
from app.models.engagement import Notification, Reminder
from app.models.opportunity import (
    EligibilityRuleCountry, OfficialSource, Opportunity, OpportunityDegreeLevel,
    OpportunityEligibilityRule, OpportunityField, Organization, VerificationEvent,
)
from app.models.reference import AcademicField, Country, DegreeLevel, OpportunityCategory
from app.models.user import (
    StudentPreferredCategory, StudentPreferredCountry, StudentProfile, User, UserPreference,
)

__all__ = [
    "AIRecommendation", "AcademicField", "Application", "ApplicationEvent", "ApplicationTask",
    "AuditLog", "Country", "DegreeLevel", "DocumentChunk", "EligibilityRuleCountry",
    "KnowledgeDocument", "Notification", "OfficialSource", "Opportunity", "OpportunityCategory",
    "OpportunityDegreeLevel", "OpportunityEligibilityRule", "OpportunityField", "Organization",
    "Reminder", "SavedOpportunity", "StudentPreferredCategory", "StudentPreferredCountry",
    "StudentProfile", "User", "UserPreference", "VerificationEvent",
]
