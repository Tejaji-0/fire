# Judging Pitches: Hyperspectral Imaging for Multimodal Wildfire Prediction

Three scripts (2, 6 and 10 minutes). Each one says what to say, where on the poster to point, and how to stand and move. All numbers come from the poster, the paper and the logbook.

Speaking pace is about 140 words per minute, with pauses built in. Each script is about 15% shorter than its time limit, so there is room for a judge to cut in.

---

## 0. Poster map (learn this first)

The poster has three columns. Each zone has a letter, and the stage directions point to these letters.

```
┌──────────────────────┬───────────────────────────────┬──────────────────────┐
│ A  1 Intro +         │ F  Fig 2 – pipeline flow      │ K  BIG TILES         │
│    Research question │    + rolling-year timeline    │    0.623 | +0.125    │
├──────────────────────┤                               │    73.3% | 85.0%     │
│ B  2 Hypothesis +    ├───────────────────────────────┼──────────────────────┤
│    Variables/controls│ G  Ten data types | HSI box   │ L  Table 3           │
├──────────────────────┤    How model was built        │    with vs without   │
│ C  3 Background:     │    Table 2 (0 shared fires)   │    HSI               │
│    research gap,     │    Data summary               ├──────────────────────┤
│    water bands nm    ├───────────────────────────────┤ M  Fig 6 confusion   │
├──────────────────────┤ H  Fig 3 – EMIT SPECTRA       │    Fig 7 calibration │
│ D  Orange box:       │    (red vs blue curves)       │    What numbers mean │
│    HLS → 240 bands   │                               ├──────────────────────┤
│    + Table 1 indices ├──────────────┬────────────────┤ N  7 Conclusion      │
├──────────────────────┤ I  Fig 4     │ J  Fig 5       │    Limitations       │
│ E  Fig 1 – map       │    ABLATION  │    PR curve    │    Future work       │
│    + rows/year       │    bars      │    (dot @ 85%) │                      │
└──────────────────────┴──────────────┴────────────────┴──────────────────────┘
```

**The four "power points" that carry every pitch:** **H** (spectra = mechanism), **I** (ablation = the proof), **J** (PR curve = operating point), **K** (headline numbers).

---

## 1. Body language rules (apply to all three)

| Situation | Do | Avoid |
|---|---|---|
| **Stance** | Stand **beside** the poster at arm's length, angled about 45° toward the judge. Feet shoulder-width apart, weight even. | Standing in front of the poster, or swaying. |
| **Pointing** | Use the hand **closest to the poster**, with an **open palm or two fingers together**. Touch the zone, say the point, then **turn back to the judge before you explain it**. | Talking to the poster with your back turned. A finger jabbing at the poster. Waving across the whole poster. |
| **Eye contact** | Look at the judge on every number. If there are two judges, give each sentence to one of them and alternate. | Reading from the poster. |
| **Pauses** | **Two full seconds of silence after each headline number** (0.404%, 0.623, +0.125, 49%). A pause tells the judge the number matters. | Rushing straight past the result. |
| **Hands at rest** | Loosely at your sides or lightly together at waist height ("steeple"). | Pockets, crossed arms, or clicking a pen. |
| **Voice** | Slow down and drop your pitch slightly for results. Speed up a little for background. | Speaking in a monotone, or ending sentences on a rising, questioning tone. |
| **Limitations** | Say them **calmly, with steady eye contact and a small nod**. Owning limits builds credibility. | Apologising, looking down, or rushing through them. |
| **Interruptions** | Stop at once, nod, answer, then say *"Coming back to…"* and point to where you left off. | Finishing your sentence first. |
| **Logbook** | Keep it on the table, closed, with tabs on entries 5, 9, 13, 20, 24 and 29. Open it only when it backs up a claim. | Holding it the whole time. |

**Signature gestures (rehearse these):**
- **"Rare":** hold up your thumb and index finger almost touching while you say "0.404%, about one in 247".
- **"Stacking data types":** stack one flat hand above the other, step by step, rising.
- **"Narrow bands":** open hand with fingers spread like a comb. *"Hundreds of narrow colours, not 13 wide ones."*
- **"Sealed 2024":** one flat hand pressing down, like closing a lid.

---

## 2. The 2-minute pitch (about 270 words)

> Use it as the opener when a judge says "give me the short version", or in a hallway or quick round.

**[Before you start: stand beside zone A, smile, make eye contact, and take one breath.]**

"Hi, I'm Tejaji. My project asks one question:

**[POINT: A, the research question box]**
*Can hyperspectral satellite imaging, which sees hundreds of narrow colours, improve wildfire prediction beyond weather and the other data agencies already use?*

**[Turn back to the judge. GESTURE: "rare" pinch]**
The difficulty is that wildfires are rare. In my data, only **0.404 percent** of five-kilometre cell-days had a fire. That's about one in 247. **[PAUSE 2s]** So I tested at that real rate, not on a balanced 50-50 dataset that makes models look better than they are.

**[POINT: H, the spectra]**
Hyperspectral data measures the fuel itself. Look here: cells that burned within the next week, in red, reflected **less** near-infrared light, which indicates less green biomass, and **more** shortwave-infrared light, which indicates drier leaves.

**[POINT: I, the ablation bars. Trace up the bars with an open palm]**
I built a gradient-boosted model, tested it on years it never saw, and added one data type at a time. Ten data types took average precision from 0.045 to 0.498. **[Tap the gold bottom bar]** Adding hyperspectral gave the largest single gain: **+0.125**. **[PAUSE]**

**[POINT: K, the big tiles, then L, Table 3]**
The final model reaches **0.623** average precision, against **0.004** for random guessing. It catches **85 percent** of fires with **73 percent** precision, and it has about **half the false alarms** of the same model without hyperspectral data.

**[Step slightly toward the judge, hands together]**
So narrow-band fuel spectra add information that weather indices miss. The 2024 season is sealed as my final test. I'd be happy to walk you through any part."

**[Stop. Smile. Stay silent and let them ask.]**

---

## 3. The 6-minute pitch, casual version (about 800 words)

> Talk like you're explaining it to a smart friend, not reading a paper. Each section leads into the next with a short bridge line (shown in *italics*), so there are no hard stops. Stage directions are in **[brackets]**.

> **Check this fact before you use it:** far fewer people die directly in wildfire flames, nowhere near half a million. The large figures come from **smoke**. A 2024 study in *The Lancet* (Xu et al.) estimated about **1.5 million deaths per year** worldwide from air pollution caused by landscape fires, a category that also includes farm and prescribed burns. "Over half a million" is therefore safe only if you say it is mostly smoke, as the script does. Keep the citation in your back pocket, because a judge may ask for it.

### 0:00–0:45 The hook
**[Stand beside the poster, near zone A. Make eye contact first, then speak.]**

"Did you know that over half a million people die every year because of wildfires? **[PAUSE 2s]** And most of them don't die in the flames. They die from breathing the smoke.

So one of the most useful things we can do is figure out where a fire is likely to start *before* it starts.

Hi, I'm Tejaji. The fire-danger maps agencies use today are mostly built from **weather**: how hot it is, how dry, how windy. That's really useful. But they never actually look at the thing that burns: **the plants.**"

*Bridge: "And that's where my project comes in."*

### 0:45–1:30 The big idea
**[GESTURE: comb hand. Then POINT: C, the water-band bullet]**

"A normal camera sees three colours: red, green and blue. NASA's **EMIT** sensor, which sits on the Space Station, sees **285 narrow colours**, reaching far into infrared light we can't see.

Here's the cool part. Water inside a leaf soaks up light at very specific wavelengths, around **970, 1,450 and 1,940 nanometres**. Dry plant material has its own signature near **2,100**. So if you look at those bands, you're basically measuring **how thirsty the plants are, from space.**

**[POINT: A, the research question]**
So my question was: if I add that to everything we already use, like weather, terrain, roads, past fires and even thunder, **does the prediction actually get better?**"

*Bridge: "But testing that fairly turned out to be the hard part."*

### 1:30–2:10 Why this is tricky
**[GESTURE: "rare" pinch]**

"Wildfires are **rare**. If you split the western US into 5-kilometre squares and look at one day, only **0.404 percent** of them get a fire. **[PAUSE]** That's about **one in 247**.

A lot of studies get around that by testing on a 50-50 dataset, half fire and half no fire. It looks great on paper, but the real world doesn't work that way. So I kept the **real fire rate**. If the model works here, it works in real conditions.

Here's how much that matters: at this rate, **random guessing scores 0.004.** Keep that number in mind."

*Bridge: "So here's how I set it up."*

### 2:10–3:15 How I built it
**[POINT: F, trace the flow diagram left to right]**

"Every row in my data is one 5-km square on one day, across **11 western states**, May to October. That's **351,055 test rows with 1,419 fires.**

**[POINT: G, the ten data types box]**
Each row gets ten kinds of data: fire history, weather, fire danger, soil moisture, terrain, greenness, roads, past fire causes, the calendar (because July 4th is a real thing for fires) and thunder reports. **[POINT: G, the hyperspectral box]** The eleventh is the hyperspectral data from EMIT, the AVIRIS aircraft and the Italian PRISMA satellite.

**[POINT: D, the orange box]**
One problem: EMIT only launched in 2022, but my training data starts in 2018. So I fine-tuned an AI model to **rebuild the hyperspectral colours from regular Landsat and Sentinel images.** It got a similarity score of **0.847** out of 1.

**[POINT: F, the timeline bars. Then GESTURE: lid press]**
And I was strict about keeping it fair. The model only sees data that's **at least two days old**, it's always trained on past years and tested on a year it has never seen, **[POINT: G, Table 2]** **zero fires appear in both training and testing**, and the 2024 season is **locked away** as a final exam."

*Bridge: "Before trusting any model, though, I wanted to know whether the signal was really there."*

### 3:15–3:55 Can you actually see it?
**[POINT: H. Trace the red curve, then the blue one]**

"This is my favourite graph. The red line is the average colour signature of places that had a fire in the **next week**. The blue line is nearby places on the same day that didn't.

**[Point to 750–1,300 nm]** Fire places are **darker here**, in the near-infrared, which means less healthy green leaf. **[Point to 2,000–2,500 nm]** And they're **brighter here**, in the shortwave infrared, which means **less water in the leaves, so drier fuel.**

**[Turn to judge]** So you can literally see the dryness before the fire."

*Bridge: "So then the real test: does it help the model?"*

### 3:55–5:05 What I found
**[POINT: I, the ablation chart. GESTURE: stacking hands as you go]**

"I added the data types **one at a time** to see what each one adds. Fire history alone scores **0.045**. Then I added weather, fire danger, moisture, roads, the calendar and thunder, and it climbs step by step to **0.498.**

**[Tap the gold bar]** Then I added hyperspectral data, and it jumps to **0.623.** **[PAUSE 2s]** That's the **biggest single jump** of all eleven.

**[POINT: K, the big tiles]**
Remember random guessing was 0.004? This is over **150 times better.**

**[POINT: M, the confusion matrix]**
In real terms, it caught **1,206 of 1,419 fires**, which is 85 percent. Out of almost **350,000** quiet days, it raised only **439 false alarms**.

**[POINT: L, Table 3]**
And compared with the same model *without* hyperspectral data, that's **about half the false alarms.** For a fire crew, that's the difference between trusting an alert and ignoring it."

*Bridge: "Now, I want to be upfront about the limits."*

### 5:05–5:35 The honest part
**[POINT: N, Limitations. Calm, steady eye contact, small nod]**

"My labels are official fire **reports**, and a report date isn't always the exact moment a fire started. EMIT doesn't pass over every place regularly. And I picked my alert threshold using these same results, **[GESTURE: lid]** which is exactly why the 2024 season is locked away as an independent test."

### 5:35–6:00 The close
**[Step back to centre, hands together. Slow down.]**

"So, back to those half a million people. Right now, we predict fires mostly by looking at the **sky**. What my results show is that we should also look at the **leaf**. And with more hyperspectral satellites launching over the next few years, that's becoming possible everywhere.

Thank you, and I'd love to answer any questions."

**[Stop. Smile. Wait for questions.]**

---

## 4. The 10-minute pitch (about 1,300 words)

> For a full interview or a special-award judge. It adds the research journey from the logbook, deeper statistics and the error analysis. That is what makes a pitch sound like science and not a sales pitch.

### 0:00–0:45 Hook
**[Stand by A. Pause one beat before speaking.]**

"Hi, I'm Tejaji. Imagine you're a fire manager in August with 11 states and a limited number of crews. Your fire-danger map is mostly weather: temperature, humidity, wind. It tells you conditions are dangerous **everywhere**. What it can't tell you is **what the vegetation actually looks like right now**.

My project asks whether a satellite that measures the fuel itself, using hyperspectral imaging, can sharpen that picture."

### 0:45–2:00 Science background
**[POINT: C, the hyperspectral and sensor bullets. GESTURE: comb hand]**

"A normal satellite like Landsat sees about a dozen wide colour bands. A hyperspectral instrument sees **hundreds of narrow ones**. NASA's EMIT, on the Space Station since 2022, records **285 bands from 380 to 2,500 nanometres at about 60 metres**. AVIRIS is the airborne version, with 224 bands, and PRISMA is the Italian satellite.

Why does that matter for fire? **[POINT: D, Table 1]** Different molecules absorb at specific wavelengths. Liquid water in leaves absorbs at about **970, 1,200, 1,450 and 1,940 nanometres**. Dry matter, meaning cellulose and lignin, absorbs at about **2,100**. Chlorophyll shapes the **red edge** near 700. From those bands I computed indices: NDWI and NDII for canopy water, water-band depth at 970 and 1,200, the Cellulose Absorption Index for dry matter, NDRE for chlorophyll, and PRI for plant stress.

**[Turn to judge]** So a weather index *infers* dryness from the atmosphere, while a spectrum *measures* it in the leaf."

### 2:00–3:00 Gap, question and hypotheses
**[POINT: C, research gap]**

"I found three gaps. Hyperspectral fire research mostly maps **active or burned** areas, not fuel before a fire. Studies often use satellite **heat detections** as the label. And they evaluate on **balanced data**, which inflates performance. Operational indices like FWI, NFDRS and WFPI rarely use hyperspectral data at all.

**[POINT: A, research question. Read it slowly]**
*Does pre-issue hyperspectral reflectance improve prediction of a wildfire within 7 days, beyond environmental, historical, human-access and thunder data?*

**[POINT: B]**
H1: each data type adds skill. H2: hyperspectral data adds information the other ten miss. The null: any gain is within resampling noise. **[POINT: B, variables]** The independent variable is which data types the model gets. The dependent variables are average precision and precision at 85 percent recall. Everything else stays fixed: cell-days, test years, model settings and the alert rule."

### 3:00–4:00 Research journey (from the logbook)
**[Pick up the logbook and open it to tab 3, then tab 5. Hold it open toward the judge and put it down within 20 seconds]**

"This question didn't start out this sharp. My first version was *'can hyperspectral images tell us where a wildfire will start tomorrow?'*, which was too vague. Three findings in my logbook changed the design.

First, **[tab 4]** around July 4th, satellite hotspots jumped from fireworks and agricultural burns. A baseline model's precision dropped by 18 percent on holidays, so I **added a calendar data type**.

Second, **[tab 5]** I compared official WFIGS fire reports with satellite heat detections. Only **73 percent** of reports had a detection in the 48 hours before, and the misses clustered on **steep slopes over 25 degrees**, where terrain hides the fire from the satellite. So I switched the label to **official reports**, which is what agencies actually act on.

Third, **[tab 9]** I worked out that at a 0.404 percent fire rate, random guessing scores an average precision of about 0.004. That convinced me to **never balance the data**."

**[Put the logbook down and return to the poster.]**

### 4:00–5:30 Methods
**[POINT: F, trace the pipeline]**

"Here's the design. Five-kilometre cells across 11 western states, one row per cell per day, May to October, 2018 to 2023. Rows were sampled **before** matching fire labels. The test set has **351,055 cell-days with 1,419 fires**.

**[POINT: G]** Ten data types come from NASA POWER, gridMET, MODIS, SRTM, Census road data, the FPA-FOD cause database, calendar features and NOAA thunder reports. All of them end **at least two days before** the forecast date.

**[POINT: D, orange box]** Because EMIT only started in 2022, I fine-tuned a pretrained spatial-spectral transformer on matched HLS–EMIT pairs to rebuild 240 bands from 13. **MSE was 0.0042 and SSIM 0.847.** Those rebuilt spectra are used only for training years. Real spectra are used wherever they exist.

The model is **histogram gradient-boosted trees** in scikit-learn. **[Logbook tab 8, optional]** I tried a neural network first, but it overfit and couldn't handle missing values. Boosted trees handle missing data and mixed types natively.

**[POINT: F timeline, then G Table 2]** Validation is **rolling by year**: train on 2018–19 and test 2020, and so on through 2023. **Zero incidents cross a train/test boundary**. That matters because a big fire can burn for weeks. Confidence intervals come from a **spatial block bootstrap**: 355 blocks of 100 kilometres, resampled 1,000 times, because neighbouring cells share weather. My logbook shows the naive bootstrap gave intervals **half as wide**, which was overconfident.

**[GESTURE: lid]** The 2024 season is sealed. The model, the threshold of 0.0085 and the rules were frozen before any 2024 labels were opened."

### 5:30–6:30 Mechanism
**[POINT: H, trace both curves slowly]**

"Before claiming prediction, I checked whether there is a physical signal. In this separate EMIT experiment, I took **189 cells with a fire detection in the next seven days**, plus **1,161 controls from the same scene and date**, so lighting and atmosphere match.

**[750–1,300 nm]** Future-fire cells are **darker on the near-infrared plateau**. Near-infrared reflectance comes from scattering inside leaf mesophyll, so lower values mean less green biomass. **[2,000–2,500 nm]** They are **brighter in the shortwave infrared**, because less water is absorbing, which means drier fuel. **[Visible]** And they are slightly brighter in the visible, which suggests less chlorophyll absorption.

**[Turn to judge]** On those EMIT scenes, reflectance alone beat weather alone, with an AP of **0.698 versus 0.624**, and combining them gave **0.741**. That was a separate check with different labels, so it isn't my headline result, but it shows the mechanism is real."

### 6:30–8:15 Results
**[POINT: I. Stack hands as you read]**

"This is the core experiment, a **cumulative ablation**. I add data types in roughly causal order, from what has happened, to weather, to fuel, to landscape, to people, to spectra, always at 85 percent recall.

Fire history: **0.045**. Weather: **0.118**. Fire danger: **0.222**. Then MODIS, terrain, and fuel wetness, which is a big step to **0.389**. Then roads, cause history, calendar and thunder: **0.498**. **[Tap the gold bar. PAUSE]** Hyperspectral: **0.623**, the largest single step at **+0.125**.

**[POINT: J, the dot]**
At the frozen threshold, recall is **85.0 percent** and precision **73.3 percent**. The curve stays flat until about 85 percent recall, then falls steeply. That knee is where I placed the operating point.

**[POINT: M, confusion matrix]**
In counts: **1,206 fires caught, 213 missed, and 439 false alarms among 349,636 quiet cell-days**, a false-alarm rate of 0.13 percent. F1 is about 0.79.

**[POINT: L]**
Without hyperspectral data, precision at the same recall is 58.2 percent, which implies about **866 false alarms**. With it, there are **439**. **[PAUSE]** **That's roughly half.** And the lower bound of the 95 percent interval, **68.5**, is clearly above 58.2.

**[POINT: M, calibration plot, briefly]**
Risk also rises consistently. In the lowest-risk tenth of predictions, 0.02 percent of cells had fires. In the highest tenth it was **4.8 percent**, a **240-fold** difference."

### 8:15–9:15 Error analysis and limitations
**[POINT: N. Calm, steady]**

"I also studied where the model fails. **[Logbook tab 23]** The missed fires were **small, with a median of 12 acres compared with 45 for caught fires**, located **higher up, at 1,850 metres versus 1,200**, and more often late in the season. False alarms clustered in the Sierra foothills and the Southern California mountains.

The limitations are these. The labels are **reports, not ignitions**, so dates can be off by a day or more. EMIT revisits are irregular. Weather grids are coarse. Static features like terrain might let the model partly memorise places. And the threshold was chosen on the same pooled out-of-fold predictions I report. That's the main reason the 2024 test is sealed.

**[Logbook tab 29]** One negative result: I piloted GOES-18 lightning data and found **5.00 versus 5.02 percent** lightning rates for fire and no-fire cells. There was no signal at this scale, so I didn't spend 1.4 terabytes downloading it. I reported that too."

### 9:15–10:00 Conclusion and future
**[Step back to centre. Hands together. Slow down]**

"To conclude: combining many data types predicts official wildfire reports far above chance, with an average precision of **0.623 versus 0.004**. Hyperspectral fuel spectra add information the other ten data types lack: **+0.125 AP and roughly half the false alarms**.

**[POINT: N, future work]** Next, I'll score the sealed 2024 season, add event-level lightning data, use denser hyperspectral revisits as new missions launch, and test other regions.

The bigger idea is that fire danger today is mostly measured from the **sky**. My results suggest we should also measure the **leaf**. Thank you."

**[Stop. Hold eye contact. Smile. Wait for questions without filling the silence.]**

---

## 5. Likely judge questions: short, scientific answers

| Question | Answer (and where to point) |
|---|---|
| **"Is +0.125 really the 'biggest'? Fuel wetness added +0.122."** | "Yes, they're close. In a cumulative ablation, a step's size depends on the order. Hyperspectral data was added **last**, after ten other types, so its +0.125 is what it adds **on top of everything else**, which is the hardest test. The Table 3 interval also excludes the no-HSI precision." **[I, then L]** |
| **"Why not leave-one-out?"** | "I considered it (logbook entry 13). Correlated data types hide each other's value when you remove them one at a time. Cumulative ablation answers my actual question: what does each type add on top of the earlier ones." |
| **"Isn't the threshold tuned on the test data?"** | "It was chosen on pooled out-of-fold predictions using a rule I wrote down in advance: highest precision with recall at least 85 percent (logbook entry 20, dated before the 2022–23 results). It's still optimistic, so I list it as a limitation, and the 2024 season is sealed with the threshold frozen." **[N]** |
| **"Why average precision, not accuracy or ROC-AUC?"** | "At 0.4 percent prevalence, predicting 'no fire' everywhere is 99.6 percent accurate. ROC looks optimistic when negatives dominate (Saito & Rehmsmeier 2015). AP has a baseline equal to the prevalence, 0.004, so 0.623 is easy to interpret." |
| **"Do the rebuilt spectra inflate results?"** | "They're used only for the 2018–19 **training** years, about 500 cell-days. Every test year uses real or co-registered spectra and the same cleaning steps. Reconstruction quality was SSIM 0.847 and SAM 0.087 rad." **[D]** |
| **"Could the model just memorise locations?"** | "Partly, maybe, through static features. That's why I report it as a limitation. The rolling-year design means it always predicts a future year, and zero incidents are shared between train and test." |
| **"Is Fig 3 cherry-picked?"** | "Controls come from the **same scene and date**, so illumination and atmosphere match, and the bands show standard-error shading. I'm explicit that it's descriptive, using satellite detections, not the main result." **[H]** |
| **"How would this be used operationally?"** | "As a ranking layer on top of existing danger ratings, to decide where to pre-position crews. It isn't ready to deploy: it still needs the 2024 test, latency checks, drift monitoring and testing in other regions." |
| **"What did you do yourself versus use?"** | Be specific: data pipeline, cell-day design, leakage checks, ablation, bootstrap and error analysis were yours. The pretrained transformer base and the public datasets came from others. |
| **"What surprised you?"** | "The lightning pilot. I expected a strong signal and got 5.00 versus 5.02 percent. It taught me to run a cheap pilot before a 1.4-terabyte download." |

---

## 6. Fix these inconsistencies before judging

Judges who read the logbook may notice these differences between your three documents:

1. **Sealed test year:** the poster and paper say **2024**. Logbook entry 30 says **"seal 2026"** and "expected 2026 size". Pick one, most likely 2024, and correct the other.
2. **Forecast window:** logbook entry 3 says **"next-day"**, but the final design is **7 days**. That's fine as a documented change, but be ready to explain it.
3. **FPA-FOD cross-check:** logbook entry 27 says **2,891** WFIGS positives with 620 (21.4%) matched. The paper says **620 of 755**. These describe different denominators, so know which one you'd quote.
4. **Threshold value:** paper text says **0.0085**, but the Fig 6a legend says **0.00785**.
5. **"Set once and never changed"** (poster Fig 2) versus **"The alert cutoff was chosen on the test-year scores"** (poster Limitations). Both are true, but have the one-sentence reconciliation from the Q&A table ready.
6. **Abstract** says the cohort is "from **2020–2024**". The evaluated cohort is **2020–2023**.
7. **Poster Intro typo:** "devloped" should be "developed".

---

## 7. Rehearsal checklist

- [ ] Say the 2-minute pitch aloud **5 times** with a timer, aiming for under 1:50.
- [ ] Practise pointing to the poster from your side without looking at it. You should know where H, I, J and K are without looking.
- [ ] Record the 6-minute version on video once and watch it with the sound off to check your body language.
- [ ] Have someone interrupt you at random during the 10-minute version, then practise returning with *"Coming back to…"*.
- [ ] Memorise these numbers: **0.404% · 1 in 247 · 351,055 · 1,419 · 0.004 → 0.623 · +0.125 · 73.3% / 85.0% · 1,206 / 439 · ~49% fewer · 68.5% lower bound**.
