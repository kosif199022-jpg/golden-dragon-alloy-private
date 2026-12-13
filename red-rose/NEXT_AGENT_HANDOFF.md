# 🌹 NEXT_AGENT_HANDOFF — ابدأ من هنا دون إعادة الشغل

**تاريخ التوثيق:** 2026-11-21. **المشروع:** `kosif199022-jpg/golden-dragon-alloy-private/red-rose`. **الاسم النهائي:** الوردة الحمراء (Red Rose).

## 1. المطلوب الثابت من المستخدم

- هدف واحد نهائي: **مهارة واحدة مستقلة** تستوعب ما يمكن إعادة بنائه من السبيكة الذهبية والتنين الأسود وأي مصادر مناسبة؛ لا تعتمد على استدعاء المهارات القديمة وقت التشغيل.
- ذاكرة طويلة الأمد قابلة للاسترجاع مع تعلّم من نتائج التنفيذ الموثقة؛ لا تدريب تلقائي للنموذج ولا نشر للذاكرة الخاصة.
- قدرات فعلية للمونتاج والفيديو/الرسم/التحريك والفيزياء/الأبعاد/التفكير والإبداع والمكتبات المجانية، مع التقدم المستمر والتقارير الواضحة.
- اعتمد المستخدم رؤية نحو 1,400 سؤال/متطلب، **ولم يثبت أن 1,400 سؤال بنصوصها الحرفية وإجاباتها محفوظة أو منفذة**.
- المطلوب الحالي: حفظ الأسئلة وإجاباتها المتاحة والتعليمات بحيث يستطيع أي وكيل جديد إكمال المشروع؛ لا تعيد على المستخدم موافقاته السابقة.

للفصل بين التوجيه والحالة: `QUESTIONS_AND_ANSWERS.md` (35 جوابًا **معاد الصياغة ومُصنّف المصدر**) + `QUESTION_COVERAGE.json` (فجوات النصوص القديمة) + `AGENTS.md` (بروتوكول العمل).

## 2. آخر صورة من أدلة تنفيذ V17

| المعيار | قيمة snapshot | المرجع |
|---|---:|---|
| الإصدار الموثق قبل هذا التسليم | V17 | `RELEASE_MANIFEST_V17.json` |
| المحوّلات المسجلة داخل `REGISTRY` | 15 | `capability_runtime.py` |
| اختبارات V17 المحلية المبلغ عن نجاحها | 154 | `CAPABILITY_LEDGER_V17.md` ونتيجة PR #13 |
| المعرفة المنقولة إلى قاعدة مستقلة محلية على الجهاز وقت التنفيذ السابق | 25,675 ملخصًا/سجلًا وصفيًا | `RELEASE_V10.md`، ليست أدوات قابلة للتنفيذ |
| اكتمال الـ1,400 | **لا** | `RELEASE_MANIFEST_V17.json` |
| آخر دمج V17 على `main` وقت كتابة الملخص | `f487317b451660635c076054effa1fdf2fe5a209` | PR #13 |

**مهم:** snapshot وليس عدادًا حيًا. كل وكيل يفحص `git rev-parse HEAD` و`rose.py capabilities` والاختبارات من جديد. لا يفترض أن مصدر `alloy.db` أو قاعدة ذاكرة المالك متاحان في سحابته.

### المحولات التنفيذية المسجلة (الأسماء المعتمدة في V17)

`knowledge.search`, `knowledge.route`, `knowledge.stats`, `memory.recall`, `learning.record`, `style.list`, `audio.analyze`, `video.verify`, `video.scene_analyze`, `video.recut`, `video.timeline_analyze`, `video.edit_suggest`, `video.preview`, `video.produce`, `character.svg`.

**لا تعتبر سجل قدرة = محرك مستقل متقدم أو وكيل AI.** `video.edit_suggest` اقتراح إحصائي لا يفهم القصة، و`visemes.py` ليس تعرفًا على فونيمات الصوت، و`identity.py` تثبيت ألوان شخصية كرتونية لا ملامح شخص حقيقي.

## 3. أوامر الاستلام والتحقق

ابدأ داخل مجلد `red-rose/` على فرع ميزة نظيف:

```bash
git status --short
git rev-parse HEAD
python rose.py --help
python rose.py doctor
python rose.py capabilities
python -W error::ResourceWarning -m unittest discover -v
```

عند توفر FFmpeg وFFprobe وCairoSVG، نفذ اختبارات فيديو مستقلة؛ لا تستخدم فيديو خاص بالمستخدم أو بياناته إلا بإذن. على النسخة الموثقة:

```bash
python rose.py capability-plan "اصنع مونتاجًا"    # تخطيط فقط
python rose.py edit-suggest INPUT.mp4              # اقتراح بدون تعديل
# بعد مراجعة EDL وموافقة المستخدم فقط:
python rose.py recut INPUT.mp4 edits.json OUT.mp4 --approve-write
python rose.py verify OUT.mp4
```

قد تختلف صيغ المعاملات حسب HEAD الحالي؛ `--help` هو المرجع الفعلي. لا تشغل التصدير بمدخل افتراضي غير موجود.

## 4. الفجوة الكبرى: الأسئلة 1–1400

- **1–400:** أُشير إلى اعتمادها في المحادثات السابقة، لكن لا يوجد أرشيف متحقق من نصوص كل سؤال وإجابة في المستودع الحالي.
- **401–450:** أُشير إلى تفصيل 50 سؤالًا إضافيًا في المحادثات السابقة؛ النصوص الحرفية غير مسترجعة هنا.
- **451–1400:** اعتمد المستخدم المحاور/المقترحات، لكن تفاصيل جميع البنود ليست موثقة في الملفات الحالية.
- توجد طلبات مؤكدة عن **50 سؤالًا لكل من**: التفكير والإبداع، الرياضيات/الأبعاد، أساليب الرسم، المكتبات المجانية، الفيزياء للمونتاج؛ وألف سؤال/قدرة إضافية. **لا تفترض** أن حدود هذه الفئات تطابق نطاقات رقمية معيّنة بلا المصدر الأصلي.
- الملف `QUESTIONS_AND_ANSWERS.md` يحفظ 35 **قرارًا عمليًا بصيغة سؤال وجواب** ولا يدّعي أنه الأرشيف الكامل للأسئلة التاريخية.

**بروتوكول استرداد السؤال الأصلي:** ابدأ بالملفات والمحادثات التي للمستخدم حق الوصول إليها؛ دوّن المصدر والوقت والنص الحرفي وقرار الموافقة/الرفض. عند غياب المصدر ضع `unresolved` أو `agent-draft-not-user-approved`؛ لا تختلق تأكيدًا ولا تُنسب إجابة آلية للمستخدم.

## 5. خطة الاستكمال مرتبة، مع معيار إغلاق كل بند

**P0 — إغلاق تسليم الوكلاء:** التأكد من وجود `AGENTS.md` في الجذر والنطاق وملف Q&A وتغطية الأسئلة؛ نجاح `test_agent_handoff.py` وباقي الاختبارات. لا تغيّر حالة V17 دون دليل.

**P1 — استرداد السجل الأصلي:** استعادة النصوص 1–450 من المصدر إن أمكن، ثم 451–1400 كما هي فعلًا، بنسب اعتماد ومستندات مؤيدة. إضافة سجل تتبع مستقل (ID، نص، مصدر، إجابة، موافقة، قدرة مرتبطة، اختبارات، مخرجات)، وعدم ملء البنود الغائبة بمحتوى مُخترع.

**P2 — تحويل المعرفة إلى قدرات مثبتة:** اختر مهمة صغيرة عالية الأثر من المراجع المرخّصة (لا تنسخ runtime)؛ اكتب محركًا أصليًا + اختبار وحدة + اختبار تنفيذ + artifact وحالة صلاحيات؛ ثم أدخلها في `capability_runtime.REGISTRY` وسجلّ الأدلة.

**P3 — مونتاج أذكى، دون وعود زائفة:** إضافة تقييم فعلي للقطات (حركة/تكوين/جودة) وربط الصوت بالصورة؛ الإخراج يجب أن يكون EDL قابلًا للمراجعة، وليس حذفًا تلقائيًا. التمييز بين قياسات الصوت والتعرف على الكلام/الأحداث.

**P4 — جودة الإنتاج:** اختبارات رندر 9:16، ثبات هوية أسلوب الرسم، ترجمات عربية RTL، توقيت الكلمات عند توفر مصدر موثوق، فحص MP4 والتزامن، ومراجعة بصرية فعلية.

**P5 — حفظ الحالة:** بعد كل PR، حدث هذا الملف بسجل commit/عدد الاختبارات/ما أُنجز/ما لم يُنجز/أول أمر يستأنف به أي وكيل العمل.

## 6. قالب تسليم يستخدمه كل وكيل عند التوقف

```text
المهمة:
اسم الفرع:
HEAD commit:
ملفات تغيّرت:
اختبارات أُجريت (الأمر والعدد والنتيجة):
مخرجات موجودة فعلًا (المسار/الهاش):
بوابات الأمان والموافقات:
CI (الرابط + النتيجة):
PR/merge state:
ماذا اكتمل فعلًا:
العيوب والمتبقي:
أول أمر واضح للوكيل التالي:
```

**موانع مطلقة:** لا كتابة فوق بيانات المستخدم أو نشرها بلا موافقة؛ لا حفظ أسرار في Git؛ لا نسبة أسئلة أو أجوبة إلى المستخدم بلا مصدر؛ لا الإيحاء بتفعيل 26 ألف قدرة أو إنجاز كل 1,400؛ لا حذف مستودعات المصدر أو استدعائها في تشغيل الوردة الحمراء.


## 7. V18 traceability continuation

A new, intentionally narrow native **read-only** adapter \`qa.trace\` was added to query the documented A01–A35 paraphrases, backed by \`QA_TRACEABILITY.json\` and checked against the runtime registry. It also exposes \`question-audit\` and \`question-trace A17\` without requiring a local SQLite database. This is **not** restoration of historical question texts.

The **V17 snapshot above remains historical**: 15 native adapters and 154 local tests at that previous release. V18 changes the registry to 16 and adds regression coverage; the next agent must obtain the CI run result on the exact V18 commit before claiming it passed. New code: \`qa_trace.py\`, \`test_qa_trace_v18.py\`; main requirement is proof that a mapped ID is registered and missing verbatim sources are not fabricated.

## 8. V19 checkpoint — per-shot technical quality (P3, partial)

```text
المهمة: P3 — قياس تقني فعلي للقطات وربطه بالصوت، والناتج EDL للمراجعة فقط.
اسم الفرع: red-rose/v19-shot-quality — PR #17 مفتوح على main.
HEAD commit الأساس: 5ce29c33ebf2df0c1ea9b915104f469736fc18d0
ملفات جديدة: shot_quality_v19.py, test_shot_quality_v19.py, CAPABILITY_LEDGER_V19.md, RELEASE_MANIFEST_V19.json
ملفات تغيّرت: capability_runtime.py, rose.py, test_capability_v15.py, test_qa_trace_v18.py, QA_TRACEABILITY.json, README.md, SKILL.md, START_NEXT_AGENT.md, NEXT_AGENT_HANDOFF.md
اختبارات: python -W error::ResourceWarning -m unittest discover → 185 OK (172 قبل التغيير + 13) على Windows 11 / Python 3.12.10 / FFmpeg 9.0.2
مخرجات: تقرير JSON فقط (لا ملفات وسائط)؛ الأرقام المقاسة في CAPABILITY_LEDGER_V19.md
بوابات الأمان: المحوّل read؛ يرفض المعاملات غير المعروفة والروابط؛ التصدير ما زال عبر video.recut بموافقة
CI: 3 فحوص ناجحة و0 فاشلة على PR #17 عند commit affa7e5 (أعد التحقق على آخر commit)
PR/merge state: PR #17 مفتوح وغير مدموج. تنبيه: PR #16 (فرع feature/red-rose-v18-shot-quality-20261121، محوّل باسم video.shot_quality) مفتوح بنفس الميزة ويتعارض في shot_quality_v19.py — المالك يختار واحدًا فقط
ماذا اكتمل فعلًا: المحوّل رقم 17 video.shot_score وأمر shot-score واختباراته وتوثيقه
العيوب والمتبقي: العتبات غير مُعايرة على لقطات كاميرا حقيقية؛ لا قياس تكوين/وجوه/تركيز؛ P1 (استرداد نصوص 1–1400) ما زال unresolved؛ P4 لم يبدأ
أول أمر للوكيل التالي: cd red-rose && python rose.py shot-score <فيديو محلي مصرّح به> ثم قارن الأعلام بالمشاهدة الفعلية وعاير LIMITS باختبار جديد
```

**التالي المقترح:** (1) قرار المالك بين PR #16 وPR #17 ثم الدمج بموافقته. (2) معايرة `LIMITS` على لقطات حقيقية مصرّح بها. (3) P4: اختبار رندر 9:16 وترجمات عربية RTL.

### سجل البحث عن نصوص الأسئلة 1–1400 (2026-11-21، بلا نتيجة)

طلب المالك تنفيذ «الـ1400 سؤال وإجاباتها المقترحة». بُحث عن النصوص في الأماكن التالية ولم توجد:

- شجرة `main` كاملة (8,262 ملفًا) بالاسم والمحتوى، وقائمة الفروع وطلبات الدمج 1–17.
- جهاز المالك: سطح المكتب والتنزيلات والمستندات (أسماء ملفات ونصوص)، ولا يوجد تصدير محادثات.
- ذاكرة الوردة المحلية: جدول `memories` فارغ؛ `fused_knowledge` (25,675) أوصاف مهارات لا أسئلة.

الخلاصة: النصوص موجودة فقط في المحادثة الأصلية خارج المستودع. **الحالة ما زالت `unresolved`**؛ المطلوب من المالك تصدير المحادثة أو مشاركتها، ثم تُحفظ النصوص حرفيًا بمصدرها قبل أي تنفيذ. لا تُنفَّذ ولا تُؤلَّف أسئلة غير موجودة.
## 9. V20: independent five-source media fusion

Five ZIP inputs were scanned and registered by SHA256. Native original fusion_studio_v20.py and its two tests add fusion.route, fusion.plan, fusion.frame, fusion.render and media.iphone_export, with 2 read-only storyboard/map actions, one read-only SVG frame, and 2 write-approval-gated outputs. V18 original baseline has 16 adapters; V20 branch proposes 21. Local standalone V17-source + V20 integration 174 tests passed; 2-second 24-frame synthetic clay/map video and iPhone-compatible transcode passed full decode. Verify GitHub CI and merged main before stating V20 is released. No fonts, raw source ZIPs, secrets or private SQLite were committed. Source archive fidelity is partial, not fully fused. V19 PR #16/#17 still overlap and require separate reconciliation.

## 10. خطة الـ1,400 المعتمدة من المالك — التنفيذ بالدفعات (ابدأ من هنا)

**المصدر والاعتماد:** أرسل المالك `RED_ROSE_1400_QUESTIONS_WITH_ANSWERS.zip` يوم 2026-11-21 وكتب في الشات «نفذ الاجابات موافق على الكل». الملف محفوظ بلا تعديل في `questions/owner_1400/RED_ROSE_1400.json` (sha256 `0b878ab7…` يطابق مانيفست الأرشيف). الملف نفسه يقول إنه **صياغة جديدة** وليس النصوص الحرفية القديمة. الاعتماد يشمل الإجابات كقرارات تصميم فقط، ولا يشمل الرفع أو الدمج أو التثبيت أو الخدمات المدفوعة أو حذف ملفات المالك.

**البنية:** 1,400 سؤال = 280 موضوعًا × 5 عدسات (العقد، الخوارزمية، اختبار القبول، الصلاحيات والخصوصية، الأداء). المتتبّع `roadmap_1400.py` + `ROADMAP_1400_STATUS.json` لا يرقّي موضوعًا إلا إذا وُجد الموديول والدالة وملف اختبار يستدعيها، ويُعاد التحقق عند كل تحميل.

**الحالة المقاسة (فرع `red-rose/v20-roadmap-1400`، commit `b4d784b`):**

| الدفعة | الفصول | الموديولات | المواضيع |
|---|---|---|---:|
| موجود قبلها | 02.02، 15.01–03، 16.02، 16.05، 20.01، 20.07، 21.04، 25.02، 26.01 | كود V15–V19 | 11 |
| 1 | 05، 08، 19 | geometry_v20، physics_v20، science_v20 | 30 |
| 2 | 04، 09، 11، 24 | thinking_v21، decision_v21، code_analysis_v21، accounting_v21 | 40 |
| 3 | 01، 02 (9)، 03، 26 (9)، 27 | governance_v22، architecture_v22، agents_v22، learning_v22، compose_v22 | 48 |

- **129 من 280 موضوعًا** و**632 من 1,400 سؤالًا** مُجابة في كود مختبر. المتبقي 768 سؤالًا (151 موضوعًا).
- الاختبارات: `python -X utf8 -W error::ResourceWarning -m unittest discover` → **574 OK** (Windows 11، Python 3.12.10، FFmpeg 9.0.2).
- السجل: **35 محوّلًا**؛ الموديولات الحسابية تعمل عبر `capability-run <adapter> '{"op":"…","params":{…}}'` وكلها read.
- دليل حقيقي على المستودع: فحص الاستيراد القديم على 88 ملفًا = صفر استيراد لمحركات التنين/السبيكة؛ فحص التغليف على 149 ملفًا = لا قاعدة خاصة.
- دُمج `main` (PR #18، محوّلات fusion) في الفرع، وأُصلح باج ويندوز في `fusion_studio_v20._font` (كان يبحث عن خطوط لينكس فقط فيسقط 5 اختبارات على ويندوز).
- مسودة منفصلة: `questions/G01–G30.json` = 1,500 سؤال كتبها وكيل بطلب المالك، موسومة `agent-draft-not-user-approved`، لا تُحسب ضمن الـ1,400.

**المتبقي (151 موضوعًا) بالترتيب المقترح:**
1. محض بلا ملفات: 06 الاستايلات، 13 التصميم، 14 الشخصيات، 18 ثلاثي الأبعاد، 22 الويب (أجزاء أوفلاين فقط: robots وتحليل HTML وتطبيع الأرقام)، 10 التطبيقات (توليد في الذاكرة)، 25 الأمن (9)، 07 المكتبات (بيانات الرخص)، 17 المؤثرات (مصفوفات صغيرة).
2. يحتاج ملفات وFFmpeg/SQLite (خارج `PURE_MODULES`، باختبارات مجلد مؤقت وبوابة كتابة): 12 المعرفة، 23 قواعد البيانات، 15 (7)، 16 (8)، 20 (8)، 21 (9)، ثم 28 التكامل النهائي.
3. لا يُرقّى أي موضوع إلى `e2e_verified` بدون إيصال مخرج حقيقي (sha256).

**أول أمر للوكيل التالي:**
```bash
cd red-rose && python rose.py roadmap && python -X utf8 -W error::ResourceWarning -m unittest discover
```
ثم اختر الفصل التالي من القائمة، واتبع نمط `physics_v20.py` (TOPICS/OPS/run)، وأضف المحوّل إلى `PURE_MODULES` و`REGISTRY`، وحدّث `ROADMAP_1400_STATUS.json` وعدّاد الاختبارين `test_capability_v15.py` و`test_qa_trace_v18.py`.

**حالة الرفع:** الفرع محلي فقط وغير مرفوع. PR #17 (V19) مفتوح ومتعارض مع main بعد دمج #18؛ هذا الفرع يحتوي V19 + دمج main + الدفعات 1–3. PR #16 مفتوح ومكرر لـV19.

## 11. خطة الـ1,400 — الحالة النهائية المقاسة (تحل محل أرقام القسم 10)

**الفرع:** `red-rose/v20-roadmap-1400` (محلي، غير مرفوع). **المرجع الحي:** `python rose.py roadmap` — لا تنقل أرقامًا أعلى مما يطبعه.

| المقياس | القيمة |
|---|---:|
| المواضيع (280) | 278 `unit_tested` + 2 `e2e_verified` |
| الأسئلة المُجابة في كود مختبر | **1,398 من 1,400** |
| المحوّلات في السجل | 51 (39 حسابية read، 7 ملفات/وسائط mixed، والباقي V15–V20) |
| الاختبارات | `python -X utf8 -W error::ResourceWarning -m unittest discover` → **970 OK** (Windows 11، Python 3.12.10، FFmpeg 9.0.2، حوالي 3.5 دقيقة) |

**الموضوعان المثبتان end-to-end بإيصال (sha256):**
- 28.04 فيديو متكامل: `67c7a7d8…` (H.264، yuv420p، 270×480، 24 فريمًا، 2.000 ث، فك كامل، وفُحص فريم بالعين).
- 28.09 إصدار محمول: `ec6f4a3d…` (195 ملفًا، لا قواعد خاصة، فُك وتطابقت البصمات وشُغّل الـCLI منه).
- الوسائط نفسها لا تُرفع إلى Git حسب السياسة؛ الإيصال هو الدليل.

**السؤالان الباقيان يحتاجان المالك لا الكود:**
- 1,385 (28.05، عدسة القبول): لقطات شاشة حقيقية على هاتف وحاسوب.
- 1,400 (28.08، عدسة القبول): تقييم بشري لجودة المونتاج مقابل مرجع مرخص.
الأداتان جاهزتان (`release.verify` → `device_checklist` و`edit_rubric`) وتعيدان `needs_human_*` حتى يصل الدليل.

**قيود مهمة اكتُشفت أثناء التنفيذ:**
- FFT بايثون صافٍ على 65,536 عينة يستغرق 8–30 ث؛ صار `load_test` افتراضيًا على حجم smoke والحمل الأقصى بطلب صريح.
- كل موديول يذكر حدوده في `limits` لكل نتيجة (مثلًا: لا فهم دلالي للمشاهد، لا تعرف على وجوه، لا رأي محاسبي مهني، لا اتصال بالشبكة).
- أُصلح باج ويندوز في `fusion_studio_v20._font` القادم من PR #18.

**الرفع:** لم يُرفع شيء من هذا الفرع. يحتوي V19 (PR #17) + دمج main (PR #18) + الدفعات 1–6 + الفصل 28. الرفع/PR يحتاج موافقة المالك الصريحة.

**أول أمر للوكيل التالي:**
```bash
cd red-rose && python rose.py roadmap && python rose.py roadmap-topic 28.05
```

## 12. الصهر الكامل للسبيكة والتنين — V27 (2026-11-22)

**طلب المالك:** «قم بالصهر الكامل فورا»، ثم أثناء العمل: «لا تختبر شيء، اكتفِ بالرأي المبدئي أنها تعمل، ومع تجربة الوردة الحمراء أصلحها». لذلك موديولات V27 **مكتوبة وغير مختبرة** (`coded`)؛ التحقق الوحيد: `py_compile` وتحميل `capability_runtime` بـ55 محوّلًا. أي عطل يظهر عند تجربة المالك يُصلَّح وقتها.

**مقياس الصهر:** `fusion_map_v27.py` يصنّف كل وحدة من الـ25,675 (جدول `fused_knowledge` المحلي الخاص، قراءة فقط) إلى عائلة وفئة: native / guidance / meta_catalog / network / paid / external_app / missing. النتيجة الإجمالية في `FUSION_COVERAGE.json` (أعداد فقط، بلا نصوص خاصة):

| الفئة | الوحدات |
|---|---:|
| native (محوّل أصلي موجود) | 15,180 |
| guidance (منهج/قاعدة محفوظة كمعرفة) | 3,305 |
| meta_catalog (أدوات فهرسة حلّ محلها السجل) | 1,169 |
| network (يحتاج إنترنت؛ الوردة أوفلاين بقرار) | 2,727 |
| paid (خدمة مدفوعة؛ ممنوعة بلا موافقة) | 466 |
| external_app (Blender/Adobe/محرك صوت خارجي) | 302 |
| missing | 2,526 |

- **88.6%** من الوحدات القابلة للصهر (22,180) لها مقابل أصلي. التصنيف بالكلمات المفتاحية (تقريبي)، و«native» تعني وجود محوّل للعائلة لا إعادة كل سلوك قديم.
- الناقص معظمه مهارات كتالوج عامة لمنتجات أطراف ثالثة (2,277) خارج مهمة الوردة.

**المحوّلات الجديدة (coded، غير مختبرة):**
- `motion.core` (motion_v27): 36 منحنى، 27 انتقالًا SVG، 12 حركة كاميرا، انتقالات على الإيقاع.
- `text.motion` (typemotion_v27): 15 أسلوب كتابة متحركة لا يقطّع الحروف العربية، كابشن وكاريوكي من توقيتات مُعطاة، SRT، بطاقات أسماء، مقاسات المنصات.
- `graphics.motion` (graphics_v27): تحويل أشكال، رسم الخط، نيون/خامات بالطلب فقط، جزيئات، رسوم بيانية، خرائط مسار تخطيطية، شروحات، بكسل، موك واجهات، كشف شعار.
- `studio.render` (studio_v27): تايملاين بطبقات → معاينة SVG → رندر MP4 بموافقة مع ميكس AAC مقاس بالـLUFS وducking، 13 تلوينًا لا تُطبَّق إلا بطلب المالك، فحص تسليم. خيارات FFmpeg فيه كُتبت من الذاكرة ولم تُراجع — أول مرشح للإصلاح.

**أول أمر لتجربة المالك:**
```bash
python rose.py capability-run studio.render '{"op":"example_timeline"}'
python rose.py capability-run studio.render '{"op":"preview_frame","params":{"spec":<الناتج>,"t":1.0}}'
```

## 13. V28 — إكمال الصهر: النت والجسور والمدفوع وخطط التشغيل (2026-11-22)

**طلب المالك:** «كمل كله وكل المحتوى حقوق ملكية لي حلله». أُضيفت 4 محوّلات (59 في السجل)، **مكتوبة وغير مختبرة** بطلب المالك؛ مُدرجة في `capability_runtime.CODED_UNTESTED` (8 محوّلات) ويعرضها `release.verify` منفصلة.

| المحوّل | الموديول | يغطي | البوابة |
|---|---|---|---|
| `net.fetch` | net_v28 | DL/WEB/COLLECT/GITHUB/TIKTOK/INSTAGRAM… (2,727 وحدة) | كل اتصال `--approve-write` + قائمة نطاقات + robots + بلا كوكيز/دخول |
| `app.bridge` | bridges_v28 | Blender/Adobe/NLE/Remotion/TTS (302) | تشغيل البرامج والكتابة بموافقة؛ يعيد `not_installed` بصدق |
| `prompt.prepare` | prompts_v28 | GEN/SUNO/GEMINI/PROMPT (466) | لا يتصل بأي خدمة؛ يُنتج طلب موافقة لا يمكن اعتماده من داخله |
| `playbook.library` | playbooks_v28 | مهارات الكتالوج (2,526 كانت ناقصة) | بناء الفهرس كتابة بموافقة؛ الذاكرة الخاصة تُفتح بعلم صريح فقط |

**التحليل المنفّذ فعلًا:** `build_index` على `~/.red-rose/memory.sqlite3` (قراءة فقط، بإذن المالك) → `~/.red-rose/playbooks_v28.sqlite3` محليًا (لا يُرفع): **14,890 خطة تشغيل** من 16,527 صفًا (1,637 مكررًا دُمج)، الثقة: 982 عالية، 8,326 متوسطة، 5,582 ضعيفة؛ الدروس الخاصة مستبعدة. أُصلح عطل ظهر من أول استخدام: البحث كان يرفض الفهرس المشتق لأنه داخل `~/.red-rose`.

**التغطية (`FUSION_COVERAGE.json`):** كل الـ25,675 وحدة لها طريق في الوردة، **لكن بأنواع مختلفة**: 19,654 أصلي/مُستوعب (76.5%)، 2,526 خطة تشغيل مستخلصة آليًا، 3,495 بموافقة أو جسر لبرنامج خارجي. «طريق» ≠ «مختبر».

**قيود:** الاستخراج نصّي تقريبي (أهداف تُقطع أحيانًا)؛ الشبكة والجسور لم تُشغَّل قط؛ بعض أعلام yt-dlp وخيارات FFmpeg كُتبت من الذاكرة.


## V29 — source-guided intelligence (limited independent distillation)

Read `SOURCE_INTELLIGENCE_AUDIT_V29.json`, `V29_INTELLIGENCE_GUIDE.md`, `intelligence_director_v29.py` and its two regression test files. The owner attached ten sources (one includes eight nested skills), including video/motion reference skills, an iPhone utility, a Figma binary and *Thinking, Fast and Slow*. They were reviewed, **not copied whole** or loaded as runtime engines.

`intelligence.director` is a new **read-only** native adapter with three explicit ops: `decision_review`, `storyboard_plan`, `layout_audit`. It adds evidence calibration, bias review, frame-exact storyboard allocation and overflow detection. It is deterministic and cannot understand content like a trained video model. It does not overwrite or render user files. It also cannot guarantee the user's professional/creative outcome. See the guide for commands and limitations.

The V27/V28 set of 8 `CODED_UNTESTED` adapters **remains unverified**. Do not call this full fusion of the source code or a wholesale increase in model IQ.

## V30 — completed supervised storyboard-to-video bridge

The standalone module `storyboard_pipeline_v30.py` connects V29 `storyboard_plan` to V20 `fusion_studio_v20.plan/render_video`, dispatch via `storyboard.pipeline` mixed adapter with `compile` (read) and `render` (approved write). Tests `test_storyboard_pipeline_v30.py` enforce frame exactness, Arabic captions, no silent 3D downgrade, map route validation, no overwrite, approval spoof protection and original 5s MP4 SHA/QA. Does **not** solve cinematic semantic editing or the eight V27–V28 `CODED_UNTESTED` adapters. Run full suite on main, update provenance and test count based on CI; use the V30 guide for commands. Next agent should test those older unverified adapters rather than declaring full fusion.

## V43 — independent app-intelligence and cartoon-reel source fusion

`intelligence.fusion` is a new **read-only** native adapter derived from the uploaded `app-super-mind.skill` (12 readiness dimensions, 9 evidence gates, paired dev/heldout results) and the Abu Kab cartoon RAR (22s/30fps/660-frame scene timeline, deterministic seekable beat contract, character/prop and licensed music checks). Five bounded operations: `readiness`, `ladder`, `paired_eval`, `reel_preflight`, `reel_seek`. See [V43_FUSION_GUIDE.md](V43_FUSION_GUIDE.md), [SOURCE_FUSION_AUDIT_V43.json](SOURCE_FUSION_AUDIT_V43.json) and `examples/abu_kab_reel_v43.json`.

No original archives or media/music/font assets are imported or committed. V43 adds measurable **assessment tools**, not full neural training or an actual replication of the full reel. Do not claim all archived skills are rendered or fully fused. Verify all new tests and existing routing quality gates before merge.

**V43 follow-up:** rebuild/publish `references/OPS_CATALOG.json` from the current native registry when available; `rose_catalog.load()` detects added adapters and builds missing ops in-memory. Verify the remaining pre-existing routing held-out abstention floor without lowering it. For a true visual port, produce licensed assets and independently verify a new H264 MP4, which is outside this partial source distillation.
## V44 checkpoint — 2026-11-23 (unmerged stacked feature)

Branch: `feature/red-rose-v44-quality-feedback-20261123`, branched from `feature/red-rose-v43-abu-kab-super-mind-fusion` (base PR #38 is **unmerged**). New native read-only ops `intelligence.fusion.reel_rhythm` and `intelligence.fusion.feedback_cycle` are in `intelligence_fusion_v43.py`; old five ops remain. `rose_catalog.py` now invalidates stale on-disk/in-memory operation lists, not only adapter names. Added `test_quality_feedback_v44.py` and updated two V43 assertions from 5 to 7 ops; guide: `V44_QUALITY_FEEDBACK_GUIDE.md`.

**Not claimed:** no local Python tests, full-suite CI result, catalogue regeneration, real video render, independently inspected user footage, or automatic learning in this environment. The GitHub changes were committed directly through the connected GitHub integration; the owner desktop was offline at implementation time. The pre-existing on-disk `references/OPS_CATALOG.json` and `references/OPS.md` have a strict drift test and **must be regenerated** on a Python checkout with `python rose.py catalog-build --approve-write`, committed and tested. Do not lower test thresholds or merge while red. Run the three V43/V44 tests and then the entire suite; report actual counts and failures. Memory remains local and can be written only with explicit owner approval. PR stack: V43 #38 → V44 (see open PR).

## V43 — أبو كاب + عقل التطبيق الفائق (partial source fusion)

Two uploaded sources were inspected: `ريل أبو كاب.rar` (688 members, 22s seek-based SVG/JS narrative) and `app-super-mind.skill` (22 files, nine-step improvement ladder and twelve measured organs). Native read-only engines `reel.motion` and `mind.audit` were added and tested in `test_fusion_v43.py`. Consult `FUSION_PROVENANCE_V43.json` and `V43_ABU_CAP_SUPER_MIND_GUIDE.md`. Source music/font/media are NOT committed. V43 does not automatically render the whole original reel, execute the uploaded skill scripts, or install a model. The previous V42 held-out abstention floor problem must be handled separately without weakening its gate.

## V46 checkpoint — 2026-11-24
Branch red-rose-v46-self-maintenance: rose_env.py snapshot, verify_media.py chunked digest, rose_maintenance.py and test_maintenance_v46.py, rose_ext.py registration, V46_MAINTENANCE_GUIDE.md and agent instructions. Run `python rose_maintenance.py audit`, `python -m unittest test_maintenance_v46 test_env_v29 test_verify_media`, then full suite and benchmark. Actual CI and timings pending; no main merge yet. Known auto-repair rule is deliberately limited to legacy whole-file hash allocation.

## Unified V54 checkpoint
Integrated current main e4acb37, V49-V54 (a611f1d), V47-V48 (776cd05) and alternate shot detail. 68 + 3 targeted tests passed; routing freeze and abstention floor failures remain. Read V54_UNIFIED_GUIDE.md and UNIFIED_BRANCH_LEDGER_V54.json. Inspect current HEAD for exact checkpoint; next action is full regression and a separate routing evaluation repair, not lowering the floor.

## V56 device absorption checkpoint
Merged latest main b84909c into unified branch. Source-derived procedural steps, council/hypothesis review, reference index and bounded White queue batch are native. See V56_DRAGON_ABSORPTION.md. 88 distinct focused tests passed (85 + 3); full suite pending, routing freeze mismatch not waived. No claim all source capabilities were implemented. Preserve local-only RE and studio extensions.

## V56 checkpoint — 2026-11-25: «ضيف كل القدرات وكل اللي وصلنا ليه»
```text
المهمة: إدخال ما وصلت إليه جلسة 2026-11-20 (دمج Maven Toon في التنين الذهبي، ودمج كل فروع التنين والسبيكة وkosif-tool) إلى الوردة كقدرات أصلية.
اسم الفرع: claude/golden-dragon-warehouse-restaurant-imnzph (من main b84909c)
ملفات جديدة: reel_craft_v56.py, test_reel_craft_v56.py, V56_REEL_CRAFT_GUIDE.md
ملفات تغيّرت: capability_runtime.py (reel.craft في IO_ADAPTERS وREGISTRY و7 ALIASES), media_library_v35.py (_safe_extract أقوى),
  references/OPS_CATALOG.json + OPS.md (catalog-build), عدّاد المحوّلات 64 ← 65 في 6 اختبارات, DISCOVERIES.md (11 صف), هذا الملف
اختبارات: test_reel_craft_v56 = 12 OK (لينكس، Python 3.13، FFmpeg)؛ الحزمة كاملة: انظر PR (مقارنة مع main على نفس الجهاز)
مخرجات: فيديو اختبار مُركّب 6 ث بالكريدت: 180/180 فريم، صوت MD5 مطابق، gate ✓، فريم بالعين (الكريدت أول وآخر، الكارت آخر 3 ث، العربي متوصّل)
بوابات الأمان: credit_overlay كتابة بـ --approve-write فقط، لا كتابة فوق ملف، staging داخل مجلد الناتج؛ باقي العمليات قراءة
ماذا اكتمل فعلًا: المحوّل 65 reel.craft بخمس عمليات، وفك zip الآمن
العيوب والمتبقي: لم يُعَد بناء محرك Maven Toon نفسه (مرجع فقط)؛ story_plan خطة بلا رندر؛ اختبار الكريدت يتخطّى لو مفيش خط عربي (RED_ROSE_TEST_ARABIC_FONT)
أول أمر للوكيل التالي: cd red-rose && python -m unittest test_reel_craft_v56 -v && python rose.py describe reel.craft.credit_overlay
```


## 2026-11-29 ? Main reconciliation of PR #92
Preserve PR #91 scene timeline/reference schema and dispatch the procedural schema from PR #92 through the same pen scene command. Added explicit write adapters for original scene and reference video repaint, safety tests and catalogue regeneration. Both scene formats remain supported; no blanket merge of unrelated historical commits. Full regression and CI required before merging. GPU acceleration and advanced temporal stroke correspondence remain incomplete.

## V62 integration checkpoint
Merged the main media and character changes into the experimental mind candidate. Read V62_MIND_GUIDE.md; fresh regression results required before release. No claim of complete corpus absorption.


## V74 Stage 1 checkpoint - 2026-11-28
Branch red-rose-v74-pen-stage1 from cb41e06. Native living_pen/ (strokes, tools, render, CLI, sample JSON/PNG, README), test_living_pen_v74.py, additive rose_ext.py and rose_fast_cli.py registrations. Windows Python 3.12.10: 17 focused tests OK; sample SHA-256 1025488aac9bb58f781778016f8c0ab1c5e873109bd7fc92367a310957ca5dd6. Real nib photo comparison not tested (no reference supplied); full-suite verification not certified. First command: python -X utf8 -W error::ResourceWarning -m unittest test_living_pen_v74 -v. Owner review before Stage 2. See PR for exact commit and regression status.

## Academy lesson 01 — 2026-11-28
Branch red-rose-pen-academy-eye from 8d1ae71. Added living_pen/academy.py, test_pen_academy_eye.py, native pen lesson CLI, V77_PEN_ACADEMY_GUIDE.md and discovery note. First commands and acceptance criteria in guide. Tests authored, exact-checkout execution and owner sample review pending; preserve V69/V76 integration blockers and do not merge unfinished work.

## Unified academy methods checkpoint
Owner requested concurrent construction, measurement, reference synthesis and description/imagination, including teacher/student/examiner roles. See V77_PEN_TEACHER_STUDENT.md. Native prototype living_pen/description_plan.py compiles explicit absolute or anchor-relative points; test_pen_description_plan.py authored, not run. No autonomous model agents, natural language interpreter, image measurement or 3D material implementation claimed. Run focused tests, render and review samples before promotion; continue all methods through each lesson. PR #77 remains draft.

## Five drawing schools checkpoint
PR #77 extended with native trace_school.py (local contour tracing, dotted transparent guide, plan measurement and coverage), construction_school.py (nose/mouth/ear/face), reference_school.py (local palette and abstract ratio synthesis), teacher/trace/lesson CLI paths and focused tests test_pen_schools.py/test_pen_reference_school.py. No photographic reconstruction, automatic landmark inference, text-to-plan agent, 3D or adaptive learning yet. Reference descriptors not yet connected to automatic scene planning. Local checkout attempt failed DNS for raw.githubusercontent.com; tests authored, not executed locally. Run focused and full exact-head CI and visual sample review before merge. Keep all other integration blockers.

## Unified coordinator and parallel foundations checkpoint
Added academy_coordinator.py to select exactly one geometry source (construction, explicit teacher plan, or trace), gather optional reference palette/ratio evidence, measure, render and report examiner coverage; reference evidence is not yet automatically applied to geometry. Added stage_primitives.py: conservative explicit 2D diffusion with no-flux boundaries and rate <= 1/4, affine point motion, nearest-frame audio onset timing. These are foundations, not complete media, mesh animation or film systems. Tests test_pen_academy_coordinator.py and test_pen_stage_primitives.py authored; exact-head execution pending. Previous head a3a9358 memory workflow passed; regression was in progress. No automatic dialogue, book ingestion, self-training, full photo analysis or 3D lighting claimed. PR #77 remains draft; maintain V74 stage reviews and V69/V76 integration blockers. Continue all tracks without lowering tests or claiming unverified capability.

## Description-to-code training checkpoint — 2026-11-28
Owner supplied a Golden Dragon suggestion: description/code pairs, progressive geometry, render/critique/retry, separate evaluation. Added original living_pen/description_training.py and test_pen_description_training.py. Bilingual synthetic outline examples (circle/square/triangle and above relation), seeded train/eval with different size bands; descriptions can repeat and this is not a robust generalization benchmark. Native stroke JSON is the code representation; no arbitrary model-generated code execution. Compare RGB foreground IoU and foreground MAE, select best of up to eight candidate plans without changing code. No actual model fine-tuning, autonomous candidate generation, general text interpretation, CLIP or SVG import/export. For square and triangle, spline rounding means no guarantee of sharp vertices. Tests authored; exact-head CI and owner sample review pending. Existing trace fix 3e6ab83: two errors in prior 1738-test run, fixed scalar conversion; rerun was still in progress when checked. Continue PR #77; do not claim any commercial provider or training is required for the current deterministic prototypes.

## Relative movement school checkpoint
Native motion_school.py, test_pen_motion_school.py and `rose.py pen motion PLAN.json --out NEW.png --approve-write` added. Commands in Arabic/English for move, turn, pen lift/lower, pressure, color, width and nominal speed; each pen-down movement becomes a native stroke. No foreign interpreter or arbitrary code execution. Pen-up travel time is not included in the stroke timeline; curved motion and physical acceleration across consecutive commands remain pending. Centerline and vector modules and test_pen_centerline_vector.py also present; exact-head CI and owner sample review required. PR #77 remains draft.

## 2026-11-29 — primary drawing checkpoint
Branch `red-rose-pen-primary-method` based on PR #83 head `6ec48024f6903d60305fe0af1dbeda3507a0c83e`. New `living_pen/story_workflow.py`, `story_commands.py`, `PRIMARY_DRAWING_METHOD.md`, `test_story_workflow.py`, `test_story_commands.py`; CLI registration and skill instructions updated. Exact tested blobs and measured sample receipt in guide. First command: `python -m unittest test_story_painter test_story_workflow test_story_commands -v` (18 local passed). Full repository CI and integrated CLI pending; do not merge before gates. Next: structured scene construction, semantic layers and pressure paths. Prior PRs #79/#82/#83 not main.

## Magic Ink V6 checkpoint
Branch red-rose-magic-ink-v6 based on fa825b426fb8db642ecaac55e2c22e8c11ffd0fb. Style registry, motion-plan CLI and six focused tests added. Source blob 297306aec0072d7225ef733900ea206e1234cc6e, tests 5201a258ae20057133ad5dc0a6324125c3515773 (repository import path). Run `python -m unittest test_magic_ink -v`, exact-head CI and visual review. Do not report full video renderer or stable main promotion while V69 gate and other release blockers remain.

## Magic Ink Japanese art checkpoint
Branch red-rose-magic-ink-japanese-art: `living_pen/japanese_art.py`, `test_japanese_art.py`, `living_pen/GLOBAL_LANGUAGE_LEDGER.md`, CLI registration and Magic Ink guide. Seven local focused tests passed on exact source/test blobs listed in ledger. Run `python -m unittest test_japanese_art -v`. Full exact-head CI and prior main release blockers remain pending. Do not claim foreign interpreters or full garment motion integrated.

## Living Pen Global Bootstrap checkpoint
Branch `red-rose-pen-bootstrap` based on PR #86. Added `living_pen/bootstrap.py`, `test_pen_bootstrap.py`, CLI registration and `living_pen/BOOTSTRAP.md`. Exact source/test blobs and eight focused local test results in guide. Run `python -m unittest test_pen_bootstrap -v` and `python rose.py pen bootstrap` first. Actual local core/motion/video imports succeeded; optional vector/physics missing packages. Network installer mocked, no real download attempted. Full CI and earlier #85/#86 regression failures plus #79 blockers still pending.

## Magic Ink video repaint checkpoint
Native `living_pen/video_repaint.py`, `test_video_repaint.py`, `living_pen/VIDEO_REPAINT.md`, CLI + bootstrap repaint profile + explicit capability registry. Run `python -m unittest test_video_repaint -v` then approved `python rose.py pen video-repaint INPUT.mp4 --out NEW.mp4 --approve-write`. Reference-driven only; no private media included. Source prototype demonstration is not exact-head QA. Pending new branch CI, full regression, previous release blockers and manifest/ledger reconciliation before main promotion.

## Unified Living Pen runtime checkpoint
See `living_pen/FUSION_RUNTIME.md`. Seven-mode native `pen fusion` and `pen.fusion` registry route, sample scene and focused tests. 39/39 local tests; 72-frame procedural sample independently decoded, 1,650,729 marks. Full overlapping baseline regression failed (15 failures, 1 error, 3 skips); exact-head full regression and release ledger/freeze reconciliation pending. Preserve V69 gates; no main merge.

## V69 runtime dua gate and ranked search
Read V69_RUNTIME_GUIDE.md. Runtime enforcement is now present at the named entrypoints; old generic dua plans without an explicit hashed asset/word timing contract fail before writes. VN remains analysis only and montage-code remains general-only. V69 search uses bilingual grouped lexical terms and path/title weighting; fixture results in V69_KNOWLEDGE_EVAL.json, not a private-corpus accuracy claim. Keep independent visual/audio, licensing and write gates. Never use alternate paths to evade a failed gate.

## Release reconciliation checkpoint — 2026-11-29
Actual merge of V69 runtime branch 8ff141a87c3129322447995400029cc174a33752 with unified pen 57084e47b106483908d84321eac436a5c6b49bf8 in red-rose-pen-release-reconcile. Resolved ten conflicts: combined six documentation sections, preserved both CLI registrations and kept existing routing FREEZE/REPORT pair unchanged pending a genuine rerun. Focused joint tests: 60 run, 59 passed, one skipped, zero failures/errors. This is a development merge, not a release. Remaining: PR #78 figure/stroke schema reconciliation, actual routing freeze and registry/catalogue regeneration, portable/full regression, exact-head CI and owner review. No main promotion until verified.

## 2026-11-30 ? integration candidate
Merged release-reconcile ancestry into the current main snapshot locally; resolved eight paths, preserving both scene schemas, the three pen adapters, newest owner dua rules and V69 runtime gate. Rebuilt catalogue (68 adapters, 386 entries) and reran routing measurement (test n=80, top1=0.4, top3=0.6; existing floors unchanged). 73 focused regression tests passed after updating exact adapter-count assertions and adding fusion approval/overwrite coverage. Full regression and exact-head CI remain release gates; independent historical figure prototype and portable export not merged by this change. No raw media or credentials added.

### 2026-11-30 ? Living Pen native workers / PR #98 checkpoint
Baseline 0027d429: GitHub CI passed (1888 tests, 9 skipped; all six worker tests including real Ruby and Node passed). Windows initial Ruby failure reproduced as fallback once; direct retry succeeded. Changed living_pen/language_workers.py timeout from 5 to 20 seconds and test_pen_language_workers.py to require native PNG/no fallback. Local modified-source six tests passed, three 512x512 PNGs decoded and pixel-identical. No new installs or registry additions. Recheck CI on the new commit and inspect sample before merge; then qualify Japanese Nadesiko and other workers separately.

### 2026-11-30 - Nadesiko specialist checkpoint
PR 98 regression failure reproduced: R6 scanned a temporary file path as a media-duration claim. Fixed in 9b6fc5e and all 39 delivery/worker tests passed on Windows. Separate stacked Nadesiko branch adds a pinned isolated profile, native Japanese spiral source, bounded geometry/PNG integration, tests and Windows/Linux CI. Local native Nadesiko, Ruby and JavaScript tests passed; native and Python spiral PNGs pixel-identical. No claim of full workforce or cloud production qualification.


### 2026-11-30 — workforce 3D preview / PR #100
Nadesiko PR #99 merged into main at 842da29. Tonyu original probe passed Windows/Linux CI on d81de83; expanded PR #100 remains draft pending new exact-head full regression and review. New workforce_director.py validates actual Ruby and Node radial data, Nadesiko spiral and Tonyu gait, feeds original workers/dragon_blender.py scene and optionally repaints using existing Magic Ink VideoPainter. Native output at b28d027: Blender 5.2.3 LTS, 60 frames, 12 fps, 360x202, exactly 5 seconds, 932629 marks, full independent FFmpeg decode and contact sheet reviewed. Stylized block-like characters, approximate gait and sword contacts; not Disney quality. Video and receipt: https://github.com/kosif199022-jpg/red-rose-outputs/releases/tag/living-pen-workforce-preview-b28d027 (private outputs repo). No raw media committed to source. At 6c046ed, 18 targeted Windows tests passed, catalogue has 168 mixed candidates, 5 bounded native adapters, Blender experimental bridge. setup_workforce_cloud.sh provisions pinned Node profiles on approved request; actual Claude Cloud not tested. No capability registry promotion or exhaustive worldwide research claim. Next: qualify Go/C++/Rust and shaders against real scene IR, improve rig contacts/materials and lighting, full 24fps render, isolated packaging test, current CI and release gate review. Reproduce: python -m unittest -v test_pen_workforce_director test_pen_tonyu_probe test_pen_language_workers test_pen_nadesiko_worker; python rose.py pen workforce-dragon --nadesiko-dir TRUSTED_PROFILE --tonyu-dir TRUSTED_COMPILER --out NEW.mp4 --preview --paint --approve-write.

### 2026-11-30 — Living Pen book school and student journal
The owner uploaded seven drawing books, which were reassembled from chunks and sha256-verified. They were read privately; the five scanned ones went through Tesseract OCR.
- Added `living_pen/book_school.py` (63 lessons across 10 tracks, with page refs into each PDF).
- Added `living_pen/book_exercises.py` (15 native measured exercises, plus `twins_check` and `silhouette_check`).
- Added `living_pen/continuous_learning.py` (the private Leitner journal; mistakes become rules).
- Added `living_pen/student_commands.py` (the `pen school` and `pen learn` CLI), registered in `living_pen/cli.py`.
- Added `living_pen/STUDENT_SCHOOL.md`, plus the student constitution in `living_pen/AGENTS.md` and `CLAUDE.md`.
- Tests: `test_pen_book_school.py` and `test_pen_continuous_learning.py`, 21 passed. The existing pen suite also passed: 155 passed, 3 skipped.
- Books and journal are not in Git.
- Next: wire the brief into the workforce director and academy coordinator, so they request it automatically before a job.
- **Second batch (same day).** The owner uploaded 13 animation/reel skill kits, a Figma file and the earlier V75/V76 pen upgrade zips.
  - Techniques were folded in natively: 88 lessons in total, plus a `style` track.
  - Lessons cite their sources as `kit:<name>` (registered in `book_school.KITS`).
  - Added 26 native exercises, plus `pen school analyze value-map|palette` and `pen learn record --scores`.
  - The critic scorecard gives pass only when every score is at least 8.
  - The uploaded scripts and V76 modules were read, not executed or copied.
- **Third batch.** The V77 package was read, not executed. Its ideas were rebuilt in `living_pen/book_algorithms.py`, which adds:
  - 4 more exercises.
  - VAL-10 and CMP-04 (90 lessons in total).
  - `pen school analyze hatching|balance`.
- **Fourth pass: deep read of all seven books, chapter by chapter.** Every uncovered chapter was read from the private OCR, and each page ref was re-checked.
  - 46 new lessons, 136 in total, plus two new tracks: `nature` (animals, trees, fruit, markings) and `story` (agenda, reading order, rhythm, pantomime, angle thumbnails, scenes that only explain).
  - Highlights: mouth without outline, ear placement, eyes in pairs, clothing folds, knee and foot, hand segments, age proportions, running, muscle forms, chibi, Disney dialogue sync, stagger, contact shadow, pose test, the seven steps, Hart comedy staging and cutting.
  - STO-02 adapts Hart's left-to-right reading rule to Arabic (right to left).
  - Added `living_pen/book_deep.py`, with 5 measured exercises: `lip-sync`, `stagger-vibration`, `age-growth`, `contact-shadow` and `eye-pair-tilt`.
  - Tests: `DeepReadTests`. A test caught vibration frames that nearly overlapped, and that was fixed.
- **V78 package (read, not executed).** Its ideas were rebuilt in `living_pen/book_media.py`:
  - Kubelka-Munk pigment mixing, a bristle dry brush, a Verlet hair chain and an SDF five-value mannequin.
  - 139 lessons in total, plus 3 exercises (`km-darks`, `verlet-hair`, `sdf-five-values`).
  - Tests: `MediaV78Tests`.
- **Form painter (lake-girl workshop).** `living_pen/form_painter.py` holds the method behind the Disney-style lake-girl video:
  - Volumetric shading instead of black outlines, the Disney eye, a labelled reference grid with a silhouette overlay, and the `METHOD` steps.
  - 146 lessons in total (VAL-16, CAR-10, CAR-11, ANI-19, OBS-09, CMP-09, FRM-14), plus 2 exercises (`form-sphere`, `disney-eye`). `pen school draw` accepts raster exercises.
  - Tests: `FormPainterTests`. The full scene script stays in the session scratchpad, not in Git.
- **First full showcase.** A 5-second girl-fishing video (1080x1920, 24 fps), drawn entirely with the pen:
  - The background was painted with the story_painter brush; the girl and fish were drawn with Stroke and Qalam ink.
  - Uses IK, springs, stagger, contact shadows and complementary darks.
  - The scene script lives in the session scratchpad, not in Git. The video was delivered to the owner.

### V76 deep fusion candidate
Portable baseline d803895: 52 local tests passed; actual 5s, 120-frame arm-abduction study and five-stage head progression produced. This installer has not been tested on current main. Run catalog-build, targeted registry tests and full regression on isolated feature branch. Do not merge until exact-head CI succeeds.

Windows integration against main cfe0d1a: exact transferred patch SHA-256 77bf17087c9758f5416c68ff3780a9b94e882db3193101079bd81c2fcb8df92e; 91 targeted tests passed with actual Ruby, Node, Nadesiko and Tonyu. Generated catalogue reports 78 adapters and 396 entries. Full exact-head regression remains a merge gate. Go PR #102 is separate.

## 2026-12-01 integration checkpoint
Candidate based on 6ccee367: merged TOON/book school, V77 science library, science exercises, native Go physics, Magic Pen workflow and equivalent couple-motion ancestry. TOON chroma edge replication and input validation: 8 focused tests passed on the combined worktree. Other tests and CI not yet certified; do not promote on failure. Historical divergent branches and portable workflow remain for review. No private media or PDF included.


## 2026-12-01 — Living Pen native alloy checkpoint

Owner's clarified final identity: Living Pen is the one skill that absorbs reusable capabilities of Red Rose, Black Dragon and Golden Dragon as lessons, guidance, exercises, goals, ink, animation, models and innovative variants. Keep the current directory and CLI as compatibility during migration; do not delete history or discard non-media capabilities. Candidate branch `integration/living-pen-native-alloy-20261201` based on merged PR #107. Changes: `living_pen/unified_scene.py` (native TOON medium/finish), `fusion_runtime.py` (native-scene route), `learning_units.py` (reviewed source-card validation and three native model variants), `student_commands.py` (study/model subcommands), tests `test_unified_scene.py`, `test_pen_learning_units.py`, and README. No private source files imported. Source-card/model code is not automatic source comprehension or retraining. Tests authored, not yet run locally; CI and visual inspection required. Laptop unavailable during this session. Historical branches still require content comparison; don't infer complete coverage from merge ancestry. First test: `python -m unittest -v test_pen_learning_units test_unified_scene`. Then execute the README commands and inspect the resulting animation. Preserve the existing journal and permission gates.


## 2026-12-01 — persistent Living Pen learning library candidate
Stacked on PR #109 head 6f65301. Native `living_pen/learning_library.py`, `learning_units.py` registration and `test_pen_learning_library.py` are committed (feature/test head 3d72cb9). Discovery in DISCOVERIES.md. Commands from red-rose/: `python -m unittest -v test_pen_learning_library test_pen_learning_units test_unified_scene`; in an existing isolated local directory, `python rose.py pen learn remember --library <dir> --approve-write`, `python rose.py pen learn library --library <dir>`, `python rose.py pen learn replay-lesson --library <dir> --digest <sha> --variant 1 --out <unused.json> --approve-write`. Stored reviewed cards remain candidates; no automatic source analysis, retraining, or certification. Exact duplicate is idempotent; changed content keeps the previous version; digest checked on read. User data stays local. Tests authored but not executed on this head; laptop offline. Require exact-head CI and visual review, then reconcile into main after PR #109. No historical branches deleted. Full registry/manifest and portable package validation remain pending.

## 2026-12-01 — owner PC preflight candidate
Owner requires asking about PC connection before every new drawing/video task, then using suitable advanced native tools on the independently verified device. Added read-only `living_pen/device_preflight.py`, CLI registration and five focused tests, plus mandatory SKILL/AGENTS instructions. Use `python -m unittest -v test_pen_device_preflight`; inspect real owner-host connection and tool smoke tests before claiming PC capability. Existing bootstrap handles approved isolated wheel installs; foreign runtime installation remains an agent-mediated, official-source, separately approved workflow. No real owner-PC installation or rendering in this change. Exact-head CI pending.

## 2026-12-01 — compiled curve candidate
C and C++ freestanding WASM compiled by Zig and executed by Node on owner PC returned 25 for x*x+y*y at (3,4). Added a bounded Bezier adapter with exact integer validation and no fallback, CLI `python rose.py pen compiled-curve --worker cpp --out curve.png --approve-write`, and tests `python -m unittest -v test_pen_compiled_curve`. This is not general C/C++ application support. Existing isolated Nadesiko 3.8.12 and pinned Tonyu compiler were located; prior motion/spiral tests are not full cinematic certification. No new installations in this batch. Candidate requires exact-head CI.

## 2026-12-01 — global drawing workers
Owner requests international drawing languages, not just Japanese. New `global-draw --worker wenyan|lua|hsp|paper --out new.png --approve-write` uses fixed programs in isolated local profiles and validates normalized geometry. Wenyan 0.3.4 installed from official npm package; actual owner PC produced 17 validated points each for Wenyan, Lua 5.4, HSP3 3.7 and Paper.js 0.12.18, no fallback. Geometry verified; complete render/CI qualification pending. Other catalog entries remain research or previously bounded adapters, not automatically installed or executable. Never treat profile presence as successful execution. Preserve explicit write and host preflight gates.

## 2026-12-01 — Native language academy 107 candidate
See `living_pen/LANGUAGE_ACADEMY_107.md`, `language_curriculum_107.json`, `language_lab.py`, `test_language_lab.py`. Five original executable motion lessons ran locally (Node, Ruby, Go, Java, Python), six focused tests passed on the standalone module. CLI registration added; exact-head CI and full regression still required. Prior film proof: 37/107 outputs, 12 fresh pixel-ablation checks, 720 frames, full decode; no final qualification. Do not bypass existing merge gates or merge historic drafts indiscriminately.

## 2026-12-01 — four-reference cartoon school
New `living_pen/cartoon_school.py`, `CARTOON_SCHOOL_FOUR_REFERENCES.md`, `test_cartoon_school.py` and `pen cartoon-lesson` route. Four original teacher-plan exercises: modular animal construction, expression landmarks, analytic hand/prop grip, deterministic tapered ink. Six isolated geometry tests passed in ChatGPT environment. Owner device offline; exact-head renderer/CI and main merge not certified. Source PDF pages are identified in the guide; no book binaries or copied illustrations committed.

## 2026-12-01 — animation academy eight-reference update
Additive `living_pen/animation_academy.py`, `test_animation_academy.py`, `ANIMATION_ACADEMY_EIGHT_REFERENCES.md`, CLI `pen animation-study`. Preserves existing turtle `motion_school.py`. Ten isolated numeric tests, 72 teacher-plan compiles and CLI guard verified locally. Owner Windows machine offline; full renderer, film integration, 107 fresh native runs and main promotion pending. Only selected reference pages studied; no copyrighted drawings or PDFs committed.

## 2026-12-01 — Illusion of Life study
`living_pen/disney_study.py`, `test_disney_study.py`, `DISNEY_STUDY_PROTOCOL.md`, `pen disney-study` added. Full 546-page text index only; selected chapter 3 lessons. Twelve calibrated numeric proxies, 72 teacher plans compiled, independent 3-second before/after ball study decoded. Remaining semantic reading, visual review, runtime integration and main promotion pending.

## 2026-12-01 — owner-PC adoption of main 0ba7f6b + packaging fixes (branch fix/red-rose-install-pack-living-pen-20261201, PR pending CI)
Files changed vs main: `PACKAGE_MANIFEST.json` (dirs + root_docs), `rose_pack.py` (PACKAGE_POLICY.json copy, root_docs collect), `rose_selfcheck.py` (mixed read path), `qa_trace.py`, `roadmap_1400.py` (pc_only when private source absent), `living_pen/disney_acting.py` (hair cap), tests `test_skill_package_v29.py`, `test_qa_trace_v18.py`, `test_disney_acting.py`. Evidence and causes in DISCOVERIES.md (same date). Verified: pack -> pack-verify ok (508 files, selfcheck failed 0, title-frame-ar selftest ok). Next: exact-head CI on the PR must pass before merge; local Windows full suite on this tree: 2110 tests OK (3 skipped).

## 2026-12-01 checkpoint — Living Pen channel scene (language academy → real animation)

```text
المهمة: اعتماد الوردة الحمراء والقلم الحي من main، فحص الكود والاختبارات، وتطوير قدرة تنفيذية فعلية في التحريك.
اسم الفرع: claude/red-rose-living-pen-skills-5vt35l (من main 5fa3e39)
ملفات جديدة: living_pen/channel_scene.py, living_pen/CHANNEL_SCENE.md, test_pen_channel_scene.py
ملفات تغيّرت: living_pen/language_lab.py (4 دروس جديدة C/C++/Rust/TypeScript + مرجع بايثون + بوابة تطابق + إصلاح استبدال N),
  living_pen/cli.py (تسجيل channel-scene), living_pen/language_curriculum_107.json (9 منفذة / 98 مقترحة),
  living_pen/LANGUAGE_ACADEMY_107.md, DISCOVERIES.md, NEXT_AGENT_HANDOFF.md
اختبارات: test_pen_channel_scene + test_language_lab = 27 OK. الجناح الكامل: 2131 OK (11 skipped) بعد تثبيت cairosvg وopencv في السحابة؛ قبلها 20 فشل كلها بسبب الحزمتين دول بس.
مخرجات: MP4 تجريبي 1080x1920 30fps 120 فريم (محلي في السحابة، مش في Git)، فك كامل ناجح، شيت فريمات اتراجع بالعين.
بوابات: --approve-write، ملف جديد فقط، لا fallback صامت، تطابق مع المرجع ≤1e-6، ablation يمنع قناة بلا أثر.
ماذا اكتمل: كل الدروس التسعة بتشتغل بلغاتها الأصلية وبتحرك لقطة حقيقية.
المتبقي: مراجعة المالك للّقطة؛ ربط القنوات بـ unified_scene/الشخصيات الكاملة؛ 98 درسًا مقترحًا؛ صوت ومزامنة.
أول أمر للوكيل التالي: python rose.py pen channel-scene --out shot.png --approve-write
```

## Checkpoint 2026-12-13 — constellation dua reel (`pen dua-constellation`)
- New `living_pen/dua_constellation.py`: dua reel drawn entirely by code. A kneeling figure (Living Pen rim light) lights one icon star per supplication (droplet, crescent, compass, leaf, mended heart, wheat). Each star has a thread draw-on, an overshoot pop and a slow drift; then the stars gather into one light (two rings drawn on, turning squares, dawn glow). Text uses bevelled two-tone (white/gold) Lalezar with kashida, plus an English subtitle and `@elkosif`. The audio is stream-copied.
- Job JSON drives everything (line windows in frames, measured on the reference with hard cuts). CLI: `rose.py pen dua-constellation job.json out.mp4 --approve-write [--still N ...]`. Tests: `test_pen_dua_constellation.py` (7).
- Lalezar is the nearest available heavy face to the reference's font, not an exact match.
