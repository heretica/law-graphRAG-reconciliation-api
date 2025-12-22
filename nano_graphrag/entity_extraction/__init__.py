"""
Entity extraction modules for nano_graphrag.

This package provides:
- Generic entity extraction (TypedEntityRelationshipExtractor)
- Grand Débat National specific extraction (GrandDebatEntityExtractor)
"""

from .module import (
    ENTITY_TYPES,
    Entity,
    Relationship,
    TypedEntityRelationshipExtractor,
    # Grand Débat specific
    GRAND_DEBAT_ENTITY_TYPES,
    GRAND_DEBAT_RELATIONSHIP_TYPES,
    GrandDebatRelationship,
    GrandDebatEntityExtractor,
)

from .grand_debat_module import (
    ENTITY_TYPES as GD_ENTITY_TYPES,
    EXTRACTABLE_ENTITY_TYPES,
    RELATIONSHIP_TYPES,
    THEMATIQUES,
    # Entity models
    Citoyen,
    Contribution,
    Consultation,
    Opinion,
    Proposition,
    Doleance,
    Verbatim,
    Thematique,
    ActeurInstitutionnel,
    ServicePublic,
    TypeImpot,
    NiveauConfiance,
    ReformeDemocratique,
    ReformeFiscale,
    ModeScrutin,
    MesureEcologique,
    CourantIdeologique,
    Consensus,
    Territoire,
    TypedRelationship,
    # Utility functions
    generate_id,
    parse_contribution_header,
    extract_commune_from_filename,
    detect_thematiques,
    ENTITY_MODELS,
)

__all__ = [
    # Generic extraction
    "ENTITY_TYPES",
    "Entity",
    "Relationship",
    "TypedEntityRelationshipExtractor",
    # Grand Débat extraction
    "GRAND_DEBAT_ENTITY_TYPES",
    "GRAND_DEBAT_RELATIONSHIP_TYPES",
    "GrandDebatRelationship",
    "GrandDebatEntityExtractor",
    # Grand Débat models
    "EXTRACTABLE_ENTITY_TYPES",
    "RELATIONSHIP_TYPES",
    "THEMATIQUES",
    "Citoyen",
    "Contribution",
    "Consultation",
    "Opinion",
    "Proposition",
    "Doleance",
    "Verbatim",
    "Thematique",
    "ActeurInstitutionnel",
    "ServicePublic",
    "TypeImpot",
    "NiveauConfiance",
    "ReformeDemocratique",
    "ReformeFiscale",
    "ModeScrutin",
    "MesureEcologique",
    "CourantIdeologique",
    "Consensus",
    "Territoire",
    "TypedRelationship",
    # Utilities
    "generate_id",
    "parse_contribution_header",
    "extract_commune_from_filename",
    "detect_thematiques",
    "ENTITY_MODELS",
]
