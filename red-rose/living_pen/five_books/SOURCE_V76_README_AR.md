# حزمة التطوير العميق لمحرك «القلم الحي» (Living Pen V76 Deep Edition)

نسخة مطورة وموسّعة بعمق فوق V75 وفرع [`living-pen-main-reconcile-pr92`](https://github.com/kosif199022-jpg/golden-dragon-alloy-private/tree/living-pen-main-reconcile-pr92/red-rose/living_pen) (الالتزام [`d803895`](https://github.com/kosif199022-jpg/golden-dragon-alloy-private/commit/d8038959cb1c8615d87368b5dd223928b8aa4330)) بعد إعادة فحص فهارس وفصول الكتب الخمسة واستخلاص تقنيات إضافية متقدمة ودمجها في **خط إنتاج موحد (`FiveBooksMasterPipeline`)**.

## أبرز الإضافات العميقة الجديدة في V76
1. **محرك التحليل والدمج الشامل (`master_pipeline.py`):** يربط الكتب الخمسة في خط إنتاج واحد (`FiveBooksMasterPipeline`) يحلل أي صورة مرجعية إلى خريطة قيم Hammond الـ 5 + لوحة ألوان Scobie الـ 5 + غسلة أحادية اللون + فحص توازن الكتل السوداء، ويولّد شريط إعادة تشغيل تدريجي من 5 مراحل (`Stages 1 → 5`) متوافق مع `PRIMARY_DRAWING_METHOD.md`.
2. **ترقية Lee Hammond (`shading_media_school.py`):**
   - `value_map_from_image`: تحويل أي صورة مرجعية PNG لمقياس القيم الـ 5 بلا خطوط صلبة.
   - `PuzzlePieceTrainer`: تقطيع أي صورة مرجعية لشبكة ألغاز مرقّمة (`7×10`) مقلوبة أو مبعثرة لتدريب العين المجردة (ص 8–9).
   - `SurfaceTextureShader`: محاكاة سطوح المعدن والزجاج والفرو وخامة ورق `Velour/Suede` مقابل `Bristol`.
3. **ترقية Sketching in Manga (`manga_planning_school.py`):**
   - `EXPRESSION_MUSCLES`: محرك تعابير وجهية عضلية لـ 7 مشاعر (`neutral`, `joy`, `anger`, `sadness`, `surprise`, `smirk`, `determination`).
   - `perspective_box_figure`: تقنية «تخيّل الصندوق» المنظورية (ص 144–149).
   - `action_speed_lines`: خطوط التركيز الشعاعية (`shuchu-sen`) وخطوط الحركة الموازية (`koka-sen`).
   - `ARCHETYPES`: قوالب الأجسام الخمسة من الفصل الرابع (ص 130–139).
4. **ترقية Gottfried Bammes (`life_anatomy_school.py`):**
   - `shoulder_girdle_kinematics`: ميكانيكا اقتران الترقوة ولوح الكتف مع رفع الذراع (`0°..180°`، ص 136–140).
   - `bammes_geometric_blocks` (ص 18) و`bammes_profile_canon` (ص 30) و`MOVEMENT_PRESETS` (الجلوس، الاستلقاء، الركض، حمل الأوزان).
5. **ترقية Christopher Hart (`cartoon_cinematography_school.py`):**
   - `comedy_team_contrast` (تباين Type A مقابل Type B)، `speech_balloon_strokes` (رسم فقاعات الكلام والصراخ والتفكير متجهياً)، و`CameraDirector.build_shot_sequence` لتوليد تسلسل 4 لقطات مضمون التوافق مع قاعدة 180 درجة.
6. **ترقية Lorna Scobie (`daily_practice_curriculum.py`):**
   - `two_handed_mirror_plan` (اليوم 59)، `negative_space_profile_plan` (اليوم 349)، `monochrome_block_tone` (ص 215)، و`extract_palette_swatches` (ص 45).
7. **ترقية Magic Ink & CLI (`enhanced_magic_ink.py` + `upgrade_cli.py`):**
   - 6 مقاطع حركية جديدة (مع إضافة `arm-abduction-girdle` و`running-sprint-fall`) و10 أوامر CLI فرعية ومحولات `CAPABILITY_ADAPTERS` محمية جميعها بـ `--approve-write`.

## التحقق السريع للمبرمج
```bash
python3 -W error::ResourceWarning -m unittest discover -s tests -v
python3 -m living_pen_upgrade.upgrade_cli master-stage --emotion determination --out stages.png --approve-write
```
