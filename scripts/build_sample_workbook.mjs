import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";


const repoRoot = path.resolve(import.meta.dirname, "..");
const outputDir = path.join(repoRoot, "outputs", "risk_eda_poc");
const outputPath = path.join(outputDir, "major_infrastructure_risk_register.xlsx");

const NAVY = "#071522";
const PANEL = "#0D2233";
const PANEL2 = "#102A3D";
const INK = "#E8F0F5";
const MUTED = "#8FA7B6";
const TEAL = "#22D3B6";
const AMBER = "#F7B955";
const CORAL = "#FF6B6B";
const BLUE = "#58A6FF";
const LIGHT = "#EAF0F4";
const DARK_TEXT = "#17222B";

const columns = [
  "Project ID", "Project Name", "Risk ID", "Risk Title", "Risk Description", "Cause", "Risk Event", "Consequence",
  "Risk Class", "Direction", "Status", "Occurred", "Risk Owner", "Date Identified", "Last Review Date", "Next Review Date",
  "Risk Maturity (1-5)", "Project Phase", "Schedule Activity ID", "RBS Level 1", "RBS Level 2", "RBS Level 3",
  "Treatment Strategy", "Treatment Action", "Dependency Risk IDs", "Occurrence Model", "Inherent Probability", "Residual Probability",
  "Inherent Poisson Rate / Year", "Residual Poisson Rate / Year", "Inherent Cost Min", "Inherent Cost Most Likely", "Inherent Cost Max",
  "Residual Cost Min", "Residual Cost Most Likely", "Residual Cost Max", "Schedule Impact Days Min", "Schedule Impact Days Most Likely",
  "Schedule Impact Days Max", "Start Date Min", "Start Date Most Likely", "Start Date Max", "End Date Min", "End Date Most Likely",
  "End Date Max", "Contingency Allocation", "Actual Cost Impact", "Contingency Drawn", "Actual Start Date", "Actual End Date",
  "Base Estimate Link", "Risk Criticality Weight", "Was Emergent", "Expected Residual Cost", "Actual vs Expected Error",
];

const owners = ["Design Director", "Commercial Director", "Construction Director", "Environment Lead", "Stakeholder Director", "HSE Director", "Planning Director", "Project Controls Director"];

const riskDefs = [
  ["Design maturity drives quantity growth", "Incomplete design definition leaves quantities uncertain", "design quantities increase during detailed design", "earthworks and structures cost more than allowed", "Technical & Design", "Design Development", "Quantity Definition", "Design"],
  ["Geotechnical interpretation uncertainty", "Sparse ground investigation creates geotechnical uncertainty", "weaker ground conditions are confirmed", "foundation treatment and excavation cost increase", "Technical & Design", "Ground Conditions", "Geotechnical", "Construction"],
  ["Utilities records are incomplete", "Historic utility records contain gaps", "unmapped services are discovered", "design changes and service protection delay enabling works", "Technical & Design", "Interfaces", "Utilities", "Enabling Works"],
  ["Systems integration design rework", "Interface requirements between systems remain immature", "systems design packages conflict", "integration rework increases engineering effort and delays testing", "Technical & Design", "Systems", "Integration Design", "Testing & Commissioning"],
  ["Flood modelling assumptions change", "Catchment data and climate assumptions remain uncertain", "updated flood modelling increases design levels", "drainage and civil scope expand", "Technical & Design", "Design Development", "Hydrology", "Design"],
  ["Temporary works methodology variability", "Construction methodology is not fully developed", "temporary works quantities exceed the estimate", "site overhead and temporary works cost increase", "Technical & Design", "Constructability", "Temporary Works", "Construction"],
  ["Value engineering reduces retaining scope", "Alternative retaining solutions are technically feasible", "value engineering removes high-cost retaining elements", "capital cost and installation duration reduce", "Technical & Design", "Design Development", "Value Engineering", "Design", "Opportunity"],

  ["Steel supplier price escalation", "Global demand tightens structural steel supply", "supplier quotations exceed tender assumptions", "procurement cost increases", "Commercial & Supply Chain", "Market Capacity", "Steel Supply", "Procurement"],
  ["Tier-one contractor insolvency", "Contractor balance-sheet stress remains elevated", "the main contractor becomes financially distressed", "replacement procurement and mobilisation increase cost and delay", "Commercial & Supply Chain", "Counterparty", "Insolvency", "Construction"],
  ["Long-lead switchgear delivery", "Factory capacity for high-voltage equipment is constrained", "switchgear delivery misses the required date", "commissioning access and energisation are delayed", "Commercial & Supply Chain", "Market Capacity", "Long-lead Equipment", "Procurement"],
  ["Contract interpretation dispute", "Scope boundaries are ambiguous in contract documents", "a supplier submits a material variation claim", "commercial settlement increases outturn cost", "Commercial & Supply Chain", "Contract", "Claims", "Construction"],
  ["Labour subcontractor productivity", "Subcontract market capacity is constrained", "subcontract labour productivity is below estimate", "workface cost and schedule duration increase", "Commercial & Supply Chain", "Market Capacity", "Labour", "Construction"],
  ["Bulk materials alliance saving", "Aggregated demand creates purchasing leverage", "the project secures alliance pricing for bulk materials", "procurement cost reduces", "Commercial & Supply Chain", "Procurement Strategy", "Bulk Materials", "Procurement", "Opportunity"],
  ["Foreign equipment warranty gap", "Overseas supplier terms differ from project requirements", "warranty coverage excludes critical failures", "rectification and spares cost increase", "Commercial & Supply Chain", "Contract", "Warranty", "Testing & Commissioning"],

  ["Wet weather earthworks disruption", "Seasonal rainfall exceeds the planning allowance", "earthworks workfaces repeatedly close", "plant standby and recovery shifts increase cost", "Construction & Delivery", "Site Conditions", "Weather", "Construction", "Threat", "Poisson"],
  ["Tunnelling production rate uncertainty", "Ground behaviour and learning rates remain uncertain", "tunnel advance rates fall below the estimate", "direct cost and site overhead increase", "Construction & Delivery", "Productivity", "Tunnelling", "Construction"],
  ["Possession access is cancelled", "Rail access competes with operational priorities", "planned possession access is cancelled", "crews stand down and work is resequenced", "Construction & Delivery", "Access", "Possessions", "Construction", "Threat", "Poisson"],
  ["Concrete production variability", "Batch plant performance varies by shift", "concrete output is below the planned rate", "pours extend and labour cost increases", "Construction & Delivery", "Productivity", "Concrete", "Construction"],
  ["Crane availability interruptions", "Shared heavy-lift resources have limited redundancy", "critical crane availability is interrupted", "lifting operations and follow-on work are delayed", "Construction & Delivery", "Plant", "Cranes", "Construction", "Threat", "Poisson"],
  ["Early works packaging accelerates access", "A separable early works scope is available", "an early works package releases workfaces sooner", "later construction duration and preliminaries reduce", "Construction & Delivery", "Delivery Strategy", "Early Works", "Enabling Works", "Opportunity"],
  ["Rework from quality defects", "Inspection hold points are inconsistently applied", "installed work fails quality inspection", "demolition and rework increase cost", "Construction & Delivery", "Quality", "Rework", "Construction", "Threat", "Poisson"],
  ["Site logistics congestion", "Multiple contractors share constrained access routes", "logistics congestion restricts deliveries", "crew productivity falls and shifts extend", "Construction & Delivery", "Site Conditions", "Logistics", "Construction"],

  ["Environmental approval conditions expand", "Regulator expectations evolve during assessment", "approval conditions require additional mitigation", "environmental scope and monitoring cost increase", "Environment & Approvals", "Approvals", "Conditions", "Planning"],
  ["Contaminated soil is encountered", "Historic land use records are incomplete", "contaminated soil is discovered during excavation", "classification, haulage and disposal cost increase", "Environment & Approvals", "Contamination", "Soil", "Enabling Works"],
  ["Protected species seasonal exclusion", "Ecology surveys identify protected habitat", "seasonal exclusion restricts clearing", "work is resequenced and site overhead increases", "Environment & Approvals", "Ecology", "Protected Species", "Enabling Works"],
  ["Water discharge non-compliance event", "Treatment controls operate near capacity", "a discharge sample exceeds consent limits", "work stops for investigation and remediation", "Environment & Approvals", "Compliance", "Water", "Construction", "Threat", "Poisson"],
  ["Heritage find during excavation", "Subsurface heritage potential remains uncertain", "an archaeological item is uncovered", "excavation pauses for assessment and recovery", "Environment & Approvals", "Heritage", "Archaeology", "Construction"],
  ["Carbon design optimisation", "Low-carbon material alternatives become available", "design adopts lower-carbon construction materials", "whole-life carbon and procurement cost reduce", "Environment & Approvals", "Sustainability", "Carbon", "Design", "Opportunity"],

  ["Land acquisition settlement exceeds allowance", "Property valuations rise above the acquisition basis", "landowners reject initial settlement offers", "acquisition cost and access timing increase", "Stakeholder & Land", "Property", "Acquisition", "Planning"],
  ["Community noise objections", "Construction noise affects nearby residents", "community objections trigger additional controls", "acoustic treatment and restricted hours increase cost", "Stakeholder & Land", "Community", "Noise", "Construction"],
  ["Indigenous engagement changes route", "Cultural knowledge is identified through engagement", "route alignment requires local adjustment", "design rework and approvals take longer", "Stakeholder & Land", "Cultural Heritage", "Route", "Design"],
  ["Business disruption compensation", "Access changes affect adjacent businesses", "businesses claim disruption compensation", "stakeholder settlement cost increases", "Stakeholder & Land", "Community", "Business Impacts", "Construction"],
  ["Local workforce agreement", "Regional employment demand supports a coordinated agreement", "stakeholders agree a stable local workforce plan", "turnover and mobilisation cost reduce", "Stakeholder & Land", "Community", "Workforce", "Procurement", "Opportunity"],
  ["Land access licence renewal", "Temporary access depends on short-term licences", "a land access licence is not renewed on time", "crews remobilise and the workfront is delayed", "Stakeholder & Land", "Property", "Access Licence", "Enabling Works"],

  ["High-potential safety incident", "Concurrent high-risk work increases exposure", "a serious safety incident occurs", "work stops and investigation and recovery cost increase", "Safety & Assurance", "Safety", "High Potential Incident", "Construction"],
  ["Repeated minor safety events", "Workforce turnover weakens task familiarity", "minor safety events occur across workfaces", "lost time and supervision effort increase", "Safety & Assurance", "Safety", "Minor Incidents", "Construction", "Threat", "Poisson"],
  ["Independent assurance finding", "Evidence packs are incomplete at gate review", "assurance identifies a material compliance gap", "rework and approval delay increase", "Safety & Assurance", "Assurance", "Gate Finding", "Testing & Commissioning"],
  ["Fire-life-safety test failure", "Systems interfaces are not fully commissioned", "integrated fire test does not pass first time", "rectification and retesting delay opening", "Safety & Assurance", "Systems Assurance", "Fire Test", "Testing & Commissioning"],
  ["Safety-by-design workshop closes hazards", "Design teams can eliminate access hazards early", "safety-by-design decisions remove temporary protection needs", "construction cost and exposure reduce", "Safety & Assurance", "Safety", "Design Elimination", "Design", "Opportunity"],

  ["Design package approval delay", "Reviewer capacity is constrained", "design packages miss approval dates", "procurement and construction interfaces are delayed", "Schedule & Interfaces", "Design Interface", "Approvals", "Design"],
  ["Third-party utility relocation delay", "Utility owner resources are limited", "utility relocation is completed late", "civil workfaces and follow-on activities are delayed", "Schedule & Interfaces", "External Interface", "Utilities", "Enabling Works"],
  ["Rail timetable interface change", "Operational planning assumptions continue to evolve", "the future timetable changes access requirements", "commissioning sequence and possession strategy require rework", "Schedule & Interfaces", "Operational Interface", "Timetable", "Testing & Commissioning"],
  ["Late systems handover documents", "Multiple suppliers produce evidence on different schedules", "handover documents arrive after testing", "acceptance and operational readiness are delayed", "Schedule & Interfaces", "Handover", "Documentation", "Handover"],
  ["Interface events across work packages", "Package boundaries create repeated coordination points", "interface events require clarification and resequencing", "management effort and delay accumulate", "Schedule & Interfaces", "Package Interface", "Coordination", "Construction", "Threat", "Poisson"],
  ["Testing window is compressed", "Construction completion consumes planned float", "testing begins with a compressed window", "parallel testing raises resource cost and completion risk", "Schedule & Interfaces", "Commissioning Interface", "Testing Window", "Testing & Commissioning"],

  ["Construction wage escalation", "Labour market demand remains above forecast", "enterprise agreement rates exceed the estimate", "construction labour cost increases", "Market & Economic", "Inflation", "Labour Rates", "Construction"],
  ["Diesel price volatility", "Energy markets remain volatile", "diesel prices exceed the estimate during bulk earthworks", "plant operating cost increases", "Market & Economic", "Commodities", "Fuel", "Construction", "Threat", "Poisson"],
  ["Interest rate affects financing", "Financing assumptions are exposed to market rates", "interest rates remain above the business-case assumption", "financing and holding cost increase", "Market & Economic", "Financing", "Interest Rate", "Procurement"],
  ["Exchange rate on imported systems", "Imported systems are priced in foreign currency", "the exchange rate moves adversely before payment", "systems procurement cost increases", "Market & Economic", "Foreign Exchange", "Imported Systems", "Procurement"],
  ["Commodity hedge saving", "Procurement can lock key commodity prices", "a hedge fixes prices below the risk allowance", "material procurement cost reduces", "Market & Economic", "Commodities", "Hedging", "Procurement", "Opportunity"],
];

if (riskDefs.length !== 50) throw new Error(`Expected 50 risks, received ${riskDefs.length}`);

const phaseDates = {
  "Planning": [new Date("2023-01-01"), new Date("2023-12-31")],
  "Design": [new Date("2023-04-01"), new Date("2024-12-31")],
  "Procurement": [new Date("2024-01-01"), new Date("2025-09-30")],
  "Enabling Works": [new Date("2024-07-01"), new Date("2025-12-31")],
  "Construction": [new Date("2025-01-01"), new Date("2027-12-31")],
  "Testing & Commissioning": [new Date("2026-07-01"), new Date("2028-03-31")],
  "Handover": [new Date("2027-09-01"), new Date("2028-08-31")],
};

const addDays = (date, days) => new Date(date.getTime() + days * 86_400_000);
const round1000 = (value) => Math.round(value / 1000) * 1000;

function statusFor(index, phase, riskClass) {
  const contingent = riskClass === "Contingent Event";
  if (phase === "Planning") return index % 2 === 0 ? "Closed - Occurred" : "Closed - Did Not Occur";
  if (phase === "Design") return ["Closed - Occurred", "Closed - Did Not Occur", "Retired"][index % 3];
  if (phase === "Procurement") return ["Closed - Occurred", "Active", "Closed - Did Not Occur"][index % 3];
  if (phase === "Enabling Works") {
    if (contingent && index % 4 === 0) return "Closed - Occurred";
    if (contingent && index % 4 === 1) return "Closed - Did Not Occur";
    return index % 3 === 0 ? "Active" : "Open";
  }
  if (phase === "Construction") {
    if (contingent && index % 6 === 1) return "Closed - Occurred";
    if (contingent && index % 6 === 2) return "Closed - Did Not Occur";
    return index % 4 === 0 ? "Active" : "Open";
  }
  if (phase === "Testing & Commissioning" && contingent && index % 4 === 1) return "Closed - Occurred";
  return "Open";
}

const riskRows = riskDefs.map((def, index) => {
  const [title, cause, event, consequence, rbs1, rbs2, rbs3, phase, directionInput = "Threat", modelInput] = def;
  const riskClass = index % 3 === 0 ? "Inherent Uncertainty" : "Contingent Event";
  const direction = directionInput;
  const occurrenceModel = riskClass === "Inherent Uncertainty" ? "Always" : (modelInput || (index % 5 === 0 ? "Poisson" : "Bernoulli"));
  const [phaseStart, phaseEnd] = phaseDates[phase];
  const startMin = addDays(phaseStart, (index * 23) % 180);
  const startMl = addDays(startMin, 35 + (index % 3) * 15);
  const startMax = addDays(startMl, 45 + (index % 4) * 15);
  const endMin = addDays(startMin, 75 + (index % 5) * 20);
  const endMl = addDays(startMl, 130 + (index % 6) * 25);
  const endMaxCandidate = addDays(startMax, 240 + (index % 7) * 30);
  const endMax = endMaxCandidate > addDays(phaseEnd, 180) ? addDays(phaseEnd, 180) : endMaxCandidate;
  const scale = 280_000 + (index % 10) * 210_000 + Math.floor(index / 10) * 160_000;
  const inherentMin = round1000(scale * 0.45);
  const inherentMl = round1000(scale * (1.05 + (index % 3) * 0.18));
  const inherentMax = round1000(scale * (2.00 + (index % 4) * 0.25));
  const residualMin = round1000(inherentMin * (0.48 + (index % 2) * 0.08));
  const residualMl = round1000(inherentMl * (0.55 + (index % 3) * 0.05));
  const residualMax = round1000(inherentMax * (0.62 + (index % 2) * 0.06));
  const inherentProbability = occurrenceModel === "Poisson" ? null : (riskClass === "Inherent Uncertainty" ? 1 : Math.min(0.82, 0.22 + (index % 6) * 0.10));
  const residualProbability = occurrenceModel === "Poisson" ? null : (riskClass === "Inherent Uncertainty" ? 1 : Math.max(0.05, inherentProbability * (0.58 + (index % 3) * 0.07)));
  const inherentRate = occurrenceModel === "Poisson" ? 0.55 + (index % 4) * 0.28 : null;
  const residualRate = occurrenceModel === "Poisson" ? inherentRate * (0.52 + (index % 3) * 0.08) : null;
  const status = statusFor(index, phase, riskClass);
  const occurred = status === "Closed - Occurred" || status === "Active" ? "Yes" : (status === "Closed - Did Not Occur" || status === "Retired" ? "No" : "Unknown");
  const expectedCount = riskClass === "Inherent Uncertainty" ? 1 : (occurrenceModel === "Poisson" ? residualRate * Math.max(1, (endMax - startMin) / 31_557_600_000) : residualProbability);
  const pertMean = (residualMin + 4 * residualMl + residualMax) / 6;
  const sign = direction === "Opportunity" ? -1 : 1;
  const expected = sign * expectedCount * pertMean;
  const contingency = direction === "Opportunity" ? 0 : round1000(Math.max(expected, 0) * (0.98 + (index % 4) * 0.06));
  const actualFactor = 0.68 + (index % 6) * 0.17;
  const actual = status === "Closed - Occurred" ? round1000(sign * residualMl * actualFactor) : (status === "Active" ? round1000(sign * residualMl * 0.28) : 0);
  const drawn = direction === "Opportunity" ? 0 : (status === "Closed - Occurred" || status === "Active" ? Math.min(contingency, Math.max(0, actual)) : 0);
  const emergent = [9, 19, 29, 39, 49].includes(index) ? "Yes" : "No";
  const identified = emergent === "Yes" ? addDays(startMin, -10) : addDays(startMin, -(120 + (index % 5) * 60));
  const lastReview = status === "Open" || status === "Active" ? new Date("2026-06-30") : addDays(startMl, 30);
  const nextReview = status === "Open" || status === "Active" ? ([14, 24, 34, 44].includes(index) ? new Date("2026-07-31") : new Date("2026-09-30")) : null;
  const actualStart = occurred === "Yes" ? startMl : null;
  const actualEnd = status === "Closed - Occurred" ? endMl : null;
  const strategy = direction === "Opportunity" ? "Exploit" : ["Treat", "Transfer", "Tolerate"][index % 3];
  const action = direction === "Opportunity"
    ? `Assign an owner to capture and validate the ${rbs3.toLowerCase()} benefit.`
    : `Complete the planned ${rbs3.toLowerCase()} control and confirm residual assumptions at the next review.`;
  const dependency = index > 1 && index % 7 === 0 ? `R-${String(index).padStart(3, "0")}` : "";
  const scheduleMin = direction === "Opportunity" ? 1 : 2 + (index % 5) * 2;
  const scheduleMl = scheduleMin + 5 + (index % 6) * 3;
  const scheduleMax = scheduleMl + 12 + (index % 7) * 5;
  const owner = owners[["Technical & Design", "Commercial & Supply Chain", "Construction & Delivery", "Environment & Approvals", "Stakeholder & Land", "Safety & Assurance", "Schedule & Interfaces", "Market & Economic"].indexOf(rbs1)];
  const description = `Because ${cause.toLowerCase()}, there is a risk that ${event}, resulting in ${consequence}.`;
  return [
    "MIP-001", "HarbourLink Eastern Corridor Upgrade", `R-${String(index + 1).padStart(3, "0")}`, title, description, cause, event, consequence,
    riskClass, direction, status, occurred, owner, identified, lastReview, nextReview, 2 + (index % 4), phase, `ACT-${phase.replace(/[^A-Z]/gi, "").slice(0, 4).toUpperCase()}-${String(index + 1).padStart(3, "0")}`,
    rbs1, rbs2, rbs3, strategy, action, dependency, occurrenceModel, inherentProbability, residualProbability, inherentRate, residualRate,
    inherentMin, inherentMl, inherentMax, residualMin, residualMl, residualMax, scheduleMin, scheduleMl, scheduleMax,
    startMin, startMl, startMax, endMin, endMl, endMax, contingency, actual, drawn, actualStart, actualEnd,
    `WBS-${1 + (index % 7)}.${1 + (index % 5)}.${1 + (index % 4)}`, 0.25 + (index % 4) * 0.2, emergent, null, null,
  ];
});

const workbook = Workbook.create();
workbook.comments.setSelf({ displayName: "User" });
const summary = workbook.worksheets.add("Register Summary");
const register = workbook.worksheets.add("Risk Register");
const phases = workbook.worksheets.add("Phase Dates");
const dictionary = workbook.worksheets.add("Data Dictionary");
const sources = workbook.worksheets.add("Sources");

for (const sheet of [summary, register, phases, dictionary, sources]) sheet.showGridLines = false;

summary.getRange("A1:H1").merge();
summary.getRange("A1").values = [["HarbourLink Eastern Corridor Upgrade · Risk Register Summary"]];
summary.getRange("A1:H1").format = { fill: NAVY, font: { color: INK, bold: true, size: 18 }, rowHeight: 34, verticalAlignment: "center" };
summary.getRange("A3:A9").values = [["Risk count"], ["Inherent uncertainty"], ["Contingent events"], ["Contingency allocation"], ["Contingency drawn"], ["Contingency spent"], ["Settled risks"]];
summary.getRange("B3").formulas = [["=COUNTA('Risk Register'!$C$5:$C$54)"]];
summary.getRange("B4").formulas = [["=COUNTIF('Risk Register'!$I$5:$I$54,\"Inherent Uncertainty\")"]];
summary.getRange("B5").formulas = [["=COUNTIF('Risk Register'!$I$5:$I$54,\"Contingent Event\")"]];
summary.getRange("B6").formulas = [["=SUM('Risk Register'!$AT$5:$AT$54)"]];
summary.getRange("B7").formulas = [["=SUM('Risk Register'!$AV$5:$AV$54)"]];
summary.getRange("B8").formulas = [["=IFERROR(B7/B6,0)"]];
summary.getRange("B9").formulas = [["=COUNTIF('Risk Register'!$K$5:$K$54,\"Closed - Occurred\")+COUNTIF('Risk Register'!$K$5:$K$54,\"Closed - Did Not Occur\")+COUNTIF('Risk Register'!$K$5:$K$54,\"Retired\")"]];
summary.getRange("A3:B9").format = { fill: "#F4F7F9", font: { color: DARK_TEXT }, borders: { preset: "outside", style: "thin", color: "#CBD5DC" } };
summary.getRange("A3:A9").format.font = { bold: true, color: "#455A67" };
summary.getRange("B3:B5").format.numberFormat = "#,##0";
summary.getRange("B6:B7").format.numberFormat = '"A$"#,##0';
summary.getRange("B8").format.numberFormat = "0%";
summary.getRange("B9").format.numberFormat = "#,##0";
summary.getRange("A11:D11").values = [["Project phase", "Expected residual cost", "Actual cost impact", "Contingency allocation"]];
const phaseNames = Object.keys(phaseDates);
summary.getRange(`A12:A${11 + phaseNames.length}`).values = phaseNames.map((phase) => [phase]);
for (let row = 12; row < 12 + phaseNames.length; row += 1) {
  summary.getRange(`B${row}`).formulas = [[`=SUMIF('Risk Register'!$R$5:$R$54,A${row},'Risk Register'!$BB$5:$BB$54)`]];
  summary.getRange(`C${row}`).formulas = [[`=SUMIF('Risk Register'!$R$5:$R$54,A${row},'Risk Register'!$AU$5:$AU$54)`]];
  summary.getRange(`D${row}`).formulas = [[`=SUMIF('Risk Register'!$R$5:$R$54,A${row},'Risk Register'!$AT$5:$AT$54)`]];
}
summary.getRange(`A11:D${11 + phaseNames.length}`).format.borders = { preset: "inside", style: "thin", color: "#D7E0E5" };
summary.getRange("A11:D11").format = { fill: PANEL2, font: { color: INK, bold: true }, wrapText: true };
summary.getRange(`B12:D${11 + phaseNames.length}`).format.numberFormat = '"A$"#,##0';
summary.getRange("A3:A18").format.columnWidth = 28;
summary.getRange("B3:D18").format.columnWidth = 22;
summary.getRange("F3:H9").merge();
summary.getRange("F3").values = [["Model intent\n\nThis workbook is a synthetic, upload-ready risk register. It separates inherent uncertainty from contingent events; Poisson models repeat frequency and Beta-PERT models severity and timing. The Streamlit app recomputes all analytical fields and does not rely on workbook formula caching."]];
summary.getRange("F3:H9").format = { fill: PANEL, font: { color: INK }, wrapText: true, verticalAlignment: "top", borders: { preset: "outside", style: "thin", color: "#29475A" } };
summary.getRange("F3:H9").format.columnWidth = 18;
const phaseChart = summary.charts.add("bar", summary.getRange(`A11:D${11 + phaseNames.length}`));
phaseChart.title = "Risk cost by project phase (A$)";
phaseChart.hasLegend = true;
phaseChart.yAxis = { numberFormatCode: '"A$"#,##0' };
phaseChart.setPosition("F10", "N28");
summary.freezePanes.freezeRows(1);

register.getRange("A1:L1").merge();
register.getRange("A1").values = [["HarbourLink Eastern Corridor Upgrade · Synthetic Risk Register"]];
register.getRange("A2:L2").merge();
register.getRange("A2").values = [["50 synthetic risks for Streamlit proof-of-concept analysis. Input fields are white; derived formula fields are teal. Amounts are nominal A$ for demonstration only."]];
register.getRange("A1:L1").format = { fill: NAVY, font: { color: INK, bold: true, size: 17 }, rowHeight: 32, verticalAlignment: "center" };
register.getRange("A2:L2").format = { fill: PANEL, font: { color: MUTED, italic: true }, rowHeight: 28, verticalAlignment: "center" };
register.getRange("A4:BC4").values = [columns];
register.getRange("A4:BC4").format = { fill: PANEL2, font: { color: INK, bold: true }, wrapText: true, rowHeight: 44, verticalAlignment: "center", borders: { preset: "outside", style: "thin", color: "#2B4A5E" } };
register.getRange("A5:BC54").values = riskRows;
for (let row = 5; row <= 54; row += 1) {
  register.getRange(`BB${row}`).formulas = [[`=IF(J${row}=\"Opportunity\",-1,1)*IF(I${row}=\"Inherent Uncertainty\",1,IF(Z${row}=\"Poisson\",AD${row}*MAX(1,AS${row}-AN${row})/365.25,AB${row}))*((AH${row}+4*AI${row}+AJ${row})/6)`]];
  register.getRange(`BC${row}`).formulas = [[`=IF(OR(K${row}=\"Closed - Occurred\",K${row}=\"Closed - Did Not Occur\",K${row}=\"Retired\"),AU${row}-BB${row},\"\")`]];
}
register.getRange("A5:BC54").format = { fill: "#FFFFFF", font: { color: DARK_TEXT, size: 9 }, verticalAlignment: "top" };
register.getRange("BB5:BC54").format = { fill: "#DDF7F2", font: { color: "#0D5A4E", bold: true } };
register.getRange("E5:H54").format.wrapText = true;
register.getRange("X5:X54").format.wrapText = true;
register.getRange("A5:BC54").format.rowHeight = 54;
register.getRange("A:A").format.columnWidth = 12;
register.getRange("B:B").format.columnWidth = 29;
register.getRange("C:C").format.columnWidth = 10;
register.getRange("D:D").format.columnWidth = 34;
register.getRange("E:E").format.columnWidth = 58;
register.getRange("F:H").format.columnWidth = 36;
register.getRange("I:M").format.columnWidth = 19;
register.getRange("N:P").format.columnWidth = 15;
register.getRange("Q:S").format.columnWidth = 18;
register.getRange("T:V").format.columnWidth = 25;
register.getRange("W:Y").format.columnWidth = 28;
register.getRange("Z:AD").format.columnWidth = 18;
register.getRange("AE:AM").format.columnWidth = 19;
register.getRange("AN:AS").format.columnWidth = 17;
register.getRange("AT:AV").format.columnWidth = 20;
register.getRange("AW:AX").format.columnWidth = 17;
register.getRange("AY:BC").format.columnWidth = 21;
register.getRange("N5:P54").format.numberFormat = "yyyy-mm-dd";
register.getRange("AN5:AS54").format.numberFormat = "yyyy-mm-dd";
register.getRange("AW5:AX54").format.numberFormat = "yyyy-mm-dd";
register.getRange("AA5:AB54").format.numberFormat = "0%";
register.getRange("AC5:AD54").format.numberFormat = "0.00";
register.getRange("AE5:AJ54").format.numberFormat = '"A$"#,##0';
register.getRange("AK5:AM54").format.numberFormat = "0.0";
register.getRange("AT5:AV54").format.numberFormat = '"A$"#,##0';
register.getRange("AZ5:AZ54").format.numberFormat = "0%";
register.getRange("BB5:BC54").format.numberFormat = '"A$"#,##0';
register.getRange("I5:I54").dataValidation = { rule: { type: "list", values: ["Inherent Uncertainty", "Contingent Event"] } };
register.getRange("J5:J54").dataValidation = { rule: { type: "list", values: ["Threat", "Opportunity"] } };
register.getRange("K5:K54").dataValidation = { rule: { type: "list", values: ["Open", "Active", "Closed - Occurred", "Closed - Did Not Occur", "Retired"] } };
register.getRange("L5:L54").dataValidation = { rule: { type: "list", values: ["Yes", "No", "Unknown"] } };
register.getRange("W5:W54").dataValidation = { rule: { type: "list", values: ["Treat", "Transfer", "Tolerate", "Terminate", "Exploit"] } };
register.getRange("Z5:Z54").dataValidation = { rule: { type: "list", values: ["Always", "Bernoulli", "Poisson"] } };
register.getRange("BA5:BA54").dataValidation = { rule: { type: "list", values: ["Yes", "No"] } };
register.getRange("K5:K54").conditionalFormats.add("containsText", { text: "Closed", format: { fill: "#DDF7F2", font: { color: "#0D5A4E" } } });
register.getRange("K5:K54").conditionalFormats.add("containsText", { text: "Active", format: { fill: "#FFF1D5", font: { color: "#8A5700" } } });
register.getRange("J5:J54").conditionalFormats.add("containsText", { text: "Opportunity", format: { fill: "#E5F0FF", font: { color: "#1C5FA8" } } });
register.tables.add("A4:BC54", true, "RiskRegisterTable").style = "TableStyleMedium2";
register.freezePanes.freezeRows(4);
register.freezePanes.freezeColumns(3);
workbook.comments.addThread({ cell: register.getRange("BB4") }, "Formula-derived probability-weighted residual cost. The Streamlit app recomputes this value and uses Monte Carlo rather than the formula for percentiles.");

phases.getRange("A1:D1").merge();
phases.getRange("A1").values = [["Project phase reference dates"]];
phases.getRange("A1:D1").format = { fill: NAVY, font: { color: INK, bold: true, size: 16 }, rowHeight: 30 };
phases.getRange("A3:D3").values = [["Project Phase", "Planned Start", "Planned Finish", "Purpose"]];
phases.getRange("A4:D10").values = phaseNames.map((phase) => [phase, phaseDates[phase][0], phaseDates[phase][1], "Reference window for the synthetic demonstration project"]);
phases.getRange("A3:D3").format = { fill: PANEL2, font: { color: INK, bold: true } };
phases.getRange("B4:C10").format.numberFormat = "yyyy-mm-dd";
phases.getRange("A3:D10").format.borders = { preset: "inside", style: "thin", color: "#D7E0E5" };
phases.getRange("A:D").format.columnWidth = 24;
phases.getRange("D:D").format.columnWidth = 54;

const definitions = {
  "Risk Class": "Inherent Uncertainty is continuous variability that is always sampled; Contingent Event is a discrete event.",
  "Occurrence Model": "Always for inherent uncertainty, Bernoulli for a one-off event, or Poisson for repeat event frequency.",
  "Inherent Probability": "Pre-treatment one-off occurrence probability; enter as a decimal between zero and one.",
  "Residual Probability": "Post-treatment one-off occurrence probability used by the current simulation.",
  "Poisson Rate / Year": "Expected repeat event count per year, not the probability that at least one event occurs.",
  "Cost Min / Most Likely / Max": "Three-point impact magnitude used to parameterise a Beta-PERT distribution.",
  "Schedule Impact Days": "Three-point schedule severity before the optional criticality weight. This does not replace network propagation.",
  "Start / End Date ranges": "Three-point windows used to sample timing and spread cost across months.",
  "Contingency Allocation": "Risk-specific allocation. The model compares remaining allocation with simulated remaining net impact.",
  "Actual Cost Impact": "Realised cost impact to date; benefits are negative. Closed non-occurrence is zero.",
  "Contingency Drawn": "Amount of allocated contingency already drawn or spent.",
  "Risk Criticality Weight": "Indicative 0–1 schedule weighting only; not a critical-path calculation.",
  "Was Emergent": "Yes when the risk was not reasonably visible at the planned identification point.",
};
dictionary.getRange("A1:E1").merge();
dictionary.getRange("A1").values = [["Data dictionary · standard risk register template"]];
dictionary.getRange("A1:E1").format = { fill: NAVY, font: { color: INK, bold: true, size: 16 }, rowHeight: 30 };
dictionary.getRange("A3:E3").values = [["Field", "Required by app", "Data type", "Definition / modelling use", "Example"]];
const dateNames = new Set(["Date Identified", "Last Review Date", "Next Review Date", "Start Date Min", "Start Date Most Likely", "Start Date Max", "End Date Min", "End Date Most Likely", "End Date Max", "Actual Start Date", "Actual End Date"]);
const numericNames = new Set(columns.filter((name) => /Probability|Rate|Cost|Days|Allocation|Drawn|Maturity|Weight|Error/.test(name)));
const requiredNames = new Set(["Risk ID", "Risk Title", "Risk Description", "Risk Class", "Direction", "Status", "Project Phase", "RBS Level 1", "RBS Level 2", "RBS Level 3", "Occurrence Model", "Residual Cost Min", "Residual Cost Most Likely", "Residual Cost Max", "Start Date Min", "Start Date Most Likely", "Start Date Max", "End Date Min", "End Date Most Likely", "End Date Max", "Contingency Allocation"]);
const dictionaryRows = columns.map((name, index) => {
  let definition = definitions[name] || "Standard identification, governance, classification or audit field used in the risk register.";
  if (name.includes("Poisson Rate")) definition = definitions["Poisson Rate / Year"];
  if (name.includes("Cost Min") || name.includes("Cost Most Likely") || name.includes("Cost Max")) definition = definitions["Cost Min / Most Likely / Max"];
  if (name.includes("Schedule Impact Days")) definition = definitions["Schedule Impact Days"];
  if (name.includes("Start Date") || name.includes("End Date")) definition = definitions["Start / End Date ranges"];
  const type = dateNames.has(name) ? "Date" : (numericNames.has(name) ? "Number" : "Text");
  const example = riskRows[0][index] instanceof Date ? riskRows[0][index] : riskRows[0][index] ?? "";
  return [name, requiredNames.has(name) ? "Yes" : "Recommended", type, definition, example];
});
dictionary.getRange(`A4:E${3 + dictionaryRows.length}`).values = dictionaryRows;
for (let index = 0; index < columns.length; index += 1) {
  const row = index + 4;
  const name = columns[index];
  if (dateNames.has(name)) dictionary.getRange(`E${row}`).format.numberFormat = "yyyy-mm-dd";
  if (name.includes("Probability") || name.includes("Weight")) dictionary.getRange(`E${row}`).format.numberFormat = "0%";
  if (name.includes("Cost") || name.includes("Allocation") || name.includes("Drawn") || name.includes("Error")) dictionary.getRange(`E${row}`).format.numberFormat = '"A$"#,##0';
  if (name.includes("Rate / Year")) dictionary.getRange(`E${row}`).format.numberFormat = "0.00";
}
dictionary.getRange("A3:E3").format = { fill: PANEL2, font: { color: INK, bold: true }, wrapText: true };
dictionary.getRange(`A4:E${3 + dictionaryRows.length}`).format = { font: { color: DARK_TEXT, size: 9 }, verticalAlignment: "top" };
dictionary.getRange(`D4:D${3 + dictionaryRows.length}`).format.wrapText = true;
dictionary.getRange("A:A").format.columnWidth = 33;
dictionary.getRange("B:C").format.columnWidth = 18;
dictionary.getRange("D:D").format.columnWidth = 66;
dictionary.getRange("E:E").format.columnWidth = 34;
dictionary.getRange(`A4:E${3 + dictionaryRows.length}`).format.rowHeight = 38;
dictionary.freezePanes.freezeRows(3);

const sourceRows = [
  ["Australian Government Guidance Note 3A — Probabilistic contingency estimation", "https://investment.infrastructure.gov.au/sites/default/files/documents/guidance-note-3A-probabilistic-cost-estimation-v2.pdf", "Inherent ranges, contingent risks, Monte Carlo, Beta-PERT and materiality screening."],
  ["UK Infrastructure and Projects Authority — Cost Estimating Guidance", "https://www.gov.uk/government/publications/cost-estimating-guidance/cost-estimating-guidance", "Risk-register likelihood, impact, mitigation, dependencies, assumptions, cost justification and decision reporting."],
  ["HM Treasury Orange Book — Management of Risk", "https://www.gov.uk/government/publications/orange-book/the-orange-book-management-of-risk-principles-and-concepts", "Common criteria, risk taxonomy, treatment, monitoring, ownership and limitations."],
  ["ONS example risk-register headings", "https://www.ons.gov.uk/aboutus/transparencyandgovernance/freedomofinformationfoi/riskregisterinformation", "Identification, cause-event-impact, ownership, treatment, dates and contingency-plan fields."],
  ["NumPy Poisson sampling", "https://numpy.org/doc/stable/reference/random/generated/numpy.random.Generator.poisson.html", "Repeat event count sampling from an expected rate over a fixed interval."],
  ["SciPy beta distribution", "https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.beta.html", "Beta distribution calculations used for PERT sampling and Bayesian credible intervals."],
];
sources.getRange("A1:C1").merge();
sources.getRange("A1").values = [["Primary guidance and technical references"]];
sources.getRange("A1:C1").format = { fill: NAVY, font: { color: INK, bold: true, size: 16 }, rowHeight: 30 };
sources.getRange("A3:C3").values = [["Source", "URL", "How it informed the template"]];
sources.getRange("A4:C9").values = sourceRows;
sources.getRange("A3:C3").format = { fill: PANEL2, font: { color: INK, bold: true } };
sources.getRange("A4:C9").format = { font: { color: DARK_TEXT }, wrapText: true, verticalAlignment: "top" };
sources.getRange("A:A").format.columnWidth = 46;
sources.getRange("B:B").format.columnWidth = 90;
sources.getRange("C:C").format.columnWidth = 62;
sources.getRange("A4:C9").format.rowHeight = 52;

await fs.mkdir(outputDir, { recursive: true });
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);

const summaryCheck = await workbook.inspect({ kind: "table", range: "Register Summary!A1:D18", include: "values,formulas", tableMaxRows: 20, tableMaxCols: 6 });
const registerCheck = await workbook.inspect({ kind: "table", range: "Risk Register!A4:BC8", include: "values,formulas", tableMaxRows: 8, tableMaxCols: 55, maxChars: 9000 });
const errorCheck = await workbook.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A", options: { useRegex: true, maxResults: 300 }, summary: "final formula error scan" });
const summaryPreview = await workbook.render({ sheetName: "Register Summary", range: "A1:N28", scale: 1.2, format: "png" });
const registerPreview = await workbook.render({ sheetName: "Risk Register", range: "A1:L12", scale: 1.1, format: "png" });
const phasePreview = await workbook.render({ sheetName: "Phase Dates", range: "A1:D10", scale: 1.2, format: "png" });
const dictionaryPreview = await workbook.render({ sheetName: "Data Dictionary", range: "A1:E18", scale: 1.0, format: "png" });
const sourcesPreview = await workbook.render({ sheetName: "Sources", range: "A1:C9", scale: 1.0, format: "png" });
await fs.writeFile(path.join(outputDir, "register_summary_preview.png"), new Uint8Array(await summaryPreview.arrayBuffer()));
await fs.writeFile(path.join(outputDir, "risk_register_preview.png"), new Uint8Array(await registerPreview.arrayBuffer()));
await fs.writeFile(path.join(outputDir, "phase_dates_preview.png"), new Uint8Array(await phasePreview.arrayBuffer()));
await fs.writeFile(path.join(outputDir, "data_dictionary_preview.png"), new Uint8Array(await dictionaryPreview.arrayBuffer()));
await fs.writeFile(path.join(outputDir, "sources_preview.png"), new Uint8Array(await sourcesPreview.arrayBuffer()));
console.log(summaryCheck.ndjson);
console.log(registerCheck.ndjson);
console.log(errorCheck.ndjson);
console.log(outputPath);
