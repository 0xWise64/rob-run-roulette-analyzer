# ROB RUN Roulette Analyzer

A small always-on-top bar for the roulette table in the game **ROB RUN**. It reads every spin result
straight from the game window, keeps the history, and shows a plain suggestion for the next spin
together with an honest statement of how much that suggestion can be trusted.

![The bar in English](docs/bar-en.png)
![The bar in Arabic](docs/bar-ar.png)

> **Read this first.** Roulette has a built-in house edge (2.7% on a single-zero wheel). On a fair
> wheel no tool, betting system or pattern can beat it, and this one does not claim to. What it does
> is watch for a wheel that is *not* fair, and tell you plainly when there is evidence and when there
> is none. Most of the time the answer is "No lean: a random pick", and that is the truthful answer.

## What it does

- **Reads the result automatically** from the game's result diamond, including while the game is
  behind other windows (after Alt+Tab). Nothing has to be typed.
- **Suggests the next spin** as five plain picks: colour, Even | Odd, 1-18 | 19-36, 1st | 2nd | 3rd
  and three numbers. The picks are worked out for the coming spin, change after every result and
  agree with each other (the three numbers always lie in the suggested dozen).
- **Says how far to trust it** in a few words: *No lean: a random pick* while the results look like
  chance, then *Confidence: low / medium / high*. A pick gets an amber or green frame only when the
  statistics back it.
- **Keeps score of itself**: under the spin count the bar shows how many of its picks really won,
  next to what chance alone wins (`Picks won 24 of 56 (chance 25)`).
- **PRO mode**: one decision per spin instead of the picks - *skip*, *wait* or *bet N chips on X* -
  made the way a professional would make it: no bet without a proven edge. See [PRO mode](#pro-mode).
- **Session limits**: once the bets it watched are down 20% or up 30% of the bankroll you brought to
  the table, the stake line turns into a warning to stop. Closing and reopening the bar does not
  clear it: a session goes on until you press `New session` or the bar has been closed for half an
  hour.
- **Keeps every spin**: the recorded results carry over from one session to the next, because only
  many spins can show a pattern. `New session` restarts your own win and loss count, nothing else.
- **Reads your chips**: the chips you hold are read from the game's tray, kind by kind, so a stake
  is always one you can put down: it is counted in the smallest chip you hold and given with its
  value. One small unit per pick without evidence, half Kelly (capped at 10%) spread over the best
  numbers of a confirmed bet. When one chip is all you hold, or more than 5% of it, the bar says
  that instead of naming a stake.
- **Checks what the game really pays**: when you stake one chip on one spot, the chips that come back
  show what that kind of bet pays. If the game pays more than the standard table, the bar says which
  bet that makes profitable even on a fair wheel.
- **Stays out of the way**: the bar hides itself whenever the game is not the active window and
  keeps recording in the background.
- **Arabic and English** interface, switchable from the bar.

![A confirmed pattern](docs/bar-confirmed.png)
![The stop-loss warning](docs/bar-stop-loss.png)
![A single chip in hand](docs/bar-one-chip.png)

## An example from a real session

Before this spin an earlier version of the bar suggested **Black**, Odd, 1-18, the 2nd dozen and the
numbers 13, 17 and 20, all at "Confidence: low" (today's version says "No lean: a random pick" for
the same data):

![Before the spin: the bar suggests Black](docs/example-before.jpg)

The ball landed on **8**, a black number, so the colour suggestion was right. So was 1-18; Odd, the
dozen and the three numbers were not.

![After the spin: 8, black](docs/example-after.jpg)

That is all such a pick is worth. A colour pick comes true about half the time on any wheel, so one
hit shows nothing by itself. The author's 320 recorded spins, replayed pick by pick:

| Picks | Outside picks won | Three numbers hit |
|---|---|---|
| chance alone | 44.6% | 8.1% |
| as the bar rated numbers until this version (history wiped four times, as it was) | 536 of 1,260 (42.5%) | 18 of 315 (5.7%) |
| as it rates them now (whole history kept) | 567 of 1,276 (44.4%) | 23 of 319 (7.2%) |

Both are within what luck does around chance. The difference is that the current version knows it:
it said "No lean: a random pick" on 309 of those 319 spins. The bar is worth following only when a
pick gets an amber or green frame.

## How the picks are made

Every number gets a rating for the coming spin from three ingredients:

1. how often it has come up;
2. how far, in wheel pockets, results tend to land from the one before;
3. how long since it last came up (a generator that avoids repeats, or favours them).

An ingredient counts only once its counts scatter more than a fair wheel scatters them 9 times in
10, and even then a prior holds it back while the history is short. The dozen whose three best
numbers rate highest is suggested together with those numbers, and the other picks are whatever
most of the three numbers are. When no ingredient counts, every number rates the same, the picks are
drawn at random and the bar says so.

Earlier versions leaned on small differences in the counts ("hot" numbers). On a fair wheel those
are noise, and following them made the picks look like they meant something.
`python tests/compare_ratings.py` runs both ratings through the bar's picks on the same simulated
results (20 sessions of 400 spins per wheel; the figure is how often the three numbers hit, where
chance is 8.1%, and the last column is how often the current rating found nothing to lean on):

| Simulated wheel | Before | Now | Nothing leaning (now) |
|---|---|---|---|
| fair | 8.1% | 7.8% | 88% of spins |
| avoids the last 12 results half the time | 7.4% | 9.1% | 27% |
| shuffled bag (every number once per 37 spins) | 4.4% | 20.6% | 7% |
| repeats one of the last 6 results 12% of the time | 8.7% | 10.8% | 22% |
| number 17 comes up 1 time in 20 instead of 1 in 37 | 9.1% | 8.4% | 74% |
| seven neighbouring pockets, each 1.6 times as likely | 8.9% | 8.3% | 63% |
| lands about 12 pockets after the last result (spread 6) | 17.3% | 17.7% | 10% |
| the same, spread 10 | 10.3% | 10.5% | 32% |

Each figure comes from about 8,000 picks, so it scatters by roughly 0.3 points either way: on the
fair wheel 8.1% and 7.8% are both simply chance. The current rating gains where the results depend
on the ones before (it can see repeats being avoided or favoured, which the previous rating could
not; on the shuffled bag the previous one kept picking numbers that had already been dealt). It
gives a little back on a wheel with one favoured number or sector, because it waits longer before
it trusts the counts. That is the price of not following noise on a fair wheel. None of these
simulated wheels is ROB RUN's: on the recorded spins nothing leans (see above).

## PRO mode

The `PRO` button swaps the pick grid for a single call. A professional does not bet because a colour
"is due"; a professional bets only when there is a proven edge, and then sizes the bet from it. The
bar does the same:

| Light | Call | When |
|---|---|---|
| red | **Skip this spin** | no evidence of a bias: every bet loses the house edge on average. The line under it says how strong the strongest lead is (100 confirms a bet) |
| amber | **Wait** | a signal is being watched but is not confirmed yet (watching is free, betting is not) |
| amber | **Sit this spin out** | a confirmed pattern needs the previous result, and that one was not recorded |
| green | **Bet N chips on ...** | a bet is statistically confirmed, or the game was seen paying more than a fair wheel costs |

![PRO mode with nothing to bet on](docs/bar-pro-skip.png)
![PRO mode with a confirmed pattern](docs/bar-pro-bet.png)

- **The stake** is half the Kelly fraction of the conservative edge, capped at 10% of the chips read
  from the tray. It is never less than one chip (the smallest you hold), and the bar says so when
  that chip is more than a bankroll that small should risk.
- **Session limits**: while there is nothing to bet on, the last line warns once the bets watched
  this session are down 20% or up 30% of the bankroll brought to the table. Otherwise it names the
  least harmful way to play for fun: the smallest chip on an even-money bet, never doubling after a
  loss; with a single chip in hand it says that any bet would stake all of it. A session goes on
  until you press `New session`, or until the bar has been closed for half an hour.
- **The record**: the details panel counts how many spins the professional judged, how many bets were
  called and how those did, next to the tally of the grid's picks.

On a fair wheel PRO mode says "Skip this spin" on every spin. That is the point of it. Replayed over
the author's own 320 recorded spins it never called a bet: the strongest of the roughly 500
candidates stands at an evidence value of 0.02, where a bet needs 100. Over the same spins the
grid's picks, had each been played at one unit a spin, would have lost 39 units on the outside picks
and 43 on the numbers, which is what the house edge and ordinary luck do to any picks on a fair
wheel.

## How the "evidence" works

About 500 candidate bets are watched, covering the ways a video-game wheel can be flawed:

- a number, a group of neighbouring wheel pockets or an outside bet that comes up too often (the
  three "2 to 1" rows included: they have no box on the grid, so a confirmed one is named in the
  stake line and in PRO mode);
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
| `▾` | statistics, strategy notes, bankroll field, add a result by hand, undo, new session (your win and loss count restarts; the recorded spins are kept) |
| `⏸` | pause / resume watching |
| `English` / `عربي` | switch language |
| `PRO` | the professional's call instead of the pick grid (lit while on) |
| `✕` | close |

The bar can be dragged anywhere. If a result is shown in the game but could not be read (for
example another in-game panel covered it), the bar says so and you can add it by hand.

**Keep the history.** A pattern can only show in many spins: a strong one needs 30 to 100, a faint
one thousands. Nothing in the bar deletes recorded spins. To start the analysis from zero (after a
game update that changes the wheel, say), close the bar and move `history.csv` somewhere else.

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
| `tests/compare_ratings.py` | the current rating of the numbers against the previous one, on simulated wheels |

Created at run time and never committed: `history.csv` (your results), `captures/` (a small
picture of each result as it was read), `config.json`, `events.log`.

## Privacy

Everything stays on your PC. The analyzer looks only at two small pieces of the game window (the
countdown with the result diamond, and your chip tray) and makes no network connections. The only link it ever
opens is the credit line, and only when you click it.

## Limits and honesty notes

- Built against one early-access version of the game on one PC. A game update that moves or
  restyles the result diamond will break the reading until the reader is adjusted.
- 63 saved result captures (the first 19, and later a run of 44 in a row) were each checked by eye
  against what was recorded and all matched; the reader has not been tested beyond the author's own
  sessions.
- The standard payouts are assumed (35 to 1 on a number, 2 to 1 on dozens, 1 to 1 on even-money
  bets) until the game is seen paying something else twice. Payouts are learned only from rounds
  where exactly one of the smallest chips was staked; what happens to an even-money bet on zero is
  not detected.
- Chip counts up to 4 have been read in the real game, and every slot at least once, but the
  readings were not checked one by one against pictures; larger counts were tested only on
  composited pictures. The values of the last two chip slots were read off small labels as 50K and
  100K and may be wrong.
- The picks shown with "No lean: a random pick" are exactly that, and those with "Confidence: low"
  follow a lean that is probably chance. Expect both to win about as often as chance. The bar and
  the details panel keep a running tally of how the picks actually did.
- On the author's wheel nothing has come close to evidence in 320 spins. The strongest lead is that
  numbers not seen in the last 24 spins came up 168 times in 296 where a fair wheel expects 149.
  Among 500 candidates one this far out is ordinary, and it would take roughly 2,000 more spins
  like these to confirm it. Until then it is not a reason to bet.
- PRO mode's "bet" and "wait" calls were exercised only on simulated wheels. On the author's real
  results there has never been enough evidence, so the only call seen in the game is "skip".
  Its session limits count only the rounds the bar watched from the start of betting to the result.
- The betting countdown was seen to drop out of the bar's sight for a moment in the middle of
  betting, several times in the author's sessions. A countdown that is back within 6 seconds, with
  no spin in between, is now taken as the same betting phase. Before, the chips already on the
  table were booked as lost at that moment, before the wheel had stopped, and a win in such a round
  would have gone uncounted.
- Arabic text is drawn line by line by Tk, which was seen to draw a long line (about 200 bytes of
  UTF-8 and up) in pieces placed left to right, so its end landed before its start. Long Arabic
  lines in the details panel are therefore broken into shorter ones; the lines of the bar itself
  are kept short as written.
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
*مش* عادلة وبتقولك بصراحة لما يكون فيه دليل ولما مايكونش. أغلب الوقت هتلاقيها بتقول «بلا ترجيح: اختيار
عشوائي»، وده الرد الصادق.

مثال حقيقي (الصورتين فوق): قبل اللفة الشريط اقترح **أسود**، والنتيجة طلعت 8 وهو أسود، فاقتراح اللون كان
صح. بس اقتراح اللون بيصيب حوالي نص المرات بالصدفة على أي عجلة، فإصابة واحدة ماتثبتش حاجة؛ العبرة
بالإطار البرتقالي أو الأخضر حوالين الاختيار. وتحت عدد اللفات الشريط بيعرض سجل اقتراحاته نفسه: كسبت كام
من كام، والصدفة لوحدها كانت تكسب كام.

كل اللفات المسجلة بتفضل محفوظة من جلسة للتانية، لأن أي نمط مش بيبان غير في لفات كتير. زرار «جلسة جديدة»
بيصفّر حساب مكسبك وخسارتك بس، ولما خسارتك توصل 20% من رصيدك أو مكسبك 30% الشريط بيقولك توقف، والتحذير
بيفضل حتى لو قفلت الشريط وفتحته تاني. والرهان المقترح محسوب بأصغر شيب معاك فعلًا: لو معاك شيب واحد أو
شيبات قليلة الشريط بيقولك ده قد إيه من رصيدك بدل ما يقترح رهان ماتقدرش تحطه.

زرار `PRO` بيبدّل الشبكة بقرار واحد زي ما المحترف بيقرر: «لا تراهن هذه اللفة» طول ما مفيش دليل،
«انتظر» لما تظهر إشارة لسه ما اتأكدتش، و«راهن بكذا شيب على كذا» لما الانحياز يتأكد إحصائيًا، وحجم
الرهان محسوب من الشيبات اللي معاك. على عجلة عادلة هيقول «لا تراهن» كل لفة، وده المقصود.

![وضع المحترف](docs/bar-pro-ar.png)

التشغيل: `pip install -r requirements.txt` وبعدها `python app.py`، واللغة بتتغير من زرار في الشريط.

## License

[MIT](LICENSE)

Developed by [@0xWise](https://x.com/0xWise)
