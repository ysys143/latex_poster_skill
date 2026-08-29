# Working method

How to run the revision loop on a poster. Distilled from a 26-hour port of a
hand-laid deck: 26 rounds of feedback, and six occasions where the confident
diagnosis was the wrong one.

- [Set up the feedback channel first](#set-up-the-feedback-channel-first)
- [Symptoms come from people, causes come from tools](#symptoms-come-from-people-causes-come-from-tools)
- [Feedback arrives in three phases, in order](#feedback-arrives-in-three-phases-in-order)
- [One cause, three symptoms](#one-cause-three-symptoms)
- [When the question is taste, build variants](#when-the-question-is-taste-build-variants)
- [Six wrong calls](#six-wrong-calls)
- [Keep what was superseded](#keep-what-was-superseded)

## Set up the feedback channel first

Do this before the first revision round, not after. Three channels, in
increasing precision:

1. **A screenshot.** Zoomed in beats full-page — a crop carries more usable
   information than a whole poster at thumbnail scale.
2. **A PDF annotation.** On macOS, Skim notes can be pulled out with coordinates:
   ```bash
   skimnotes get -format plist poster.pdf -     # page and position included
   ```
   A note reading "this part is empty" at `x=8.0 y=92.6 w=69.3 h=4.1` locates
   itself.
3. **A sentence.** If the spec bundle is mapped (see `spec-sources.md`), "the
   footnote in §2 is covering the figure" is enough.

Whichever is used, **locating the complaint is what determines the accuracy of
the fix.**

Then verify the channel actually works, because it can break. In one round a
defect was reported that had already been fixed. The poster was fine; the viewer
was not:

```
Skim had open:  /Users/…/.Trash/poster.pdf
```

`rm` was configured to move to Trash, the build deleted `poster.pdf` before
regenerating, and the viewer's file handle followed the file into the Trash and
kept auto-refreshing it. A plain `rm` would have surfaced as "file not found"
immediately. The fix was to overwrite in place and never delete.

**If the feedback channel is unreliable, every judgement built on it is
worthless.** Check it before doubting the poster.

## Symptoms come from people, causes come from tools

This division of labour carried the whole project:

> The person reports **that something is wrong**. The measurement tools find
> **why**.

Everything the author pointed at was an impression — "sticking out", "overlapping",
"all over the place", "too big", "not aesthetic", "unnatural". No coordinates,
no causes. Each translated cleanly:

| What was said | What was measured |
|---|---|
| "sticking out" | banner margins +0.04 left / +0.89 right — asymmetric |
| "overlapping" | text ink ends 113.80, figure starts 113.72 — 0.08cm |
| "all over the place" | gaps 0.20 / 0.40 / 0.60 / 1.40 — spread 1.20 |
| "this gap is smaller than that one" | header 1.53 vs cards 2.72 — ratio 0.56x, reference 1.21x |
| "this part is empty" | fill 76%, 7.0cm of dead space at the bottom |

**The reverse direction does not work.** When the tool reported "fill 76%" first,
it was read as a defect, and it was not — the reference poster had the same 7cm
of quiet space by design. Numbers do not generate impressions. Do not go looking
for complaints in a metrics dump.

## Feedback arrives in three phases, in order

| Phase | Form | Example | What resolves it |
|---|---|---|---|
| early | **defects** | "text and image overlap" | measure, locate, fix |
| middle | **relations** | "the title-band gap is smaller than the Results–Conclusion gap" | turn constants into derived values |
| late | **aesthetics** | "the type and layout still aren't beautiful" | build variants, choose by eye |

The order is not a coincidence. **You cannot judge aesthetics while defects
remain** — arguing about a typeface over a poster with overlapping text and a
banner sticking out of its box is not a real conversation. Feedback moves to the
next phase because the previous one actually closed.

Two consequences:

- If aesthetic feedback arrives while defects are open, fix the defects. The
  aesthetic complaint will change once they are gone.
- If you are still getting defect reports, do not offer typeface variants.

## One cause, three symptoms

Worth internalising, because it changes how you triage.

At one point the poster had three apparently unrelated problems:

```
Results figure row gap    2.00 -> 5.56cm     (stretched to fill)
§6 text/figure overlap    0.08cm             (band D got tight)
band B left column        0.07cm short       (slack pooled in Results)
```

The page had 7cm to spare, and it was **trapped at the bottom of one card**
while another column was 0.7mm short. Fixed one at a time, each would have been
compressed somewhere different, and by the third the conclusion would have been
"reduce the font size".

When several small defects appear at once in a derived layout, look for a single
misallocation before treating them separately.

## When the question is taste, build variants

Once measurement stops answering the question, stop tuning numbers in the dark.
Typeset two or three structurally different options, render them, and look.

Three rounds run this way, and what each produced:

| Round | Variants | Chosen | What it revealed |
|---|---|---|---|
| structure | A byline row / B two-column / C centred | **A** | B split the subtitle from the title and hyphenated; C lost word spaces |
| typesetting | A1 reduce drop / A2 shrink / **A3 rhythm only** | **A3** | the diagnosis behind A1 and A2 was wrong |
| typeface | T1 condensed / **T2 two-tone** / T3 serif | **T2** | the instruction to use a condensed face was backwards |

**Always include a variant that could refute your own diagnosis.** In the
typesetting round the diagnosis was "the 132pt title is too large and is pushing
everything else out", and A1/A2 both shrank it. A3 was a control: same type
scale, spacing rhythm fixed only.

```
        top margin   title->subtitle   subtitle->byline
before     0.89          0.53               1.93
A3         1.69          0.47               1.11
```

A3 won. The problem was never size; it was rhythm. Without the control, the
wrong diagnosis would have shipped — and A1 had in fact *introduced* a defect,
enlarging the subtitle until it was wider than the title.

## Six wrong calls

Recorded because the pattern in them is more useful than any individual fix.

1. **Trusting a file name.** The most authoritative-sounding artefact in the
   bundle was a stale render. Only comparison against the author's own deck
   showed it. → Adjudicate by measurement, never by which file sounds official.

2. **Preferring the simpler architecture.** Given "copy the reference's six
   rectangles as constants" versus "derive heights from content", the constants
   were recommended as adequate for a one-off. The author chose derivation — and
   was right, because the content file was still being revised. → Ask how long
   the content will keep changing before choosing hardcoding.

3. **Reading a metric as an instruction.** "Fill is low" was read as "add
   content", so figure rows were spread apart. It could equally have meant "the
   box is too big", which was the truth. Fill went 76% → 91% and the poster got
   worse. → A threshold cannot tell you which side of it to fix.

4. **Confirming the spec instead of judging the result.** Every round included
   reading the render, but reading it to check that instructions had been
   carried out. "The 2+2 grouping is clearly visible" is compliance, not
   judgement — and the spec being complied with had itself been written without
   looking at a render. → Ask "is this good", not "did this happen".

5. **Arithmetic dressed as visual judgement.** Variants A1/A2 came from wanting
   the ratio table to look even. That `1.75/1.78/1.38` is more uniform than
   `2.44/1.50/1.50` is a property of the numbers, not evidence that it looks
   better. → Evenness of a ratio table is not an aesthetic argument.

6. **Getting a font property backwards.** "Use a condensed face to fit more
   width at the same height." Condensed means *narrower* at the same cap height;
   under a height budget it delivers less width. Measured, the serif face was
   widest and the condensed face narrowest. → Condensed helps when width is
   fixed and you need more characters, which was the opposite problem.

The common thread: five of the six were confident, articulate, and wrong in a
way that measurement or a control variant exposed immediately. The sixth (2) was
a judgement about the future that the author simply knew better.

A note on how (6) got caught: the agent asked to implement it reported back that
the target was **geometrically impossible regardless of typeface** — 79.1cm of
title width needed 7.8cm of height and the band had 4.67cm. Reporting the
impossibility beat quietly approximating it.

## Keep what was superseded

Keep every round's record, every rejected variant, and — most importantly — **the
reason behind each deliberate departure from the reference.**

Three departures were made on that poster: the header band grew past the
reference's 12.2cm, the Arial-only type spec was broken for the display face,
and the Results card kept its empty lower region. Without recorded reasons, a
later comparison against the reference reads all three as errors and reverts
them.

A rule with no recorded reason survives exactly until the first person who finds
it inconvenient.
