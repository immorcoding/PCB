# Research: power delivery and corridors inside a fine-pitch BGA ball field

Date: 2026-12-13. Branch `research/bga-power-corridors`, not to be merged. Read-only research; this note is the only file added.

Quotes marked "as extracted" were read through a summarising fetch tool and need a spot-check against the source before they are cited. (标了 "as extracted" 的引文须先对照原文核实，再引用。正文为英文。)

The PDF copies used for the verbatim quotes are not archived in the repo; their URLs are in section 10.

## How the quotes were obtained

- Verbatim, from the PDF text layer (local copies run through pdftotext): TI-ESC, TI-PDN, TI-AM62P-SCH, TI-AM64-HDC, NXP-HDG, NXP-AN3951, PFEIL-IPC07.
- "As extracted" = read through a summarising fetch tool (HTML and magazine pages: AMD-UG1099, PFEIL-PCD08, the Altium and Speeding Edge pages, BOG-SIJ, FED-FORUM). Spot-check before quoting in a review.
- Confidence tags: [vendor] silicon-vendor guide; [EDA] EDA-vendor paper, blog or consultancy article; [practitioner] named engineer; [forum] unvetted post, not established practice; [unverified] snippet only.

## Bottom line

- Vendor guides agree on: stack-up and layer order and the power/ground floorplan first; fan out every ball, power balls included, before routing; reserve copper and decoupling space before medium/low-priority nets are routed; decoupling as close as possible to the power vias; small analog rails fed through a ferrite plus a bulk capacitor on the load side, not as a track out of the field.
- Via channels are how TI gets 0.65/0.8 mm without HDI. Two traces between vias at 0.65 mm do not fit UG1099's standard spacings (derived in section 7j).
- Shifting vias is zero-sum: opening a channel on one side closes one on the other ([EDA] PFEIL-PCD08, Part 2, shifted vias).
- No source gives a neck-down rule for a small rail inside the field, or a "1 via per 1-2 balls" ratio.

## 1. Order of work

No single source gives the full sequence; the points below are separate statements.

- Stack-up and layer order first: [vendor] NXP-AN3951 s3.1 (p.8): "The stack-up should be addressed first because it sets the constraints for the routing and spacing." [vendor] TI-PDN s2 (p.3): "it is recommended to consider layer order in the early stages of the PCB PDN design cycle, putting high priority supplies in the top half of the stack-up and low-priority supplies in the bottom half." [vendor] AMD-UG1099, Power Delivery to the FPGA (as extracted): "Power needs must be assessed early in the design phase to assure that there are enough layers and area."
- Floorplan and critical interfaces: [vendor] TI-ESC s6-7 (p.9-10): floorplan first; "Priority shall be given to component placements without pin-mux options such as DDR, CSI, DSI, USB, OLDI/LVDS"; DDR and high-speed interfaces dictate placement.
- Fanout of all balls, power included, before routing: [vendor] NXP-AN3951 s3.2 (p.9): "Freescale recommends completing the fanout of all the components before the routing of the nets to determine the real space and restrictions for the routing." [EDA] ALT-PETERSON-GND: "If you place the GND vias first, they will act as routing constraints against your signals…". [EDA] PFEIL-PCD08 Part 2 (as extracted): "it is best to gain the power integrity benefits by adding fanouts for all power and ground pins."
- Critical signals routed first; power space reserved before the rest: [vendor] TI-ESC s8 (p.11), priority table: DDR 10, CSI/DSI 9, OLDI 9, OSC 8, USB2/OSPI 8, Power distribution 7, RGMII 6, eMMC 5, ... Quote: "The one surprise may be power distribution, which is often left to last. This then results in poor decoupling performance or current starvation and excessive power supply noise due to insufficient copper to carry the power and ground currents. Space for copper and decoupling must be allocated before routing the middle and low priority interfaces."
- Planes, pours and decoupling placed before high-speed simulation: [vendor] TI-ESC s11 (p.18): "The power distribution planes and pours and all of the decoupling must be placed before PCB simulations are executed for the SerDes and DDR routes, as these can influence the return currents for the high-speed interfaces."
- Altium orders it differently: [EDA] ALT-YAP headings run exit routes, then "BGA Design Task 2: Ground and Power", then "BGA Design Task 3: Determining the PCB Layer Stack" (see section 8).

## 2. Via channels / corridors

- TI "via channel array" (VCA): [vendor] TI-ESC s2 (p.3-5): "Via Channel Array Technology ... is a way of enabling routing channels to escape innermost BGA positions." "the vias are grouped in a radial pattern instead of a series of concentric rings"; "the only vias that must be placed in between balls are some of the power vias in areas of ground or power copper pour"; "The rest of the vias must be placed into the via channels." Channel positions are only in figures (not extractable).
- [vendor] NXP-HDG s3.2.2 (p.37): "The fanout scheme creates a four quadrant structure that facilitates the placement of decoupling and bulk capacitors on the bottom side of the PCB." Fanout figure legend (s3.2.1): bottom layer shows GND (cyan) and power rails (brown); figures only.
- [vendor] NXP-AN3951 s3.2 (p.9): fanout options include "Place the vias at a 45° angle to the device edge, which creates two routing channels in the middle of the BGA."
- [EDA] PFEIL-PCD08 Part 2 (as extracted): quadrant dog-bone has "fanout vias in the center spaced between the ball pads, and angled in one of four directions"; it "opens up additional routing channels in the center row and column". Shifted vias are zero-sum: "for every additional route channel opened on one side, it will close a route channel on the other", "the net result being the same number of route channels across the entire BGA". Via-in-pad: "There are no additional route channels in the center column and row."
- [EDA] ALT-PETERSON-ROUTING (as extracted): a fanout with "a row of vias between the pads and a clear routing channel between the vias on each layer" "effectively doubles the number of traces that can fit in the fanout compared to the traditional dog bone fanout."
- [EDA] ALT-YAP: "Because some of these balls have been removed, it's possible to route signals there and reach these inner pins." (removed balls as routes)
- [vendor] AMD-UG1099, Power (as extracted): "Because most of the BGA power pins are located in the center of the BGA area ... the path the current travels traverses a myriad of vias in the BGA area."
- [EDA] PFEIL-IPC07, "Arrangement of power and ground pins": "Sometimes they are grouped in the center, other times sprinkled around the device in regular or irregular patterns that could interrupt the ability to use the same fanout pattern for the I/O pins."
- Shared by several nets and layers: only partly covered. [vendor] TI-ESC s5: "Via sharing across BGA pins provides for easier escape routing and also robust electrical connection by connecting multiple pins" (VSS, Fig. 5-1, inside pours). [EDA] PFEIL-PCD08 Part 4 (as extracted): power and ground vias "are paired" with buried/blind vias so power can extend through the board. No source gives a channel shared by several nets across several layers with numbers.
- Channel direction and count relative to the supply entry: no source. Inference only: copper must reach the channel from the regulator entry point ([vendor] TI-PDN s4: "the best available entry point for power"), so orient channels toward the entry.

## 3. Small analog rails (PLL/PHY, 0.9/1.8 V, one or two balls)

- Standard vendor practice is a filtered (ferrite) feed, not a track out of the field. [vendor] TI-AM62P-SCH (SPRADN4B, p.24): "The processor family supports multiple analog supply pins that provides power supply to sensitive analog circuitry like VDDA_MCU, VDDA_PLLx [x = 0-4], VDDA_1P8_CSI_DSI and VDDA_1P8_OLDI0. Filtered (ferrite) power supplies are recommended." Checklist (p.26-27): "Filters (ferrite) are provided for peripheral analog supplies (CSI_DSI, PLL, USB (1.8V), MCU_OSC0), as per the SK schematic implementation." Also: "The recommendation is to use feedthrough (3-terminal) capacitors ... Use of 3-terminal capacitors minimizes the loop inductance."
- [vendor] TI-AM64-HDC (SPRAD67 Rev D, s3.3 Power Supply Filtering): "For supply rails that includes a ferrite filter, a bulk capacitor is recommended on the load side of ferrite (connecting to the processor pins)." Analog pins listed: VDDA_MCU, VDDA_PLLx.
- Track-level numbers in vendor guides (none for PLL neck-downs): [vendor] NXP-HDG s3.7 (DDR power, VREF, p.61): "Use 30 mils trace between decoupling cap and destination." "Maintain a 25 mils clearance from other nets." "Isolate VREF and/or shield with ground." For VTT: "Use a wide-island trace for current capacity."
- Current rule of thumb: [vendor] AMD-UG1099 Power (as extracted): "The space between vias can conservatively carry about 0.05A per mil of trace width (for 0.5 oz copper)." Table: 0.27 A per channel at 0.8 mm (0.5 oz), 0.41 A at 1 oz.
- IR budget: [vendor] TI-PDN s4 (p.8-9): "allowable voltage variation at the BGA of the device is typically specified at 2.5% of the nominal voltage" (footnote 1: generic). Remote-sense devices: "a supply input voltage difference of 5 mV under maximum current loading is maintained across all balls connected to a common power rail."
- Target impedance: [vendor] TI-PDN s5 Eq. (3) (p.11): Z_TARGET = V_rail x %ripple x 0.5 x I_MAX. Mid-frequency caps (p.12): 1-100 nF, ESR 10-100 mOhm, ESL 0.5-1 nH.
- Not found: a neck-down length or width for a small rail inside a 0.65/0.8 mm field.
- Unverified: TI DLPC120-Q1 datasheet (search snippet) shows a series ferrite plus 0.1 uF and 0.01 uF shunts on PLL supplies; an Altium ferrite guide (too large to fetch) reportedly argues a series bead raises output impedance. Not checked.

## 4. Large core rails: plane sectors, antipads, via counts

- Solid planes first: [vendor] TI-PDN s2 (p.3): "Whenever possible the power and ground planes should be solid to provide a continuous return path for return current." s3 (p.5): "wide traces and copper area fills are recommended for PDN layout." [vendor] NXP-AN3951 s3.5 (p.17): "The power planes should be solid and include enough copper to handle the return current path. Plan the vias that connect to the power plane carefully and avoid having necks on the plane. The air gap between the planes should be 15 mils." "Use more than one via when connecting top or bottom planes to an inner layer. Also, add GND vias near the power vias if possible."
- [vendor] NXP-HDG s3.6.9 (p.58-60): "Spacing the vias some mils apart facilitates the GND copper flowing in the plane."
- [vendor] TI-ESC s4 (p.7), example 10-layer stack: L3 and L8 ground planes; L5 and L6 "Power/Gnd Fill for signals" (pours on inner layers); all vias plated through, no microvias.
- Antipads ("Swiss cheese"):
  - [practitioner] BOG-SIJ (2017; test: 35 mil holes on a 50 mil grid): "Holes in the power and ground planes absolutely increase the spreading inductance in the cavity." "It's just that the increase is only 50%." Overlapping holes forming large gaps are "a far bigger problem than a 50% increase in spreading inductance."
  - [EDA, consultancy] ALT-KNACK (Speeding Edge): at 0.8 mm pitch, "This would result in no web at all in the planes and certainly no room for signal traces in signal layers." At 1 mm with through-hole vias, "the clearance pad or opening in the power plane can be no larger than 25.37 mils or 0.644 mm." Workaround: pads fanned out "to an array of pads or holes on a 50-mil pitch"; power-layer pins at a 0.5 mm memory BGA "fanned out to 1 mm pitch and have through-hole vias".
  - [vendor] AMD-UG1099 (as extracted): "Micro-vias under the BGA pads are recommended for 0.5 mm devices in order to reach the power planes."
  - No vendor antipad diameters found in TI or NXP texts. AMD UG583 "Pads and Antipads" gave no dense-BGA numbers.
- Via count per ball: no 1-via-per-1-2-balls ratio in any primary source read. What exists: [vendor] TI-PDN s3 (p.5): "The maximum current-carrying capacity of each transitional via should be evaluated through simulation to determine the appropriate number of vias required..." (method, not ratio). [vendor] NXP-AN3951 s2.3 (p.6-7): "The power nets are connected with two vias instead of one and with wide traces or shapes to handle the current load." (regulator, not BGA). [vendor] TI-ESC s5: VSS vias shared across pins in pours.

## 5. Decoupling capacitors on the back side under the BGA

- [vendor] TI-PDN s5 (p.11): "the mid-frequency capacitors have been placed directly underneath the processor (on the bottom side of the PCB)." s6 checklist (p.13): "Reserve the space directly underneath the processor for this purpose." "Do not share vias among multiple capacitors." "attempt to achieve a ratio of 1:1 (or better) for component pins and associated vias."
- Mounting preference (TI-PDN s3, p.7), in order: 1. via-in-pad, 2. dual offset via, 3. single offset via, 4. pad-to-via trace (short), 5. pad-to-via trace (long). "If the PCB manufacturing process allows, and if cost-effective, via-in-pad (VIP) geometries are strongly recommended."
- TI AM62Px PDN table 7-9 (p.37): loop ESL from capacitor pads to the BGA "must be as low as possible and not exceed 1.5 nH"; footnote 8: "Maximum Loop Inductance for decoupling capacitor when placed underneath processor BGA."
- [vendor] NXP-HDG s3.2.2 (p.37): "The 0201 decoupling and 0603 bulk capacitors should be mounted as close as possible to the power vias. The distance should be less than 50 mils." "Tie caps to GND plane directly with a via."
- [vendor] NXP-AN3951 s2.4 (p.8): two options: caps on the bottom layer connected by the fanout vias, or a cap on the IC layer with a via to the cap and the power trace going to the IC pin.
- [vendor] TI-ESC s11 (p.18): for CAP_VDDS caps "should be placed as close to the pin as possible"; "This placement can be improved if the capacitors can be placed directly under the SoC."
- Counterpoint: [practitioner] BOG-SIJ para 5 quotes the app-note view that "capacitors should only be placed under the BGA" and says "a quick way to settle this argument is by building a virtual prototype and comparing the impedance profile"; "If the capacitor mounting inductance is higher than the spreading inductance, the impact of the holes may not even be seen."
- [EDA] ALT-PETERSON-DECAP (2026): "Use planes when you have a BGA package as the capacitor placement will be much less important." "directly routing a surface trace from a decoupling capacitor to a specific internal power or ground ball is not possible." "In the case where the capacitor is on the opposite side of the IC, the path inductance will still be limited by the vias." L_total = ESL + L_traces + L_vias.
- [forum] FED-FORUM (2016, robertferanec): "Have a look at the bottom - there are decoupling capacitors and it was not possible to use one power VIA per one power pin." "Usually we use 1 cap per pin (or as recommended by design guide)." Forum opinion, not an established rule.
- Vias or capacitors first: no source states the order. Closest: TI reserves the space under the processor; Altium says place GND vias first because they constrain signals.

## 6. Early assumptions and what the sources report

- Uniform one-via-per-ball dog-bone. Consequence: the pattern breaks when power and ground are interspersed ([EDA] PFEIL-IPC07, "Arrangement of power and ground pins"); "it is not true that any one method can be applied to all situations" ([EDA] PFEIL-IPC07, Reality Strikes). Alternative: per-region patterns; share vias inside pours ([vendor] TI-ESC s2, s5); fan out power and ground pins individually where power integrity needs it ([EDA] PFEIL-PCD08 Part 2, as extracted).
- Math and pattern proposals that ignore power and ground: [EDA] PFEIL-IPC07: "these proposals do not account for the impact of power and ground pins, the distribution FPGA banks in various arrangements...". Consequence: layer count underestimated.
- Via positions fixed before escape directions and layers are known: [vendor] AMD-UG1099 (as extracted): "Fixed locations lead to layout trade-offs that can have an impact on the number of required signal layers." Alternative: fan out first (NXP-AN3951 s3.2) but re-pattern where constraints bind; PFEIL-IPC07 says dense areas "require contortion of the fanout via patterns" and "each area needs to be customized".
- Private wide channel per rail: shifted patterns are zero-sum (section 2). Inference: a channel reserved for one rail costs another net a channel.
- Layer count chosen late: NXP-AN3951 and TI-PDN say decide early; ALT-YAP places the layer stack after power (conflict, section 8).
- Capacitors placed first: no source reports this as a failure. TI reserves the space first. Altium's "place GND vias first" concerns signals, not capacitors.
- Signals first, power last: the TI-ESC s8 quote in section 1 is the clearest documented failure: poor decoupling, current starvation, supply noise from insufficient copper.
- Fixed layer per signal class: PFEIL-IPC07 ("Signal Integrity" section) routes all signals in a bank on one layer for a common reference plane; NXP-AN3951 s3.4.2.1 says do not change layers after fanout for DDR. The reported failure is assigning layers before the fanout is known (AMD-UG1099 "fixed locations"), not the fixed layer itself.
- Ignoring where each supply enters: [vendor] TI-PDN s4: the early DC analysis sets "the best available entry point for power"; s5 (p.12): "The bulk capacitors should be located near the point of entry of the supply entrance to the board."
- Dog-bone works at any pitch: [EDA] ALT-YAP: "the standard dog-bone fanout may no longer work due to tolerances, annular ring, and solder mask requirements." [EDA] ALT-PETERSON-WHICH (as extracted): "When ball density becomes so high that the pad pitch gets closer to 0.5 mm, dog bone fanout can no longer be used unless the drill size is reduced, sometimes below 8 mils."
- Fanning out unused pins: no primary source recommends it or warns against it. PFEIL-PCD08 Part 2 (as extracted) lists "30% to 50% of the BGA pins that will likely be assigned to power, ground or unused", so unused pins are part of the planning count.
- "Place ALL vias first!" is a chapter title in Phil's Lab #95 (PHILS-95, 2023); content not accessible: [unverified].

## 7. Numbers

(a) 0.8 mm, AMD-UG1099 "Recommended BGA Ball Pad, Via, and Trace Dimensions" (as extracted from an HTML table; verify against the page):
- Via pitch 31.40 mil; via drill 10 mil; via plating 19 mil; land pad 15.7 mil (0.40 mm); pad-to-via distance 22.27 mil.
- Between vias, routing distance R = 21 mil: one trace 4 mil with 8 mil spacing; two traces 3 mil with 5 mil spacing.
- Between pads, R = 15 mil: one trace 4 mil with 5 mil spacing; two traces 3 mil with 3 mil spacing (footnote: "3 mil pad-to-trace is not supported by all manufacturers").
- Text: "One or two traces can be routed in-between vias for 1.0 mm, 0.92 mm, and 0.80 mm pitch devices." At 0.5 mm: "It is not practical to route traces in-between vias spaced 0.5 mm apart"; use "Via-In-Pad technology for added pitch between vias."
- Internal check: the 0.8 and 0.92 mm rows satisfy 3·S2 + 2·W2 = R (21 and 26 mil). The 1.0 mm two-trace spacing as extracted (10 mil) gives 38 mil against R = 29, so that cell was probably misread.

(b) TI-ESC Table 3-1 (p.6), 17 x 17 mm, 0.65/0.8 mm pitch, VCA: via pad 18 mil; via hole 8 mil; breakout trace/space 4/4 mil; "Number of layers used for escape: 5"; BGA land pad 0.3 mm; recommended PCB layers 4 or 10; solder-resist clearance 0.07 mm max.

(c) NXP-HDG s3.2.2: pad 18 mil / drill 8 mil; s3.2: 16 mil pad with 20 mil solder-mask opening.

(d) [EDA] ALT-PETERSON-TYPES (as extracted, 2025/26): 0.8 mm dog-bone max via pad 20.8 mil; drill 12.8 mil (Class 2) / 10.8 mil (Class 3) at 4 mil clearance. Via-in-pad max pad 27.6 mil; drill 19.6 / 17.6 mil. "In other words, using these large vias in via-in-pad would double the number of layers required to fan out the BGA." "Below 0.5 mm pitch, microvias will be required..."

(e) Pitch thresholds, [EDA] ALT-PETERSON-RULES (as extracted): "Mechanically-drilled vias typically transfer into via-in-pad around 0.65mm pitch"; "Laser-drilled blind/buried via stacks can be used in dog bone fanout down to 0.5mm pitch"; "Below 0.5mm pitch: you will have to use via-in-pad fanout." Also ALT-PETERSON-WHICH: dog-bone "practically this will be used when the BGA pitch is larger than 0.5 mm to 0.75 mm".

(f) Rows per layer: [vendor] AMD-UG1099 (as extracted): one signal row per layer; "The exception to this is the outermost row, which allows two routes per layer"; necking the trace gives two rows (three on the outermost); "back drilling can prevent the ability to route more than one signal in-between pads and vias." [EDA] ALT-PETERSON-WHICH (as extracted): "One PCB layer is sufficient to route a two row thick square at the edge of the BGA. The next two row square deeper into the BGA requires its own signal layer." [EDA] ALT-PETERSON-TYPES: large via-in-pad vias "to provide room to route two rows of BGA pins per layer".

(g) Copper: AMD-UG1099 current per channel (0.8 / 0.92 / 1.0 mm): 0.27 / 0.51 / 0.67 A at 0.5 oz; 0.41 / 0.77 / 1.00 A at 1 oz. Per-mil rule: 0.05 A (0.5 oz), 0.075 A (1 oz). Drill-to-copper 8 mil standard, 6.5-8 mil advanced.

(h) PDN targets, TI-PDN Table 7-9 (AM62Px, VDD_CORE / VDDS_DDR, p.37): static max Reff 3 mOhm; frequency of interest 1 MHz; ZTARGET 12 mOhm (main row) with sub-rows 20 mOhm (1-20 MHz) and 40 mOhm (20-50 MHz); decoupling max loop inductance 1.5 nH. Example counts read from the text layer: 0.1 uF x5, 1 uF x16, 2.2 uF x1, 10 uF x2. Column alignment is ambiguous; verify in the PDF.

(i) Impedance-curve approach: [vendor] NXP-HDG s3.18 (p.68): "NXP recommends that a user's board be at or below the impedances curves shown" (example: VDD_ARM_CAP at 100 MHz, 0.065 Ohm).

(j) DERIVED, my arithmetic, not published. Assumes UG1099 geometry holds at 0.65 mm.
- Copper strip between two vias in one row = pitch - drill - 2 x drill-to-copper. This reproduces the UG1099 current-per-channel row at all three pitches. At 0.65 mm (25.6 mil): 10 mil drill with 8 mil drill-to-copper gives -0.4 mil (no copper); 8 mil drill with 8 mil gives 1.6 mil; 8 mil drill with 6.5 mil (advanced) gives 4.6 mil, about 0.23 A at 0.5 oz.
- Routing distance between vias R = pitch - drill (reproduces UG1099 R at 0.8/0.92/1.0 mm). At 0.65 mm: R = 15.6 mil (10 mil drill) or 17.6 mil (8 mil drill). One trace needs 2·S1 + W1: UG1099's 8/4 mil does not fit either case; with 5 mil spacing it fits only with the 8 mil drill (14 <= 17.6). Two traces need 3·S2 + 2·W2 <= R: this fits only with 8 mil drill and about 3 mil spacing (15-17 mil), which is the fabricator edge UG1099 warns about. Consistent with TI using channels (not between-ball vias) at 0.65 mm and with Altium moving to via-in-pad around 0.65 mm.

## 8. Where sources disagree

- Layer count first: NXP-AN3951, TI-PDN and AMD-UG1099 want it decided early. ALT-YAP puts the stack after ground/power planning and says signal layer count "will influence the number of plane layers".
- Through-hole fanout at 0.65 mm: TI-ESC shows a 0.65/0.8 mm package on PTH vias with channels (10 layers). ALT-PETERSON-RULES says mechanically drilled vias move to via-in-pad around 0.65 mm. UG1099 says between-via routing is impractical at 0.5 mm and recommends via-in-pad there. The via-in-pad threshold depends on the channel approach.
- Power/ground vias per ball: PFEIL-PCD08 (2008, as extracted) says fan out every power and ground pin. TI-ESC (2024) shares VSS vias inside pours. TI-PDN wants 1:1 for capacitor pins. A forum post says the i.MX6 reference shares vias on all power/ground pins; this is unverified (the NXP fanout figures are images, not text).
- Decoupling placement importance: TI and NXP want caps under the BGA or on the bottom within about 50 mil of power vias. BOG-SIJ calls "only under the BGA" possibly "hype" and says to measure. ALT-PETERSON-DECAP says with planes, cap placement matters much less for BGA.
- Swiss-cheese magnitude: BOG-SIJ gives about 50% more spreading inductance (35 mil holes on 50 mil grid). ALT-KNACK says no copper web at 0.8 mm with through-hole plane vias. Different pitch, hole and antipad, so not a direct contradiction, but the magnitude is disputed.
- Dog-bone limit: ALT-PETERSON-WHICH puts it near 0.5-0.75 mm; ALT-PETERSON-TYPES keeps dog-bone at 0.8 mm; ALT-YAP calls dog-bone standard up to 1 mm.
- Power vs DDR first: TI-ESC routes DDR first and power seventh, but reserves power space before medium/low nets; ALT-PETERSON-GND says place GND vias first. A sequencing difference, not a contradiction.
- Date effect: PFEIL-IPC07 (2007) projected HDI for above 2000 pins at 0.8 mm. TI-ESC (2024) shows 0.65/0.8 mm on a 10-layer PTH board without HDI.

## 9. What I could not find or read

- Pfeil's book ("BGA Breakouts and Routing", Mentor): the Parallax copy returned empty; Scribd copies not fetched; edition and date unclear (Altium cites a 2nd edition, 2010). Only PFEIL-IPC07 (2007 APEX paper) and PFEIL-PCD08 (2008 series) were read.
- Lee Ritchey: the 2007 Current Source piece not found; known only second-hand via ALT-KNACK's reference list.
- Rick Hartley: nothing BGA-specific found.
- Eric Bogatin: no BGA decoupling article found; only BOG-SIJ (2017).
- Robert Feranec: the 2016 webinar "Advanced PCB Layout - CPU, Memory & BGA Power Fanout" not found; forum posts only.
- Phil's Lab #95: chapter titles only (Power Fanout 16:06, Decoupling 18:24, "Place ALL vias first!" 20:28, 0.5 mm tips 21:48), no transcript.
- Microchip AC462 (PolarFire fanout): HTTP 403.
- Intel PDN guide 683073 (mounting inductance): redirects to a 404 page. A search snippet quoting about 0.5 nH for a 0402 part is unverified.
- AMD UG583 capacitor and antipad pages: fetch errors or generic text; UG1099 used instead.
- TI AM62Px PDN application note (cited by TI-ESC): not found.
- Altium ferrite-bead guide (file too large), Cadence HDI decoupling and antipad posts (listing pages only), Design007 antipad article: not verified.
- Small-rail neck-down width or length inside the field: no source found.
- "1 via per 1-2 balls": no source found.
- Channel direction relative to the supply entry: no source found (inference only).
- Traces-between-vias at 0.65 mm: no vendor table found (derived only, section 7j).
- Rockchip: no official public BGA layout guide surfaced (only third-party copies of an RK3288 guide; not used). Allwinner and MediaTek: not searched.
- A "60% signal / 40% power-ground" split seen in a search summary: not found in the Altium pages read. Do not use.

## 10. Source list

- [TI-ESC] Texas Instruments, "AM62Px Escape Routing for PCB Design", SPRAD96B, rev. B, Nov 2023 - Jan 2024. https://www.ti.com/lit/pdf/SPRAD96B . Read: PDF text layer. [vendor]
- [TI-PDN] Texas Instruments, "Sitara Processor Power Distribution Networks: Implementation and Analysis", SPRAC76H, rev. H (revised Oct 2025), 41 pp. https://www.ti.com/lit/pdf/sprac76h . Read: PDF text layer. [vendor]
- [TI-AM62P-SCH] Texas Instruments, "AM62P, AM62P-Q1 Processor Family Schematic, Design Guidelines and Review Checklist", SPRADN4B (Oct 2024, rev. Sep 2025). https://www.ti.com/lit/pdf/SPRADN4 . Read: PDF text layer. [vendor]
- [TI-AM64-HDC] Texas Instruments, "Hardware Design Considerations for Custom Board Using AM6442, AM6422, AM6412 and AM2434 Processor", SPRAD67 rev. D. https://www.ti.com/lit/pdf/SPRAD67 . Read: PDF text layer. [vendor]
- [NXP-HDG] NXP, "Hardware Development Guide for i.MX 6 ... Applications Processors", IMX6DQ6SDLHDG rev. 3, 06/2018, 116 pp. Community-hosted copy: https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/imx-processors/167183/1/IMX6DQ6SDLHDG.pdf (check against NXP's original). Read: PDF text layer. [vendor]
- [NXP-AN3951] NXP/Freescale, "i.MX Layout Recommendations", AN3951 rev. 1.0 (cover 9/2009; back page 09/2008). https://www.nxp.com/docs/en/application-note/AN3951.pdf . Read: PDF text layer. [vendor] (old, i.MX31-based; principles still apply).
- [AMD-UG1099] AMD (Xilinx), "Recommended Design Rules and Strategies for BGA Devices User Guide (UG1099)", 2025 revision (search snippet: v2.1, 24 Oct 2025). https://docs.amd.com/r/en-US/ug1099-bga-device-design-rules (sub-pages: General-BGA-and-PCB-Layout-Overview, Layer-Count-Optimization, Recommended-BGA-Ball-Pad-Via-and-Trace-Dimensions-for-1.0-mm-0.92-mm-0.8-mm-and-0.5-mm-Devices, Power-Delivery-to-the-FPGA). Read: summarising fetch (as extracted). [vendor]
- [PFEIL-IPC07] Charles Pfeil (Mentor Graphics), "BGA Breakout Challenges", IPC APEX 2007. https://www.electronics.org/system/files/technical_resource/E10%26S05_01.pdf . Read: PDF text layer. [EDA]
- [PFEIL-PCD08] Charles Pfeil, "Fanout Patterns", parts 1-4, Printed Circuit Design & Fab, dated 28 Mar 2008. https://pcdandf.com/pcdesign/index.php/2008-archive-articles/3555-fanout-patterns-parts-1-2-3-and-4 . Read: summarising fetch (as extracted). [EDA]
- [PFEIL-PCD08b] Charles Pfeil, "BGA Breakouts and Routing", PCD&F, 3 Jan 2008 (general; little usable). https://pcdandf.com/pcdesign/index.php/2008-archive-articles/3031-bga-breakouts-and-routing . [EDA]
- [ALT-YAP] Charley Yap (Altium), "How to Successfully Design With a BGA", created 27 Apr 2022, updated 21 Jul 2025. https://resources.altium.com/pcb-design-blog/how-to-successfully-design-a-bga . As extracted. [EDA]
- [ALT-PETERSON-RULES] Zachariah Peterson (Altium), "PCB Design Rules for Large BGA Fanout", created 11 Jan 2019, updated 21 May 2026. https://resources.altium.com/p/design-rules-to-fanout-a-large-bga . As extracted. [EDA]
- [ALT-PETERSON-ROUTING] Zachariah Peterson (Altium), "PCB Routing Tips: Navigating Your Way Through BGA Fanout Options", created 25 Sep 2018, updated 20 May 2026. https://resources.altium.com/p/pcb-routing-tips-navigating-your-way-through-bga-fanout-options . As extracted. [EDA]
- [ALT-PETERSON-TYPES] Zachariah Peterson (Altium), "How to Match PCB Via Types to BGA Pitch", created 17 Sep 2025, updated 29 Mar 2026. https://resources.altium.com/p/how-match-pcb-types-bga-pitch . As extracted. [EDA]
- [ALT-PETERSON-WHICH] Zachariah Peterson (Altium), "Which BGA pad and fanout strategy is right for your PCB", created 25 Sep 2022, updated 18 Jun 2023. https://resources.altium.com/p/which-bga-pad-and-fanout-strategy-right-your-pcb . As extracted. [EDA]
- [ALT-PETERSON-GND] Zachariah Peterson (Altium), "Ground Plane Connectivity in HDI PCBs Maintains Signal Integrity", created 16 Mar 2026. https://resources.altium.com/p/ground-plane-connectivity-hdi-pcbs-maintains-signal-integrity . As extracted. [EDA]
- [ALT-PETERSON-DECAP] Zachariah Peterson (Altium), "Decoupling Capacitor Connections: Traces or Vias?", created 14 Jan 2026, updated 16 May 2026. https://resources.altium.com/p/decoupling-capacitor-connections-traces-or-vias . As extracted. [EDA]
- [ALT-KNACK] Kella Knack (Speeding Edge; hosted on Altium), "Pad Stack Design and Fine Pitch Components, Part 2", created 2 Dec 2019, updated 16 Mar 2020. https://resources.altium.com/p/pad-stack-design-and-fine-pitch-components-part-2 . As extracted. [EDA/consultancy]
- [BOG-SIJ] Eric Bogatin, "How Bad are Swiss Cheese Planes?", Signal Integrity Journal, 9 May 2017. https://www.signalintegrityjournal.com/blogs/4-eric-bogatin-signal-integrity-journal-editor/post/427-how-bad-are-swiss-cheese-planes . As extracted. [practitioner]
- [FED-FORUM] FEDEVEL forum thread "2757 bga fanout" (posts 2016; robertferanec and others). https://fedevel.com/forum/beginners/2757-bga-fanout . As extracted. [forum]
- [PHILS-95] Philip Salmony (FEDEVEL), "BGA PCB Design Tips" (Phil's Lab #95), page dated 15 Feb 2023; chapter titles only. https://fedevel.com/blog/bga-pcb-design-tips-phils-lab-95 . [unverified]
- [PCBLIB-03] PCB Libraries, "Metric BGA Routing" (dated 12/14/2003, 6 pp.), hosted at https://physics.umd.edu/hep/HTR/sandwichRev2/Rev2Files/TP_MetricBGARouting.pdf . Read but not used: dimension text not reliably legible.
