# التحليل العميق للكتب الخمسة وربطها بمعمارية محرك «القلم الحي» (Living Pen V75)

يستند هذا التحليل إلى فحص المستودع الفعلي على فرع [`living-pen-main-reconcile-pr92`](https://github.com/kosif199022-jpg/golden-dragon-alloy-private/tree/living-pen-main-reconcile-pr92/red-rose/living_pen) حتى الالتزام [`d803895`](https://github.com/kosif199022-jpg/golden-dragon-alloy-private/commit/d8038959cb1c8615d87368b5dd223928b8aa4330)، مع الالتزام الصارم بجميع عقود الهندسة في [`AGENTS.md`](https://github.com/kosif199022-jpg/golden-dragon-alloy-private/blob/living-pen-main-reconcile-pr92/red-rose/AGENTS.md) و[`PRIMARY_DRAWING_METHOD.md`](https://github.com/kosif199022-jpg/golden-dragon-alloy-private/blob/living-pen-main-reconcile-pr92/red-rose/living_pen/PRIMARY_DRAWING_METHOD.md): تنفيذ CPU حتمي بـ Python + NumPy + Pillow فقط، بدون شبكة أو GPU أو خطوط خارجية، مع بوابات `--approve-write` وإيصالات SHA-256.

## 1. Lee Hammond's Big Book of Drawing (208 صفحة) → `shading_media_school.py`
### المبادئ المستخلصة
- **عناصر التظليل الخمسة ومقياس القيم (5-Box Value Scale):** تحويل السطوح ثلاثية الأبعاد إلى خمس قيم منضبطة (`#1 Black` إلى `#5 White`): `Cast Shadow` (الظل الساقط)، `Shadow Edge` (حافة الظل/اللب)، `Halftone` (النصف اللوني)، `Reflected Light` (الضوء المنعكس)، و`Full Light` (الإضاءة الكاملة).
- **قاعدة «الحواف بالظل لا بالخطوط الصلبة» (Edges, Not Outlines):** الفصل البصري بين الأجسام يتم بتباين القيمة اللونية (`tone against tone`) لا بإحاطتها بخط أسود موحد السماكة.
- **نظرية التقطيع والشبكة (Graphing / Puzzle-Piece Theory):** تفكيك المرجع إلى مربعات (1 بوصة / ½ بوصة) أو قلبه رأساً على عقب (`upside_down`) لتجاوز الذاكرة الرمزية ورسم الأشكال المجردة المتداخلة.
- **فيزياء الخامات والأدوات:** سلوك متمايز لكل خامة: `Graphite 2B`، `Ebony Pencil`، `Tortillion` (دمج اتجاهي ناعم)، `Kneaded Eraser` (الرفع/الرسم العكسي للإضاءة)، `Prismacolor` (شمعي ناعم + burnishing)، `Verithin` (صلب حاد للتفاصيل)، `Col-Erase` (طيني بودري قابل للدمج)، و`Watercolor Pencil` (انتشار شعري رطب).
- **بناء ملامح البورتريه:** الأنف من 3 كرات، الشفاه على هيئة حرف M مضغوط مع زوايا غائرة (pit/comma)، بريق العين الفردي نصفه في البؤبؤ ونصفه في القزحية، والشعر عبر «شريط الضوء» (band of light) وضربات مستدقة.

### التحويل البرمجي في Living Pen
- `FiveElementsShader`: يحسب خريطة التظليل الخماسية على CPU لسطح كروي/أسطواني/مستوٍ مع إضاءة منعكسة وحافة ظل ناعمة دون خطوط خارجية صلبة.
- `MEDIA_PROFILES`: قاموس فيزيائي متوافق مع `tools.Qalam` يحدد الصلابة، التعتيم، نصف قطر الدمج (tortillion smudge)، معامل الرفع (lifting)، وحبيبات الورق (Bristol / Velour).
- `graphing_grid_plan()` و`hammond_feature_plan()`: تُخرج خططاً متوافقة مع `description_plan.compile_plan` لتغذية `academy_coordinator.py` و`training_school.py`.

## 2. Sketching Manga-Style Vol. 1: Sketching to Plan (184 صفحة) → `manga_planning_school.py`
### المبادئ المستخلصة
- **التخطيط المنطقي (`Sketching to Plan`) و«خطوط البحث» (`Seeking Lines`):** الرسم من البناء المنطقي لا النسخ الأعمى، عبر خطوط بحث خفيفة مترددة تتكثف تدريجياً نحو الخط الحبري النهائي — وهو ما يطابق تماماً مراحل إعادة التشغيل `story-replay` (Stages `0..5`) في `PRIMARY_DRAWING_METHOD.md`.
- **تخطيط الرأس (`Circle-and-X`) والوحدات الفكية:** دائرة جمجمة + صليب محوري يحدد اتجاه النظر ثلاثي الأبعاد (`yaw`, `pitch`) مع 5 قوالب فك (`oval`, `rectangular`, `triangular`, `trapezoidal`, `home_base`).
- **درجات التبسيط الأربع (4 Degrees of Stylization):** تطبيق عناصر التبسيط الثلاثة (تقليل خطوط الكنتور، تبسيط الخطوط المعقدة، المبالغة في السمات المميزة) عبر مستويات `0..3`.
- **العمود الفقري `S-Curve` وخط المحور الأمامي ومركز الثقل:** نسب الجسم حسب النوع (`1:8` ذكر جذاب، `1:7.5` أنثى جذابة، `1:5.5` واقعي، `1:4.5` شونين، `1:2.5` تشيبي) مع التحقق من بقاء مركز الثقل ضمن قاعدة الارتكاز.
- **طيات الملابس والتظليل الخلوي (`Cel-Shading`):** توليد خطوط الطيات بناءً على نقاط الشد (المفاصل) واتجاه الجاذبية وسماكة القماش، وإزاحة الصبغة (`hue-shift`) في الإضاءة والظل مع خط الحافة الأبيض (`rim white`).

### التحويل البرمجي في Living Pen
- `circle_and_x_head()`, `stylize_contour()`, `seeking_lines_pass()`, `manga_figure_rig()`, `fabric_crease_plan()`, `cel_shade_ramp()`.

## 3. Drawing on the Funny Side of the Brain — Christopher Hart (162 صفحة) → `cartoon_cinematography_school.py`
### المبادئ المستخلصة
- **هندسة الفكاهة والمبالغة:** تقليص كتلة الجمجمة خلف الأذن، تحريك وحدة العين-الأنف مقابل الفم، «غش العيون» (`cheating eyes`)، تبادل أحجام الملامح (كبير مقابل صغير)، وعكس نسب الحيوانات (معصم وكاحل أعرض من الكتف والفخذ).
- **تطوير الوضعية على 3 درجات (`Tweaking`):** تحويل الوضعية من `funny` → `funnier` → `funniest` عبر تضخيم خط الفعل والتباين.
- **بنية القصة المصورة ذات 4 لوحات (`4-Panel Gag`):** `Establishing → Beat → Setup → Punchline` مع نبضات صامتة، ردود فعل متأخرة، وحد أقصى `18 كلمة` لفقاعة الحوار.
- **الإخراج السينمائي وقاعدة 180 درجة (`Crossing the Line`):** التحقق من عدم كسر محور الكاميرا بين اللقطات، التأطير المتماثل المسطح للكوميديا مقابل الزوايا الحادة للدراما، وتوزيع كتل الأسود بالتناوب (`alternating blocks of black`) لسهولة القراءة.

### التحويل البرمجي في Living Pen
- `cartoon_character_plan()`, `tweak_pose_progression()`, `gag_storyboard_plan()`, و`CameraDirector` (مدقق قاعدة 180 درجة وتوازن الكتل السوداء لتكامل مباشر مع `unified_scene.py`).

## 4. 365 Days of Drawing — Lorna Scobie (322 صفحة) → `daily_practice_curriculum.py`
### المبادئ المستخلصة
- **منظومة الركائز الخمس (5 Pillars):** `imagination`، `tutorial`، `relaxation`، `colour_theory`، `observational` موزعة على شبكة 365 يوماً وتختتم بـ 5 مشاريع تتويجية (الأيام 361–365).
- **التمارين الحركية والبصرية الأساسية:** الرسم الكنتوري الأعمى (`blind_contour`)، المساحات السلبية (`negative_space`)، التجريد التدريجي بـ 4 مراحل، ميزانية الخطوط (8–10 خطوط)، حلقات الضغط (رفيع إلى سميك)، ومزج الألوان المتكاملة لإنتاج بني وأسود طبيعي بدل الأسود المصمت.

### التحويل البرمجي في Living Pen
- `get_daily_exercise(day)`, `blind_contour_exercise()`, `negative_space_exercise()`, `progressive_abstraction_exercise()`, `minimalist_line_budget()`, `pressure_loop_exercise()`, `complementary_swatch_palette()`, و`CurriculumTracker` بآلية حفظ محمية بـ `--approve-write`.

## 5. Complete Guide to Life Drawing — Gottfried Bammes (315 صفحة) → `life_anatomy_school.py` & `enhanced_magic_ink.py`
### المبادئ المستخلصة
- **معايير النسب التشريحية العلمية (8H + الأعمار):** البالغ 8 رؤوس (عرض الكتفين ~2H للذكر و~1.5H للأنثى، السرة عند 3H، العانة عند منتصف 4H، أسفل الركبة عند 6H، الذراع 3.5H)، مع نسب الأعمار (`4 سنوات: 5.5H`، `10 سنوات: 6.5H`، `12 سنة: 7.0H`).
- **البناء المجسم ثلاثي الأبعاد (`Stereometric Construction`):** القفص الصدري والحوض كأوعية بيضاوية ثلاثية الأبعاد يربطها عمود فقري مرن مع حساب انضغاط وتمدد الأنسجة البطنية اللينة عند الانحناء والالتواء.
- **ميكانيكا `Contrapposto` والمشي:** انتقال مركز الثقل (`S1 → S2`) فوق قدم الارتكاز، ميلان الحوض المقابل لميلان الكتفين والانحناء المعاكس للعمود الفقري، ومراحل المشي كـ «سقوط متحكم فيه».
- **تشريح المفاصل والمقاطع العرضية:** دوران الزند والكعبرة (`pronation/supination`) في الساعد، قوس القدم ثلاثي النقاط، ومروحة مشط اليد.

### التحويل البرمجي في Living Pen
- `proportion_canon()`, `stereometric_torso_plan()`, `contrapposto_rig()`, `locomotion_phase()`, `joint_architecture_plan()` — ومرتبطة مباشرة بترقية `enhanced_magic_ink.py` التي تضيف 4 مقاطع حركية جديدة متوافقة مع `magic_ink.py` و`scene.py` و`unified_scene.py`.
