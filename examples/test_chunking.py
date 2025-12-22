#!/usr/bin/env python3
"""
Test script for verifying contribution-based chunking works correctly.

This script tests the chunking logic without running the full LLM extraction.
"""

import sys
from pathlib import Path

# Add parent to path if running directly
sys.path.insert(0, str(Path(__file__).parent.parent))

from nano_graphrag.entity_extraction.grand_debat_module import (
    parse_contribution_header,
    extract_commune_from_filename,
    detect_thematiques,
)


def test_header_parsing():
    """Test parsing of contribution headers."""
    print("=" * 60)
    print("Testing header parsing...")
    print("=" * 60)

    test_cases = [
        "1. Manuscrit (2 pages), 37 lignes, 296 mots (couple)",
        "2. Dactylographié (2 pages collées), 37 lignes, 416 mots (collectif)",
        "3. Manuscrit, 1 ligne, 5 mots (femme)",
        "4. Manuscrit, 20 lignes, 119 mots",
        "5. Manuscrit (feuille de cahier collée sur une autre contribution), 23 lignes, 299 mots (femme)",
    ]

    for header in test_cases:
        result = parse_contribution_header(header)
        print(f"\nHeader: {header}")
        print(f"  Number: {result['number']}")
        print(f"  Type: {result['type']}")
        print(f"  Pages: {result['pages']}")
        print(f"  Lines: {result['lines']}")
        print(f"  Words: {result['words']}")
        print(f"  Demographic: {result['demographic']}")


def test_commune_extraction():
    """Test extraction of commune names from filenames."""
    print("\n" + "=" * 60)
    print("Testing commune extraction...")
    print("=" * 60)

    test_cases = [
        "Cahier-de-doleances-dAndilly-transcription-3-11.txt",
        "Cahier-de-doleances-de-Rochefort-transcription-4-42.pdf",
        "Cahier-de-doleances-de-La-Rochelle-transcription-1-20.txt",
        "Cahier-de-doleances-du-Chateau-dOleron-transcription-2-15.txt",
    ]

    for filename in test_cases:
        commune = extract_commune_from_filename(filename)
        print(f"\nFilename: {filename}")
        print(f"  Commune: {commune}")


def test_thematique_detection():
    """Test detection of thematic sections in text."""
    print("\n" + "=" * 60)
    print("Testing thematique detection...")
    print("=" * 60)

    test_cases = [
        "Que le taux de CSG sur les retraites soit calculé individuellement et non sur le revenu du foyer.",
        "Non-cumul des mandats des élus. Nous demandons la proportionnelle au nom de la démocratie.",
        "Pour certains condamnés, suppression des remises de peine et perpétuité réelle.",
        "Supprimer tous les pesticides dans l'agriculture et faire de l'agriculture bio.",
        "Plus de professeurs dans les collèges-lycées, mieux payés. Plus de personnels soignants.",
    ]

    for text in test_cases:
        themes = detect_thematiques(text)
        print(f"\nText: {text[:60]}...")
        print(f"  Themes: {themes}")


def test_contribution_splitting():
    """Test splitting a sample cahier by contributions."""
    print("\n" + "=" * 60)
    print("Testing contribution splitting...")
    print("=" * 60)

    sample_text = """Cahier d'Andilly
1. Manuscrit (2 pages), 37 lignes, 296 mots (couple)
[Prénom NOM, Adresse]
Fiscalité
Que le taux de CSG sur les retraites soit calculé individuellement.
____
2. Dactylographié (2 pages collées), 37 lignes, 416 mots (collectif)
REVENDICATIONS ANDILLY MARANS COURÇON
1 Mise en place du RIC CARL en toutes matières.
____
3. Manuscrit, 1 ligne, 5 mots (femme)
[Prénom Nom, Adresse]
RIC CARL en toutes matières.
____
"""

    contributions = sample_text.split("____")
    print(f"Found {len(contributions)} contributions")

    for i, contrib in enumerate(contributions):
        contrib = contrib.strip()
        if not contrib or len(contrib) < 20:
            continue

        metadata = parse_contribution_header(contrib)
        themes = detect_thematiques(contrib)

        print(f"\nContribution {i+1}:")
        print(f"  Number: {metadata.get('number')}")
        print(f"  Type: {metadata.get('type')}")
        print(f"  Demographic: {metadata.get('demographic')}")
        print(f"  Themes: {themes}")
        print(f"  Content preview: {contrib[:100].replace(chr(10), ' ')}...")


if __name__ == "__main__":
    test_header_parsing()
    test_commune_extraction()
    test_thematique_detection()
    test_contribution_splitting()
    print("\n" + "=" * 60)
    print("All tests completed!")
    print("=" * 60)
