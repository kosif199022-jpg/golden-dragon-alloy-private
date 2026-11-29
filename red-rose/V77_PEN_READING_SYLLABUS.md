# Living Pen Academy — reading and exercise syllabus
Owner-provided bibliography, 2026-11-28. These are references to study, not claims of book ingestion or permission to reproduce or train on their contents. Original exercises below implement general mathematical and artistic principles independently.

| Track | Reference candidates | Target capability |
|---|---|---|
| Observation and control | Betty Edwards, Drawing on the Right Side of the Brain; Bert Dodson, Keys to Drawing; Mark Kistler, You Can Draw in 30 Days; Kimon Nicolaides, The Natural Way to Draw | contour, negative space, measured placement, pen control, gesture |
| Form and anatomy | Andrew Loomis, Figure Drawing for All It's Worth; Drawing the Head and Hands; Fun with a Pencil; George Bridgman, Constructive Anatomy; Michael Hampton, Figure Drawing: Design and Invention; Mike Mattesi, Force: Dynamic Life Drawing | volumes, proportion, articulated joints, head and hands, action lines |
| Perspective | Ernest Norling, Perspective Made Easy; Scott Robertson, How to Draw; Andrew Loomis, Successful Drawing | vanishing points, pinhole projection, spatial consistency |
| Light and composition | James Gurney, Color and Light; Richard Schmid, Alla Prima; Marcos Mateu-Mestre, Framed Ink; Molly Bang, Picture This | values, color, diffuse/specular light, framing, visual balance |
| Animation and visual storytelling | Richard Williams, The Animator's Survival Kit; Stan Lee and John Buscema, How to Draw Comics the Marvel Way; Scott McCloud, Understanding Comics | timing, spacing, poses, sequential composition |

Original current additions: optics_school.py (perspective wireframe, pinhole projection, diffuse value function, hatch value scale); test_pen_optics_school.py. Existing trace, ruler, gesture and head exercises remain. Delta school now exposed via CLI. No anatomical model, complete rendering of lighting/materials, or animation based on these books yet. Rights and source review required before ingesting any actual content; free online availability is not a training license.

Commands:
- python rose.py pen exercise perspective-box --out box.png --approve-write
- python rose.py pen exercise value-scale --out values.png --approve-write
- python rose.py pen delta PLAN.json --out delta.png --approve-write

Prioritize observable geometry, proportions, perspective, then lighting, then motion, while retaining all parallel tracks. Tests authored, current exact-head CI not verified.
