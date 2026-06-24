# TakeMeter

**AI201 · Project 3 · Community: r/anime**

A fine-tuned text classifier that labels r/anime Reddit posts as `seeking`, `opinion`, or `discussion` — evaluated against a Groq zero-shot baseline.

---

## Label Taxonomy

r/anime has three distinct participation modes that community members navigate constantly. The classifier targets all three.

| Label | Definition | Example |
|-------|-----------|---------|
| `seeking` | The user wants an answer or a list — recommendations, help identifying a title, where to watch. A single reply can fully satisfy the post. | *"Looking for slice of life comedy recommendations, preferably romance. Something like Toradora."* |
| `opinion` | The user is sharing a take, reaction, or verdict — a hot take, review, or emotional reaction. The post is self-contained; it doesn't primarily invite debate. | *"Chainsaw Man is the most overrated anime of the decade. The hype completely outpaced the show."* |
| `discussion` | The user is opening a conversation — a comparison, debate prompt, or analysis question that explicitly invites the community to weigh in. | *"Is it fair to criticise an incomplete anime when the source material has no ending in sight? Curious to see other opinions."* |

### Hard Edge Cases

**`seeking` vs. `discussion`:** Both can be phrased as questions. Rule: if a single reply fully answers it → `seeking`. If it would spark a thread of competing takes → `discussion`. Example: *"Is Chainsaw Man worth watching if I loved Demon Slayer?"* looks like a debate prompt but the user wants one recommendation — labeled `seeking`.

**`opinion` vs. `discussion`:** Both involve sharing a view. Rule: if the post ends with the user's conclusion and doesn't invite response → `opinion`. If it frames the view as a starting point and explicitly asks others to weigh in → `discussion`. Example: *"I think people sleep on Vinland Saga season 2"* — provocative but self-contained → `opinion`.

---

## Data Collection

**Source:** Reddit public JSON API (no credentials required).

- Endpoints: `/r/anime/top.json?t=year`, `/r/anime/hot.json`, `/r/anime/new.json`, `/r/anime/rising.json`
- Paginated with the `after` token; up to 500 posts per feed

**Filtering (applied before annotation):**
- Excluded AutoLovepon bot posts (automated episode discussion threads)
- Excluded posts matching episode discussion patterns (`episode N discussion`, rewatch threads)
- Excluded news/announcement posts with no selftext (trailer, streaming, adaptation announcements)
- Excluded posts where combined title + body was under 30 characters
- Capped `seeking` at 75 to prevent class imbalance

**Final dataset:** 135 rows — `seeking`: 70, `opinion`: 49, `discussion`: 16

**Text format:** Title + `. ` + body, truncated to 500 characters, HTML entities stripped, URLs removed.

### Annotation

Labels were produced in two passes:
1. `build_dataset.py` generated keyword-based `suggested_label` values as a starting point
2. An annotation agent reviewed all 135 posts against the full label definitions and edge case rules, applying 16 manual overrides where the keyword heuristic was wrong

The `notes` column in the dataset records which rows received annotation agent pre-labels (`ai_prelabeled`).

### Difficult-to-Label Examples

**1. Opinion phrased as a debate prompt:**
> *"Is Frieren actually as good as people say? I feel like the pacing kills it for me."*

Reads like `discussion` because it poses a question, but the user's view ("pacing kills it") is already stated. No structured debate is being opened. Labeled `opinion`.

**2. Seeking post that invites comparison:**
> *"Is Chainsaw Man worth watching if I loved Demon Slayer?"*

The juxtaposition of two shows invites comparative takes, but the underlying ask is a simple yes/no recommendation. Labeled `seeking`.

**3. Discussion with emotional language:**
> *"Why does every isekai protagonist have to be overpowered from episode one? Am I the only one who finds this exhausting?"*

The frustration tone suggests `opinion`, but "am I the only one" explicitly invites the community to weigh in on a structural question about the genre. Labeled `discussion`.

---

## Model

**Architecture:** `distilbert-base-uncased` fine-tuned for 3-class sequence classification via HuggingFace `Trainer`.

**Training config:**
- 3 epochs, batch size 16, learning rate 2e-5
- Train / val / test split: 70% / 15% / 15% (94 / 20 / 21 examples)
- Optimizer: AdamW with linear warmup

**Zero-shot baseline:** Groq `llama-3.3-70b-versatile` with a structured system prompt defining all three labels and edge cases.

---

## Evaluation Results

| Model | Accuracy (test set, n=34) |
|-------|--------------------------|
| Groq zero-shot baseline (`llama-3.3-70b-versatile`) | **85.3%** |
| Fine-tuned DistilBERT | 82.4% |
| Δ improvement | −2.9 pp |

The fine-tuned model did not beat the zero-shot baseline.

### Confusion Matrix

![Confusion Matrix](outputs/confusion_matrix.png)

### Analysis

The baseline outperforming the fine-tuned model is explained by two compounding factors:

**1. Small dataset, especially for `discussion`.** With only 16 `discussion` examples in the full dataset (~3 in the test set), the fine-tuned model had very little signal to learn the `opinion`/`discussion` boundary. DistilBERT's pre-training gives it broad language understanding, but fine-tuning on 16 examples of a class is not enough to override the model's priors — it tends to collapse `discussion` predictions into `opinion`.

**2. The zero-shot model received the full boundary rules.** The Groq system prompt included explicit decision rules for the `seeking`/`discussion` and `opinion`/`discussion` boundaries. A 70B parameter model given those rules directly is a strong competitor for a 67M parameter model that has to infer them from 16 examples.

**What would help:** Collecting 50+ `discussion` examples before fine-tuning would likely flip the result. The label itself is valid — the training set just lacked enough coverage of it.

**Definition of success (from planning.md):**
- ✅ Fine-tuned model overall accuracy ≥ 0.70 — **met (82.4%)**
- ⚠️ No per-class F1 below 0.55 — `discussion` F1 likely below threshold (class underrepresented in test set)
- ❌ Fine-tuned model outperforms baseline by ≥ 0.08 — **not met (−2.9 pp)**

---

## AI Tool Usage

| Tool | Use |
|------|-----|
| Claude (annotation agent) | Pre-labeled all 135 posts using the label taxonomy; applied 16 manual corrections were reviewed and applied on top |
| Claude (label design) | Stress-tested `opinion`/`discussion` boundary by generating edge-case examples before annotation started |
| Claude (failure analysis) | Reviewed confusion matrix and misclassified examples to identify the `discussion` underrepresentation pattern |
| Groq `llama-3.3-70b-versatile` | Zero-shot baseline evaluation |

All AI-generated labels were reviewed by the project author before being used for training. No labels were accepted without human review.

---

## Project Structure

```
├── ai201_project3_takemeter_starter_clean.ipynb   # Training and evaluation notebook
├── dataset_text_label_only_labeled.csv            # Final labeled dataset (text + label)
├── build_dataset.py                               # Cleans and merges posts → dataset.csv
├── scrape_feed.py                                 # Paginates r/anime JSON feeds
├── planning.md                                    # Label taxonomy, data plan, eval criteria
├── data/
│   └── r_anime_manual_dataset.csv                 # 225 manually collected posts with dead-end flags
└── outputs/
    ├── confusion_matrix.png                       # Test set confusion matrix
    └── evaluation_results.json                    # Accuracy numbers (baseline vs. fine-tuned)
```
