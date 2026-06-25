# MedStock-AI — Example Research Paper (teaching material)

A complete, realistic, journal-style research paper produced as a **teaching exemplar**
for a Master's-level AI course. It shows students who can already program what a real
paper looks like end-to-end: structure, scientific tone, methods, an implemented system
with code, experiments with figures and tables, and genuine references.

**Topic:** an AI decision-support system for **community-pharmacy medicine inventory
management** — per-SKU demand forecasting (XGBoost et al.) coupled with expiry-aware
(FEFO) reorder optimisation and ABC-VEN prioritisation.

> ⚠️ **Honesty note for the instructor.** This is a *didactic mock-up*, not a real
> empirical study. The "PharmDispense" dataset and all numeric results (MAPE 12.7 %,
> fill rate 91.2 % → 97.6 %, −22 % cost, etc.) are **illustrative and internally
> consistent but invented** for teaching. The **literature references [1]–[13] are real,
> verified publications**. Replace the placeholder authors/affiliation before any reuse,
> and never present the results as actual findings.

## Files

| File | What it is |
|------|------------|
| `MedStock-AI_paper.docx` | **The paper** (Word, self-contained — figures embedded). Main deliverable. |
| `MedStock-AI_paper.pdf`  | PDF render of the same paper, for quick viewing. |
| `paper.md`               | Markdown source of the paper (easy to edit / diff). |
| `figures/`               | The five figures as PNGs. |
| `make_figures.py`        | Reproducibly regenerates all figures (matplotlib). |
| `polish_docx.py`         | Applies journal styling to the pandoc output. |

## Rebuild from source

```bash
# 1. regenerate figures (needs: pip install matplotlib numpy)
python make_figures.py

# 2. markdown -> Word (needs: pandoc, and pip install python-docx)
pandoc paper.md -o MedStock-AI_paper.docx --resource-path=.
python polish_docx.py        # serif body, justified text, centred figures, page numbers
```

## How to use it in class — the anatomy to point at

The paper deliberately follows the standard **IMRaD-style** skeleton so you can map each
part to its purpose:

1. **Title + Abstract + Keywords** — the abstract is structured (Background / Objective /
   Methods / Results / Conclusion) and every headline number reappears, unchanged, in the body.
2. **Introduction** — motivation, the gap in prior work, an explicit numbered **list of
   contributions**, and a roadmap of the paper.
3. **Related Work** — grouped thematically, *critically* compared (not just listed), ending
   with the precise research gap.
4. **Materials and Methods** — problem formalisation with consistent notation
   (`SS_i = z·σ_i·√L_i`, `ROP_i = μ_i·L_i + SS_i`), data, features, models, and a rigorous
   evaluation protocol (temporal split, walk-forward validation, Diebold–Mariano test).
5. **System Implementation** — architecture diagram + four **runnable, idiomatic Python
   listings** (synthetic data, feature engineering, XGBoost walk-forward training, FEFO policy).
6. **Experiments and Results** — tables and figures; results stated plainly, tied back to the method.
7. **Discussion** — interpretation, "why XGBoost beat LSTM", operational impact, and an
   explicit **Limitations / threats-to-validity** subsection.
8. **Conclusion and Future Work**, then standard apparatus: **Data/Code Availability,
   Ethics, Funding, Conflicts of Interest, Author Contributions**, and **References**.

Good discussion prompts for students: *Where is the claim, and where is the evidence for it?
Is every figure/table referenced in the text? Are the numbers in the abstract the same as in
the results? Could a reader reproduce this from the methods alone?*
