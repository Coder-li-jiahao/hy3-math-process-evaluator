# Demo Capture & Recording Guide

> Phase 6A. **No fake screenshots or fake GIFs are committed.** This guide
> explains how to produce the three real screenshots, an optional GIF, and the
> 2-minute video *by hand* using the live Streamlit app. Everything below uses
> only the **frozen** evaluator output — nothing is re-run or re-scored.

---

## 0. Prerequisites

```bash
# from the project root
pip install -r requirements.txt
streamlit run app.py
# opens http://localhost:8501
```

No `HY3_API_KEY` is required: the six built-in demo cases replay the frozen
reference output offline (the deterministic localization + CAIR layer is
recomputed live from the stored step judgments; the classifier label is the
stored one). Live re-judging / Solve+Evaluate need a key, but the demo cases
do not.

---

## 1. Browser window

- **Recommended size:** `1440 × 900` (close-to 16:10 / 16:9 desktop window).
- Streamlit renders in **wide** layout already.
- Set browser zoom to **100%** (or 90% if you need a little more vertical
  room to fit the inputs + the five core cards in one shot).
- Use a clean, neutral browser theme; avoid extensions that add sidebars.

---

## 2. Which demo example to load

In the app:

1. **Evaluation Mode** → keep **A · Evaluate Existing Solution**.
2. **Load Example** → pick
   **`Correct Final Answer + Invalid Reasoning (CAIR)`**
   (the 3rd item in the dropdown — the interior-angles-of-a-triangle case).
3. Click **Load Example / 加载**, then **Evaluate / 评估**.

This single case is used for **all three** screenshots, because it is the
project's core demonstration (correct final answer, invalid reasoning).

Expected on-screen result (frozen, must match exactly):

| Card | Value |
| --- | --- |
| Final Answer | ✅ Correct |
| Process | ❌ Incorrect |
| Localization | `LOCATED` |
| First Error | Step 2 |
| Error Type | `E05_INVALID_INFERENCE · Invalid Inference` |
| **CAIR** | **True ⚠ — Correct Answer, Invalid Reasoning** |

A red `st.warning` banner appears under the cards reading
*"CAIR — Correct Answer, Invalid Reasoning detected…"*

---

## 3. The three screenshots

Save each as a **PNG** (not JPEG) with the exact filename below so the
README references resolve once enabled.

### Screenshot 1 — `docs/assets/demo/main_demo.png`  (Main Demo)

- **What to show:** the **Problem** input, the **Candidate Solution** text
  area, **and** the five core result cards together.
- **Framing:** scroll so the top of the page (Problem / Gold / Candidate
  inputs) is just above the fold and the five cards (`Final Answer`,
  `Process`, `Localization`, `First Error`, `Error Type`) are fully visible
  directly beneath. You may shrink the browser window height slightly or use
  90% zoom to fit both regions.
- **Filename:** `docs/assets/demo/main_demo.png`

### Screenshot 2 — `docs/assets/demo/cair_demo.png`  (CAIR — most important)

- **What to show:** the **red CAIR warning banner** plus the `Error Diagnosis`
  block, with the five cards still in view above it. The banner text
  *"Correct Answer, Invalid Reasoning"* must be clearly readable.
- **Framing:** scroll down just enough so the five cards sit near the top and
  the red CAIR `⚠` warning + `Localization` / `First error step` /
  `Classified root cause: E05_INVALID_INFERENCE` lines are the focal point.
- **Filename:** `docs/assets/demo/cair_demo.png`

### Screenshot 3 — `docs/assets/demo/step_evaluation.png`  (Step-level)

- **What to show:** the **Step-by-step Evaluation** table, with
  **`**FIRST ERROR**`** visibly marked on **Step 2** (status ❌ INCORRECT),
  and Steps 1 and 3 marked ✅ CORRECT.
- **Framing:** scroll to the *Step-by-step Evaluation / 逐步评估* header; keep
  the table header (`Step | Candidate Reasoning | Status | Evaluation | Conf.`)
  and all three rows in frame, ensuring the bold **FIRST ERROR** tag on Step 2
  is obvious.
- **Filename:** `docs/assets/demo/step_evaluation.png`

---

## 4. Enabling the README image references

The README already contains the image lines as **disabled HTML comments**
(`<!-- SCREENSHOT-ENABLE: ![...](...) -->`). After you have saved the three
PNGs into `docs/assets/demo/`, enable them:

- Open `README.md`.
- Search for `SCREENSHOT-ENABLE`.
- For each match, delete the `<!-- SCREENSHOT-ENABLE: ` prefix and the
  trailing ` -->`, leaving the raw markdown image line, e.g.
  `![CAIR Demo](docs/assets/demo/cair_demo.png)`.
- Re-run `python scripts/check_readme_links.py` — it should report
  `All local links resolve OK.`

Until the PNGs exist, leave the comments disabled so the link checker does
not flag broken references.

---

## 5. Optional GIF — `docs/assets/demo/demo.gif`  (8–15 s, no audio)

Recommended only if you have a lightweight screen-capture tool
(e.g. **Peek** on Linux, **Kap** on macOS, or **OBS Studio**).

Capture sequence (loop or single take):

1. Click **Load Example** on the CAIR case (or show it already loaded).
2. Click **Evaluate / 评估**.
3. Show the five summary cards appearing.
4. Scroll down to the **FIRST ERROR** row in the step table.

- Length: **8–15 seconds**.
- Resolution: match the 1440×900 window; 30 fps is fine.
- Audio: **none**.
- Save as `docs/assets/demo/demo.gif`.

> If you cannot auto-capture a GIF in your environment, **do not** commit a
> placeholder. The three PNGs above are sufficient; the GIF is optional.

---

## 6. Recording flow for the 2-minute video

Follow `docs/demo_video_script_final.md` (≈120 s). Suggested screen flow:

| Time | Screen |
| --- | --- |
| 0–12 s | Title card + motivation quote ("correct answer ≠ correct reasoning"). |
| 12–28 s | Architecture diagram (README `## System Architecture`). |
| 28–70 s | Streamlit CAIR demo: load case → Evaluate → five cards → CAIR banner → step table. |
| 70–92 s | Benchmark Evidence cards (97.8% / 97.8% / 73.9% / 100%). |
| 92–106 s | Failure analysis (E08 red bar / confusion heatmap from `docs/assets/results/`). |
| 106–116 s | Repeatability note (20 × 3 runs, 100% agreement). |
| 116–120 s | GitHub link + MIT + project name. |

Keep every on-screen number **identical** to the README / report wording to
avoid drift. MATH-500 is mentioned in **one sentence only**, with the
contamination caveat — not as a headline.
