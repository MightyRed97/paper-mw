# WebBalance — Example Research Paper (teaching material)

A complete, realistic, journal-style research paper produced as a **teaching exemplar**
for students majoring in **web technologies**. It shows what a real systems paper looks
like end-to-end: structure, scientific tone, a system model with notation, an
implemented system with **Node.js code**, an evaluation with figures and tables, and
genuine references.

**Topic:** *WebBalance* — an adaptive, response-time-aware **Layer-7 load balancer** for
heterogeneous web-server clusters. It combines EWMA-smoothed response-time feedback,
dynamic capacity weights, and the **power-of-two-choices** rule, and is compared against
Round-Robin, Weighted-RR, Least-Connections, Least-Response-Time, and plain P2C.

> ⚠️ **Honesty note for the instructor.** This is a *didactic mock-up*, not a real
> measurement study. The testbed and all numeric results (p99 287 ms, +37.6 % throughput,
> Jain 0.985, etc.) are **illustrative and internally consistent but invented** for
> teaching. The **22 references are real, verified publications** (Mitzenmacher's power-of-
> two, *The Tail at Scale*, C3, Maglev, Prequal, the 1998 World-Cup-trace study, etc.).
> The Node.js listings are written to be correct and runnable, but the reported numbers
> were not produced by running them. Replace the placeholder authors/affiliation before
> any reuse, and never present the results as actual findings.

## Files

| File | What it is |
|------|------------|
| `WebBalance_paper.docx` | **The paper** (Word, self-contained — figures embedded). Main deliverable. |
| `WebBalance_paper.pdf`  | PDF render of the same paper, for quick viewing. |
| `paper.md`              | Markdown source of the paper (easy to edit / diff). |
| `figures/`              | The five figures as PNGs. |
| `make_figures.py`       | Reproducibly regenerates all figures (matplotlib). |
| `polish_docx.py`        | Applies journal styling to the pandoc output. |

## Rebuild from source

```bash
# 1. regenerate figures (needs: pip install matplotlib numpy)
python make_figures.py

# 2. markdown -> Word (needs: pandoc, and pip install python-docx)
pandoc paper.md -o WebBalance_paper.docx --resource-path=.
python polish_docx.py        # serif body, justified text, centred figures, page numbers
```

## How to use it in class — the anatomy to point at

The paper follows a standard **systems-paper** skeleton, slightly different from an
experiment-driven empirical paper — worth contrasting with the medicine example:

1. **Title + Abstract + Keywords** — structured abstract; every headline number reappears in the body.
2. **Introduction** — the tail-latency problem, why static load balancing fails, an explicit
   numbered **contributions** list, and a roadmap.
3. **Related Work** — three research traditions critically compared, ending with the precise gap.
4. **System Model and Algorithms** — formal notation (`s_j = (a_j + 1)·r_j / w_j`,
   EWMA `r_j ← α·x_j + (1−α)·r_j`), the baselines, and the proposed policy with a complexity argument.
5. **Implementation** — architecture (Figure 1) + five **runnable Node.js/Docker listings**
   (backend, reverse proxy, P2C selector, EWMA/weight controller, docker-compose).
6. **Evaluation** — workload model (open-loop, **coordinated-omission-aware**), metrics, results
   (Tables 1–2, Figures 2–5), and an honest **sensitivity / scope** analysis.
7. **Discussion** (incl. **Limitations / threats to validity**) and **Conclusion**, then
   Artifact/Reproducibility, Acknowledgements, Funding, Conflicts, Author Contributions, and References.

Good discussion prompts for students: *Is the proposed method clearly separated from the
baselines? Where is the claim and where is its evidence? Does the paper state where its method
does NOT help (Section 5.4)? Is the measurement methodology defensible (open vs. closed loop,
coordinated omission)? Could you reproduce the testbed from Section 4 alone?*
