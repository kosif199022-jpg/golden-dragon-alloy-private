# التقرير المعماري للتطوير العميق (Living Pen V75 → V76 Deep Edition)

| الكتاب المرجعي | ما كان موجوداً في V75 | ما أضيف بعمق في V76 |
|---|---|---|
| **1. Lee Hammond's Big Book of Drawing** | كرة العناصر الخمسة، 8 خامات، شبكة التقسيم، ملامح البورتريه | محول أي صورة مرجعية إلى مقياس 5-Box (`value_map_from_image`) + `PuzzlePieceTrainer` (شبكة 7×10 مقلوبة/مبعثرة ص 8–9) + محاكي سطوح المعدن والزجاج والفرو (`SurfaceTextureShader`) + ورق `Velour/Suede` |
| **2. Sketching Manga-Style Vol. 1** | `Circle-and-X`، 5 فكوك، 4 درجات تبسيط، `Seeking Lines`، طيات الملابس، `Cel-Shading` | محرك تعابير عضلية لـ 7 مشاعر (`EXPRESSION_MUSCLES` ص 41–42) + تقنية «تخيّل الصندوق» (`perspective_box_figure` ص 144–149) + خطوط السرعة الشعاعية والموازية (`action_speed_lines`) + 5 قوالب أجسام (`ARCHETYPES`) |
| **3. Drawing on the Funny Side of the Brain** | مبالغة الوضعية 3 درجات، لوحة 4 كادرات، حد 18 كلمة، مدقق 180 درجة | محرك تباين فرق الكوميديا (`comedy_team_contrast`) + راسم فقاعات الكلام/الصراخ/التفكير المتجهية (`speech_balloon_strokes`) + مولد تسلسل 4 لقطات مضمون لقاعدة 180 درجة (`build_shot_sequence`) |
| **4. 365 Days of Drawing (Lorna Scobie)** | منهج 365 يوماً بـ 5 ركائز، كنتور أعمى، حلقات الضغط، مزج المتكاملات | تمرين الرسم باليدين المتناظر (اليوم 59 ص 62) + البروفايل بالمساحة السلبية (اليوم 349 ص 300) + الغسلة أحادية اللون بـ 3 قيم (ص 215) + مستخرج 5 ألوان من أي صورة مرجعية (ص 45) |
| **5. Complete Guide to Life Drawing (Bammes)** | معايير 8H والأعمار، `Contrapposto`، المشي، 3 مفاصل | ميكانيكا اقتران الترقوة ولوح الكتف مع رفع الذراع (`shoulder_girdle_kinematics` ص 136–140) + الكتل الهندسية (`bammes_geometric_blocks` ص 18) + المنظور الجانبي (`bammes_profile_canon` ص 30) + مكتبة حركات الجلوس والاستلقاء والركض وحمل الوزن |
| **الدمج الشامل و`Magic Ink`** | 4 مقاطع حركية و6 أوامر CLI | **`FiveBooksMasterPipeline`** (خط إنتاج موحد من 5 مراحل متوافق مع `story-replay`) + 6 مقاطع حركية + 10 أوامر CLI ومحولات `CAPABILITY_ADAPTERS` |
