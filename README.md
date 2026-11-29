# ROB RUN Roulette Analyzer

A small always-on-top bar for the roulette table in the game **ROB RUN**. It reads every spin result
straight from the game window, keeps the history, and shows a plain suggestion for the next spin
together with an honest statement of how much that suggestion can be trusted.

![The bar in English](docs/bar-en.png)
![The bar in Arabic](docs/bar-ar.png)

> **Read this first.** Roulette has a built-in house edge (2.7% on a single-zero wheel). On a fair
> wheel no tool, betting system or pattern can beat it, and this one does not claim to. What it does
> is watch for a wheel that is *not* fair, and tell you plainly when there is evidence and when there
> is none. Most of the time the answer is "Confidence: low", and that is the truthful answer.

## What it does

- **Reads the result automatically** from the game's result diamond, including while the game is
  behind other windows (after Alt+Tab). Nothing has to be typed.
- **Suggests the next spin** as five plain picks: colour, Even | Odd, 1-18 | 19-36, 1st | 2nd | 3rd
  and three numbers. The picks are worked out for the coming spin, change after every result and
  agree with each other (the three numbers always lie in the suggested dozen).
- **Says how far to trust it** in one word (confidence: low / medium / high). A pick gets an amber or
  green frame only when the statistics back it.
- **Reads your chips**: the chips you hold are read from the game's tray, so stakes are given in
  chips: one small unit per pick without evidence, half Kelly (capped at 10%) spread over the best
  numbers of a confirmed bet. With a single chip it says so instead of pretending you can spread it.
- **Checks what the game really pays**: when you stake one chip on one spot, the chips that come back
  show what that kind of bet pays. If the game pays more than the standard table, the bar says which
  bet that makes profitable even on a fair wheel.
- **Stays out of the way**: the bar hides itself whenever the game is not the active window and
  keeps recording in the background.
- **Arabic and English** interface, switchable from the bar.

![A confirmed pattern](docs/bar-confirmed.png)

## An example from a real session

Before this spin the bar suggested **Black**, Odd, 1-18, the 2nd dozen and the numbers 13, 17 and 20,
all at "Confidence: low":

![Before the spin: the bar suggests Black](docs/example-before.jpg)

The ball landed on **8**, a black number, so the colour suggestion was right. So was 1-18; Odd, the
dozen and the three numbers were not.

![After the spin: 8, black](docs/example-after.jpg)

That is exactly what "Confidence: low" means. A colour pick comes true about half the time on any
wheel, so one hit shows nothing by itself. Over the 67 spins since this way of picking was introduced,
the picks won 116 of 268 outside bets (43%, where chance gives about 45%) and 4 of 67 three-number
bets (6%, chance 8%). The bar is worth following only when a pick gets an amber or green frame.

## How the "evidence" works

About 500 candidate bets are watched, covering the ways a video-game wheel can be flawed:

- a number, a group of neighbouring wheel pockets or an outside bet that comes up too often;
- the result landing a preferred distance from the previous result, or from the one before it
  (a sloppy physics simulation, including one that alternates direction);
- numbers that avoid repeating ("shuffled bag" generators) or repeat too readily.

Each is tested with an anytime-valid test (a likelihood-ratio e-process against "this bet is not
profitable"), and they share one false-alarm budget. The guarantee holds no matter how often you look:

> on a wheel with no profitable bet, the chance that **anything is ever** shown as confirmed is at most 1%.

`python tests/simulate_engine.py` checks this by simulation. A run on the author's machine:

| Wheel | Result |
|---|---|
| Fair, 300 sessions of 6,000 spins | confirmed 0 times (guarantee: at most 1%) |
| One number at 1/20 instead of 1/37 | confirmed after about 1,850 spins |
| Red at 55% of non-zero spins | confirmed after about 3,800 spins |
| Result lands ~12 pockets after the last one (spread 6) | confirmed after about 30 spins |
| Same, spread 3 | confirmed after about 12 spins |
| Same, but the direction alternates every spin | confirmed after about 17 spins |
| "Shuffled bag" generator (every number once per 37 spins) | confirmed after about 36 spins |
| Repeats one of the last 6 results 12% of the time | confirmed after about 280 spins |

So a real number or colour bias needs thousands of spins to prove; a sloppy "physics" pattern or a
generator with memory shows up within a session.

## Requirements

- Windows 10 or 11
- Python 3.11 (other 3.x versions probably work; only 3.11 was used)
- ROB RUN running in a borderless or windowed mode, **not minimized**. Developed and tested at
  1920x1080; other sizes are scaled by window height but were not tested.

```
pip install -r requirements.txt
```

## Run

```
python app.py
```

or double-click `run.bat`. Then just play: each result appears in the bar within a second.

| Control | What it does |
|---|---|
| `▾` | statistics, strategy notes, bankroll field, add a result by hand, undo, new session |
| `⏸` | pause / resume watching |
| `English` / `عربي` | switch language |
| `✕` | close |

The bar can be dragged anywhere. If a result is shown in the game but could not be read (for
example another in-game panel covered it), the bar says so and you can add it by hand.

## Files

| File | Role |
|---|---|
| `app.py` | the bar: suggestion, history, bankroll, window behaviour |
| `monitor.py` | the watching loop |
| `reader.py` | turns the picture of the result diamond into a number |
| `background.py` | reads the game window while it is behind other windows |
| `glyphs.py`, `digits.npz` | the small digit recogniser and its trained weights |
| `engine.py` | the statistics |
| `texts.py` | every string, in Arabic and English |
| `training/train_digits.py` | retrains the digit recogniser (needs Pillow and scikit-learn) |
| `tests/simulate_engine.py` | simulation check of the statistical guarantee |

Created at run time and never committed: `history.csv` (your results), `captures/` (a small
picture of each result as it was read), `config.json`, `events.log`.

## Privacy

Everything stays on your PC. The analyzer looks only at two small pieces of the game window (the
countdown with the result diamond, and your chip tray) and makes no network connections. The only link it ever
opens is the credit line, and only when you click it.

## Limits and honesty notes

- Built against one early-access version of the game on one PC. A game update that moves or
  restyles the result diamond will break the reading until the reader is adjusted.
- The first 19 saved result captures were each checked by eye against what was recorded and all
  matched; the reader has not been tested beyond the author's own sessions.
- The standard payouts are assumed (35 to 1 on a number, 2 to 1 on dozens, 1 to 1 on even-money
  bets) until the game is seen paying something else twice. Payouts are learned only from rounds
  where exactly one of the smallest chips was staked; what happens to an even-money bet on zero is
  not detected.
- Chip counts were read from the real game only as "1" and "0" (the author held a single chip);
  other counts were tested on composited pictures. The values of the last two chip slots were read
  off small labels as 50K and 100K and may be wrong.
- The picks shown with "Confidence: low" are estimates from little data. Expect them to win about
  as often as chance. The details panel keeps a running tally of how the picks actually did.
- This is an unofficial fan tool, not affiliated with or endorsed by the makers of ROB RUN. It only
  looks at the screen; it does not read or change the game's memory or files. Check the game's
  rules before using any companion tool, and use it at your own risk.

## Retraining the digit recogniser

```
pip install Pillow scikit-learn
python training/train_digits.py
```

The trainer renders digits from the fonts installed on your PC. The author's copy also used digit
shapes cut from the game's own screen; those are the game's artwork and are not included here. The
shipped `digits.npz` was trained with them, and a model trained on fonts alone read all of them correctly.

## بالعربي

شريط صغير فوق لعبة **ROB RUN** بيقرأ نتيجة كل لفة روليت من نافذة اللعبة تلقائيًا، وبيعرض اقتراح بسيط
للفة الجاية: اللون، Even | Odd، ‏1-18 | 19-36، ‏1st | 2nd | 3rd، وثلاثة أرقام، ومعاه كلمة واحدة عن الثقة.

الروليت فيها أفضلية ثابتة للبيت (2.7%)، ومفيش أداة تقدر تكسب عجلة عادلة. الأداة دي بتراقب لو العجلة
*مش* عادلة وبتقولك بصراحة لما يكون فيه دليل ولما مايكونش. أغلب الوقت هتلاقيها بتقول "الثقة: ضعيفة"،
وده الرد الصادق.

مثال حقيقي (الصورتين فوق): قبل اللفة الشريط اقترح **أسود**، والنتيجة طلعت 8 وهو أسود، فاقتراح اللون كان
صح. بس اقتراح اللون بيصيب حوالي نص المرات بالصدفة على أي عجلة، فإصابة واحدة ماتثبتش حاجة؛ العبرة
بالإطار البرتقالي أو الأخضر حوالين الاختيار.

التشغيل: `pip install -r requirements.txt` وبعدها `python app.py`، واللغة بتتغير من زرار في الشريط.

## License

[MIT](LICENSE)

Developed by [@0xWise](https://x.com/0xWise)
