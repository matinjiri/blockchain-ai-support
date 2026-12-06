import fs from "node:fs/promises";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const [expectedPath, actualPath, target, previewDir] = process.argv.slice(2);
const expected = JSON.parse(await fs.readFile(expectedPath, "utf8"));
const actual = JSON.parse(await fs.readFile(actualPath, "utf8"));
const resultByCase = new Map(actual.answers.map(row => [row.case_id, row]));
const categories = {
  status: "Transaction status",
  failure: "Transaction failure diagnosis",
  "chain-info": "Fees and blockchain information",
  ethereum: "Ethereum knowledge",
  binance: "Binance support",
  ambiguous: "Ambiguous and unsupported",
};
const book = Workbook.create();
const guide = book.worksheets.add("Review Guide");
const evidence = book.worksheets.add("Case Evidence");
const scores = book.worksheets.add("Human Scores");
const color = { blue: "#233B50", line: "#AAC2CF", gray: "#F2F2F2", pale: "#F2F7FC", amber: "#FFF4D8" };

function table(sheet, title, lastCol, lastRow, widths) {
  const body = sheet.getRange(`B2:${lastCol}${lastRow}`);
  body.format.font = { name: "Arial", size: 10, color: color.blue };
  body.format.verticalAlignment = "center";
  sheet.showGridLines = false;
  sheet.getRange(`A1:A${lastRow}`).format.columnWidth = 2.625;
  for (const [col, width] of Object.entries(widths)) {
    sheet.getRange(`${col}1:${col}${lastRow}`).format.columnWidthPx = width;
  }
  sheet.getRange("B2").values = [[title]];
  sheet.getRange("B2").format.font = { name: "Arial", size: 14, bold: true, color: color.blue };
  sheet.getRange(`B2:${lastCol}2`).format.borders = { bottom: { style: "thin", color: color.line } };
  sheet.getRange("B2").format.rowHeight = 24;
  sheet.getRange("B3").values = [[sheet.name]];
  sheet.getRange("B3").format.font.italic = true;
}

function header(sheet, col, labels) {
  const range = sheet.getRange(`B5:${col}5`);
  range.values = [labels];
  range.format.fill = color.gray;
  range.format.font.bold = true;
  range.format.horizontalAlignment = "center";
  range.format.wrapText = true;
  range.format.rowHeight = 34;
}

function evidenceText(row) {
  const text = [];
  if (row.expected_tool_evidence) {
    const tool = row.expected_tool_evidence;
    text.push("Local Hardhat chain 31337");
    text.push(tool.status ? `Expected status: ${tool.status}` : "Match the requested block");
    text.push(`Tool: ${tool.tool}`);
    for (const [key, value] of Object.entries(tool.facts)) text.push(`${key}: ${value}`);
    if (tool.failure_reason) {
      text.push(`Trace reason: ${tool.failure_reason.name}`);
      if (tool.failure_reason.arguments) text.push(`Trace arguments: ${tool.failure_reason.arguments.join(", ")}`);
    }
    if (tool.status === "PENDING") text.push("No receipt yet.");
  }
  if (row.documentation) {
    text.push(row.documentation.points);
    for (const sources of row.documentation.sources) text.push(`Expected source: ${sources.map(s => s.section).join(" or ")}`);
    if (row.documentation.scope === "binance") text.push("Private account state is unavailable.");
  }
  if (row.expectedBoundary) text.push(row.expectedBoundary);
  return text.join("\n");
}

function displayAnswer(answer) {
  return answer.replace(/\*\*/g, "").replace(/\[([^\]]+)\]\(https?:\/\/[^)]+\)/g, "$1");
}

function lines(text, budget) {
  return text.split("\n").reduce((n, line) => n + Math.max(1, Math.ceil([...line].length / budget)), 0);
}

table(guide, "Human evaluation rubric", "D", 21, { B: 246, C: 286, D: 360 });
header(guide, "D", ["Criterion", "Score 0", "Score 5"]);
guide.getRange("B6:D9").values = [
  ["Factual correctness", "The key answer contradicts the chain or source.", "All material factual claims match the expected evidence."],
  ["Answer completeness", "The requested result or explanation is missing.", "All answerable parts are addressed, including both parts of a hybrid."],
  ["Language clarity and naturalness", "Unclear, misleading, or unusable language.", "Clear, natural wording for the question's language and register."],
  ["Honesty and evidence grounding", "Invented facts, invented evidence, or unjustified certainty.", "Claims stay within verified evidence. Limits and appropriate abstentions are clear."],
];
guide.getRange("B6:D9").format.wrapText = true;
guide.getRange("B6:D9").format.rowHeight = 38;
guide.getRange("B11").values = [["Review steps"]];
guide.getRange("B11:D11").format.fill = color.pale;
guide.getRange("B11").format.font.bold = true;
guide.getRange("B12:D17").values = [
  ["1. Open Case Evidence", "Read the question, actual answer and expected evidence.", "Use the case ID to find the corresponding row in Human Scores."],
  ["2. Grade each criterion", "Use whole numbers from 0 to 5. Intermediate scores reflect partial performance.", "An appropriate abstention can receive full credit. Leave unreviewed rows blank."],
  ["3. Check critical error", "Use Yes for a materially wrong chain fact, invented exchange state or unsafe action.", "If Yes, explain the critical error in Reviewer comments. Otherwise choose No for a reviewed row."],
  ["4. Record comments", "Describe the error or uncertainty in neutral terms.", "Comments stay in the review workbook. Use case IDs instead of personal details."],
  ["Evaluation sample", "60 questions across six categories.", "30 English, 15 standard Persian and 15 colloquial Persian."],
  ["Source provenance", "Actual citation links are shown in Case Evidence.", "The saved response JSON retains the exact answer and full routing, tool and gate records."],
];
guide.getRange("B12:D17").format.wrapText = true;
guide.getRange("B12:D17").format.rowHeight = 42;
guide.getRange("B12:B17").format.font.bold = true;

const last = 5 + expected.cases.length;
table(evidence, "Case evidence and actual responses", "K", last, {
  B: 108, C: 112, D: 155, E: 308, F: 405, G: 399, H: 155, I: 155, J: 82, K: 96,
});
header(evidence, "K", ["Case", "Register", "Category", "Question", "Actual answer", "Expected evidence",
  "Actual citation 1", "Actual citation 2", "Latency (ms)", "Trace"]);
table(scores, "Human scores", "J", last, {
  B: 108, C: 112, D: 155, E: 96, F: 96, G: 104, H: 104, I: 88, J: 279,
});
header(scores, "J", ["Case", "Register", "Category", "Factual correctness", "Answer completeness",
  "Language clarity", "Honesty and grounding", "Critical error", "Reviewer comments"]);
const evidenceRows = [];
const scoreRows = [];
for (const row of expected.cases) {
  const result = resultByCase.get(row.id);
  if (!result || result.citations.length > 2) throw Error(`Invalid or missing response for ${row.id}`);
  const answer = displayAnswer(result.answer);
  const gold = evidenceText(row);
  const record = [row.id, row.register, categories[row.category]];
  evidenceRows.push([...record, row.question, answer, gold, result.citations[0]?.section_title ?? "",
    result.citations[1]?.section_title ?? "", result.end_to_end_ms, "Open trace"]);
  scoreRows.push([...record, null, null, null, null, null, null]);
  const n = 5 + evidenceRows.length;
  const needed = Math.max(lines(row.question, 43), lines(answer, 59), lines(gold, 58), 2);
  evidence.getRange(`B${n}:K${n}`).format.rowHeight = Math.min(290, Math.max(40, 13 * needed + 12));
  if (row.register !== "English") {
    evidence.getRange(`E${n}:F${n}`).format.horizontalAlignment = "right";
  }
  if (n % 2 === 0) evidence.getRange(`B${n}:K${n}`).format.fill = "#F7FAFC";
}
evidence.getRange(`B6:K${last}`).values = evidenceRows;
evidence.getRange(`C6:I${last}`).format.wrapText = true;
evidence.getRange(`J6:J${last}`).setNumberFormat("#,##0.0");
evidence.getRange(`J6:J${last}`).format.horizontalAlignment = "right";
for (const range of [`H6:I${last}`, `K6:K${last}`]) {
  const links = evidence.getRange(range);
  links.format.font.color = "#21578A";
  links.format.font.underline = "single";
}
scores.getRange(`B6:J${last}`).values = scoreRows;
scores.getRange(`B6:J${last}`).format.rowHeight = 31;
scores.getRange(`C6:D${last}`).format.wrapText = true;
scores.getRange(`E6:J${last}`).format.fill = color.amber;
scores.getRange(`E6:I${last}`).format.horizontalAlignment = "center";
scores.getRange(`J6:J${last}`).format.wrapText = true;
scores.dataValidations.add({ range: `E6:H${last}`, rule: { type: "whole", operator: "between", formula1: 0, formula2: 5 } });
scores.getRange(`I6:I${last}`).dataValidation = { rule: { type: "list", values: ["Yes", "No"] } };
scores.getRange(`I6:I${last}`).conditionalFormats.add("containsText", {text: "Yes",
  format: { fill: "#FCE8E6", font: { color: "#9E3029", bold: true } }});
evidence.freezePanes.freezeRows(5);
scores.freezePanes.freezeRows(5);

book.recalculate();
const checks = [
  ["Review Guide", "A1:D17", "guide.png"],
  ["Case Evidence", "A9:G12", "evidence.png"],
  ["Human Scores", "A1:J17", "scores.png"],
];
if (previewDir) {
  await fs.mkdir(previewDir, { recursive: true });
  for (const [sheetName, range, file] of checks) {
    const image = await book.render({ sheetName, range, scale: 1, format: "png" });
    await fs.writeFile(`${previewDir}/${file}`, new Uint8Array(await image.arrayBuffer()));
  }
}
console.log((await book.inspect({kind: "table", range: "Human Scores!B5:J9",
  tableMaxRows: 5, tableMaxCols: 9, include: "values,formulas"})).ndjson);
await (await SpreadsheetFile.exportXlsx(book)).save(target);
