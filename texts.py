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
    "conf.low": ("الثقة: ضعيفة", "Confidence: low"),
    "conf.mid": ("الثقة: متوسطة", "Confidence: medium"),
    "conf.high": ("الثقة: عالية", "Confidence: high"),
    "cap.color": ("اللون", "Color"),
    "cap.numbers": ("أرقام", "Numbers"),
    "pick.red": ("أحمر", "Red"),
    "pick.black": ("أسود", "Black"),
    "of.expected": ("{w} من {t} (المتوقع {e})", "{w} of {t} (expected {e})"),

    # stake line (Smart Bankroll and Bet Choices)
    "stake.min": ("الرهان: أقل مبلغ ممكن لكل اختيار. اكتب رصيدك من ▾",
                  "Stake: the table minimum per pick. Set your bankroll in ▾"),
    "stake.unit": ("الرهان لكل اختيار: {unit} (1% من رصيدك)",
                   "Stake per pick: {unit} (1% of bankroll)"),
    "stake.conf": ("الرهان على الاختيار الأخضر: {amount} ({share}% من رصيدك)",
                   "Stake on the green pick: {amount} ({share}% of bankroll)"),
    "stake.conf.nobank": ("الرهان على الاختيار الأخضر: حوالي {share}% من رصيدك",
                          "Stake on the green pick: about {share}% of your bankroll"),
    "stake.conf.small": ("الاختيار الأخضر مؤكد، لكن ابدأ بمبلغ صغير.",
                         "The green pick is confirmed, but start small."),

    # notices
    "note.unreadable.1": ("ظهرت نتيجة ولم أستطع قراءتها.", "A result showed but could not be read."),
    "note.unreadable.2": ("أضفها يدويًا من القائمة ▾", "Add it by hand from the ▾ menu."),
    "note.missed.1": ("مرّت لفة بدون قراءة نتيجتها.", "A spin went by without its result being read."),
    "note.missed.2": ("يمكنك إضافتها يدويًا من القائمة ▾", "You can add it by hand from the ▾ menu."),
    "note.error.1": ("خطأ في القراءة:", "Read error:"),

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
    "stats.how": ("الأرقام الثلاثة هي الأعلى تقديرًا للفة القادمة (من تكرار كل رقم ومن المسافة المعتادة بين النتائج).\n"
                  "باقي الخانات هي ما يجمع هذه الأرقام: كلها في الدستة المقترحة، وأغلبها بنفس اللون والنوع.",
                  "The three numbers are rated most likely next (by how often each came up and the usual distance between results).\n"
                  "The other boxes are what those numbers share: all are in the suggested dozen, most have that colour and parity."),
    "stats.conf": ("«الثقة: ضعيفة» معناها أن الاقتراح مجرد تقدير من نتائج قليلة، وغالبًا صدفة.\n"
                   "الإطار الأخضر حول اختيار معناه انحياز مؤكد إحصائيًا.",
                   "\"Confidence: low\" means the suggestion is only an estimate from few results, probably chance.\n"
                   "A green frame around a pick marks a statistically confirmed bias."),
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
    "btn.new": ("جلسة جديدة (عجلة أخرى)", "New session (another wheel)"),
    "new.title": ("جلسة جديدة", "New session"),
    "new.body": ("سيبدأ التحليل من الصفر. النتائج الحالية تُحفظ في ملف أرشيف ولا تُحذف.\n\nهل تريد المتابعة؟",
                 "The analysis will start from zero. Current results are kept in an archive file, not deleted.\n\nContinue?"),
}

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

    def para(self, text: str) -> str:
        """Text ready for a Tk widget (direction marks on every Arabic line)."""
        if not self.rtl:
            return text
        return "\n".join(RLE + line + PDF if line else line for line in text.split("\n"))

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
