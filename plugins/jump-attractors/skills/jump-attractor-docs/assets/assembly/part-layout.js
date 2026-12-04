// part-layout.js
// ---------------------------------------------------------------------------
// WHERE each real part model sits in the 3D viewer, and which way it faces.
// Read by part-models.js (to draw the parts) and by models/check_fit.py (to
// check nothing hits anything), so both always use the same positions.
//
// Each entry in "parts":
//   label    a name for this one placed part, used in the fit check's report ("DC jack J2")
//   model    which STL: its name in part-models-data.js (the file name without "-mm.stl")
//   partId   the part id in parts-data.js, so pointing at it shows its name and BOM number.
//            Several placed parts can share one id (five identical lights).
//   turn     which STL axis becomes the viewer's x, y (up) and z (toward the visitor),
//            e.g. "X,Z,-Y": viewer x = STL X, viewer up = STL Z, viewer z = minus STL Y
//   at       where the STL's 0,0,0 goes, in the viewer's INCHES [x, y, z]
//   group    which explode group it moves with (a name from EXPLODE in models.js)
//
// "meantToTouch": pairs of labels that are supposed to touch (a board in its socket,
//                 a lid on its box). The fit check doesn't report them.
// "mountedThrough": pairs [holder, part] where the part goes through a hole in the
//                 holder (a jack through a box wall). A label ending in * matches every
//                 label that starts with it ("DC jack*").
//
// Keep it in this form (names in "quotes", no comments below this header, no comma after
// the last item): check_fit.py reads it as JSON.
//
// EXAMPLE (from the template): the example solenoid lying in the project box. Replace it.
// ---------------------------------------------------------------------------

const PART_LAYOUT = {
  "units": "inches",
  "parts": [
    { "label": "solenoid", "model": "solenoid-rob-11015", "partId": "example",
      "turn": "X,Z,-Y", "at": [1.2, -6.4, 0.42], "group": "boxContents" }
  ],
  "meantToTouch": [],
  "mountedThrough": []
};
