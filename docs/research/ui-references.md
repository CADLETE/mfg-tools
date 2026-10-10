# UI references: Elecbits XOR, PCBWay, JLCPCB

Collected October 2026 for the PCB quote tool redesign. The owner asked for "the same quality and the same detailing" as these three. They are third-party products: the screenshots are internal reference only and must not be published. We copy patterns (layout, density, interaction), never artwork, text or branding.

## Findings
Screenshots are in `docs/research/ui-refs/`: `xor-new-pcb-1..8.png` are the owner's screenshots of the logged-in XOR page `xor.elecbits.in/pcb/new` (top to bottom of the page); `pcbway-1..3.png`, `jlc-home-1.png`, `jlc-quote-1..2.png`, `elecbits-1..2.png` were taken by us in October 2026.

### Elecbits XOR (`/pcb/new`): the model the owner wants
- **Shell:** black left sidebar with blue icon tiles (Home, New Project, My Projects, Billing/Finance, XOR for B2B, Engineering Solutions, Consult Expert, Contact Us, Logout). It collapses to an icon rail when scrolling. Light grey page, white rounded cards with soft shadow, blue accent, big bold page title with a one-line subtitle ("Upload and configure your PCB specifications").
- **Two columns:** left card "Gerber Files" with a dashed drop zone ("Drop file here or browse", "Only .zip files accepted. Max size 100 MB", a "secure and confidential" note and a guidelines link). Right: a stack of **collapsible section cards**, each with a bold title and a chevron:
  1. *Project Information*: Project Name (required), Project Type (select), Additional Notes, Product Type chips with small icons (Industrial/Consumer Electronics, Aerospace, Medical).
  2. *Board Configuration*: **Base Material as photo tiles** (FR-4 "Most common", Flex "Polyimide flexible PCB", Aluminum "Metal core PCB (MCPCB)", Copper Core "High thermal copper-base PCB", Rogers "High-frequency laminate", PTFE Teflon "Low-loss RF material"); Number of Layers chips 1, 2, 4, "More" menu; Material Type chip grid (FR4 TG135, FR4 TG155, Nan Ya NP-140F, KB6164-TG135, Nan Ya NP-155F, KB-6165-TG155, S1141 TG140, S1000H TG155, FR4 TG170, Shengyi S1000-2M-TG170); Different Design chips 1, 2, 4, custom; PCB Qty box; Board Dimensions as one split box (Board Width X | Board Length Y); Stackup toggle; PCB Thickness select; Surface Finish chips with a small board picture (HASL with lead, LeadFree HASL, ENIG).
  3. *Electrical and Surface*: Copper Weight with a **cut-away illustration** next to Outer (1 oz, 2 oz) and Inner (0.5, 1, 2 oz, greyed out for 2-layer boards); Impedance Control toggle that reveals an Ohm input; Board Outline Tolerance chips (plus or minus 0.2 mm Regular, plus or minus 0.1 mm Precision); PCB Colour and Silkscreen Colour as a colour-dot button with a menu.
  4. *Vias and Drill Structure*: Via Covering as **picture chips** (Plugged, Untented, Tented, Epoxy Filled and Capped, Copper Paste Filled and Capped); Min Drill Size and Via Plating Method pair with a small diagram; grey information notes that explain automatic upgrades ("High-precision 0.15 mm vias ... 4-wire Kelvin Test and FR4 Tg155 are automatically selected").
  5. *Edge and Mechanical Features*: toggles with photos: Gold Fingers (reveals Beveling No, 30, 45), Castellated Holes (reveals edge count 1 to 4), Backdrill, Edge Plating, Blind Slots; Press-Fit Hole chips (No, Yes with tolerance).
  6. *Testing, Quality and Identification*: Electrical Test (Flying Probe Fully Test), 4-Wire Kelvin Test (Yes/No), Appearance Quality (IPC Class 2 Standard, Superb Quality), Inspection Report (No, Final Inspection, Electrical Test, RoHS Test), Silkscreen Technology (Ink-jet/Screen Printing, High-precision), UL Marking (Yes/No).
  7. *Packaging and Handling*: toggles Paper between PCBs and Blank Box; **Confirm Production File** (Yes/No); Delivery Format (Single PCB, Panel by Customer); Box Type (With Company logo, Blank Box); Mark on PCB (Remove Mark, Order Number); Delivery (Standard, Express); PCB Remark textarea.
  - A large full-width **Create Project** button at the end (greyed until valid).
- **Interaction details to copy:** selected chip = blue border plus a small check in a triangle at the top-right corner; disabled chips are greyed (inner copper on 2 layers); a toggle reveals its sub-options; a short grey info box explains consequences; sub-options only appear when relevant.

### PCBWay (`pcbway.com/orderonline.aspx`)
Step tracker (Online Quote, Upload Gerber File, Payment, Fabrication, Shipment, Confirm and Review); product tiles with pictures; one white card of **label-left, chip-right** rows with no dropdowns; selected chip = green border and tick corner; colour squares on mask and silkscreen chips; material tiles with pictures; diagrams beside track/spacing, hole size, copper; green "?" help per label; "Customized Services and Advanced Options" folded; sticky right price panel ("Please click on Calculate"); optional SMD stencil and assembly sections as checkbox cards.

### JLCPCB (`jlcpcb.com`, `cart.jlcpcb.com/quote`)
Dark premium hero with a product photo and an **inline quick-quote bar** (layers, size, quantity, "Get Instant Quote"); quote page opens with a big blue "Add gerber file" strip ("Only accept zip or rar, Max 100 MB", "All uploads are secure and confidential"); material tiles with pictures; layer chips with a gold "High Precision PCB" band; colour dots on PCB colour chips; "High-spec Options" collapsible; sticky right panel with Charge Details, Build Time radio (2 days, 24 hours), Calculated Price, Save to Cart, Shipping Estimate and Coupons. A **Confirm Production file** option exists here too, matching our confirmation principle.

## What we take from each
- XOR: sectioned collapsible cards, left rail shell, two-column layout with the Gerber card on the left, picture tiles for material and via covering, toggles that reveal sub-options, grey consequence notes, **Confirm Production File** and delivery options, a single big final button.
- PCBWay: label-left chip-right density, no dropdowns, colour squares, folded advanced options, the tiny "?" help.
- JLCPCB: dark premium start screen with a quick-quote bar, upload as the first strip, the sticky right summary, the build-time radio.
- Ours on top: the **rotatable 3D board**, and the green/yellow/red confirm-every-value model (D1 to D12), which none of them has.


## What we take from each
- **XOR:** sectioned collapsible cards, left rail shell, two-column layout with the Gerber card on the left, picture tiles for material and via covering, toggles that reveal sub-options, grey consequence notes, Confirm Production File and delivery options, one big final button.
- **PCBWay:** label-left chip-right density, no dropdowns, colour squares, folded advanced options, the small "?" help.
- **JLCPCB:** dark premium start screen with a quick-quote bar, upload as the first strip, the sticky right summary, the build-time radio.
- **Ours on top:** a rotatable 3D board, and the green/yellow/red confirm-every-value model (docs/DEVELOPMENT_PLAN.md D1 to D12), which none of the three has.
