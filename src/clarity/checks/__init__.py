"""All guideline checks. Each module lists its guidelines in GUIDELINES."""

from clarity.checks import appearance, general, labelling, notation

ALL_GUIDELINES = [
    *general.GUIDELINES, *notation.GUIDELINES, *labelling.GUIDELINES, *appearance.GUIDELINES,
]
