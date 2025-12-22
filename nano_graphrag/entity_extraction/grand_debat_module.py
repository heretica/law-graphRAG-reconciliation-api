"""
Grand Débat National - Domain-specific entity and relationship models.

This module defines Pydantic models for all 24 entity types and 30 relationship types
from the Grand Débat National ontology, used for extracting structured data from
"Cahiers de doléances" (grievance books).
"""

import re
import hashlib
from typing import Optional, Literal
from pydantic import BaseModel, Field
from nano_graphrag._utils import clean_str


# =============================================================================
# ENTITY TYPES (24 types from ontology)
# =============================================================================

ENTITY_TYPES = [
    "CITOYEN",
    "CONTRIBUTION",
    "QUESTION",
    "THEMATIQUE",
    "TYPE_REPONDANT",
    "CLUSTER_SEMANTIQUE",
    "ENCODAGE",
    "OPINION",
    "PROPOSITION",
    "REFORME_DEMOCRATIQUE",
    "REFORME_FISCALE",
    "DOLEANCE",
    "VERBATIM",
    "TERRITOIRE",
    "COURANT_IDEOLOGIQUE",
    "COURANT_LAIQUE",
    "CONSULTATION",
    "CONSENSUS",
    "ACTEUR_INSTITUTIONNEL",
    "SERVICE_PUBLIC",
    "TYPE_IMPOT",
    "MODE_SCRUTIN",
    "MESURE_ECOLOGIQUE",
    "NIVEAU_CONFIANCE",
]

# Extractable entities (subset that can be extracted from text)
EXTRACTABLE_ENTITY_TYPES = [
    "OPINION",
    "PROPOSITION",
    "DOLEANCE",
    "VERBATIM",
    "THEMATIQUE",
    "ACTEUR_INSTITUTIONNEL",
    "SERVICE_PUBLIC",
    "TYPE_IMPOT",
    "MESURE_ECOLOGIQUE",
    "NIVEAU_CONFIANCE",
    "COURANT_IDEOLOGIQUE",
    "MODE_SCRUTIN",
    "REFORME_DEMOCRATIQUE",
    "REFORME_FISCALE",
    "CONSENSUS",
]


# =============================================================================
# RELATIONSHIP TYPES (30 types from ontology)
# =============================================================================

RELATIONSHIP_TYPES = [
    # Citizen participation flow
    "SOUMET",              # Citoyen → Contribution
    "CLASSE_DANS",         # Citoyen → TypeRepondant
    "RESIDE_DANS",         # Citoyen → Territoire

    # Contribution lifecycle
    "REPOND_A",            # Contribution → Question
    "REGROUPEE_DANS",      # Contribution → ClusterSemantique
    "POSSEDE",             # Contribution → Encodage
    "EXPRIME",             # Contribution → Opinion
    "FORMULE",             # Contribution → Proposition
    "FAIT_REMONTER",       # Contribution → Doleance
    "CONTIENT",            # Contribution → Verbatim
    "TRADUIT",             # Contribution → NiveauConfiance

    # Theme & Consultation structure
    "APPARTIENT_A",        # Question → Thematique
    "FAIT_PARTIE_DE",      # Thematique → Consultation
    "INCLUT",              # Thematique → MesureEcologique
    "PRIORISE",            # TypeRepondant → Thematique

    # Semantic processing
    "GENERE",              # Encodage → ClusterSemantique
    "REPRESENTE",          # Verbatim → TypeRepondant

    # Opinion & Consensus
    "SINSCRIT_DANS",       # Opinion → CourantIdeologique
    "CONTRIBUE_A",         # Opinion → Consensus
    "REVELE",              # Consultation → Consensus
    "PORTE_SUR_MESURE",    # Consensus → MesureEcologique

    # Reform specializations
    "EST_TYPE_DE",         # ReformeDemocratique/ReformeFiscale/CourantLaique → parent
    "PROPOSE",             # ReformeDemocratique → ModeScrutin
    "PORTE_SUR_IMPOT",     # ReformeFiscale → TypeImpot

    # Trust & Services
    "CIBLE",               # NiveauConfiance → ActeurInstitutionnel
    "GERE",                # ActeurInstitutionnel → ServicePublic
    "CONCERNE",            # Doleance → ServicePublic
    "FINANCE",             # TypeImpot → ServicePublic
]


# =============================================================================
# THEMATIC CATEGORIES
# =============================================================================

THEMATIQUES = [
    "FISCALITE",
    "POLITIQUE",
    "JUSTICE",
    "IMMIGRATION",
    "SANITAIRE",
    "ECOLOGIE",
    "SOCIAL",
    "EDUCATION",
    "SECURITE",
    "ECONOMIE",
    "DEMOCRATIE",
    "SERVICES_PUBLICS",
    "INSTITUTIONS",
    "EUROPE",
    "TRANSPORT",
    "LOGEMENT",
    "EMPLOI",
    "RETRAITES",
    "POUVOIR_ACHAT",
]


# =============================================================================
# PYDANTIC MODELS - Core Entities
# =============================================================================

class Citoyen(BaseModel):
    """Citizen who submitted a contribution."""
    citoyenId: str = Field(..., description="Unique identifier for the citizen")
    codePostal: Optional[str] = Field(None, description="Postal code of residence")
    dateParticipation: Optional[str] = Field(None, description="Date of participation")
    demographic: Optional[str] = Field(None, description="Demographic category (homme/femme/couple/collectif)")

    def to_dict(self):
        return {
            "entity_type": "Citoyen",
            "citoyenId": self.citoyenId,
            "codePostal": self.codePostal,
            "dateParticipation": self.dateParticipation,
            "demographic": self.demographic,
        }


class Contribution(BaseModel):
    """A citizen's contribution to the Grand Débat."""
    contributionId: str = Field(..., description="Unique identifier for the contribution")
    texte: str = Field(..., description="Full text content of the contribution")
    dateCreation: Optional[str] = Field(None, description="Date of creation")
    estPartielle: bool = Field(False, description="Whether the contribution is partial")
    commune: Optional[str] = Field(None, description="Commune where the contribution was made")
    contributionNumber: Optional[int] = Field(None, description="Number within the cahier")
    manuscritType: Optional[str] = Field(None, description="Type: manuscrit/dactylographié")

    def to_dict(self):
        return {
            "entity_type": "Contribution",
            "contributionId": self.contributionId,
            "texte": clean_str(self.texte) if self.texte else "",
            "dateCreation": self.dateCreation,
            "estPartielle": self.estPartielle,
            "commune": self.commune,
            "contributionNumber": self.contributionNumber,
            "manuscritType": self.manuscritType,
        }


class Consultation(BaseModel):
    """The Grand Débat National consultation."""
    consultationId: str = Field(default="grand-debat-2019", description="Consultation ID")
    nom: str = Field(default="Grand Débat National", description="Name of consultation")
    dateDebut: str = Field(default="2019-01-15", description="Start date")
    dateFin: str = Field(default="2019-03-15", description="End date")
    nombreParticipants: Optional[int] = Field(None, description="Number of participants")

    def to_dict(self):
        return {
            "entity_type": "Consultation",
            "consultationId": self.consultationId,
            "nom": self.nom,
            "dateDebut": self.dateDebut,
            "dateFin": self.dateFin,
            "nombreParticipants": self.nombreParticipants,
        }


# =============================================================================
# PYDANTIC MODELS - Content Extraction Entities
# =============================================================================

class Opinion(BaseModel):
    """An opinion or stance expressed in a contribution."""
    opinionId: str = Field(..., description="Unique identifier")
    position: str = Field(..., description="Position: pour, contre, nuancé")
    sujet: str = Field(..., description="Subject of the opinion")
    intensite: float = Field(0.5, ge=0, le=1, description="Intensity of the opinion (0-1)")
    description: Optional[str] = Field(None, description="Detailed description")

    def to_dict(self):
        return {
            "entity_type": "Opinion",
            "opinionId": self.opinionId,
            "position": clean_str(self.position),
            "sujet": clean_str(self.sujet),
            "intensite": self.intensite,
            "description": clean_str(self.description) if self.description else "",
        }


class Proposition(BaseModel):
    """A concrete proposal or reform suggestion."""
    propositionId: str = Field(..., description="Unique identifier")
    titre: str = Field(..., description="Title of the proposal")
    description: str = Field(..., description="Detailed description")
    categorie: str = Field(..., description="Category: democratique, fiscale, ecologique, etc.")

    def to_dict(self):
        return {
            "entity_type": "Proposition",
            "propositionId": self.propositionId,
            "titre": clean_str(self.titre),
            "description": clean_str(self.description),
            "categorie": clean_str(self.categorie),
        }


class Doleance(BaseModel):
    """A grievance or complaint raised by a citizen."""
    doleanceId: str = Field(..., description="Unique identifier")
    objet: str = Field(..., description="Object/subject of the grievance")
    gravite: str = Field("moyenne", description="Severity: faible, moyenne, forte")
    description: Optional[str] = Field(None, description="Detailed description")

    def to_dict(self):
        return {
            "entity_type": "Doleance",
            "doleanceId": self.doleanceId,
            "objet": clean_str(self.objet),
            "gravite": clean_str(self.gravite),
            "description": clean_str(self.description) if self.description else "",
        }


class Verbatim(BaseModel):
    """A representative quote from a contribution."""
    verbatimId: str = Field(..., description="Unique identifier")
    texte: str = Field(..., description="The quoted text")
    estTypique: bool = Field(False, description="Whether this is a typical/representative quote")
    scoreRepresentativite: float = Field(0.5, ge=0, le=1, description="Representativeness score")

    def to_dict(self):
        return {
            "entity_type": "Verbatim",
            "verbatimId": self.verbatimId,
            "texte": clean_str(self.texte),
            "estTypique": self.estTypique,
            "scoreRepresentativite": self.scoreRepresentativite,
        }


class Thematique(BaseModel):
    """A thematic category (Fiscalité, Politique, etc.)."""
    thematiqueId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the theme")
    description: Optional[str] = Field(None, description="Description of the theme")

    def to_dict(self):
        return {
            "entity_type": "Thematique",
            "thematiqueId": self.thematiqueId,
            "nom": clean_str(self.nom),
            "description": clean_str(self.description) if self.description else "",
        }


# =============================================================================
# PYDANTIC MODELS - Institutional Entities
# =============================================================================

class ActeurInstitutionnel(BaseModel):
    """An institutional actor (government, organization, etc.)."""
    acteurId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the actor")
    type: str = Field(..., description="Type: gouvernement, collectivité, institution, etc.")
    niveauConfiance: Optional[float] = Field(None, ge=0, le=1, description="Trust level")

    def to_dict(self):
        return {
            "entity_type": "ActeurInstitutionnel",
            "acteurId": self.acteurId,
            "nom": clean_str(self.nom),
            "type": clean_str(self.type),
            "niveauConfiance": self.niveauConfiance,
        }


class ServicePublic(BaseModel):
    """A public service (école, hôpital, etc.)."""
    serviceId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the service")
    domaine: str = Field(..., description="Domain: santé, éducation, transport, etc.")
    priorite: Optional[int] = Field(None, ge=1, le=10, description="Priority level")

    def to_dict(self):
        return {
            "entity_type": "ServicePublic",
            "serviceId": self.serviceId,
            "nom": clean_str(self.nom),
            "domaine": clean_str(self.domaine),
            "priorite": self.priorite,
        }


class TypeImpot(BaseModel):
    """A type of tax (CSG, ISF, TVA, etc.)."""
    impotId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the tax")
    categorie: str = Field(..., description="Category: direct, indirect, local, etc.")
    sentimentMoyen: Optional[str] = Field(None, description="Average sentiment: positif, négatif, neutre")

    def to_dict(self):
        return {
            "entity_type": "TypeImpot",
            "impotId": self.impotId,
            "nom": clean_str(self.nom),
            "categorie": clean_str(self.categorie),
            "sentimentMoyen": clean_str(self.sentimentMoyen) if self.sentimentMoyen else None,
        }


class NiveauConfiance(BaseModel):
    """A trust level expressed towards an institution."""
    niveauId: str = Field(..., description="Unique identifier")
    valeur: str = Field(..., description="Value: très faible, faible, moyen, élevé, très élevé")
    intensite: float = Field(0.5, ge=0, le=1, description="Intensity")
    pourcentage: Optional[float] = Field(None, ge=0, le=100, description="Percentage")

    def to_dict(self):
        return {
            "entity_type": "NiveauConfiance",
            "niveauId": self.niveauId,
            "valeur": clean_str(self.valeur),
            "intensite": self.intensite,
            "pourcentage": self.pourcentage,
        }


# =============================================================================
# PYDANTIC MODELS - Reform Entities
# =============================================================================

class ReformeDemocratique(BaseModel):
    """A democratic reform proposal."""
    reformeId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the reform")
    description: str = Field(..., description="Description of the reform")
    nombreMentions: Optional[int] = Field(None, description="Number of mentions")

    def to_dict(self):
        return {
            "entity_type": "ReformeDemocratique",
            "reformeId": self.reformeId,
            "nom": clean_str(self.nom),
            "description": clean_str(self.description),
            "nombreMentions": self.nombreMentions,
        }


class ReformeFiscale(BaseModel):
    """A fiscal/tax reform proposal."""
    reformeFiscaleId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the reform")
    description: str = Field(..., description="Description of the reform")
    impact: Optional[str] = Field(None, description="Expected impact")

    def to_dict(self):
        return {
            "entity_type": "ReformeFiscale",
            "reformeFiscaleId": self.reformeFiscaleId,
            "nom": clean_str(self.nom),
            "description": clean_str(self.description),
            "impact": clean_str(self.impact) if self.impact else None,
        }


class ModeScrutin(BaseModel):
    """A voting/electoral method."""
    scrutinId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the voting method")
    description: Optional[str] = Field(None, description="Description")
    nombreMentions: Optional[int] = Field(None, description="Number of mentions")

    def to_dict(self):
        return {
            "entity_type": "ModeScrutin",
            "scrutinId": self.scrutinId,
            "nom": clean_str(self.nom),
            "description": clean_str(self.description) if self.description else None,
            "nombreMentions": self.nombreMentions,
        }


class MesureEcologique(BaseModel):
    """An ecological/environmental measure."""
    mesureId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the measure")
    domaine: str = Field(..., description="Domain: énergie, transport, agriculture, etc.")
    consensusObjectif: bool = Field(False, description="Whether there's consensus on objectives")
    clivageModalites: bool = Field(False, description="Whether there's disagreement on methods")

    def to_dict(self):
        return {
            "entity_type": "MesureEcologique",
            "mesureId": self.mesureId,
            "nom": clean_str(self.nom),
            "domaine": clean_str(self.domaine),
            "consensusObjectif": self.consensusObjectif,
            "clivageModalites": self.clivageModalites,
        }


# =============================================================================
# PYDANTIC MODELS - Ideological & Geographic
# =============================================================================

class CourantIdeologique(BaseModel):
    """An ideological current/position."""
    courantId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the ideological current")
    description: Optional[str] = Field(None, description="Description")
    pourcentage: Optional[float] = Field(None, ge=0, le=100, description="Percentage of support")

    def to_dict(self):
        return {
            "entity_type": "CourantIdeologique",
            "courantId": self.courantId,
            "nom": clean_str(self.nom),
            "description": clean_str(self.description) if self.description else None,
            "pourcentage": self.pourcentage,
        }


class Consensus(BaseModel):
    """An area of agreement/consensus."""
    consensusId: str = Field(..., description="Unique identifier")
    sujet: str = Field(..., description="Subject of consensus")
    type: str = Field(..., description="Type: fort, modéré, émergent")
    intensite: float = Field(0.5, ge=0, le=1, description="Intensity")
    pourcentageAccord: Optional[float] = Field(None, ge=0, le=100, description="Agreement percentage")

    def to_dict(self):
        return {
            "entity_type": "Consensus",
            "consensusId": self.consensusId,
            "sujet": clean_str(self.sujet),
            "type": clean_str(self.type),
            "intensite": self.intensite,
            "pourcentageAccord": self.pourcentageAccord,
        }


class Territoire(BaseModel):
    """A geographic territory."""
    territoireId: str = Field(..., description="Unique identifier")
    nom: str = Field(..., description="Name of the territory")
    type: str = Field(..., description="Type: commune, département, région")
    population: Optional[int] = Field(None, description="Population")

    def to_dict(self):
        return {
            "entity_type": "Territoire",
            "territoireId": self.territoireId,
            "nom": clean_str(self.nom),
            "type": clean_str(self.type),
            "population": self.population,
        }


# =============================================================================
# TYPED RELATIONSHIP MODEL
# =============================================================================

class TypedRelationship(BaseModel):
    """A typed relationship between two entities."""
    src_id: str = Field(..., description="Source entity ID")
    src_type: str = Field(..., description="Source entity type")
    tgt_id: str = Field(..., description="Target entity ID")
    tgt_type: str = Field(..., description="Target entity type")
    relationship_type: str = Field(..., description="Type of relationship (from RELATIONSHIP_TYPES)")
    weight: float = Field(1.0, ge=0, le=1, description="Relationship strength")
    properties: Optional[dict] = Field(default_factory=dict, description="Additional properties")

    def to_dict(self):
        return {
            "src_id": clean_str(self.src_id),
            "src_type": clean_str(self.src_type),
            "tgt_id": clean_str(self.tgt_id),
            "tgt_type": clean_str(self.tgt_type),
            "relationship_type": clean_str(self.relationship_type.upper()),
            "weight": self.weight,
            "properties": self.properties or {},
        }


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def generate_id(entity_type: str, content: str) -> str:
    """Generate a unique ID for an entity based on type and content."""
    content_hash = hashlib.md5(content.encode()).hexdigest()[:8]
    return f"{entity_type.lower()}-{content_hash}"


def parse_contribution_header(text: str) -> dict:
    """
    Parse contribution header to extract metadata.
    Format: "N. Type (pages), X lignes, Y mots (demographic)"
    Example: "1. Manuscrit (2 pages), 37 lignes, 296 mots (couple)"
    """
    metadata = {
        "number": None,
        "type": None,
        "pages": None,
        "lines": None,
        "words": None,
        "demographic": None,
    }

    # Extract first line as header
    lines = text.strip().split('\n')
    if not lines:
        return metadata

    header = lines[0]

    # Match contribution number
    num_match = re.match(r'^(\d+)\.', header)
    if num_match:
        metadata["number"] = int(num_match.group(1))

    # Match type (Manuscrit/Dactylographié)
    type_match = re.search(r'(Manuscrit|Dactylographié)', header, re.IGNORECASE)
    if type_match:
        metadata["type"] = type_match.group(1).lower()

    # Match pages
    pages_match = re.search(r'\((\d+)\s*pages?\)', header, re.IGNORECASE)
    if pages_match:
        metadata["pages"] = int(pages_match.group(1))

    # Match lines
    lines_match = re.search(r'(\d+)\s*lignes?', header, re.IGNORECASE)
    if lines_match:
        metadata["lines"] = int(lines_match.group(1))

    # Match words
    words_match = re.search(r'(\d+)\s*mots?', header, re.IGNORECASE)
    if words_match:
        metadata["words"] = int(words_match.group(1))

    # Match demographic
    demo_match = re.search(r'\((homme|femme|couple|collectif)\)', header, re.IGNORECASE)
    if demo_match:
        metadata["demographic"] = demo_match.group(1).lower()

    return metadata


def extract_commune_from_filename(filename: str) -> str:
    """
    Extract commune name from filename.
    Example: "Cahier-de-doleances-dAndilly-transcription-3-11.txt" -> "Andilly"
    """
    # Remove path and extension
    name = filename.split('/')[-1].replace('.txt', '').replace('.pdf', '')

    # Extract commune name pattern
    match = re.search(r'Cahier-de-doleances-(?:de?-?|du-?)?([A-Za-z\-]+)-transcription', name, re.IGNORECASE)
    if match:
        commune = match.group(1)
        # Clean up: remove trailing hyphens and capitalize
        commune = commune.strip('-').replace('-', ' ')
        # Handle special cases
        commune = commune.replace("L ", "L'").replace("d ", "d'")
        return commune.title()

    return "Unknown"


def detect_thematiques(text: str) -> list[str]:
    """
    Detect thematic sections in a contribution text.
    Returns list of detected thematiques.
    """
    thematique_patterns = {
        "FISCALITE": [r'\bfiscalit[ée]\b', r'\bimp[oô]t', r'\btaxe', r'\bCSG\b', r'\bISF\b', r'\bTVA\b'],
        "POLITIQUE": [r'\bpolitique\b', r'\b[ée]lu', r'\bmandat', r'\bS[ée]nat', r'\bAssembl[ée]e'],
        "JUSTICE": [r'\bjustice\b', r'\btribunal', r'\bprison', r'\bpeine', r'\bcondamn'],
        "IMMIGRATION": [r'\bimmigr', r'\b[ée]tranger', r'\br[ée]fugi[ée]', r'\bfronti[èe]re'],
        "SANITAIRE": [r'\bsant[ée]\b', r'\bh[oô]pital', r'\bm[ée]decin', r'\bsoign'],
        "ECOLOGIE": [r'\b[ée]colog', r'\benvironnement', r'\bpollut', r'\bclimat', r'\bbio\b'],
        "SOCIAL": [r'\bsocial', r'\bretraite', r'\bch[oô]mage', r'\bPMA\b', r'\bGPA\b'],
        "EDUCATION": [r'\b[ée]ducation\b', r'\b[ée]cole', r'\bprofesseur', r'\buniversit'],
        "SECURITE": [r'\bs[ée]curit[ée]\b', r'\bpolice\b', r'\bgendarm', r'\bterror'],
        "DEMOCRATIE": [r'\bd[ée]mocrat', r'\bRIC\b', r'\br[ée]f[ée]rendum', r'\bvote'],
    }

    detected = []
    text_lower = text.lower()

    for thematique, patterns in thematique_patterns.items():
        for pattern in patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                detected.append(thematique)
                break

    return list(set(detected))


# =============================================================================
# ENTITY TYPE REGISTRY
# =============================================================================

ENTITY_MODELS = {
    "Citoyen": Citoyen,
    "Contribution": Contribution,
    "Consultation": Consultation,
    "Opinion": Opinion,
    "Proposition": Proposition,
    "Doleance": Doleance,
    "Verbatim": Verbatim,
    "Thematique": Thematique,
    "ActeurInstitutionnel": ActeurInstitutionnel,
    "ServicePublic": ServicePublic,
    "TypeImpot": TypeImpot,
    "NiveauConfiance": NiveauConfiance,
    "ReformeDemocratique": ReformeDemocratique,
    "ReformeFiscale": ReformeFiscale,
    "ModeScrutin": ModeScrutin,
    "MesureEcologique": MesureEcologique,
    "CourantIdeologique": CourantIdeologique,
    "Consensus": Consensus,
    "Territoire": Territoire,
}
