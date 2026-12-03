"""Every string the bar shows, in Arabic and in English.

Arabic lines are drawn right-to-left. Tk draws each line on its own and knows
nothing about paragraph direction, so each Arabic line is wrapped in explicit
direction marks, and Latin or range tokens inside it ("1-18", "1st 12") are
wrapped again so they are not reordered.
"""
from __future__ import annotations

LRE, RLE, PDF, RLM = "‪", "‫", "‬", "‏"

#        key: (Arabic, English)
STR = {
    # status block
    "st.paused": ("متوقف", "Paused"),
    "st.hidden": ("اللعبة مغلقة أو مصغّرة", "Game closed/minimized"),
    "st.watching.screen": ("يراقب اللعبة", "Watching the game"),
    "st.betting.screen": ("يراقب (وقت الرهان)", "Watching (betting)"),
    "st.diamond.screen": ("ظهرت نتيجة", "Result showing"),
    "st.watching.background": ("يراقب في الخلفية", "Watching in background"),
    "st.betting.background": ("في الخلفية (وقت الرهان)", "Background (betting)"),
    "st.diamond.background": ("ظهرت نتيجة (خلفية)", "Result (background)"),
    "count": ("لفات: {n}", "Spins: {n}"),
    "count.unread": (" · لم تُقرأ: {k}", " · unread: {k}"),
    "record": ("الاقتراحات كسبت {w} من {b} (الصدفة {e})", "Picks won {w} of {b} (chance {e})"),
    "record.rate": ("الاقتراحات كسبت {w} (الصدفة {e})", "Picks won {w} (chance {e})"),
    "evidence.huge": ("أكثر من مليون", "over a million"),
    "chips": ("آخر النتائج", "Last results"),
    "lang.button": ("English", "عربي"),

    # suggestion box
    "wait.title": ("في انتظار أول نتيجة", "Waiting for the first result"),
    "wait.l1": ("العب عادي، وكل نتيجة تظهر في اللعبة", "Just play. Every result the game shows"),
    "wait.l2": ("تُسجَّل هنا تلقائيًا.", "is recorded here automatically."),
    "bad.title": ("التحليل غير موثوق حاليًا", "Analysis not reliable right now"),
    "bad.l1": ("{k} لفة لم تُقرأ نتيجتها، وهذا قد يُظهر انحيازًا وهميًا.",
               "{k} spins were not read, which can fake a bias."),
    "bad.l2": ("أضف النتائج الفائتة يدويًا أو اضبط القراءة أولًا.",
               "Add the missing results by hand, or fix the reading first."),
    # the suggestion: one plain pick per kind of bet, for the next spin
    "grid.title": ("اقتراح اللفة الجاية", "Suggestion for the next spin"),
    "conf.none": ("بلا ترجيح: اختيار عشوائي", "No lean: a random pick"),
    "conf.low": ("الثقة: ضعيفة", "Confidence: low"),
    "conf.mid": ("الثقة: متوسطة", "Confidence: medium"),
    "conf.high": ("الثقة: عالية", "Confidence: high"),
    "cap.color": ("اللون", "Color"),
    "cap.numbers": ("أرقام", "Numbers"),
    "pick.red": ("أحمر", "Red"),
    "pick.black": ("أسود", "Black"),
    "of.expected": ("{w} من {t} (المتوقع {e})", "{w} of {t} (expected {e})"),

    # stake line (Smart Bankroll and Bet Choices)
    "stake.min": ("الرهان: أصغر شيب لكل اختيار. رصيدك يُقرأ من اللعبة تلقائيًا.",
                  "Stake: the smallest chip per pick. Your bankroll is read from the game."),
    # A chip is the smallest one the player holds; its value is always given with it.
    "stake.onechip": ("معك شيب واحد ({amount}): أي رهان يضع كل رصيدك. اللون أعلى فرصة (48.6%).",
                      "You hold one chip ({amount}): any bet stakes it all. Colour has the best chance (48.6%)."),
    "stake.few": ("أصغر شيب معك ({amount}) يساوي {p} من رصيدك: اختيار واحد فقط في اللفة.",
                  "Your smallest chip ({amount}) is {p} of what you hold: one pick a spin at most."),
    "stake.unit": ("الرهان لكل اختيار: {n} شيب ({amount})",
                   "Stake per pick: {n} chip(s) ({amount})"),
    "stake.conf.numbers": ("الإطار الأخضر: {n} شيب ({amount}) على كل رقم من: {numbers}",
                           "Green pick: {n} chip(s) ({amount}) on each of: {numbers}"),
    "stake.conf.many": ("الإطار الأخضر: {n} شيب ({amount}) على كل رقم من {m} رقمًا (القائمة في التفاصيل)",
                        "Green pick: {n} chip(s) ({amount}) on each of {m} numbers (list in details)"),
    "stake.conf.outside": ("الإطار الأخضر: {n} شيب ({amount}) على {pick}",
                           "Green pick: {n} chip(s) ({amount}) on {pick}"),
    "stake.row": ("راهن: {n} شيب ({amount}) على {pick}", "Bet: {n} chip(s) ({amount}) on {pick}"),
    "stake.conf.onechip": ("معك شيب واحد: ضعه على الاختيار الأخضر ({pick}).",
                           "You hold one chip: put it on the green pick ({pick})."),
    "stake.conf.nobank": ("الإطار الأخضر: راهن بحوالي {share}% من رصيدك",
                          "Green pick: stake about {share}% of your bankroll"),

    # the game's own payouts make a bet profitable
    "rule.title": ("ميزة من قواعد الدفع في اللعبة", "An edge from the game's own payouts"),
    "rule.line": ("اللعبة تدفع {r}× على {kind}: ربح متوقع {ev} حتى مع عجلة عادلة.",
                  "The game pays {r}x on {kind}: expected gain {ev} even on a fair wheel."),
    "kind.straight": ("الرقم", "a number"),
    "kind.dozen": ("الدستة", "a dozen"),
    "kind.even": ("رهانات 1 إلى 1", "even-money bets"),

    # PRO mode: the one decision a professional would make for the coming spin
    "pro.title": ("قرار المحترف", "The professional's call"),
    "pro.tag.none": ("الدليل: لا يوجد", "Evidence: none"),
    "pro.tag.watch": ("الدليل: غير مؤكد", "Evidence: not confirmed"),
    "pro.tag.sure": ("الدليل: مؤكد", "Evidence: confirmed"),
    "pro.tag.rule": ("ميزة من قواعد الدفع", "Edge from the payouts"),
    "pro.skip": ("لا تراهن هذه اللفة", "Skip this spin"),
    "pro.skip.1": ("لا دليل على انحياز حتى الآن (اللفات: {n}).", "No evidence of a bias so far (spins: {n})."),
    "pro.skip.2": ("قوة أقوى إشارة: {e} (التأكيد يحتاج 100). أي رهان الآن يخسر {edge} في المتوسط.",
                   "Strongest lead: {e} (confirming needs 100). Any bet now loses {edge} on average."),
    "pro.wait": ("انتظر: إشارة لم تتأكد بعد", "Wait: a signal, not confirmed yet"),
    "pro.wait.1": ("{what} كسب {count}: تحت المراقبة.", "{what} won {count}: being watched."),
    "pro.wait.2": ("لا رهان قبل التأكيد؛ قد تكون مجرد صدفة.",
                   "No bet before it is confirmed; it may still be chance."),
    "pro.hold": ("انتظر هذه اللفة", "Sit this spin out"),
    "pro.hold.1": ("يوجد نمط مؤكد يعتمد على النتيجة السابقة، وهي لم تُسجَّل.",
                   "A confirmed pattern needs the previous result, and that was not recorded."),
    "pro.hold.2": ("يعود قرار الرهان بعد تسجيل النتيجة القادمة.",
                   "The betting call returns once the next result is recorded."),
    "pro.pattern": ("نمط في الأرقام", "A numbers pattern"),
    "pro.number": ("الرقم {n}", "number {n}"),
    "pro.bet.chips": ("راهن: {n} شيب على {pick}", "Bet: {n} chip(s) on {pick}"),
    "pro.bet.onechip": ("راهن: شيبك الوحيد على {pick}", "Bet: your one chip on {pick}"),
    "pro.bet.share": ("راهن: حوالي {share}% من رصيدك على {pick}", "Bet: about {share}% of your bankroll on {pick}"),
    "pro.bet.each": ("راهن: {n} شيب على كل رقم من القائمة ({m})", "Bet: {n} chip(s) on each listed number ({m})"),
    "pro.bet.share.each": ("راهن: حوالي {share}% من رصيدك على أرقام القائمة ({m})",
                           "Bet: about {share}% of your bankroll over the listed numbers ({m})"),
    "pro.bet.1": ("{what} كسب {count}. الربح المتوقع {ev} على الأقل.",
                  "{what} won {count}. Expected gain: at least {ev}."),
    "pro.bet.1.est": ("{what} كسب {count}. الربح المتوقع حوالي {ev}.",
                      "{what} won {count}. Expected gain: about {ev}."),
    "pro.size": ("حجم الرهان: {share}% من الرصيد (نصف كيلي، بحد أقصى 10%).",
                 "Stake size: {share}% of the bankroll (half Kelly, capped at 10%)."),
    "pro.numbers": ("الأرقام: {numbers}", "Numbers: {numbers}"),
    "pro.numbers.details": ("قائمة الأرقام في التفاصيل (سطر أرقام الرهان).",
                            "The numbers are listed in the details (bet numbers line)."),
    "pro.bank": ("الرصيد: {amount} · إجمالي الرهان: {staked} شيب ({total}).",
                 "Bankroll: {amount} · total stake: {staked} chip(s) ({total})."),
    "pro.nobank": ("الرصيد يُقرأ من اللعبة وقت الرهان، أو اكتبه في التفاصيل.",
                   "Your bankroll is read from the game during betting, or type it in the details."),
    "pro.over": ("تنبيه: أصغر رهان ممكن ({total}) أكبر من الحجم الآمن لرصيد {amount}.",
                 "Caution: your smallest possible bet ({total}) is too big for a bankroll of {amount}."),
    "pro.allin": ("تنبيه: هذا كل رصيدك، وخسارته واردة حتى مع أفضلية مؤكدة.",
                  "Caution: this is your whole bankroll, and it can be lost even with a confirmed edge."),
    "pro.broke": ("لا يوجد شيب معك الآن.", "You hold no chips right now."),
    "pro.stop.loss": ("خسرت {x} ({p}) في هذه الجلسة: توقف الآن ولا تطارد الخسارة.",
                      "Down {x} ({p}) this session: stop now and do not chase the loss."),
    "pro.stop.win": ("ربحت {x} ({p}) في هذه الجلسة: احتفظ بالربح وتوقف.",
                     "Up {x} ({p}) this session: keep the win and stop."),
    "pro.fun": ("للتسلية فقط: أصغر شيب على {pick}، ولا تضاعف بعد الخسارة.",
                "For fun only: the smallest chip on {pick}, and never double after a loss."),
    "pro.fun.one": ("معك شيب واحد ({amount}): أي رهان للتسلية يضع كل رصيدك.",
                    "You hold one chip ({amount}): a bet for fun would stake all you have."),

    # notices
    "note.unreadable.1": ("ظهرت نتيجة ولم أستطع قراءتها.", "A result showed but could not be read."),
    "note.unreadable.2": ("أضفها يدويًا من قائمة التفاصيل.", "Add it by hand from the details menu."),
    "note.missed.1": ("مرّت لفة بدون قراءة نتيجتها.", "A spin went by without its result being read."),
    "note.missed.2": ("يمكنك إضافتها يدويًا من قائمة التفاصيل.", "You can add it by hand from the details menu."),
    "note.error.1": ("خطأ في القراءة:", "Read error:"),
    "note.session.1": ("جلسة جديدة: حساب مكسبك وخسارتك يبدأ من الآن.",
                       "New session: your wins and losses count from now."),
    "note.session.2": ("التحليل يحتفظ بكل اللفات المسجلة: كثرتها هي ما يكشف أي نمط.",
                       "The analysis keeps every recorded spin: only many spins can reveal a pattern."),

    # details: statistics
    "stats.colors": ("أحمر {r} · أسود {b} · صفر {z}   (المتوقع 48.6% · 48.6% · 2.7%)",
                     "Red {r} · Black {b} · Zero {z}   (expected 48.6% · 48.6% · 2.7%)"),
    "stats.even": ("{odd} {o} · {even} {e}   |   {low} {lo} · {high} {hi}   (المتوقع 48.6%)",
                   "{odd} {o} · {even} {e}   |   {low} {lo} · {high} {hi}   (expected 48.6%)"),
    "stats.dozens": ("{d1} {a} · {d2} {b} · {d3} {c}   |   صفوف {two}: سفلي {x} · أوسط {y} · علوي {z}   (المتوقع 32.4%)",
                     "{d1} {a} · {d2} {b} · {d3} {c}   |   {two} rows: bottom {x} · middle {y} · top {z}   (expected 32.4%)"),
    "stats.hot": ("الأكثر ظهورًا (عدد المرات): {items}", "Most frequent (count): {items}"),
    "stats.cold": ("الأقل ظهورًا (عدد المرات): {items}", "Least frequent (count): {items}"),
    "stats.why": ("سبب اقتراح الأرقام: {reason}.", "Why these numbers: {reason}."),
    "stats.paper": ("لو لُعب كل اختيار بوحدة كل لفة: الخارجية كسبت {ow} من {ob} ({onet}) · الأرقام {nw} من {nb} ({nnet})",
                    "Had every pick been played at 1 unit a spin: outside won {ow} of {ob} ({onet}) · numbers {nw} of {nb} ({nnet})"),
    "stats.how": ("الأرقام الثلاثة هي الأعلى تقديرًا للفة القادمة، والتقدير له ثلاثة مكوّنات: تكرار كل رقم، المسافة المعتادة بين النتائج، ومدة غياب الرقم.\n"
                  "باقي الخانات هي ما يجمع هذه الأرقام: كلها في الدستة المقترحة، وأغلبها بنفس اللون والنوع.",
                  "The numbers shown rate highest on three ingredients: how often each came up, the usual distance between results, and how long since each was last seen.\n"
                  "The other boxes are what those numbers share: all are in the suggested dozen, most have that colour and parity."),
    "stats.lean": ("وزن كل مكوّن الآن (صفر = النتائج لا تختلف عن الصدفة): التكرار {f} · المسافة {d} · مدة الغياب {g}",
                   "Weight of each ingredient now (zero = the results look like chance): frequency {f} · distance {d} · time since last seen {g}"),
    "stats.lean.none": ("لا شيء يرجّح أي رقم الآن، فالاقتراح المعروض اختيار عشوائي.",
                        "Nothing favours any number right now, so the suggestion shown is a random pick."),
    "stats.lead": ("أقوى مرشح حتى الآن: {reason}. قوة الدليل {e}، والتأكيد يحتاج 100.",
                   "Strongest lead so far: {reason}. Evidence {e}; confirming needs 100."),
    "why.outside": ("{bet} كسب {count}", "{bet} won {count}"),
    "stats.conf": ("«بلا ترجيح» معناها أن النتائج لا تختلف عن الصدفة. «الثقة: ضعيفة» معناها ميل بسيط في النتائج، وغالبًا صدفة.\n"
                   "الإطار الأخضر حول اختيار معناه انحياز مؤكد إحصائيًا، وهو الوحيد الذي يستحق الرهان.",
                   "\"No lean\" means the results look like chance. \"Confidence: low\" means a slight lean in the results, probably chance.\n"
                   "A green frame around a pick marks a statistically confirmed bias: the only thing worth a bet."),
    "stats.betlist": ("أرقام الرهان: {numbers}", "Bet numbers: {numbers}"),
    "stats.pro": ("قرارات المحترف (اللفات: {n}): راهن {b} مرة وكسب {w} ({net}).",
                  "The professional's calls (spins: {n}): bet {b} times, won {w} ({net})."),
    "stats.pro.none": ("قرارات المحترف (اللفات: {n}): لم يراهن ولا مرة، لعدم وجود دليل كافٍ.",
                       "The professional's calls (spins: {n}): no bet at all, for lack of evidence."),
    "stats.bank": ("رصيدك المقروء من اللعبة: {amount} ({chips} شيب)", "Bankroll read from the game: {amount} ({chips} chip(s))"),
    "stats.session": ("في هذه الجلسة: راهنت بـ {staked} وعاد إليك {returned} ({net})",
                      "This session: staked {staked}, got back {returned} ({net})"),
    "stats.pay": ("عوائد اللعبة لكل شيب: رقم {s} · دستة {d} · 1 إلى 1: {e}",
                  "What the game returns per chip: number {s} · dozen {d} · even money {e}"),
    "pay.seen": ("{r}× (شوهد {n})", "{r}x (seen {n} times)"),
    "pay.assumed": ("{r}× (قياسي)", "{r}x (standard)"),
    "stats.progress": ("البيانات: {n} لفة. نمط مسافة قوي يتأكد خلال 30 إلى 100 لفة؛ انحياز رقم أو لون يحتاج آلاف اللفات.",
                       "Data: {n} spins. A strong distance pattern is confirmed within 30-100 spins; a number or colour bias needs thousands."),
    "net.up": ("ربح {x}", "up {x}"),
    "net.down": ("خسارة {x}", "down {x}"),
    "paper.up": ("ربح {x} وحدة", "up {x} units"),
    "paper.down": ("خسارة {x} وحدة", "down {x} units"),
    "paper.flat": ("بلا ربح أو خسارة", "even"),
    "stats.note": ("هذه أرقام وصفية فقط. على عجلة عادلة لا تتنبأ بالنتيجة القادمة.",
                   "These figures only describe the past. On a fair wheel they do not predict the next result."),
    "stats.empty": ("لا توجد نتائج مسجلة بعد.", "No results recorded yet."),

    # details: reasons behind a numbers suggestion
    "why.number": ("الرقم {n} ظهر {count}", "number {n} came up {count}"),
    "why.sector": ("القطاع حول {n} على العجلة ظهر {count}", "the wheel sector around {n} came up {count}"),
    "why.same": ("النتيجة في نفس خانة السابقة: {count}", "the result repeated the previous pocket: {count}"),
    "why.around": ("النتيجة حول خانة السابقة: {count}", "the result landed around the previous pocket: {count}"),
    "why.offset": ("النتيجة على بُعد {pockets} من السابقة: {count}",
                   "the result landed {pockets} after the previous one: {count}"),
    "why.offset.near": ("النتيجة على بُعد حوالي {pockets} من السابقة: {count}",
                        "the result landed about {pockets} after the previous one: {count}"),
    "why.arc": ("قوس من {k} رقمًا على العجلة حول {n} ظهر {count}",
                "a wheel arc of {k} numbers around {n} came up {count}"),
    "why.offset.arc": ("النتيجة ضمن قوس من {k} خانة حول مسافة {d} من السابقة: {count}",
                       "the result landed in an arc of {k} pockets around {d} after the previous one: {count}"),
    "why.offset2.arc": ("النتيجة ضمن قوس من {k} خانة حول مسافة {d} من النتيجة قبل السابقة: {count}",
                        "the result landed in an arc of {k} pockets around {d} after the result before last: {count}"),
    "why.fresh": ("أرقام لم تظهر في آخر {w} لفة ظهرت {count}",
                  "numbers not seen in the last {w} spins came up {count}"),
    "why.seen": ("أرقام ظهرت في آخر {w} لفة تكررت {count}",
                 "numbers seen in the last {w} spins came up again {count}"),

    # details: strategy
    "strat.wheel.head": ("العجلة والقواعد (Pick the Right Wheel and Rules)", "Pick the Right Wheel and Rules"),
    "strat.wheel.1": ("عجلة اللعبة أوروبية بصفر واحد، وهي النوع الأفضل: نسبة البيت 2.7% (الأمريكية بصفرين 5.3%).",
                      "This game's wheel is European (single zero), the better kind: house edge 2.7% (American double zero: 5.3%)."),
    "strat.wheel.2": ("راقب رهان أحمر/أسود عند الصفر: لو رجع نصفه (La Partage) فتكلفة الرهانات 1 إلى 1 تنزل إلى 1.35%.",
                      "Watch a red/black bet when zero hits: if half comes back (La Partage), even-money bets cost only 1.35%."),
    "strat.bank.head": ("الرصيد واختيار الرهان (Smart Bankroll and Bet Choices)", "Smart Bankroll and Bet Choices"),
    "strat.bank.1": ("الرهان الخارجي يكسب حوالي نصف المرات فيتذبذب الرصيد ببطء. الأرقام تدفع 35 إلى 1 لكن بتذبذب عالٍ.",
                     "Outside bets win about half the time, so the bankroll swings slowly. Numbers pay 35 to 1 but swing hard."),
    "strat.bank.2": ("الوحدة = 1% من الرصيد = {unit}. توقف عند خسارة {loss} (20%) أو ربح {gain} (30%). لا تضاعف بعد الخسارة.",
                     "Unit = 1% of bankroll = {unit}. Stop at a loss of {loss} (20%) or a win of {gain} (30%). Never double after a loss."),
    "strat.bank.2.nobank": ("اكتب رصيدك لحساب الوحدة وحدود الجلسة: الوحدة 1% منه، وتوقف عند خسارة 20% أو ربح 30%.",
                            "Enter your bankroll for a unit size and session limits: unit = 1% of it; stop at a 20% loss or a 30% win."),
    "strat.same": ("كل الرهانات لها نفس الخسارة المتوقعة (2.7%) ما لم يثبت انحياز؛ هذه القواعد تحدّ الخسارة ولا تصنع ربحًا.",
                   "Every bet has the same expected loss (2.7%) unless a bias is proven; these rules limit losses, they do not create profit."),
    "bank.label": ("رصيدك الحالي:", "Your bankroll:"),

    # details: controls
    "pad.label": ("إضافة نتيجة يدويًا:", "Add a result by hand:"),
    "btn.undo": ("تراجع عن آخر نتيجة", "Undo last result"),
    "btn.new": ("جلسة جديدة (التحليل محفوظ)", "New session (analysis kept)"),
}

# Tk was seen to draw a long line (about 200 bytes of UTF-8 and up) in pieces
# placed left to right, so the end of a long right-to-left sentence landed
# before its start. Arabic lines are kept under this many bytes, direction
# marks included.
MAX_RUN = 180


def _split(line: str, limit: int = MAX_RUN - 6) -> list[str]:
    """Break a line at spaces so that no piece is longer than limit bytes of UTF-8.

    The pieces come out about equally long (no last word left on its own).
    A space inside an embedded token (LRE ... PDF, e.g. "1st 12") is never a
    break point: the token must stay on one line with its marks.
    """
    size = len(line.encode("utf-8"))
    if size <= limit:
        return [line]
    pieces = -(-size // limit)
    target = size / pieces                      # the length each piece would have if all were equal
    depth = offset = 0
    cut = None                                  # (how far from ideal, index of the space)
    for i, ch in enumerate(line):
        if ch in (LRE, RLE):
            depth += 1
        elif ch == PDF:
            depth -= 1
        elif ch == " " and depth == 0 and 0 < offset <= limit and size - offset - 1 <= limit * (pieces - 1):
            # the end of a sentence or of a list item is a better place than the middle of a phrase
            cost = abs(offset - target) - (target / 3 if line[i - 1] in ".،؛·" else 0)
            if cut is None or cost <= cut[0]:
                cut = (cost, i)
        offset += len(ch.encode("utf-8"))
        if offset > limit and cut is not None:
            break
    if cut is None:
        return [line]
    return [line[:cut[1]]] + _split(line[cut[1] + 1:], limit)


_SIMPLE = {"odd": "Odd", "even": "Even", "low": "1-18", "high": "19-36",
           "dozen1": "1st 12", "dozen2": "2nd 12", "dozen3": "3rd 12"}
_COLORS = {"red": ("أحمر", "Red"), "black": ("أسود", "Black")}
_ROWS = {"col1": ("السفلي", "bottom"), "col2": ("الأوسط", "middle"), "col3": ("العلوي", "top")}


class Lang:
    def __init__(self, code: str) -> None:
        self.code = "en" if code == "en" else "ar"
        self.rtl = self.code == "ar"
        self._i = 0 if self.rtl else 1
        self.anchor = "e" if self.rtl else "w"
        self.far_anchor = "w" if self.rtl else "e"
        self.justify = "right" if self.rtl else "left"
        self.near = "right" if self.rtl else "left"     # the side a line starts from
        self.far = "left" if self.rtl else "right"

    def __call__(self, key: str, **kw) -> str:
        text = STR[key][self._i]
        return text.format(**kw) if kw else text

    def para(self, text: str, wrap: bool = False) -> str:
        """Text ready for a Tk widget (direction marks on every Arabic line).

        wrap: also break long Arabic lines at a space (see MAX_RUN). Use it
        for free-flowing text; a line drawn at a fixed place must be short
        enough as written.
        """
        if not self.rtl:
            return text
        lines = []
        for line in text.split("\n"):
            lines += _split(line) if wrap else [line]
        return "\n".join(RLE + line + PDF if line else line for line in lines)

    def tok(self, s) -> str:
        """A Latin or numeric token that must stay in one piece inside Arabic text.

        The trailing right-to-left mark stops the numbers that follow (a count,
        a percentage) from being pulled into the token's left-to-right run.
        """
        return LRE + str(s) + PDF + RLM if self.rtl else str(s)

    def numbers(self, nums) -> str:
        return (" ، " if self.rtl else ", ").join(str(n) for n in nums)

    def bet(self, hyp) -> str:
        """Display name of an outside bet, using the labels printed on the game's table."""
        key = hyp.key
        if key in _COLORS:
            return _COLORS[key][self._i]
        if key in _SIMPLE:
            return self.tok(_SIMPLE[key])
        row = _ROWS[key][self._i]        # one of the three "2 to 1" rows of the table
        return f"الصف {row}" if self.rtl else f"{row} row"

    def why(self, hyp, count: str) -> str:
        """One clause saying what a numbers suggestion is based on."""
        if hyp.family == "number":
            return self("why.number", n=hyp.anchor, count=count)
        if hyp.family == "sector":
            return self("why.sector", n=hyp.anchor, count=count)
        if hyp.family == "arc":                    # anchor is a wheel position
            from engine import WHEEL
            return self("why.arc", k=hyp.k, n=WHEEL[hyp.anchor], count=count)
        if hyp.family in ("offset_arc", "offset2_arc"):
            key = "why.offset.arc" if hyp.family == "offset_arc" else "why.offset2.arc"
            return self(key, k=hyp.k, d=hyp.anchor, count=count)
        if hyp.family == "recency":
            return self("why.fresh" if hyp.key.startswith("fresh") else "why.seen", w=hyp.anchor, count=count)
        near = hyp.family == "offset_sector"
        d = hyp.anchor
        if d == 0:
            return self("why.around" if near else "why.same", count=count)
        if self.rtl:
            pockets = ("خانة واحدة" if d == 1 else "خانتين" if d == 2 else
                       f"{d} خانات" if d <= 10 else f"{d} خانة")
        else:
            pockets = "1 pocket" if d == 1 else f"{d} pockets"
        return self("why.offset.near" if near else "why.offset", pockets=pockets, count=count)
