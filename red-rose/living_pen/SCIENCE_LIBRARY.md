# Living Pen Science Library (V77) / مكتبة القلم الحي العلمية

الرياضيات والفيزياء متحوّلة لوحدات بتتشغّل وتتقاس. الدرس مايتحسبش متعلّم غير لما وحدته تعدّي الاختبار.

```bash
python rose.py pen-science selftest --pretty     # كل الضمانات المقاسة (exit 1 لو أي واحدة وقعت)
python rose.py pen-science lessons               # الـ 39 درس
python rose.py pen-science lesson S13 --pretty   # درس كامل: المعادلة، المصدر، الدالة، الاستخدام، سؤال الناقد
python rose.py pen-science find مطر
python -m living_pen.science.demo_paris_rain OUT_DIR   # مشهد إثبات: اتنين ماشيين في مطر باريس
python -m unittest test_pen_science_v77
```

| الوحدة | الفرع | للقلم |
|---|---|---|
| `integrators` | التحليل العددي، المعادلات التفاضلية | Euler ممنوع للحركة الثانوية؛ symplectic/Verlet/RK4؛ Δt الآمن؛ متابعة مخمّدة حرجًا بحل مغلق |
| `verlet_rope` | المعادلات التفاضلية | ضفيرة، طرحة، كوفية، معطف (PBD + LRA + تصادم) |
| `ik` | الجبر الخطي | رجل ودراع بعظمتين، FABRIK للسلاسل |
| `gait` | الميكانيكا الحيوية | دورة مشي بقدم مقفولة (صفر انزلاق)، رافعة المشط، نزول الحوض |
| `rain` | الموائع، الاحتمالات | سرعة النقطة من حجمها، Marshall-Palmer، خطوط الغالق، حلقات البرك |
| `optics` | البصريات | Fresnel، Snell، GGX، انعكاس الشارع المبلول، هالة الفانوس في الضباب |
| `curves` | الهندسة التفاضلية | Bezier، طول القوس، الانحناء ← سُمك الخط، Catmull-Rom، NURBS دائرة مظبوطة |
| `randomness` | الاحتمالات | Perlin/fBm، Poisson disk (Bridson)، رعشة الإيد |
| `ink_fluid` | الموائع | Stable Fluids لانتشار الحبر، حافة الألوان المائية |
| `space3d` | الجبر الخطي | quaternions، slerp، look-at، fov رأسي/أفقي |

حقوق: كل الكود أصلي (numpy + Pillow للمشهد التجريبي). الكتب اتقرت للنظرية؛ مفيش نص ولا كتب متوزعة.
الحدود المعروفة مكتوبة في `DISCOVERIES.md` (نزول الحوض، خطأ Schlick).
