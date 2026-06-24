# TakeMeter — planning.md
### AI201 · Project 3 · Community: r/anime

---

## Community

**r/anime** is one of the largest English-language anime communities on Reddit, with over 4 million members. Discourse ranges from episodic reactions posted minutes after a simulcast drops, to long analytical breakdowns of a director's body of work, to controversial rankings that spark hundreds of replies. The community is text-heavy and opinion-driven: every seasonal finale produces dozens of standalone posts, and "hot take" culture is explicitly named and encouraged in the subreddit's own vernacular.

This makes r/anime a strong fit for a discourse-quality classifier. The community has three distinct modes of participation that regular members navigate constantly: people asking for recommendations or help finding something, people sharing opinions and reactions, and people opening up topics for community debate and analysis. Classifying which mode a post belongs to tells you something meaningful about the post's role in the community's discourse ecosystem.

---

## Label Taxonomy

### Label 1: `seeking`
A post where the primary purpose is to ask for something from the community — anime recommendations, help identifying a title or scene, where to watch, or general guidance about what to watch next. The user wants an answer or a list, not a debate.

**Example 1:**
> "Looking for some slice of life comedy recommendations, preferably romance. Watched Toradora, Clannad, and Your Lie in April already."

**Example 2:**
> "Need help finding a specific movie. A long time ago I watched an anime movie that involved a guy with either gray or white hair — the art style was very realistic."

---

### Label 2: `opinion`
A post where the user is sharing a take, reaction, or verdict on an anime, character, season, episode, or moment — without primarily inviting structured debate. Covers hot takes, emotional reactions, unpopular opinions, and reviews. The post is outward-facing (sharing) rather than inward-facing (asking).

**Example 1:**
> "I was NOT ready for that ending. Episode 24 just destroyed me. I've been staring at the ceiling for an hour."

**Example 2:**
> "Chainsaw Man is the most overrated anime of the decade. The hype completely outpaced what the show actually delivered."

---

### Label 3: `discussion`
A post that proposes a topic for community engagement — comparisons, analysis questions, debate prompts, or reasoned arguments about craft, themes, or the medium that explicitly invite others to weigh in. The post opens a conversation rather than closing one.

**Example 1:**
> "A Bit Frustrated with Witch Hat Atelier's Finale — the finale was great in raising the stakes, but I feel like it sacrificed too much character interiority to do it. Anyone else feel like the adaptation pacing hurt the final arc?"

**Example 2:**
> "MAPPA vs. Ufotable — which studio has done more to push what anime can look like in the last five years? Genuinely curious where people land on this."

---

## Hard Edge Cases

### Boundary 1: `seeking` vs. `discussion`
Both can be phrased as questions. The distinction is whether the user wants a list/answer or wants a conversation.

**Rule:** If the post is satisfied by a set of specific recommendations or a factual answer → `seeking`. If the post is asking for takes, comparisons, or reasoned opinions and would generate debate in replies → `discussion`. Test: would a single reply fully answer it? If yes, `seeking`. If it would spark a thread, `discussion`.

**Hard case:**
> "Is Chainsaw Man worth watching if I loved Demon Slayer?"

Technically seeking a recommendation, but it baits a debate about the two shows' relative merit. Label: `seeking` — the user wants a yes/no or a single recommendation, not a comparative essay.

---

### Boundary 2: `opinion` vs. `discussion`
Both involve sharing a view. The distinction is whether the post is self-contained (sharing a take and moving on) or explicitly inviting others to engage with a topic.

**Rule:** If the post ends with the user's conclusion and doesn't invite a response → `opinion`. If the post frames the user's view as a starting point and asks others to weigh in ("what do you think?", "am I wrong?", "anyone else feel this way?") → `discussion`. When no explicit invitation is present, lean toward `opinion` if the post reads as a verdict and `discussion` if it reads as a prompt.

**Hard case:**
> "I think people sleep on Vinland Saga season 2. The lack of action is the whole point."

No explicit invitation, but the framing ("people sleep on") signals the user wants pushback or agreement. Label: `opinion` — the statement is self-contained even if it's provocative.

---

## Data Collection Plan

**Source:** Reddit public JSON API — no credentials required.
- Endpoints: `/r/anime/top.json?t=year`, `/r/anime/hot.json`, `/r/anime/new.json`
- Paginated using the `after` token; 1-second delay between requests

**Target:** 300 raw posts → filtered to ~250 → labeled to 210+ usable examples

**Per-label target:** ~70 examples each (33% / 33% / 33% split)

**Filters applied during scraping:**
- Exclude posts with no selftext or selftext under 15 characters
- Exclude link posts (fanart, images, video)
- Exclude megathreads, weekly/monthly threads, rewatches
- Truncate text to 500 characters (title + body concatenated)

**If a label is underrepresented after 150 posts:**
- For `seeking`: pull more from "What to Watch?" and "Help" flair posts — these are abundant
- For `opinion`: scrape comment sections from episode discussion threads (organic reactions live there)
- For `discussion`: target "Discussion" flair posts specifically; search titles containing "vs", "anyone else", "unpopular opinion", "thoughts on"

**Difficult-to-label examples (documented during annotation):**
*(To be filled in during Milestone 3 — minimum 3 required for README)*

---

## Evaluation Metrics

**Primary metric: per-class F1**
Accuracy alone is misleading on a 3-class task — a model that always predicts `reaction` (the easiest class to generate) could hit 40%+ accuracy while being useless. F1 balances precision and recall per class and exposes exactly that failure mode.

**Secondary metric: confusion matrix**
The matrix reveals directional errors — specifically whether `opinion` bleeds into `discussion` (the most likely mistake, given both involve sharing a view). A cell at (opinion → discussion) that's consistently large is a signal the boundary wasn't learned, not just that accuracy is low.

**Baseline comparison:**
The Groq zero-shot baseline tells us whether fine-tuning added anything beyond what a general LLM already knows. If the fine-tuned model doesn't beat the baseline by at least 10 percentage points in accuracy, the annotation quality or label design needs examination.

**Definition of success:**
- Fine-tuned model overall accuracy ≥ 0.70 on test set
- No per-class F1 below 0.55 (a class at 0.00 means the model hasn't learned that boundary at all)
- Fine-tuned model outperforms zero-shot baseline by ≥ 0.08 accuracy

These thresholds represent a classifier that's meaningfully better than random (33% baseline on 3 classes) and better than a general LLM with no task-specific training — which is the minimum bar for a fine-tuned model to be worth deploying.

---

## AI Tool Plan

### Label stress-testing
Before annotating, paste the three label definitions and all four edge case examples into Claude and ask it to generate 10 posts that sit at the `opinion`/`discussion` boundary specifically. If any generated post can't be cleanly labeled using the rules above, tighten the definition before starting annotation.

### Annotation assistance
Use Claude to pre-label batches of 30–40 scraped posts at a time by providing the label definitions and asking for one label per post with a one-sentence reason. Review and correct every assignment — do not accept without reading. Track which rows were pre-labeled in a `notes` column in the CSV (value: `"ai_prelabeled"`). Disclose in README AI usage section.

### Failure analysis
After running the notebook, paste the wrong predictions list from Section 4 into Claude and ask: "Do you see any systematic pattern in these misclassifications — post length, sarcasm, specific label pairs, topic type?" Then verify each pattern by re-reading the examples myself. Whatever patterns I can confirm go into the evaluation report; patterns I can't verify get discarded.

---

## Stretch Features

*(Update this section before starting any stretch feature)*

- [ ] Inter-annotator reliability — have one other person label 30 examples, report Cohen's kappa
- [ ] Confidence calibration — check whether high-confidence predictions are actually more accurate
- [ ] Error pattern analysis — identify a systematic failure mode beyond listing individual wrong predictions
- [ ] Deployed interface — simple input → label + confidence display
