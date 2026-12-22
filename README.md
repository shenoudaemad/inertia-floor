# inertia-floor · قاع التردد

<div dir="rtl">

**لما مولد كبير يفصل من الشبكة، التردد بينزل لحد فين قبل ما أول احتياطي يوصل؟ الأداة دي بتحسب القاع، وسرعة الهبوط، والوقت اللي القاع بيوصله، وإيه أرخص حاجة تمنع النزول تحت الحد.**

جرّبها في ٣٠ ثانية: <https://shenoudaemad.github.io/inertia-floor/>

## الصور · Screenshots

صور من تشغيل الصفحة نفسها، والرسم البياني محسوب بـ`simulate()` من أرقام المشروع.

**١. الصفحة (عربي): القاع ٤٩٫١٠ هرتز بعد فقد ١٫٥ جيجاوات على شبكة ٣٠ جيجاوات، وقت القاع ٢٢٫٨ ثانية.**

![inertia-floor running, default grid, Arabic UI](assets/inertia-floor-live-ar.png)

**٢. نفس الصفحة لتحت: جدول «إيه اللي كان ينقذها؟» ومنحنى القاع مع تغيير ثابت القصور.**

![inertia-floor results table and inertia curve, Arabic UI](assets/inertia-floor-results-ar.png)

**٣. الرسم البياني: التردد بعد فقد ١٫٥ جيجاوات على تلات شبكات.**

![inertia-floor chart: frequency after a 1.5 GW loss on three grids](assets/inertia-floor-chart.png)

## المشكلة

فقد مولد كبير بيفصل حمولة قدها كذا جيجاوات فجأة. التردد بينزل بمعدل بيتحدد بالقصور الذاتي (الطاقة المخزنة في الأجزاء الدوّارة)، وبيفضل ينزل لحد ما الحاكمات والاحتياطي يلحقوا يرفعوا الإنتاج. القاع اللي التردد بيوصله هو اللي بيقرر: هل الشبكة تعدّي، ولا الحماية تفصل أحمال. ومع زيارة الرياح والشمس وقلّة المولدات المتزامنة، القصور الذاتي بينزل، فالقاع بقى أعمق.

## جرّبها

في المتصفح: افتح اللينك فوق، أو حمّل الريبو وافتح `index.html` على طول. مفيش أي مكتبات ولا سيرفر ولا مفتاح.

من الطرفية (نفس الموديل، بايثون):

```bash
git clone https://github.com/shenoudaemad/inertia-floor
cd inertia-floor
python3 model.py
python3 verify.py
```

`model.py` بيطبع القاع والسرعة والاحتياطي المطلوب لسيناريو افتراضي، وبيقبل متغيرات:

```bash
python3 model.py --demand 30000 --H 4 --loss 1500 --reserve 700 --ffr 900
```

`verify.py` بيقارن التكامل العددي بحلول تحليلية مقفولة. لازم كل الفحوصات تعدّي.

## الموديل

نظام كامل على قضيب واحد (single bus)، لكل وحدة على أساس الطلب:

```
2H dx/dt = pm + pffr − D·x − dp
dpm/dt   = (clamp(−x(t−τ)/R, 0, reserve) − pm) / T_gov
dpffr/dt = (ffr(t) − pffr) / T_ffr
```

- `x` = الانحراف النسبي للتردد، `H` = ثابت القصور الذاتي بالثواني، `dp` = الفقد بالنسبة للطلب.
- `R` = انحراف الحاكم (٥٪ يعني ٥٪ تردد مقابل ١٠٠٪ قدرة)، `τ` = تأخير بدء الاستجابة، `T_gov` = ثابت زمني من الرتبة الأولى، و`reserve` = أقصى احتياطي متاح فعلاً.
- `D` = تخميد الأحمال، خطي.
- `pffr` = استجابة سريعة (بطاريات) بتأخير قصير وزمن صعود قصير.
- التكامل RK4 بخطوة ٥ مللي ثانية. سرعة الهبوط الابتدائية = `f0·dp/(2H)` بالهرتز لكل ثانية.

الحدود المرسومة على الشارت (٤٩.٥ و٤٨.٨ هرتز) من تقرير NESO عن حادثة ٩ أغسطس ٢٠١٩ في بريطانيا: ٤٩.٥ هرتز هو الحد الأدنى بعد فقد مفرد، و٤٨.٨ هرتز هو مستوى فصل الأحمال الأوتوماتيكي (LFDD).

## أمثلة محسوبة

| السيناريو | القاع | وقت القاع | سرعة الهبوط | للوصول لـ ٤٩.٥ |
|---|---|---|---|---|
| افتراضي: ٣٠ جيجاوات، H=8، فقد ١٥٠٠، احتياطي ١٥٠٠ | ٤٩.١٠ هرتز | ٢٢.٨ ث | ‎−0.156 هرتز/ث | قصور ١٥.٥ ث أو ٣٨١ ميجاوات استجابة سريعة |
| نفس الشبكة بقصور ٤ ث | ٤٨.٢٨ هرتز | ٢٠.٠ ث | ‎−0.312 هرتز/ث | ٨٦٣ ميجاوات استجابة سريعة |
| شبكة ٥٠ جيجاوات، H=14، فقد ١٨٠٠ | ٤٩.٧٠ هرتز | ١٩.٧ ث | ‎−0.064 هرتز/ث | متحقق أصلاً |
| بريطانيا ٩ أغسطس ٢٠١٩: فقد ١٤٨١ واحتياطي ١٤٨١ | ٤٩.١١ هرتز | ٢٢.٨ ث | ‎−0.154 هرتز/ث | — |

السيناريو الأخير لافت: التقرير الرسمي بيقول إن التردد اتوقف عند ٤٩.١ هرتز بعد حوالي ٢٥ ثانية. ده تشابه في الشكل مش معايرة: قيمة H=8 ث اختيرت باليد، والحادثة الحقيقية كان فيها فصل أحمال وحماية اشتغلت. مفيش هنا أي محاولة لإعادة إنتاج المنحنى الحقيقي.

## الحدود الصادقة

- **قضيب واحد.** الشبكة كلها تردد واحد. مفيش شبكة نقل، ولا تذبذب بين المناطق، ولا انهيار جهد.
- **الاحتياطي بلوك واحد.** قيمة قصوى واحدة وتأخير واحد وثابت زمني واحد. الحاكمات الحقيقية بتختلف في سرعتها وبتشبع بطرق مختلفة.
- **تخميد خطي.** الأحمال الحقيقية مش خطية وبتفصل عند حدود معينة.
- **مفيش حماية جوه الموديل.** لو الاحتياطي أقل من الفقد، التردد بيفضل ينزل للأبد، وده بالظبط اللي فصل الأحمال بيمنعه في الواقع. الأرقام بعد ما التردد ينزل تحت حد الفصل مش حقيقية.
- **مش أداة تشغيل.** النتيجة بتوضح الحساسية والاتجاه، مش قرار إرسال.
- **مفيش بيانات حقيقية للشبكة المصرية.** كل الأرقام الافتراضية افتراضات معلنة، مش قياسات.

## الملفات

| الملف | إيه فيه |
|---|---|
| `index.html` | الواجهة: متغيرات، نتايج، شارتين، عربي وإنجليزي |
| `model.js` | الموديل نفسه، شغال في المتصفح وفي node |
| `model.py` | نفس الموديل بايثون + سطر أوامر |
| `verify.py` | فحوصات ضد الحلول التحليلية |

## الرخصة

MIT.

</div>

---

# inertia-floor (English)

**When a large generator trips, how far does the frequency fall before the first reserve arrives?**

Live: <https://shenoudaemad.github.io/inertia-floor/>

The tool computes the frequency floor, the initial rate of change, the time the floor is reached, and how much inertia, reserve or fast frequency response it would take to hold a chosen floor.

## Try it

Open the live link, or clone and open `index.html` directly. No build, no server, no key, no libraries.

```bash
git clone https://github.com/shenoudaemad/inertia-floor
cd inertia-floor
python3 model.py          # the same model on the command line
python3 verify.py         # checks it against closed-form solutions
```

## The model

One bus, per unit on the demand base:

```
2H dx/dt = pm + pffr − D·x − dp
dpm/dt   = (clamp(−x(t−τ)/R, 0, reserve) − pm) / T_gov
dpffr/dt = (ffr(t) − pffr) / T_ffr
```

`x` is the per-unit frequency deviation, `H` the inertia constant in seconds, `dp` the loss in per unit of demand, `R` the governor droop, `τ` the delay before response starts, `T_gov` a first-order lag, `reserve` the response actually available, `D` linear load damping, and `pffr` a fast frequency response block with a short delay. RK4 at a 5 ms step. Initial RoCoF is `f0·dp/(2H)`.

The two lines on the chart (49.5 Hz and 48.8 Hz) come from NESO's report on the 9 August 2019 GB event: 49.5 Hz is the post-fault minimum for a single loss, 48.8 Hz is the first stage of low frequency demand disconnection.

## Worked numbers

| Scenario | Floor | Time | RoCoF | To hold 49.5 Hz |
|---|---|---|---|---|
| default: 30 GW, H=8, 1500 MW lost, 1500 MW reserve | 49.10 Hz | 22.8 s | −0.156 Hz/s | 15.5 s of inertia, or 381 MW of FFR |
| same system at H=4 | 48.28 Hz | 20.0 s | −0.312 Hz/s | 863 MW of FFR |
| 50 GW, H=14, 1800 MW lost | 49.70 Hz | 19.7 s | −0.064 Hz/s | already met |
| GB 9 Aug 2019: 1481 MW lost, 1481 MW response | 49.11 Hz | 22.8 s | −0.154 Hz/s | — |

The last row is a shape coincidence, not a fit: the official report says the fall was arrested at 49.1 Hz about 25 s in. `H=8 s` was picked by hand, and the real event included demand disconnection and protection trips the model does not have.

## Honest limits

- **One bus.** The whole system is one frequency: no transmission network, no inter-area oscillation, no voltage collapse.
- **Reserve is one block.** One maximum, one delay, one lag. Real governors differ in speed and saturate differently.
- **Linear damping.** Real demand is not linear and drops off at its own thresholds.
- **No protection inside the model.** With reserve below the loss, the frequency keeps falling forever, which is exactly what demand disconnection prevents in reality. Numbers below a disconnection setting are not real.
- **Not an operations tool.** It shows sensitivity and direction, not a dispatch decision.
- **No measured data for any real system.** Every default is a stated assumption, not a measurement.

## Licence

MIT.
