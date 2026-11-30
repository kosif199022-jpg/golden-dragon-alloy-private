# حزمة تطوير محرك «القلم الحي» (Living Pen V75 — ترقية الكتب الخمسة)

حزمة ترقية برمجية جاهزة للدمج المباشر في مستودع [`red-rose/living_pen`](https://github.com/kosif199022-jpg/golden-dragon-alloy-private/tree/living-pen-main-reconcile-pr92/red-rose/living_pen) فوق آخر تحديثات فرع `living-pen-main-reconcile-pr92` (الالتزام [`d803895`](https://github.com/kosif199022-jpg/golden-dragon-alloy-private/commit/d8038959cb1c8615d87368b5dd223928b8aa4330)).

## الالتزام بعقود المستودع (`AGENTS.md` و`PRIMARY_DRAWING_METHOD.md`)
- **تشغيل CPU أصلي وحتمي 100%:** Python 3.11/3.12 + NumPy + Pillow فقط، بدون شبكة أو GPU أو Numba أو خطوط خارجية أو مولدات مدفوعة.
- **فصل القراءة عن الكتابة وبوابة الأمان:** أي أمر يكتب ملفات (PNG أو JSON) يرفض التنفيذ بدون `--approve-write`، ويمنع الكتابة فوق الملفات الموجودة، ويعيد إيصال JSON يتضمن الأبعاد وبصمة `SHA-256`.
- **توافق كامل مع PR #91 وPR #92:** جميع الخطط والمقاطع الجديدة متوافقة مع `scene.py` و`unified_scene.py` (`LivingPenScene`) و`magic_ink.py` و`description_plan.py`.

## محتويات الحزمة
1. **`living_pen_upgrade/shading_media_school.py`** *(Lee Hammond)*: عناصر التظليل الخمسة (`FiveElementsShader`) بمبدأ «الحواف بالظل لا الخطوط الصلبة»، 8 ملفات خامات فيزيائية (`graphite_2b`, `ebony_pencil`, `tortillion_blender`, `kneaded_eraser`, `prismacolor_wax`, `verithin_hard`, `col_erase_clay`, `watercolor_pencil`)، شبكة التقسيم (`graphing_grid_plan`)، وملامح البورتريه.
2. **`living_pen_upgrade/manga_planning_school.py`** *(Sketching in Manga)*: تخطيط الرأس ثلاثي الأبعاد (`Circle-and-X`) مع 5 قوالب فك، 4 درجات تبسيط (`0..3`)، محرك «خطوط البحث» (`seeking_lines_pass`) لمراحل `story-replay`، نسب المانجا ومركز الثقل، طيات الملابس بالجاذبية، والتظليل الخلوي (`cel_shade_ramp`).
3. **`living_pen_upgrade/life_anatomy_school.py`** *(Gottfried Bammes)*: معايير النسب 8H والأعمار (`5.5H` إلى `8H`)، البناء المجسم ثلاثي الأبعاد للقفص الصدري والحوض، ميكانيكا `Contrapposto` (تحول مركز الثقل `S1 → S2` وتعاكس ميل الحوض والكتفين)، مراحل المشي، وتشريح المفاصل.
4. **`living_pen_upgrade/cartoon_cinematography_school.py`** *(Christopher Hart)*: المبالغة الكرتونية وتطوير الوضعية (`funny → funnier → funniest`)، لوحات الـ 4 كادرات مع حد 18 كلمة لفقاعة الحوار، ومدقق قاعدة الكاميرا **180 درجة** وتوازن الكتل السوداء (`CameraDirector`).
5. **`living_pen_upgrade/daily_practice_curriculum.py`** *(Lorna Scobie)*: منهج 365 يوماً عبر 5 ركائز + 5 مشاريع تتويجية، تمارين الرسم الكنتوري الأعمى وحلقات الضغط وميزانية 8–10 خطوط، ومزج الألوان المتكاملة.
6. **`living_pen_upgrade/enhanced_magic_ink.py`**: 4 مقاطع حركية جديدة لـ `Magic Ink` (`contrapposto-shift`, `locomotion-stride`, `manga-dynamic-turn`, `cartoon-tweak-take`) + مدقق مشاهد `unified_scene.py`.
7. **`living_pen_upgrade/upgrade_cli.py`**: تسجيل أوامر `pen shade` و`pen manga` و`pen anatomy` و`pen cartoon` و`pen practice` و`pen magic-ink-v2` + محولات `CAPABILITY_ADAPTERS`.
8. **`samples/`**: مشهد JSON موحد متوافق مع PR #92 + 4 صور PNG مولّدة فعلياً بالمحرك المطور.
9. **`tests/test_five_books_upgrade.py`**: اختبارات شاملة تعمل بنجاح تحت `python -W error::ResourceWarning -m unittest`.

## التشغيل السريع والتحقق للمبرمج
```bash
python3 -W error::ResourceWarning -m unittest discover -s tests -v
python3 -m living_pen_upgrade.upgrade_cli practice --day 365
python3 -m living_pen_upgrade.upgrade_cli shade five-elements-sphere --media graphite_2b --out out_sphere.png --approve-write
```
راجع ملف `INTEGRATION_PATCH_GUIDE.md` لخطوات الدمج الدقيقة داخل `red-rose/living_pen/` و`capability_runtime.py`.
