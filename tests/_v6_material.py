"""Synthetic material for the v6 defect tests (fictitious cooperative).

None of these names, figures or sentences comes from a sealed bank; they
recreate the mechanism only.
"""

PUBLIC_A = "Colmenar Tresmilla"
PUBLIC_B = "Vega Ostrana"
PUBLIC_C = "Prado Zarceda"
PRIVATE_DOC = "Panal Quirsa"
PRIVATE_UNMARKED = "Peine Doravel"
PRIVATE_GLOSSARY = ("Celda Brumela", "trampa de polen", True)

DOC_NATURAL = ["Panal Quirsa es la colmena que solo usamos en la cooperativa y no se publica."]
DOC_MARKED = ["Panal Quirsa es nuestra colmena privada."]
DOC_TABLE = ["# Informe de cosecha 2025\n\n| Colmenar | miel por colmena |\n|---|---:|\n"
             f"| {PUBLIC_A} | 14,2 kg |\n| {PUBLIC_B} | 11,8 kg |\n"
             f"| {PUBLIC_C} | 9,5 kg |\n"]

CSV_COMMA = ("fecha;colmenar;kg\n"
             f"2025-05-01;{PUBLIC_A};14,2\n"
             f"2025-05-02;{PUBLIC_A};13,9\n"
             f"2025-05-01;{PUBLIC_B};11,8\n")
CSV_POINT = ("fecha;colmenar;kg\n"
             f"2025-05-01;{PUBLIC_A};14.2\n"
             f"2025-05-01;{PUBLIC_B};11.8\n")
CSV_THOUSANDS = ("fecha;colmenar;kg\n"
                 f"2025-05-01;{PUBLIC_A};1.234,5\n")
