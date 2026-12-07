// parts-data.js
// ---------------------------------------------------------------------------
// The names, BOM numbers and DigiKey part numbers shown in the 3D viewer.
// Keep this in step with ../BOM.md when parts change.
//
// Each part has:
//   id       a short name; models.js tags every 3D shape with one of these
//   bom      the "#" from BOM.md ("1".."N", "H1".. for hardware store, "N" for on-hand), or "" if none
//   group    "new" (buy from DigiKey), "store" (hardware store), "onhand" (already have),
//            "existing" (part of the original exhibit; don't change it)
//   pn, url  the part number and its web page; maker = the maker's own part number
//   store    optional: where pn is from ("Amazon", "McMaster"…), shown as the link's label.
//            Leave it out for DigiKey.
//   modeled  false = in the BOM but not drawn in 3D (spares and optional parts)
//   what     what it does, and why it's there, in plain language
//   where    where to find it on the real exhibit
// ---------------------------------------------------------------------------

const DIGIKEY = "https://www.digikey.com/en/products/";

const PARTS = [
  // ----- New parts from DigiKey (one entry per BOM row) ----------------------
  { id: "example", bom: "1", group: "new", name: "Example part",
    pn: "XXXX-ND", maker: "Maker PART-NUMBER",
    url: DIGIKEY + "detail/maker/PART-NUMBER/000000",
    what: "What this part does and why the build needs it.",
    where: "Where it sits on the exhibit." },

  { id: "spare-example", bom: "6", group: "new", modeled: false, name: "Spare part (not installed)",
    pn: "YYYY-ND", maker: "Maker OTHER-NUMBER",
    url: DIGIKEY + "result?keywords=OTHER-NUMBER",
    what: "Spare for tuning or repairs.",
    where: "Not installed. Keep it with the spare parts." },

  // EXAMPLE breadboard parts used by the example in models.js (replace with this project's parts)
  { id: "breadboard", bom: "12", group: "new", name: "BB400 solderless breadboard", pn: "4526-BB400-ND",
    maker: "BusBoard BB400", url: DIGIKEY + "detail/busboard-prototype-systems/BB400/19200389",
    what: "Holds the microcontroller and small parts without soldering.", where: "In the project box." },
  { id: "r1m", bom: "4", group: "new", name: "Resistor 1 MΩ", pn: "CF14JT1M00CT-ND", maker: "Stackpole CF14JT1M00",
    url: DIGIKEY + "detail/stackpole-electronics-inc/CF14JT1M00/1741316", what: "Example resistor.", where: "i5 to i9." },
  { id: "r220", bom: "7", group: "new", name: "Resistor 220 Ω", pn: "CF14JT220RCT-ND", maker: "Stackpole CF14JT220R",
    url: DIGIKEY + "detail/stackpole-electronics-inc/CF14JT220R/1741346", what: "Example resistor.", where: "h11 to h18." },
  { id: "r10k", bom: "8", group: "new", name: "Resistor 10 kΩ", pn: "CF14JT10K0CT-ND", maker: "Stackpole CF14JT10K0",
    url: DIGIKEY + "detail/stackpole-electronics-inc/CF14JT10K0/1741265", what: "Example pull-down.", where: "j18 to the top − rail." },
  { id: "mosfet", bom: "2", group: "new", name: "MOSFET IRLZ44N", pn: "IRLZ44NPBF-ND", maker: "Infineon IRLZ44NPBF",
    url: DIGIKEY + "result?keywords=IRLZ44NPBF", what: "Example switch.", where: "f18, f19, f20." },
  { id: "diode", bom: "3", group: "new", name: "Diode 1N4007", pn: "1N4007-TPMSCT-ND", maker: "MCC 1N4007-TP",
    url: DIGIKEY + "detail/mcc-micro-commercial-components/1N4007-TP/773644", what: "Example diode.", where: "j19 to the top + rail (the inner one)." },
  { id: "wire", bom: "14", group: "new", name: "Hook-up wire, 22 AWG solid", pn: "1528-1743-ND", maker: "Adafruit 1311",
    url: DIGIKEY + "detail/adafruit-industries-llc/1311/6198255", what: "Jumpers and outside wires.", where: "On and off the board." },
  { id: "shrink", bom: "15", group: "new", name: "Heat shrink tubing", pn: "1528-4559-ND", maker: "Adafruit 4559",
    url: DIGIKEY + "detail/adafruit-industries-llc/4559/12396896", what: "Covers solder joints.", where: "On wire ends." },

  // ----- Already on hand -------------------------------------------------------
  { id: "nano", bom: "N", group: "onhand", name: "Arduino Nano (already have)",
    pn: "", maker: "", url: "",
    what: "Runs the code.",
    where: "On the breadboard in the project box." },

  // ----- Hardware store --------------------------------------------------------
  { id: "tape", bom: "H1", group: "store", name: "Double-sided mounting tape (VHB)",
    pn: "", maker: "Hardware store", url: "",
    what: "Sticks the project box in place.",
    where: "Under the project box." },

  // ----- The existing exhibit (don't change these) -----------------------------
  { id: "frame", bom: "", group: "existing", name: "Existing frame",
    what: "What it is and what it does today.",
    where: "Where it is." },
];

// ----- Where the exhibit is on the JUMP campus (the "Location" page, campus.js) -----
// x and y are feet east and north of the middle of the JUMP building. To find them, open the
// Location page and click the spot on the map: it shows the numbers to put here.
// floor: which floor of JUMP it's on (1 = ground floor), or 1 for things outdoors.
// building: "JUMP", another building's name, or "Outdoors".
const EXHIBIT_LOCATION = {
  name: "{{PROJECT_NAME}}",
  building: "JUMP",
  floor: 1,
  x: 0, y: 0,   // EXAMPLE: the middle of JUMP. Replace with the real spot.
  where: "{{Where to find it, in words: e.g. 'Ground floor, by the east doors, left of the stairs.'}}",
};

// Look up a part by its id, e.g. partById("nano").
function partById(id) {
  return PARTS.find(function (part) { return part.id === id; });
}
